"use strict";
const panel = $("#panel"),
  conversation = $("#conversation"),
  records = $("#records");
let timer,
  request = 0,
  chatState,
  asking = false;
function say(s) {
  const toast = $("#toast");
  const parent = [records, conversation, panel].find((d) => d.open) || document.body;
  parent.append(toast);
  toast.textContent = s;
  toast.hidden = false;
  clearTimeout(timer);
  timer = setTimeout(() => {
    toast.hidden = true;
  }, 5000);
}
async function api(path, payload) {
  const res = await fetch(
    "/api/" + path,
    payload
      ? {
          method: "POST",
          headers: { "Content-Type": "application/json", "X-Cost": "1" },
          body: JSON.stringify({ epoch: D.epoch, ...payload }),
        }
      : {},
  );
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || "请求失败");
  return data;
}
function closeAll() {
  for (const el of [records, conversation, panel]) if (el.open) el.close();
}
async function load(q = {}) {
  const id = ++request;
  const data = await api("view?" + new URLSearchParams(q));
  if (id !== request) return;
  if (!D || D.epoch !== data.epoch || JSON.stringify(D.q) !== JSON.stringify(data.q)) {
    chatState = null;
    reviewFilter = ruleFilter = billFilter = "";
  }
  D = data;
  if (!D.options.month.length) tab = "data";
  draw();
}
function openTab(next) {
  closeAll();
  tab = next;
  draw();
  window.scrollTo(0, 0);
}
function modal(el, title, sub, body, extra = "") {
  if (el.contains($("#toast"))) document.body.append($("#toast"));
  el.innerHTML = `<div class="modalHeader"><div><small>${sub}</small><h2>${title}</h2></div><div class="row">${extra}<button type="button" aria-label="关闭" data-act="close">${icon("close")}</button></div></div>${body}`;
  if (!el.open) el.showModal();
  el.scrollTop = 0;
}
function showHelp() {
  modal(
    panel,
    "指标与边界",
    "COST INTELLIGENCE",
    `<div class="body">${meta({
      自动选版: "全账本按月选择有业务项目覆盖的最新预测 R2 → R1 → 年初预算。个别项目缺预测时不回填。",
      成本与账单:
        "总成本 = BPO 人力 + 众测 + 内部人力 + 机器。BPO 总账含众测，结算单用于核对。缺机器费用时只显示已知小计。",
      计划偏差: "同月实际 − 所选计划。正数代表超计划，负数代表低于计划。年初执行率只与年初预算比较。",
      "BPO CPH":
        "外包人力成本 ÷ 同月外包 FTE，单位为美元 / FTE·月，不含众测。HC 为内部人数，人数与全职当量都不跨月累加。",
      "CPC 与 AHT":
        "CPC 为总成本 ÷ 有效产出。AHT 为按产出加权的平均处理时长，单位为秒。共享资源不分摊到单一项目。",
      缺口与归因:
        "没有参照值或分母为零时不计算比例。信号由演示规则生成，业务记录是待核查的线索，人工确认需保留证据。",
      问成本:
        "本机规则解析中英文问题，沿用月份、范围与指标。可追问“上月呢？”或“为什么？”。新对话从当前看板范围开始。",
      存储范围: "单机演示。账本、复核与问答保存在本机数据库，请仅导入可公开或已去标识的数据。",
    })}</div>`,
  );
}
function detail(id) {
  const p = D.projects.find((v) => v.row.id === id),
    r = p.row;
  const list = D.alerts.filter((a) => a.row_id === id);
  const breakdown = [...Object.entries(specs), ["total", "总计"]].map(([k, title]) => [
    title,
    usd(p.prior[k]),
    usd(p[k]),
    delta(diff(p[k], p.prior[k])),
  ]);
  modal(
    panel,
    ledgerText(p.name),
    `${p.month}　 /　 ${ledgerText(r.line)}　 /　 ${h(r.id)}`,
    `<div class="body">
 <div class="row">${tag("负责人 · " + r.owner)}${tag(r.vendor)}${tag(r.language)}</div>
 ${strip(info("当月实际", usd(p.total)), info(planName(p.plan), usd(p.budget)), info("计划偏差", delta(p.gap)))}
 <p>同月实际减计划 · 内部人力 ${delta(p.inside_gap)}，其余三类合计 ${delta(p.other_gap)}。计划仅单列内部人力。</p>
 <h3>费用变化 · 环比</h3>${table(["分项", p.prior.month, p.month, "月间变动"], breakdown)}
 <p>月间变动用于定位核查方向。计划偏差采用同月预算或预测，两者基准不同。</p>
 ${meta({ "年初 / R1 / R2": [r.base, r.r1, r.r2].map(usd).join(" · "), "总账 / 结算 / 账差": usd(p.external) + " / " + usd(p.billed) + " / " + delta(p.fee_gap), "BPO CPH": usd(p.bpo) + " ÷ " + num(p.fte) + " FTE = " + usd(p.cph), 业务记录: r.event ? ledgerText(r.event) : "暂无" })}
 <h3>需要核查的信号</h3>${signals(list, true)}
 <div class="row space">${btn("focus", "在看板查看", id, "primary")}${btn("evidence", "查底表", id)}${btn("projectChat", "追问该项目", id)}</div></div>`,
  );
}
function edit(key) {
  const a = D.alerts.find((v) => v.key === key),
    r = a.review || {};
  const amount = a.unit === "hc" ? (v) => num(v) + " 人" : usd;
  const field = (k, title, placeholder = "") =>
    `<label>${title}<textarea name="${k}" rows="2" maxlength="800" placeholder="${placeholder}" ${k === "note" ? "required" : ""}>${h(r[k])}</textarea></label>`;
  const history = [...(r.history || [])]
    .reverse()
    .map(
      (i) =>
        `<details><summary>#${i.rev}　${D.status[i.status]}　${dateTime(i.at)}</summary>${meta({ 说明: verbatim(i.note), 证据: verbatim(i.evidence || "—"), 标签: h(i.tags.join("、") || "—"), 影响金额: usd(i.amount), 行动: verbatim([i.owner, i.due, i.action].join(" ")), 复盘: verbatim(i.followup) })}</details>`,
    )
    .join("");
  modal(
    panel,
    ledgerText(a.project) + " · " + a.title,
    `${a.month}　 /　 ${a.basis}　 /　 ${D.status[a.status]}`,
    `<div class="body">
 ${strip(info("参照", amount(a.reference)), info("当月", amount(a.value)), info("偏差 " + pct(a.rate, true), delta(a.delta, amount)))}
 <div class="note"><strong>${a.label}</strong><p>${a.hint}</p><p>业务记录 · ${a.event ? ledgerText(a.event) : "暂无"}</p>${btn("detail", "查看项目与原始账单 " + icon("arrow"), a.row_id, "link")}</div>
 <h3>人工复核</h3>
 <form id="reviewForm" data-key="${h(key)}" data-rev="${r.rev || 0}">
 <div class="pair"><label>复核状态<select name="status">${opts(Object.fromEntries(D.next[a.status].map((k) => [k, D.status[k]])), a.status)}</select></label>
 <label>影响金额 · USD（可选）<input name="amount" type="number" step="0.01" placeholder="实际增加填正数" value="${r.amount != null ? r.amount / 100 : ""}"></label></div>
 <fieldset><legend>原因标签 · 可多选</legend>${D.tags.map((t) => `<label><input type="checkbox" name="tags" value="${t}" ${r.tags?.includes(t) ? "checked" : ""}>${t}</label>`).join("")}</fieldset>
 ${field("note", "核查说明 *", "记录已核查的事实和待补信息")}${field("evidence", "证据", "如模拟工单编号、核对结果或凭证摘要")}
 <div class="pair"><label>跟进人<input maxlength="60" name="owner" value="${h(r.owner)}"></label><label>截止日期<input type="date" name="due" value="${h(r.due)}"></label></div>
 ${field("action", "行动计划")}${field("followup", "复盘结论")}
 <p>已确认需标签与证据。进入行动中需跟进人、截止日期及计划，填写复盘后才可关闭。每次保存会追加一版历史。</p>
 <div class="row"><button class="primary">保存复核</button>${btn("close", "取消")}</div>
 </form>${history ? "<h3>复核历史</h3>" + history : ""}</div>`,
  );
}
async function evidence(ids) {
  const rows = await api("records?" + new URLSearchParams({ ids, epoch: D.epoch }));
  modal(
    records,
    "底表证据",
    `V${D.version}　 /　 ${rows.length} 条记录　 /　 USD`,
    `<div class="body">${rows
      .map(
        (r, i) =>
          `<details ${i === 0 ? "open" : ""}><summary>${r.month} · ${ledgerText(r.project)} · ${h(r.id)}</summary>${meta(
            {
              业务线与负责人: ledgerText(r.line + " / " + r.owner),
              供应商与语种: ledgerText(r.vendor + " / " + r.language),
              ...Object.fromEntries(Object.entries(specs).map(([k, title]) => [title, usd(r[k])])),
              结算单: usd(r.billed),
              "年初总额 / 内部": usd(r.base) + " / " + usd(r.base_inside),
              "R1 总额 / 内部": usd(r.r1) + " / " + usd(r.r1_inside),
              "R2 总额 / 内部": usd(r.r2) + " / " + usd(r.r2_inside),
              "FTE / 目标": num(r.fte) + " / " + num(r.fte_goal),
              "HC / 目标": num(r.hc) + " / " + num(r.hc_goal),
              有效产出: num(r.output),
              "AHT 秒 / 目标": num(r.seconds) + " / " + num(r.seconds_goal),
              业务记录: ledgerText(r.event || "—"),
            },
          )}</details>`,
      )
      .join("")}</div>`,
  );
}

