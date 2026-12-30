"""Local, complete ledger snapshots with independent review and chat histories.

A version identifies immutable ledger data. An epoch identifies one uninterrupted
period during which that version was active. Returning to an old ledger restores
its reviews, but neither stale browser writes nor old conversations may resume.
"""

from contextlib import contextmanager
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import secrets
import sqlite3


class Conflict(ValueError):
    """The caller has an outdated view of the workspace."""


class Missing(LookupError):
    """Unknown snapshot or unavailable conversation."""


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def _encode(value):
    return json.dumps(
        value, ensure_ascii=False, allow_nan=False, separators=(",", ":"), sort_keys=True
    )


def _fingerprint(rows):
    """Ignore CSV order and equivalent representations such as 1 and 1.0."""
    digest = sha256()
    for row in sorted(rows, key=lambda r: r["id"]):
        flat = {k: int(v) if isinstance(v, float) and v.is_integer() else v for k, v in row.items()}
        digest.update(_encode(flat).encode("utf-8"))
        digest.update(b"\n")
    return digest.hexdigest()


def _integer(value, label, minimum=0):
    if type(value) is not int or not minimum <= value <= 2**63 - 1:
        raise ValueError(f"{label}须为不小于 {minimum} 的整数。")
    return value


def _text(value, label, limit, multiline=False):
    if (
        not isinstance(value, str)
        or not value.strip()
        or len(value) > limit
        or any(ord(c) < 32 and not (multiline and c in "\n\r\t") for c in value)
        or any(0xD800 <= ord(c) <= 0xDFFF for c in value)
    ):
        raise ValueError(f"{label}须为 1–{limit} 个字符。")
    return value.strip()


def _payload_epoch(payload):
    if not isinstance(payload, dict):
        raise ValueError("请提交 JSON 对象。")
    return _integer(payload.get("epoch"), "工作区版本", 1)


