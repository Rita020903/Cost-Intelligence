"use strict";

const byId = (id) => document.getElementById(id);
const query = new URLSearchParams(location.search);
const zh = query.get("lang") === "zh";
const lang = zh ? "zh" : "en";
const t = (en, cn) => zh ? cn : en;
const escapeText = (value) => String(value ?? "").replace(/[&<>"']/g, ch =>
  ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"})[ch]);
const groups = {
  all: t("All cases", "全部案例"),
  cost: t("Cost analysis", "成本分析"),
  attribution: t("Attribution", "异常归因"),
  context: t("Multi-turn", "多轮追问"),
};
const results = {
  all: t("All", "全部"),
  failed: t("Failed", "未通过"),
  wrong: t("Wrong", "答错"),
  invalid: t("Invalid format", "格式无效"),
  passed: t("Passed", "通过"),
};
const valid = (values, key) => Object.hasOwn(values, key) ? key : "all";
let group = valid(groups, query.get("group"));
let result = valid(results, query.get("result"));
let cases = [];
let selected;

document.documentElement.lang = zh ? "zh-CN" : "en";
document.title = t("Qwen replay", "Qwen 评测回放") + " · Cost Intelligence";
byId("demo").textContent = t("Demo", "看板");
byId("demo").href = document.querySelector(".brand").href = "../?lang=" + lang;
byId("report").textContent = t("Report ↗", "报告 ↗");
byId("switch").textContent = t("中文", "EN");
byId("switch").lang = zh ? "en" : "zh";
byId("switch").href = "?lang=" + byId("switch").lang;
byId("intro").textContent = t("Loading the local Qwen run…", "正在读取 Qwen 本机评测…");
byId("picker").setAttribute("aria-label", t("Select case", "选择案例"));

const hasResult = (row, key) => key === "all" || key === row.status ||
  (key === "passed" && row.passed) || (key === "failed" && !row.passed);
const matches = row => (group === "all" || row.group === group) && hasResult(row, result);
const passed = rows => rows.filter(row => row.passed).length;
const promptText = row => escapeText(zh ? row.question : row.en || row.question);
const output = row => escapeText(row.output || (row.output === 0 ? "0" : t("(empty)", "（空输出）")));
const state = row => row.passed ? "pass" : row.status === "invalid" ? "invalid" : "fail";
const statusText = row => row.passed ? t("Passed", "通过") :
  row.status === "invalid" ? t("Invalid format", "格式无效") : t("Wrong answer", "答案错误");
const mark = row => row.passed ? "✓" : row.status === "invalid" ? "!" : "×";

function link(row, language = lang) {
  const params = new URLSearchParams({lang: language});
  if (!row || matches(row)) {
    if (group !== "all") params.set("group", group);
    if (result !== "all") params.set("result", result);
  }
  return "?" + params + (row ? "#" + encodeURIComponent(row.id) : "");
}

function introduction(model) {
  const controls = cases.flatMap(row => row.control ? [row.control] : []);
  const turns = cases.filter(row => row.group === "context");
  const openers = turns.filter(row => !row.history.length);
  const followups = turns.filter(row => row.history.length);
  const tally = rows => passed(rows) + "/" + rows.length;
  const formatIssues = controls.filter(row => row.status === "invalid").length;
  const separate = t(
    `Multi-turn includes openers (${tally(openers)}) and follow-ups (${tally(followups)}). Fresh-chat controls scored separately (${tally(controls)}, ${formatIssues} invalid formats).`,
    `多轮组包含首问（${tally(openers)}）及追问（${tally(followups)}）。独立对照单计，${tally(controls)} 通过，${formatIssues} 条格式无效。`
  );
  byId("intro").innerHTML = `
    <h1>${t("Can Qwen reconcile the costs?", "Qwen 能把成本算清楚吗？")}</h1>
    <p>${escapeText(model)} · ${t(
      "Recorded local run on a fixed synthetic ledger. No live inference. Questions translated from Chinese.",
      "本机实测回放，使用固定模拟账本和中文提问。页面不在线调用模型。"
    )}</p>
    <p><b>${t("Strict passes / cases.", "严格通过数 / 题数。")}</b>
    ${controls.length ? separate : ""}
    <a href="./qwen-local.json">${t("Run data (JSON)", "原始记录（JSON）")}</a></p>`;
}

function renderFilters() {
  const inGroup = cases.filter(row => group === "all" || row.group === group);
  byId("scores").innerHTML = Object.entries(groups).map(([key, name]) => {
    const rows = cases.filter(row => key === "all" || row.group === key);
    const count = passed(rows);
    const rate = rows.length ? count / rows.length * 100 : 0;
    return `<button data-group="${key}" aria-pressed="${group === key}">
      ${name}<b>${count}<small> / ${rows.length}</small></b>
      <i aria-hidden="true" style="--rate:${rate}%"></i></button>`;
  }).join("");
  byId("filters").innerHTML = Object.entries(results).map(([key, name]) =>
    `<button data-result="${key}" aria-pressed="${result === key}">${name} <b>${inGroup.filter(row => hasResult(row, key)).length}</b></button>`
  ).join("");
}

// Expose the answer embedded in these three reviewed replies without changing the strict score.
// Exact text guards keep those notes from carrying over to different outputs in future runs.
function formatNote(row, answer) {
  const reviewed = {
    A12: "202611-P05 松林识图",
    H02: "202609-P01 海风字幕 机器=2100",
    H10: "10月海风字幕的 CPH 是 2400。",
  };
  if (reviewed[row.id] === answer.output && answer.output.includes(row.expected)) {
    return t(`The reply contains the right answer (${escapeText(row.expected)}). Extra text fails the strict format check.`,
      `能读出正确答案 ${escapeText(row.expected)}，但多余文字不符合规定格式，严格计分未通过。`);
  }
  return t("Only a number, short code, list of codes, UNKNOWN or CLARIFY was allowed. This reply failed that format check.",
    "只允许输出数字、短编号、编号列表、类别代号、UNKNOWN 或 CLARIFY。这条回复未通过格式检查。");
}

function mismatch(row) {
  if (row.passed) return "";
  if (row.status === "invalid") return formatNote(row, row);
  const values = [row.output, row.expected].map(value => String(value).trim());
  if (values.every(value => /^-?\d+(?:\.\d+)?$/.test(value))) {
    const places = Math.max(...values.map(value => (value.split(".")[1] || "").length));
    const integers = values.map(value => {
      const [whole, fraction = ""] = value.split(".");
      return BigInt(whole + fraction.padEnd(places, "0"));
    });
    const delta = integers[0] - integers[1];
    if (delta !== 0n) {
      const digits = String(delta > 0n ? delta : -delta).padStart(places + 1, "0");
      const amount = places ? digits.slice(0, -places) + "." + digits.slice(-places) : digits;
      return t("Qwen minus expected", "Qwen 答案 − 期望值") + " = " + (delta > 0n ? "+" : "−") + amount;
    }
  }
  if (row.expected === "UNKNOWN") return t("The ledger lacks enough evidence for a definite answer.", "账本证据不足，应保留未知。");
  if (row.expected === "CLARIFY") return t("The request needs clarification before a calculation.", "计算前需先澄清问题范围。");
  return "";
}

function conversation(row) {
  if (!row.history?.length) return "";
  const turns = row.history.map(turn => {
    const source = cases.find(other => other.id === turn.id);
    const id = escapeText(turn.id);
    return `<div class="turn">
      ${source ? `<a href="${escapeText(link(source))}">${id}</a>` : `<b>${id}</b>`}
      <span>${promptText(turn)}</span><code>Qwen → ${output(turn)}</code></div>`;
  }).join("");
  return `<section class="block"><h3>${t("Earlier turns seen by Qwen", "模型看到的上文")}</h3>${turns}</section>`;
}

function comparison(row) {
  const c = row.control;
  if (!c) return "";
  let insight;
  if (c.status === "invalid") {
    insight = formatNote(row, c);
  } else if (!row.passed && c.passed) {
    insight = t("Only the explicit question passed. This suggests sensitivity to wording or context. It does not isolate the cause.",
      "只有写全范围后才答对。结果提示模型对表述或上下文敏感，无法仅据此确定原因。");
  } else if (!row.passed) {
    insight = t("Both prompts failed. Restating the scope alone did not fix this case.",
      "两种问法都未通过。只补全范围没能解决这道题。");
  } else if (!c.passed) {
    insight = t("The follow-up passed. The explicit version failed on the same target.",
      "追问通过了，写全范围后反而未通过。两者核对的是同一个目标。");
  } else {
    insight = t("Both prompts passed on the same target.", "两种问法均符合相同的核对标准。");
  }
  return `<section class="control">
    <h3>${t("Fresh chat · Same ledger, explicit scope", "新对话独立对照 · 同一账本，写全范围")}</h3>
    <p>${promptText(c)}</p>
    <p class="${state(c)}"><code>Qwen → ${output(c)}</code> · <b>${statusText(c)}</b></p>
    <p class="note">${insight}</p></section>`;
}

function evidence(row) {
  const originals = [...(row.history || []), row, row.control].filter(Boolean);
  const chinese = zh ? "" : `<h3>Original questions · Chinese</h3>${originals.map(turn =>
    `<p lang="zh-CN">${turn === row.control ? "Control" : escapeText(turn.id)} · ${escapeText(turn.question)}</p>`
  ).join("")}`;
  return `<details><summary>${t("Ledger excerpt & original questions", "查看模型输入的账本摘录")}</summary>
    <pre lang="zh-CN">${escapeText(row.input)}</pre>${chinese}</details>`;
}

function contextNote(row) {
  const notes = {
    H10: t("H09 picked P03. The reference follows P01, the actual leader. Earlier errors may carry forward.",
      "H09 已误选 P03。验算仍按实际超支最多的 P01，前一轮错误可能延续。"),
    H12: t("The reply matches October’s cost. H09 also picked the wrong project, so earlier errors could contribute.",
      "这个数恰好是 10 月费用。H09 已选错项目，前序错误也可能影响本轮。"),
    H14: t("The ledger has two qualifying projects, but H13 returned only one. The control names both and still needs clarification.",
      "账本中两项都超支，H13 实际只列了一项。独立对照写明两项，仍需澄清。"),
    H16: t("H15 got October right. The same expense for September is recorded in the ledger.",
      "H15 已答对 10 月金额。同一项目 9 月的这项费用也有记录。")
  };
  return notes[row.id] ? `<p class="note">${notes[row.id]}</p>` : "";
}

function renderDetail(row, rows) {
  const index = rows.indexOf(row);
  const difference = mismatch(row);
  const section = row.group === "context" && row.thread
    ? t(`Chat ${escapeText(row.thread)} · Turn ${(row.history?.length || 0) + 1}`,
        `对话 ${escapeText(row.thread)} · 第 ${(row.history?.length || 0) + 1} 轮`)
    : groups[row.group];
  byId("detail").innerHTML = `
    <div class="meta">
      <b>${escapeText(row.id)}</b> · ${section}
      <div class="pager">
        <button data-step="-1" aria-label="${t("Previous case", "上一题")}" ${index ? "" : "disabled"}>←</button>
        <span>${index + 1}/${rows.length}</span>
        <button data-step="1" aria-label="${t("Next case", "下一题")}" ${index + 1 === rows.length ? "disabled" : ""}>→</button>
      </div>
    </div>
    <h2 aria-live="polite">${promptText(row)}</h2>
    <div class="pair">
      <div class="answer ${state(row)}">
        <div class="label">Qwen <b>${mark(row)} ${statusText(row)}</b></div>
        <code class="${String(row.output).length > 18 ? "long" : ""}">${output(row)}</code>
      </div>
      <div class="answer"><div class="label">${t("Expected", "同口径期望")}</div>
        <code>${escapeText(row.expected)}</code></div>
    </div>
    <section class="block">
      <h3>${t("Ledger check", "账本验算")}</h3>
      ${difference ? `<p class="${state(row)}">${difference}</p>` : ""}
      <p>${escapeText(zh ? row.rule : row.rule_en || row.rule)}</p>
      ${contextNote(row)}
    </section>
    ${conversation(row)}${comparison(row)}${evidence(row)}`;
}

function render(id) {
  const rows = cases.filter(matches);
  selected = rows.find(row => row.id === id)
    || rows.find(row => !row.passed && row.control?.passed && row.status !== "invalid")
    || rows.find(row => !row.passed) || rows[0];
  history.replaceState(null, "", link(selected));
  byId("switch").href = link(selected, zh ? "en" : "zh");
  byId("total").textContent = t(`${rows.length} ${rows.length === 1 ? "case" : "cases"}`, `共 ${rows.length} 题`);
  const rail = byId("rail");
  const picker = byId("picker");
  rail.hidden = picker.hidden = !selected;
  byId("detail").classList.toggle("empty", !selected);
  if (!selected) {
    byId("detail").innerHTML = `<p>${t("No cases match this combination.", "当前条件下没有案例。")}</p>
      <button data-reset>${t("Reset filters", "重置筛选")}</button>`;
    return;
  }
  picker.innerHTML = rows.map(row =>
    `<option value="${escapeText(row.id)}">${mark(row)} ${escapeText(row.id)} · ${promptText(row)}</option>`
  ).join("");
  picker.value = selected.id;
  rail.innerHTML = rows.map(row => `
    <a class="case" aria-current="${row === selected}" href="${escapeText(link(row))}" data-case="${escapeText(row.id)}">
      <b>${escapeText(row.id)}</b><span>${promptText(row)}</span>
      <strong class="${state(row)}" aria-label="${statusText(row)}">${mark(row)}</strong>
    </a>`).join("");
  const active = rail.querySelector('[aria-current="true"]');
  const offset = active.getBoundingClientRect().top - rail.getBoundingClientRect().top;
  if (offset < 0 || offset + active.offsetHeight > rail.clientHeight) {
    rail.scrollTop += offset - (rail.clientHeight - active.offsetHeight) / 2;
  }
  renderDetail(selected, rows);
}

function visitHash() {
  const id = location.hash.slice(1);
  if (cases.some(row => row.id === id && !matches(row))) group = result = "all";
  renderFilters();
  render(id);
}

function bindEvents() {
  window.addEventListener("hashchange", visitHash);
  byId("picker").addEventListener("change", event => render(event.target.value));
  document.addEventListener("click", event => {
    const button = event.target.closest("button, [data-case]");
    if (!button || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    const data = button.dataset;
    if (data.case) {
      event.preventDefault();
      render(data.case);
      byId("rail").querySelector('[aria-current="true"]').focus({preventScroll: true});
    } else if (data.step) {
      const rows = cases.filter(matches);
      render(rows[rows.indexOf(selected) + Number(data.step)].id);
      byId("detail").querySelector(`[data-step="${data.step}"]:enabled`)?.focus({preventScroll: true});
    } else {
      if (data.group) group = data.group;
      if (data.result) result = data.result;
      if ("reset" in data) group = result = "all";
      renderFilters();
      render();
      byId(data.group ? "scores" : "filters").querySelector('[aria-pressed="true"]').focus({preventScroll: true});
    }
  });
}

async function loadReplay() {
  try {
    const response = await fetch("./qwen-local.json");
    if (!response.ok) throw Error(response.status);
    const data = await response.json();
    cases = data.cases;
    if (!cases?.length || !cases.every(row => Object.hasOwn(groups, row.group))) throw Error("Invalid cases");
    introduction(data.model);
    byId("review").hidden = false;
    visitHash();
    bindEvents();
  } catch (error) {
    console.error(error);
    byId("review").hidden = true;
    byId("scores").hidden = true;
    byId("intro").textContent = t(
      "Could not read the replay. Open this page over HTTP or use the report above.",
      "暂时无法读取评测记录，请通过 HTTP 打开页面或查看上方报告。"
    );
  }
}
loadReplay();