function cache(value) {
  const key = "cost-thread-v1";
  try {
    if (value === undefined) {
      const saved = JSON.parse(localStorage.getItem(key));
      return saved?.scope === JSON.stringify([D.epoch, D.q]) ? saved.thread : "";
    }
    localStorage.setItem(key, JSON.stringify({ scope: JSON.stringify([D.epoch, D.q]), thread: value }));
  } catch {
    return "";
  }
}
async function showChat(fresh = false, context = D.q, question = "") {
  if (asking) return;
  closeAll();
  if (fresh) cache("");
  if (fresh || !chatState) {
    const thread = cache();
    chatState = { thread: "", turn: 0, turns: [], context };
    if (thread) {
      try {
        Object.assign(chatState, await api("thread?thread=" + encodeURIComponent(thread)));
      } catch {
        cache("");
      }
    }
  }
  paintChat();
  if (question) await ask(Lang.t(question));
}
function replyHtml(text) {
  // Evidence belongs to the reviewer and must keep its exact wording.
  return text.split("\n").map((line) => {
    const [prefix, ...rest] = line.split(" · ");
    if (["核查证据", "核查记录"].includes(prefix) || (!D.demo && prefix === "当月业务记录（仅供核查）"))
      return h(prefix) + " · " + verbatim(rest.join(" · "));
    return h(line);
  }).join("\n");
}
function chatScope(q) {
  const projectNames = [["", "全部项目"], ...D.options.project.map(p => [p, p])];
  const months = [...new Set([...D.options.month, q.month])].sort().reverse();
  const unique = q.intent === "ranking" && !q.multiple && q.winner;
  return `<details class="chat-scope">
    <summary><small>当前范围　${shortScope(q)}</small><span>调整范围</span></summary>
    <form id="chatScopeForm">
      <label>月份<select name="month">${opts(Object.fromEntries(months.map(m=>[m,m])),q.month)}</select></label>
      <label>项目<select name="project">${opts(Object.fromEntries(projectNames),q.project,!D.demo)}</select></label>
      <label>对比版本<select name="plan">${opts(D.plans,q.plan)}</select></label>
      <button class="small">按此范围开新对话</button>
    </form>
  </details>${unique ? `<small class="referent">“它”指首位项目 · ${ledgerText(q.winner)}</small>` : ""}`;
}