class Store:
    def __init__(self, directory, empty=False):
        folder = Path(directory)
        folder.mkdir(parents=True, exist_ok=True)
        self.path = folder / "cost.sqlite3"
        with self._connect(write=True) as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS snapshots (
                    version INTEGER PRIMARY KEY,
                    name TEXT NOT NULL,
                    at TEXT NOT NULL,
                    demo INTEGER NOT NULL CHECK (demo IN (0,1)),
                    size INTEGER NOT NULL,
                    fingerprint TEXT UNIQUE NOT NULL,
                    ledger TEXT NOT NULL
                )
            """)
            db.execute("""
                CREATE TABLE IF NOT EXISTS rosters (
                    version INTEGER PRIMARY KEY REFERENCES snapshots(version),
                    expected TEXT NOT NULL
                )
            """)
            db.execute("""
                CREATE TABLE IF NOT EXISTS workspace (
                    singleton INTEGER PRIMARY KEY CHECK (singleton=1),
                    version INTEGER NOT NULL REFERENCES snapshots(version),
                    epoch INTEGER NOT NULL
                )
            """)
            db.execute("""
                CREATE TABLE IF NOT EXISTS review_log (
                    version INTEGER NOT NULL REFERENCES snapshots(version),
                    alert TEXT NOT NULL,
                    rev INTEGER NOT NULL,
                    at TEXT NOT NULL,
                    entry TEXT NOT NULL,
                    PRIMARY KEY (version, alert, rev)
                )
            """)
            db.execute("""
                CREATE TABLE IF NOT EXISTS chat_log (
                    epoch INTEGER NOT NULL,
                    thread TEXT NOT NULL,
                    turn INTEGER NOT NULL,
                    at TEXT NOT NULL,
                    question TEXT NOT NULL,
                    reply TEXT NOT NULL,
                    PRIMARY KEY (epoch, thread, turn)
                )
            """)
            if db.execute("SELECT 1 FROM workspace").fetchone() is None:
                if empty:
                    rows = []
                else:
                    from . import data

                    rows = data.seeds()
                version = self._add(
                    db, "空白账本" if empty else "模拟账本", rows, _fingerprint(rows), not empty
                )
                db.execute("INSERT INTO workspace VALUES (1,?,1)", (version,))

    @contextmanager
    def _connect(self, write=False):
        db = sqlite3.connect(self.path, timeout=15)
        db.row_factory = sqlite3.Row
        try:
            with db:
                db.execute("PRAGMA foreign_keys = ON")
                # Acquire the writer lock *before* checking revision counters.
                db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
                yield db
        finally:
            db.close()

    @staticmethod
    def _add(db, name, rows, fingerprint, demo=False):
        return db.execute(
            """INSERT INTO snapshots (name,at,demo,size,fingerprint,ledger)
               VALUES (?,?,?,?,?,?)""",
            (name, _now(), int(demo), len(rows), fingerprint, _encode(rows)),
        ).lastrowid

    @staticmethod
    def _active(db, epoch=None):
        row = db.execute("SELECT version, epoch FROM workspace WHERE singleton=1").fetchone()
        if epoch is not None and epoch != row["epoch"]:
            raise Conflict("账本已切换。请刷新页面后重新核对。")
        return row["version"], row["epoch"]

    @staticmethod
    def _rows(db, version):
        row = db.execute("SELECT ledger FROM snapshots WHERE version=?", (version,)).fetchone()
        return json.loads(row["ledger"])

    @staticmethod
    def _roster(db, version):
        row = db.execute("SELECT expected FROM rosters WHERE version=?", (version,)).fetchone()
        return json.loads(row["expected"]) if row else {}

    @staticmethod
    def _reviews(db, version, key=None):
        sql = "SELECT alert,rev,at,entry FROM review_log WHERE version=?"
        params = (version,)
        if key is not None:
            sql += " AND alert=?"
            params += (key,)
        result = {}
        for row in db.execute(sql + " ORDER BY alert,rev", params):
            alert = row["alert"]
            item = dict(json.loads(row["entry"]), rev=row["rev"], at=row["at"])
            history = result.get(alert, {}).get("history", [])
            history.append(item)
            result[alert] = dict(item, history=history)
        return result

    def read(self):
        """All fields come from one SQLite read transaction."""
        with self._connect() as db:
            version, epoch = self._active(db)
            listing = [
                dict(
                    version=row["version"],
                    name=row["name"],
                    at=row["at"],
                    count=row["size"],
                    demo=bool(row["demo"]),
                    active=row["version"] == version,
                )
                for row in db.execute(
                    "SELECT version,name,at,size,demo FROM snapshots ORDER BY version DESC"
                )
            ]
            current = next(item for item in listing if item["active"])
            return dict(
                version=version,
                epoch=epoch,
                name=current["name"],
                demo=current["demo"],
                rows=self._rows(db, version),
                roster=self._roster(db, version),
                reviews=self._reviews(db, version),
                snapshots=listing,
            )

    def import_data(self, payload):
        from . import data

        epoch = _payload_epoch(payload)
        name = _text(payload.get("name"), "快照名称", 80)
        raw = payload.get("csv")
        if not isinstance(raw, str) or not raw.strip():
            raise ValueError("请提供 CSV 内容。")
        # Parse and validate the entire book before acquiring a write lock.
        rows = data.parse_csv(raw)
        if not rows:
            raise ValueError("请至少导入一条成本记录。")
        roster = data.parse_roster(payload["roster"], rows) if "roster" in payload else {}
        fingerprint = _fingerprint(rows)
        if roster:
            fingerprint = sha256((fingerprint + _encode(roster)).encode("utf-8")).hexdigest()
        with self._connect(write=True) as db:
            self._active(db, epoch)
            previous = db.execute(
                "SELECT version FROM snapshots WHERE fingerprint=?", (fingerprint,)
            ).fetchone()
            if previous is not None:
                # A duplicate may be inactive. Switching requires a separate action.
                return dict(
                    epoch=epoch, version=previous["version"], count=len(rows), duplicate=True
                )
            version = self._add(db, name, rows, fingerprint)
            if roster:
                db.execute("INSERT INTO rosters VALUES (?,?)", (version, _encode(roster)))
            db.execute("UPDATE workspace SET version=?,epoch=epoch+1 WHERE singleton=1", (version,))
            return dict(epoch=epoch + 1, version=version, count=len(rows), duplicate=False)

    def activate(self, payload):
        epoch = _payload_epoch(payload)
        version = _integer(payload.get("version"), "账本编号", 1)
        with self._connect(write=True) as db:
            current, _ = self._active(db, epoch)
            if current != version:
                if (
                    db.execute("SELECT 1 FROM snapshots WHERE version=?", (version,)).fetchone()
                    is None
                ):
                    raise Missing("账本快照不存在。")
                db.execute(
                    "UPDATE workspace SET version=?,epoch=epoch+1 WHERE singleton=1", (version,)
                )
                epoch += 1
            return dict(version=version, epoch=epoch)

    def review(self, payload):
        from . import workflow

        epoch = _payload_epoch(payload)
        key = _text(payload.get("key"), "异常编号", 500)
        rev = _integer(payload.get("rev"), "复核修订号")
        with self._connect(write=True) as db:
            version, _ = self._active(db, epoch)
            review = self._reviews(db, version, key).get(key)
            if rev != (review["rev"] if review else 0):
                raise Conflict("该异常已有新的复核意见，请刷新后重试。")
            old = None if review is None else {k: v for k, v in review.items() if k != "history"}
            entry = workflow.validate(self._rows(db, version), dict(payload, key=key), old)
            db.execute(
                "INSERT INTO review_log VALUES (?,?,?,?,?)",
                (version, key, rev + 1, _now(), _encode(entry)),
            )
            return self._reviews(db, version, key)[key]

    def ask(self, payload):
        from . import chat

        epoch = _payload_epoch(payload)
        turn = _integer(payload.get("turn"), "对话轮次")
        thread = payload.get("thread", "")
        question = _text(payload.get("question"), "问题", 1000, multiline=True)
        with self._connect(write=True) as db:
            version, _ = self._active(db, epoch)
            if thread == "":
                if turn:
                    raise Conflict("新对话必须从第 0 轮开始。")
                thread = secrets.token_hex(16)
                context = payload.get("context", {})
                if not isinstance(context, dict):
                    raise ValueError("初始查询范围须为 JSON 对象。")
            else:
                thread = _text(thread, "会话编号", 64)
                latest = db.execute(
                    """SELECT turn, reply FROM chat_log WHERE epoch=? AND thread=?
                       ORDER BY turn DESC LIMIT 1""",
                    (epoch, thread),
                ).fetchone()
                if latest is None:
                    raise Conflict("当前账本没有这段对话，请开始新对话。")
                if turn != latest["turn"]:
                    raise Conflict("已有新回复，请刷新对话后再追问。")
                # Continuations use the last persisted answer, not a client-supplied scope.
                context = json.loads(latest["reply"])["context"]
            roster = self._roster(db, version)
            reply = chat.answer(
                self._rows(db, version), question, context, self._reviews(db, version),
                **({"roster": roster} if roster else {})
            )
            db.execute(
                "INSERT INTO chat_log VALUES (?,?,?,?,?,?)",
                (epoch, thread, turn + 1, _now(), question, _encode(reply)),
            )
            return dict(thread=thread, turn=turn + 1, reply=reply)

    def conversation(self, thread):
        thread = _text(thread, "会话编号", 64)
        with self._connect() as db:
            _, epoch = self._active(db)
            turns = [
                dict(question=row["question"], reply=json.loads(row["reply"]), at=row["at"])
                for row in db.execute(
                    """SELECT at,question,reply FROM chat_log WHERE epoch=? AND thread=?
                            ORDER BY turn""",
                    (epoch, thread),
                )
            ]
            if not turns:
                raise Missing("当前账本没有这段对话。")
            return dict(thread=thread, turn=len(turns), turns=turns)
