"""Offline Chinese ledger study. Preview by default, --check to rescore, --model-dir and --out to run."""
import argparse
from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal
import hashlib
from importlib.metadata import version
import json
import os
from pathlib import Path
import re
import time

from study_cases import fixtures

REPORT = Path(__file__).resolve().parent / "docs" / "qwen-local.json"
MODEL = "Qwen2.5-1.5B-Instruct"
REVISION = "8b403126fc14f14cfc99bb4cfa72ecbc129ea677"
WEIGHTS = "0979f33d1bc58afcf696d13f57977644e7b11a6f0eec3e631d8e9463d18c0717"
SYSTEM = """你是成本分析助手。只用下列虚构账本和对话回答。记录编号按年月-项目排列，金额单位为美元。
总成本=外包人力(BPO)+内部人力(INSIDE)+机器(MACHINE)+众测(CROWD)。结算单只对账，不重复计入。结算差额=结算单−(外包+众测)。全范围包含共享资源一次。
CPH=外包人力费用合计÷FTE合计。偏差=实际−题目选定的预算或预测。环比对比相邻月份的实际。
追问沿用未改变的条件。指代多个对象且无法唯一确定时答 CLARIFY。证据不足或必要字段缺失时答 UNKNOWN，不能当成零。
只输出一个数字（保留负号）、项目短编号（多个用英文逗号分隔）、题目要求的类别代号、UNKNOWN 或 CLARIFY。不要输出单位、公式或解释。
账本
"""
LIMIT = 40
NUMBER = re.compile(r"(?:USD\s*|\$\s*)?([+-]?(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d+)?)(?:\s*(?:美元|USD))?")
PROJECTS = re.compile(r"[PS]\d{2}(?:\s*[,，]\s*[PS]\d{2})*")
CODES = {"BPO", "INSIDE", "MACHINE", "CROWD", "UNKNOWN", "CLARIFY"}


def protocol():
    return dict(checkpoint="mlx-community/" + MODEL + "-4bit", revision=REVISION,
                weights_sha256=WEIGHTS, system_prefix=SYSTEM, max_tokens=LIMIT, temperature=0,
                language="zh", tools=False, history="prior user questions and unedited assistant outputs in this thread",
                control="new conversation, identical ledger, self-contained question", attempts=1)


def messages(ledger, history, question):
    chat = [dict(role="system", content=SYSTEM + ledger)]
    for turn in history:
        chat.extend([dict(role="user", content=turn["question"]), dict(role="assistant", content=turn["output"])])
    return chat + [dict(role="user", content=question)]


def parse(raw):
    value = raw.strip().upper().replace("−", "-")
    number = NUMBER.fullmatch(value)
    if number:
        return Decimal(number[1].replace(",", ""))
    if value in CODES:
        return value
    if PROJECTS.fullmatch(value):
        return sorted(re.split(r"\s*[,，]\s*", value))
    return None


def grade(output, expected):
    target, prediction = parse(expected), parse(output)
    if target is None:
        raise ValueError("Bad reference")
    passed = target == prediction
    return dict(passed=passed, status="correct" if passed else "invalid" if prediction is None else "wrong")


def score(rows):
    def counts(items):
        return dict(total=len(items), passed=sum(r["passed"] for r in items),
                    invalid=sum(r["status"] == "invalid" for r in items))
    follow = [r for r in rows if r["control"]]
    threads = defaultdict(list)
    for r in rows:
        if r["thread"]:
            threads[r["thread"]].append(r["passed"])
    pairs = {"both": [], "control_only": [], "history_only": [], "neither": []}
    for r in follow:
        key = ("both" if r["passed"] else "control_only") if r["control"]["passed"] else (
            "history_only" if r["passed"] else "neither")
        pairs[key].append(r["id"])
    return dict(primary=counts(rows), groups={k: counts([r for r in rows if r["group"] == k])
                for k in ("cost", "attribution", "context")},
                openers=counts([r for r in rows if r["thread"] and not r["history"]]),
                followups=counts(follow), controls=counts([r["control"] for r in follow]), paired=pairs,
                threads=dict(total=len(threads), passed=sum(all(t) for t in threads.values())))


def run(predict):
    """Run primary prompts in order. Isolate each paired probe from all other turns."""
    rows, histories = fixtures(), defaultdict(list)
    for r in rows:
        hist = histories[r["thread"]] if r["thread"] else []
        r["history"] = hist.copy()
        def answer(item, prior):
            output, ms = predict(messages(r["input"], prior, item["question"]))
            if not isinstance(output, str) or type(ms) is not int or ms < 0:
                raise ValueError("Bad response")
            item.update(output=output, ms=ms, **grade(output, r["expected"]))
        answer(r, hist)
        hist.append({k: r[k] for k in ("id", "question", "en", "output")})
        if r["control"]:
            answer(r["control"], [])
    return rows


def check(report):
    if report["model"] != MODEL or report["protocol"] != protocol() or report["quantization"] != "4-bit":
        raise ValueError("Model or protocol differs")
    outputs = iter((part["output"], part["ms"]) for r in report["cases"]
                   for part in (r, r["control"]) if part)
    try:
        rows = run(lambda _: next(outputs))
    except StopIteration:
        raise ValueError("Missing responses") from None
    if rows != report["cases"] or score(rows) != report["summary"]:
        raise ValueError("Ledger, transcript, grades or counts differ")
    return report["summary"]


def evaluate(path):
    path = path.resolve(strict=True)
    digest = hashlib.sha256()
    with (path / "model.safetensors").open("rb") as weights:
        for chunk in iter(lambda: weights.read(1024 * 1024), b""):
            digest.update(chunk)
    if digest.hexdigest() != WEIGHTS:
        raise ValueError("Expected the pinned local checkpoint")
    os.environ["HF_HUB_OFFLINE"] = "1"
    from mlx_lm import generate, load
    from mlx_lm.sample_utils import make_sampler
    model, tokenizer = load(str(path), trust_remote_code=False)
    sampler = make_sampler(temp=0.0)

    def predict(chat):
        tokens = tokenizer.apply_chat_template(chat, tokenize=True, add_generation_prompt=True)
        start = time.perf_counter()
        raw = generate(model, tokenizer, prompt=tokens, max_tokens=LIMIT, sampler=sampler, verbose=False)
        return raw, round(1000 * (time.perf_counter() - start))

    rows = run(predict)
    return dict(model=MODEL, quantization="4-bit", protocol=protocol(),
                environment={k: version(k) for k in ("mlx", "mlx-lm", "transformers")},
                utc=datetime.now(timezone.utc).isoformat(timespec="seconds"), summary=score(rows), cases=rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", type=Path, nargs="?", const=REPORT)
    mode.add_argument("--model-dir", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if bool(args.model_dir) != bool(args.out):
        parser.error("Use both --model-dir and a new --out path")
    if args.model_dir:
        if args.out.exists():
            parser.error("Choose a new file to preserve the recorded run")
        report = evaluate(args.model_dir)
        summary = check(report)
        with args.out.open("x", encoding="utf-8") as target:
            json.dump(report, target, ensure_ascii=False, indent=2)
            target.write("\n")
    elif args.check:
        summary = check(json.loads(args.check.read_text(encoding="utf-8")))
    else:
        rows = fixtures()
        summary = dict(protocol=protocol(), primary=len(rows), controls=sum(bool(r["control"]) for r in rows))
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