function paintChat() {
  const { turns, context } = chatState;
  const last = turns.at(-1)?.reply;
  const suggestions = last?.suggestions?.length
    ? last.suggestions
    : ["哪个项目超预算最多？", "总成本是多少？", "BPO CPH 是多少？", "有哪些异常？"];
  const history = turns
    .map(
      ({ question, reply: r }, i) =>
        `<div class="question" translate="no">${h(question)}</div><div class="reply"><small>${h(r.title)} · ${planName(r.context.plan) || "当前范围"}</small><div>${replyHtml(r.text)}</div><div class="row">${r.refs.length ? btn("evidence", "查底表 · " + r.refs.length, r.refs.join(","), "small") : ""}${r.clarification ? "" : btn("fromChat", (r.context.intent === "ranking" && r.context.winner ? "查看首位项目 " : r.context.intent === "ranking" ? "查看排名范围 " : "在看板查看 ") + icon("arrow"), i, "small")}</div></div>`,
    )
    .join("");
  modal(
    conversation,
    "问成本",
    "本机规则问答　 /　 V" + D.version,
    `<div id="turns" aria-live="polite">${history || `<div class="intro">${icon("chat")}<h2>从当前看板开始提问</h2><p>问金额、比较计划或找出异常项目。先问排名，再问“为什么？”，会沿用第一名的项目。可随时查阅引用的底表。</p></div>`}</div>
 <div class="compose">${chatScope(last?.context || context)}
 <div class="row suggestions">${suggestions.map((s) => btn("suggest", h(s), s, "small")).join("")}</div>
 <form id="askForm"><input name="question" placeholder="输入问题，按回车发送" aria-label="成本问题" required maxlength="1000" autocomplete="off"><button class="primary" aria-label="发送问题">${icon("send")}</button></form>
 <small>仅查本机账本 · 回答保留提问当时的复核状态</small></div>`,
    btn("newChat", "新对话", "", "small"),
  );
  $("#turns").scrollTop = $("#turns").scrollHeight;
  $("#askForm input").focus({ preventScroll: true });
}
async function ask(question) {
  if (asking || !question.trim()) return;
  asking = true;
  const state = chatState;
  const field = $("#askForm input");
  field.disabled = true;
  try {
    const { thread, turn, reply } = await api("ask", {
      question,
      thread: state.thread,
      turn: state.turn,
      context: state.context,
    });
    if (chatState !== state) return;
    state.thread = thread;
    state.turn = turn;
    state.turns.push({ question, reply });
    window.dispatchEvent(new CustomEvent("cost-question", { detail: {
      ranked: reply.context.intent === "ranking", clarification: reply.clarification,
    } }));
    cache(thread);
    if (conversation.open) paintChat();
  } finally {
    asking = false;
    field.disabled = false;
  }
}
async function click(button) {
  const { act, id } = button.dataset;
  if (act === "go") return openTab(id);
  if (act === "close") return button.closest("dialog").close();
  if (act === "filters") {
    expanded = !expanded;
    draw();
  }
  if (act === "reset") {
    expanded = false;
    reviewFilter = ruleFilter = billFilter = "";
    await load();
  }
  if (act === "month") await load({ ...D.q, month: id });
  if (act === "help") showHelp();
  if (act === "detail") detail(id);
  if (act === "review") edit(id);
  if (act === "focus" || act === "projectChat") {
    const p = D.projects.find((r) => r.row.id === id);
    const context = { ...D.q, project: p.name };
    if (act === "projectChat") return showChat(true, context, "成本偏差是多少？");
    await load(context);
    openTab("home");
  }
  if (act === "chat") await showChat();
  if (act === "ask") await showChat(true, D.q, id);
  if (act === "newChat") await showChat(true);
  if (act === "suggest") await ask(chatState.turns.at(-1)?.reply.context.pending_project && !D.demo ? id : Lang.t(id));
  if (act === "evidence") await evidence(id);
  if (act === "fromChat") {
    const context = chatState.turns[Number(id)].reply.context;
    const query = Object.fromEntries(Object.keys(D.q).map((k) => [k, context[k] || ""]));
    if (context.intent === "ranking" && context.winner) query.project = context.winner;
    const next =
      context.intent === "alerts"
        ? "review"
        : context.intent === "missing" || ["billed", "fee_gap"].includes(context.metric)
          ? "billing"
          : ["fte", "hc", "cph", "seconds", "cpc", "output"].includes(context.metric)
            ? "people"
            : context.intent === "ranking"
              ? "projects"
              : "home";
    order = context.metric === "gap" ? "gap" : context.metric === "cph" ? "cph" : "known";
    expanded = Object.keys(labels)
      .slice(1)
      .some((k) => query[k]);
    await load(query);
    openTab(next);
    if (context.intent === "ranking" && context.winner && D.projects.length === 1)
      detail(D.projects[0].row.id);
  }
  if (act === "activate") {
    await api("activate", { version: Number(id) });
    await load();
    say("已切换到 V" + D.version + "，之前的复核记录仍在原版本中。");
  }
}
function failure(e) {
  say(e.message || "请检查本地服务后重试。");
}
document.addEventListener("click", (e) => {
  const b = e.target.closest("[data-act]");
  if (b) click(b).catch(failure);
});
document.addEventListener("change", (e) => {
  const k = e.target.dataset.pick,
    v = e.target.value;
  if (!k) return;
  if (k === "order") order = v;
  else if (k === "billFilter") billFilter = v;
  else if (k === "reviewFilter") reviewFilter = v;
  else if (k === "ruleFilter") ruleFilter = v;
  else {
    load({ ...D.q, [k]: v }).catch(failure);
    return;
  }
  draw();
});
for (const evt of ["mouseover", "focusin", "mouseout", "focusout"])
  document.addEventListener(evt, (e) => {
    const b = e.target.closest(".bar");
    if (!b) return;
    $("#readout").textContent =
      evt === "mouseout" || evt === "focusout"
        ? $(".bar.chosen")?.dataset.hint || "选择月份查看明细"
        : b.dataset.hint;
  });
async function submit(form) {
  const values = new FormData(form),
    payload = Object.fromEntries(values);
  if (form.id === "startQuery") {
    if (asking || !payload.question.trim()) return;
    await showChat(true, D.q);
    await ask(payload.question);
    form.reset();
    return;
  }
  if (form.id === "chatScopeForm") {
    const prior = chatState.turns.at(-1)?.reply.context || chatState.context;
    const scope = Object.fromEntries(Object.keys(D.q).map(k => [k, prior[k] || ""]));
    return showChat(true, { ...scope, ...payload });
  }
  if (form.id === "askForm") return ask(payload.question);
  if (form.id === "reviewForm") {
    const key = form.dataset.key;
    const saved = await api("review", {
      ...payload,
      rev: Number(form.dataset.rev),
      key,
      tags: values.getAll("tags"),
      amount: payload.amount === "" ? null : Math.round(Number(payload.amount) * 100),
    });
    await load({ ...D.q, epoch: D.epoch });
    if (panel.open) edit(key);
    say("已保存第 " + saved.rev + " 版复核 · " + D.status[saved.status]);
  }
  if (form.id === "importForm") {
    if (payload.file.size > 4 * 1024 * 1024) throw new Error("CSV 超过 4 MiB，请分成完整的小账本。");
    const csv = new TextDecoder("utf-8", { fatal: true }).decode(await payload.file.arrayBuffer());
    const request = { name: payload.name, csv };
    if (payload.roster?.name) {
      if (payload.roster.size > 1024 * 1024) throw new Error("应报名单不是有效的 CSV。");
      request.roster = new TextDecoder("utf-8", { fatal: true }).decode(await payload.roster.arrayBuffer());
    }
    const r = await api("import", request);
    if (!r.duplicate) await load();
    say(
      r.duplicate
        ? "与 V" + r.version + " 内容一致，当前版本未变。"
        : "已启用 V" + r.version + " · " + r.count + " 条记录",
    );
  }
}
document.addEventListener("submit", (e) => {
  e.preventDefault();
  const btn = e.submitter;
  if (btn?.disabled) return;
  if (btn) btn.disabled = true;
  submit(e.target)
    .catch(failure)
    .finally(() => {
      if (btn) btn.disabled = false;
    });
});
for (const el of [panel, conversation, records]) {
  el.addEventListener("close", () => {
    if (!el.open && el.contains($("#toast"))) {
      $("#toast").hidden = true;
      document.body.append($("#toast"));
    }
  });
}
load().catch((e) => {
  $("#view").textContent = "未能读取账本。" + e.message;
});
