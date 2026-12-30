"use strict";
const $ = (selector) => document.querySelector(selector);
const h = (value) =>
  String(value ?? "").replace(
    /[<>&"']/g,
    (c) => ({ "<": "&lt;", ">": "&gt;", "&": "&amp;", '"': "&quot;", "'": "&#39;" })[c],
  );
const verbatim = (value) => `<span translate="no">${h(value)}</span>`;
const ledgerText = (value) => (D.demo ? h(value) : verbatim(value));
const snapshotName = (snapshot) => (snapshot.version === 1 ? h(snapshot.name) : verbatim(snapshot.name));
const num = (v, digits = 2) =>
  v == null ? "—" : v.toLocaleString("en-US", { maximumFractionDigits: digits });
const usd = (v) => (v == null ? "—" : (v < 0 ? "−" : "") + "$" + num(Math.abs(v) / 100));
const pct = (v, signed = false) =>
  v == null ? "—" : (signed && v > 0 ? "+" : "") + (v * 100).toFixed(1) + "%";
const delta = (v, fn = usd) =>
  v == null
    ? "—"
    : `<span class="${v > 0 ? "high" : v < 0 ? "low" : ""}">${v > 0 ? "+" : ""}${fn(v)}</span>`;
const div = (a, b) => (a != null && b ? a / b : null);
const diff = (a, b) => (a != null && b != null ? a - b : null);
const monthName = (v) => v.slice(0, 4) + " 年 " + Number(v.slice(5)) + " 月";
const dateTime = (v) => new Date(v).toLocaleString("zh-CN", { hour12: false });
const labels = { project: "项目", line: "业务线", owner: "负责人", vendor: "供应商", language: "语种" };
const tabs = {
  home: "成本总览",
  budget: "预算监控",
  projects: "项目明细",
  people: "人力与效率",
  billing: "账单核对",
  review: "异常归因",
  data: "账本管理",
};
const icons = {
  home: "M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",
  budget: "M4 6h15a2 2 0 0 1 2 2v11H4a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2l13-2v4 M21 11h-5a2 2 0 0 0 0 4h5",
  projects: "M3 7h18M3 12h14M3 17h10",
  people:
    "M14 20v-2a5 5 0 0 0-5-5H7a5 5 0 0 0-5 5v2 M12 7a4 4 0 1 1-8 0 4 4 0 0 1 8 0 M16 4a3 3 0 0 1 0 6M17 14q5 0 5 6",
  billing: "M5 3h14v18l-3-2-4 2-4-2-3 2z M9 8h6M9 12h6",
  review: "M19 10.5a8 8 0 1 1-16 0 8 8 0 0 1 16 0M17 16l5 5M11 7v4m0 3h.1",
  data: "M3 6c0-5 18-5 18 0s-18 5-18 0V18c0 5 18 5 18 0V6 M3 12c0 5 18 5 18 0",
  chat: "M20 14a3 3 0 0 1-3 3H9l-6 4V6a3 3 0 0 1 3-3h11a3 3 0 0 1 3 3z M7 9h9m-9 4h5",
  download: "M12 3v12m-5-5 5 5 5-5 M4 15v5h16v-5",
  filter:
    "M3 7h9m5 0h4 M3 17h4m5 0h9 M17 7a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0 M12 17a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0",
  close: "M5 5l14 14M5 19 19 5",
  arrow: "M4 12h16m-6-6 6 6-6 6",
  send: "M3 3l18 9-18 9 3-9z M6 12h15",
};
const icon = (name) =>
  `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round" stroke-linecap="round" aria-hidden="true"><path d="${icons[name]}"/></svg>`;
const btn = (act, text, id = "", cls = "") =>
  `<button type="button" class="${cls}" data-act="${act}" data-id="${h(id)}">${text}</button>`;
const go = (id, title) => btn("go", title + icon("arrow"), id, "link");
const tag = (s, type = "") => `<span class="tag ${type}">${h(s)}</span>`;
const opts = (entries, selected, literal = false) =>
  Object.entries(entries)
    .map(
      ([key, label]) =>
        `<option ${literal && key ? 'translate="no"' : ""} value="${h(key)}" ${key === selected ? "selected" : ""}>${h(label)}</option>`,
    )
    .join("");
const pick = (key, items, selected, title) =>
  `<select aria-label="${title}" data-pick="${key}">${opts(items, selected, !D.demo && Object.hasOwn(labels, key))}</select>`;
const empty = (msg = "这个范围暂无记录。") => `<div class="empty">${h(msg)}</div>`;
const section = (title, content, right = "", caption = "") =>
  `<article><div class="section"><div><h2>${title}</h2>${caption ? `<p>${caption}</p>` : ""}</div>${right}</div>${content}</article>`;
const table = (head, rows) =>
  rows.length
    ? `<div class="scroll"><table><thead><tr>${head.map((k) => `<th>${k}</th>`).join("")}</tr></thead><tbody>${rows.map((r) => `<tr>${r.map((v) => `<td>${v}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`
    : empty();
const info = (label, value, sub = "", cls = "") =>
  `<div class="info ${cls}"><label>${label}</label><strong>${value}</strong><small>${sub}</small></div>`;
const strip = (...cards) => `<div class="strip">${cards.join("")}</div>`;
const meta = (entries) =>
  `<dl>${Object.entries(entries)
    .map(([k, v]) => `<div><dt>${h(k)}</dt><dd>${v}</dd></div>`)
    .join("")}</dl>`;
const planName = (plan) =>
  ({ base: "年初预算", auto: "自动选版", r1: "滚动预测 R1", r2: "滚动预测 R2" })[plan];
const planAbbr = (plan) => ({ base: "年初", auto: "自动", r1: "R1", r2: "R2" })[plan];
const download = (kind, label) =>
  `<a class="button small" href="/api/export?${h(new URLSearchParams({ ...D.q, kind, epoch: D.epoch }))}">${icon("download")}${label}</a>`;
const proj = (p) => btn("detail", ledgerText(p.name), p.row.id, "link project");
const shortScope = (q) =>
  [
    q.month,
    q.project ? "" : "全部项目",
    ...Object.keys(labels)
      .map((k) => q[k])
      .filter(Boolean),
    planName(q.plan),
  ]
    .filter(Boolean)
    .map(h)
    .join(" · ");
const status = (s) =>
  tag(D.status[s], ["pending", "data"].includes(s) ? "gold" : s === "excluded" ? "" : "green");
const tint = ["#3558c8", "#8298c8", "#626d82", "#bac5d6"];
const specs = { bpo: "BPO 人力", inside: "In House 人力", machine: "机器成本", crowd: "众测成本" };
let D,
  tab = "home",
  expanded = false,
  order = "known",
  reviewFilter = "",
  ruleFilter = "",
  billFilter = "";
function draw() {
  const { q, options, alerts, current: c } = D;
  const pending = alerts.filter((a) => a.status === "pending").length;
  $("#nav").innerHTML = Object.entries(tabs)
    .map(
      ([k, name]) =>
        `${k === "home" ? "<small>工作区</small>" : k === "review" ? "<small>核查与管理</small>" : ""}<button data-act="go" data-id="${k}" ${tab === k ? 'aria-current="page"' : ""}>${icon(k)}${name}${k === "review" && pending ? `<b>${pending}</b>` : ""}</button>`,
    )
    .join("");
  $("#source").innerHTML =
    `<small><i></i> 本机已连接</small><strong>V${D.version}　${snapshotName(D)}</strong>`;
  $("#heading").innerHTML =
    `<div><small>FINANCE　 /　 ${tab === "data" ? "WORKSPACE" : "ANALYTICS"}</small><h1>${tabs[tab]} ${tag(D.demo ? "模拟数据" : "本地数据", "green")}</h1></div><div class="row">${btn("help", "指标口径")}${btn("chat", icon("chat") + " 问成本", "", "primary")}</div>`;
  const filter = (k) =>
    pick(
      k,
      { "": ["全部" + labels[k]], ...Object.fromEntries(options[k].map((v) => [v, v])) },
      q[k],
      labels[k],
    );
  let more = Object.keys(labels).slice(1);
  const n = more.filter((k) => q[k]).length;
  $("#scope").innerHTML =
    tab === "data" || !options.month.length
      ? ""
      : `<div class="filters">${pick(
          "month",
          Object.fromEntries(
            [...new Set([...options.month, q.month])]
              .sort()
              .reverse()
              .map((v) => [v, monthName(v)]),
          ),
          q.month,
          "月份",
        )}${pick("plan", { ...D.plans, auto: "自动 · " + planName(c.plan) }, q.plan, "对比版本")}${filter("project")}${btn("filters", icon("filter") + (expanded ? "收起筛选" : "更多筛选") + (n ? " (" + n + ")" : ""))}${btn("reset", "重置", "", "link")}<small>${snapshotName(D)} · V${D.version}</small></div>${expanded ? `<div class="filters">${more.map(filter).join("")}</div>` : ""}`;
  let warnings = [
    c.missing_rows.length && [
      c.coverage_basis === "roster" ? "应报名单缺整行" : "上月存在、本月缺整行",
      c.missing_rows.slice(0, 8).map(ledgerText).join(" · ") + (c.missing_rows.length > 8 ? "…" : ""),
      c.count + "/" + c.expected_rows,
      "请核实项目退出或漏报，暂不计算全范围偏差",
    ].join(" · "),
    c.missing && `${c.missing} 笔机器费用未到，暂不计算完整总额与偏差`,
    c.missing_plan && `${c.missing_plan} 项缺${planName(c.plan)}，不跨版本补齐`,
    c.missing_billed && `${c.missing_billed} 项待结算`,
  ].filter(Boolean);
  const content = { home, budget, projects, people, billing, review, data }[tab];
  $("#view").innerHTML =
    !options.month.length && tab !== "data"
      ? section("开始使用", empty("账本为空，先用模板导入一份完整的 CSV。"), go("data", "导入账本"))
      : (warnings.length && tab !== "data"
          ? `<div class="warning">${warnings.join("。")}。${tab !== "billing" ? go("billing", "核对账单") : ""}</div>`
          : "") +
        (!c.count && !["budget", "data"].includes(tab)
          ? section("没有匹配的记录", empty("换一个月份或清除筛选条件。"), btn("reset", "清除筛选"))
          : content());
}
function cards() {
  const { current: c, prior: p, comparable } = D;
  const mom = comparable ? div(diff(c.total, p.total), p.total) : null;
  return strip(
    info(
      c.missing || c.missing_rows.length ? "已知成本小计" : "当月总成本",
      usd(c.known),
      mom == null ? "环比不可用" : "较上月　" + pct(mom, true),
      "hero",
    ),
    info(planName(c.plan), usd(c.budget), "年初预算　" + usd(c.base)),
    info("较计划偏差", delta(c.gap), "偏差率　" + pct(div(c.gap, c.budget), true)),
    info("年初预算执行率", pct(c.execution), "当月实际 ÷ 当月年初预算"),
  );
}
function chart() {
  const max = Math.max(100, ...D.grid.flatMap((m) => [m.known, m.budget]));
  const ceiling =
    Math.ceil(max / 10 ** Math.floor(Math.log10(max / 3))) * 10 ** Math.floor(Math.log10(max / 3));
  const percent = (x) => (100 * x) / ceiling;
  const axis = (x) =>
    x >= 1e8 ? num(x / 1e8, 1) + "M" : x >= 1e5 ? num(x / 1e5, 1) + "k" : num(x / 100);
  const desc = (m) =>
    `${monthName(m.month)} · ${m.missing || m.missing_rows.length ? "已知" : "实际"} ${usd(m.known)} · ${planName(m.plan)} ${usd(m.budget)} · 偏差 ${usd(m.gap)}`;
  return section(
    "成本与计划走势",
    `<div class="plot"><div class="lines">${[1, 0.75, 0.5, 0.25, 0].map((v) => `<div style="bottom:${100 * v}%"><span>${axis(v * ceiling)}</span></div>`).join("")}</div><div class="bars">${D.grid.map((m, i) => `<button class="bar ${m.month === D.q.month ? "chosen" : ""}" data-act="month" data-id="${m.month}" data-hint="${desc(m)}" aria-label="${desc(m)}" ${m.count ? "" : "disabled"}><span style="height:${percent(m.known)}%" class="${m.missing || m.missing_rows.length ? "partial" : ""}"></span>${m.budget != null ? `<b style="bottom:${percent(m.budget)}%"></b>` : ""}<em>${i + 1}</em></button>`).join("")}</div></div><div id="readout">${desc(D.current)}</div>`,
    `<div class="legend"><i></i>实际<i></i>已知小计<i></i>计划</div>`,
    `${D.q.month.slice(0, 4)} 年 · 点击柱形切换月份`,
  );
}
function mix() {
  const c = D.current;
  let angle = 0;
  const parts = Object.keys(specs).map((k, i) => {
    const start = angle;
    const v = c[k] ?? D.projects.reduce((t, r) => t + (r[k] ?? 0), 0);
    angle += div(v, c.known) * 360;
    return { k, color: tint[i], v, start, sweep: angle - start };
  });
  return section(
    "成本构成",
    `<div class="composition"><div class="donut"><svg aria-hidden="true" viewBox="0 0 100 100" fill="none" stroke-width="13">
    <circle cx="50" cy="50" r="43.5" stroke="#e1e5ed"/>
    ${parts
      .filter((x) => x.sweep > 0)
      .map(
        (x) =>
          `<circle cx="50" cy="50" r="43.5" stroke="${x.color}" transform="rotate(${x.start - 90} 50 50)" pathLength="360" stroke-dasharray="${x.sweep} 360"/>`,
      )
      .join(
        "",
      )}</svg><span>${c.missing || c.missing_rows.length ? "已知小计" : "当月合计"}<strong>${usd(c.known)}</strong></span></div><div class="slices">${parts.map((x) => `<div><i style="background:${x.color}"></i>${specs[x.k]}${c[x.k] == null ? "*" : ""}<b>${usd(x.v)}</b><small>${pct(div(x.v, c.known))}</small></div>`).join("")}</div></div><p class="foot">BPO 总账 ${usd(c.external)} · 含众测${c.missing ? "　* 机器仅计已知金额" : ""}</p>`,
    go("billing", "核账"),
    "分项独立计算，含当前范围内的共享费用",
  );
}
function bridgeText() {
  const m = D.bridge;
  if (!m || D.projects.length < 2) return "";
  return (
    '<p class="foot">' +
    (m.leader > 0
      ? ledgerText(m.largest) + " " + delta(m.leader) + "，其余项目合计 " + delta(m.others) + "，"
      : "") +
    "范围净偏差 " +
    delta(m.net) +
    "</p>"
  );
}
function projectRanking() {
  const items = D.projects.filter((p) => p.gap != null).sort((a, b) => b.gap - a.gap);
  const cap = Math.max(1, ...items.map((p) => Math.abs(p.gap)));
  return section(
    "项目偏差",
    items.length
      ? `<div class="rank">${items
          .slice(0, 5)
          .map(
            (p) =>
              `<div>${proj(p)}<div class="track"><i style="width:${(Math.abs(p.gap) * 50) / cap}%;${p.gap >= 0 ? "left:50%;background:#b5706e" : "right:50%"}"></i></div><b>${delta(p.gap)}</b></div>`,
          )
          .join("")}</div>` + bridgeText()
      : empty("暂无可比较的计划。"),
    go("projects", "全部明细"),
    "同月实际减计划 · 按偏差从高到低",
  );
}
function signals(items, compact = false) {
  return items.length
    ? items
        .map(
          (a) =>
            `<button class="signal" data-id="${h(a.key)}" data-act="review"><span class="signalIcon">${icon(["HC", "CPH"].includes(a.code) ? "people" : "budget")}</span><span><strong>${ledgerText(a.project)} · ${a.title}</strong><small>${a.basis}${!compact ? " · " + a.label : ""}</small></span><b>${delta(a.delta, a.unit === "hc" ? (v) => num(v) + " 人" : usd)}<small>${a.code === "UNPLANNED" ? "零基准" : pct(a.rate, true)}</small></b>${status(a.status)}${icon("arrow")}</button>`,
        )
        .join("")
    : empty("当前条件下没有命中的信号。");
}
// Amounts are integer cents. Scale the three bars to the same cumulative range.
function varianceDesk() {
  const { bridge: m, current: c, prior, comparable, projects } = D;
  const mom = comparable ? div(diff(c.total, prior.total), prior.total) : null;
  const total = (name, amount, sub) => `<div><span>${name}</span><strong>${amount}</strong><small>${sub}</small></div>`;
  const totals = `<div class="ledger-totals">
    ${total(c.missing || c.missing_rows.length ? "已知成本小计" : "当月总成本", usd(c.known), mom == null ? "环比不可用" : "较上月　" + pct(mom, true))}
    ${total(planName(c.plan), usd(c.budget), "年初预算　" + usd(c.base))}
    ${total("较计划偏差", delta(c.gap), "偏差率　" + pct(div(c.gap, c.budget), true))}
    ${total("年初预算执行率", pct(c.execution), "当月实际 ÷ 当月年初预算")}
  </div>`;
  const breakdown = () => {
    if (!m) return empty("实际或计划不完整，暂不拆解偏差。");
    const leader = projects.find(p => p.name === m.largest);
    const rows = [];
    if (projects.length === 1) {
      rows.push([proj(leader), 0, m.net]);
    } else if (m.leader > 0) {
      rows.push([proj(leader), 0, m.leader], [btn("go", "其余项目合计", "projects", "link"), m.leader, m.net]);
    } else {
      rows.push([btn("go", "全部项目", "projects", "link"), 0, m.net]);
    }
    if (rows.length > 1) rows.push(["净偏差", 0, m.net]);
    const values = rows.flatMap(([,start,end]) => [start,end]);
    const min = Math.min(...values), range = Math.max(1, Math.max(...values) - min);
    const x = value => ((value - min) / range * 100) + "%";
    return `<div class="variance-steps">${rows.map(([name,start,end], index) => {
      const d = end - start;
      const bar = d === 0 ? "" : `<i class="${d>0?"rise":"fall"}" style="left:${x(Math.min(start,end))};width:${Math.abs(d)/range*100}%"></i>`;
      const guide = index < rows.length - 1 ? `<em style="left:${x(end)}"></em>` : "";
      return `<div class="variance-row"><div>${name}</div><div class="variance-track" aria-hidden="true"><b style="left:${x(0)}"></b>${bar}${guide}</div><strong>${delta(d)}</strong></div>`;
    }).join("")}</div>`;
  };
  const question = m && projects.length > 1 && m.leader > 0 ? "哪个项目超预算最多？" : "成本偏差是多少？";
  const o = D.omission, zero = D.zero_probe;
  const stress = o?.held ? `<details class="row-check">
    <summary>如果漏掉一行，偏差会怎样？</summary>
    <p><b>${ledgerText(o.name)}</b> · ${btn("evidence", h(o.row), o.row, "link")} · 仅在副本中移除</p>
    <p>完整偏差 ${delta(m.net)}　→　表面偏差 ${delta(o.apparent)}</p>
    <p>已到 ${o.received}/${o.expected} 行，已知小计 ${usd(o.known)}。请核实项目退出或漏报，暂不计算全范围偏差。</p>
    ${zero ? `<p><b>另一种情况</b> · 保留该行，把项目计划改为零。<br>${zero.title} · ${usd(zero.value)} · 只提示金额，不计算偏差率。</p>` : ""}
  </details>` : "";
  return `<article class="reconcile">${totals}
    <div class="investigate">
      <div class="waterfall"><div><h2>偏差拆解</h2>${go("budget","预算明细")}</div>${breakdown()}</div>
      <div class="ledger-ask"><h2>追查这笔偏差</h2>
        ${btn("ask",question + icon("arrow"),question,"lead-query")}
        <form id="startQuery"><input name="question" placeholder="从本月账目提问…" aria-label="成本问题" required maxlength="1000" autocomplete="off"><button class="primary" aria-label="发送问题">${icon("send")}</button></form>
        <small>沿用当前筛选，可追问原因、查看底表。</small>
      </div>
    </div>${stress}</article>`;
}

function home() {
  const list = [...D.alerts].sort(
    (a, b) => Number(b.status === "pending") - Number(a.status === "pending"),
  );
  return (
    varianceDesk() +
    `<div class="cols">${chart()}${mix()}</div><div class="cols equal">${projectRanking()}${section("异常信号 " + tag(list.length), signals(list.slice(0, 4), true), go("review", "全部归因"), `涉及 ${new Set(list.map((x) => x.project)).size} 个项目 · 点击查看依据并复核`)}</div>`
  );
}
function budget() {
  const y = D.annual;
  const complete = D.grid.filter((m) => m.total != null);
  const denominator = complete.reduce((t, m) => t + m.base, 0);
  return (
    strip(
      info("全年年初预算", usd(y.base), `已录入 ${y.months} / 12 月`, "hero"),
      info("齐账月实际", usd(y.actual), `机器费用齐全 · ${y.filled} 个月`),
      info("齐账月执行率", pct(div(y.actual, denominator)), "同期年初预算 " + usd(denominator)),
      info("同口径累计偏差", delta(y.gap), `${y.matched} 个月 · 计划 ${usd(y.matched_budget)}`),
    ) +
    chart() +
    (D.bridge
      ? section(
          D.q.month + " · 本月偏差拆解",
          meta({
            超计划合计: delta(D.bridge.over),
            低于计划合计: delta(D.bridge.under),
            合计偏差: delta(D.bridge.net),
            按成本类别:
              "内部人力 " + delta(D.current.inside_gap) + "　其余三类合计 " + delta(D.current.other_gap),
          }) + bridgeText(),
          go("projects", "查看项目"),
          "按项目正负偏差加总。预算仅单列内部人力，其他三项合并核对。",
        )
      : "") +
    section(
      "逐月预算监控",
      table(
        [
          "月份",
          "版本",
          "年初预算",
          "对比计划",
          "实际总额",
          "对比偏差",
          "计划余额",
          "年初执行率",
          "账本状态",
        ],
        D.grid.map((m) => [
          m.count ? btn("month", m.month, m.month, "link") : m.month,
          planAbbr(m.plan),
          usd(m.base),
          usd(m.budget),
          usd(m.total),
          delta(m.gap),
          usd(m.remaining),
          pct(m.execution),
          !m.count
            ? "无记录"
            : m.missing || m.missing_plan || m.missing_rows.length
              ? tag("缺数据", "gold")
              : m.gap > 0
                ? tag("超计划", "gold")
                : tag("计划内", "green"),
        ]),
      ),
      download("summary", "导出全年"),
      "按已导入项目统计全年，月份选择仅定位年份与高亮月。缺记录的月份不补零，累计偏差仅计实际与计划均齐全的月份。",
    )
  );
}
function projects() {
  const list = [...D.projects].sort((a, b) => (b[order] ?? -Infinity) - (a[order] ?? -Infinity));
  return (
    cards() +
    section(
      "项目成本明细",
      table(
        [
          "项目 / 负责人",
          "业务线",
          "实际",
          "计划",
          "偏差",
          "BPO 人力",
          "众测",
          "内部人力",
          "机器",
          "信号",
        ],
        list.map((p) => [
          proj(p) + "<small>" + ledgerText(p.row.owner) + "</small>",
          ledgerText(p.row.line),
          p.missing ? tag("缺账", "gold") + `<small>已知 ${usd(p.known)}</small>` : usd(p.total),
          usd(p.budget),
          delta(p.gap),
          usd(p.bpo),
          usd(p.crowd),
          usd(p.inside),
          usd(p.machine),
          p.signals.length ? tag(p.signals.length + " 项", "gold") : "—",
        ]),
      ),
      `<div class="row">${pick("order", { known: "已知成本降序", gap: "计划偏差降序", cph: "CPH 降序" }, order, "排序")}${download("ledger", "底表")}</div>`,
      "点击项目名，查看四类费用环比、业务记录与异常证据。",
    )
  );
}
function people() {
  const { current: c, prior: p, comparable } = D;
  const staff = D.projects.filter((p) => p.name !== "共享资源");
  if (!staff.length) return empty("共享资源没有单独的人力与产出指标。");
  return (
    strip(
      info("BPO FTE", num(c.fte), "目标 " + num(c.fte_goal), "hero"),
      info("In House HC", num(c.hc), "目标 " + num(c.hc_goal)),
      info(
        "BPO CPH",
        usd(c.cph),
        "环比 " + pct(comparable ? div(diff(c.cph, p.cph), p.cph) : null, true),
      ),
      info("CPC", usd(c.cpc), num(c.output) + " 件有效产出"),
    ) +
    section(
      "人力与单位成本",
      table(
        [
          "项目",
          "供应商 / 语种",
          "FTE / 目标",
          "HC / 目标",
          "CPH",
          "CPH 环比",
          "CPC",
          "有效产出",
          "AHT / 目标 (秒)",
        ],
        staff.map((r) => [
          proj(r),
          ledgerText(r.row.vendor) + " / " + ledgerText(r.row.language),
          num(r.fte) + " / " + num(r.fte_goal),
          num(r.hc) + " / " + num(r.hc_goal),
          usd(r.cph),
          pct(div(diff(r.cph, r.prior.cph), r.prior.cph), true),
          usd(r.cpc),
          num(r.output),
          num(r.seconds) + " / " + num(r.seconds_goal),
        ]),
      ),
      btn("ask", "追问 CPH", "BPO CPH 是多少？"),
      "月末 HC 与 FTE 仅看当月。CPH 按外包人力成本 ÷ 外包 FTE 计算，剔除众测。CPC 按所选总成本 ÷ 有效产出计算。",
    ) +
    section(
      "处理时长",
      meta({
        "加权 AHT": num(c.seconds) + " 秒",
        加权目标: num(c.seconds_goal) + " 秒",
        上月同范围: comparable ? num(p.seconds) + " 秒" : "—",
      }),
      "",
      "按各项目有效产出加权。缺分母或有效时长时留空。",
    )
  );
}
function billing() {
  const c = D.current;
  const list = D.projects.filter(
    (p) => !billFilter || p.missing || p.missing_billed || p.missing_plan || p.fee_gap,
  );
  return (
    strip(
      info("BPO 总账", usd(c.external), "人力 + 众测", "hero"),
      info("可核对结算单", usd(c.matched_billed), `${c.matched_count} 个业务项目`),
      info("同范围账差", delta(c.matched_gap), "结算单 − 对应 BPO 总账"),
      info("待收单据", c.missing + c.missing_billed, `机器 ${c.missing} · 结算 ${c.missing_billed}`),
    ) +
    section(
      "逐项核对",
      table(
        ["项目", "机器费用", "BPO 总账", "结算单", "账差", "对比计划", "核查结果"],
        list.map((p) => [
          proj(p),
          usd(p.machine),
          usd(p.external),
          usd(p.billed),
          delta(p.fee_gap),
          usd(p.budget),
          [
            p.missing ? "缺机器" : "",
            p.missing_billed ? "待结算" : "",
            p.missing_plan ? "缺计划" : "",
            p.fee_gap ? "有账差" : "",
          ]
            .filter(Boolean)
            .map((t) => tag(t, "gold"))
            .join(" ") || tag("已核对", "green"),
        ]),
      ),
      pick("billFilter", { "": "全部记录", issue: "只看待核查" }, billFilter, "账单筛选"),
      "缺失显示为横线，已确认的零费用显示为 $0。结算单仅用于核对，账差不改写实际成本。共享资源独立登记。",
    )
  );
}
function review() {
  const list = D.alerts.filter(
    (a) => (!reviewFilter || a.status === reviewFilter) && (!ruleFilter || a.code === ruleFilter),
  );
  const work = D.alerts.filter((a) => ["active", "confirmed"].includes(a.status));
  return (
    strip(
      info(
        "命中规则",
        D.alerts.length,
        "涉及 " + new Set(D.alerts.map((a) => a.project)).size + " 个项目",
        "hero",
      ),
      info("待核实", D.alerts.filter((a) => a.status === "pending").length, "等待人工判断"),
      info("确认与行动中", work.length, "按规则分别跟进"),
      info("已关闭", D.alerts.filter((a) => a.status === "closed").length, "已记录复盘结论"),
    ) +
    section(
      "异常复核",
      `<div class="row space">${pick("reviewFilter", { "": "所有状态", ...D.status }, reviewFilter, "状态筛选")}${pick("ruleFilter", { "": "所有规则", ...Object.fromEntries(Object.entries(D.rules).map(([k, v]) => [k, v[1]])) }, ruleFilter, "规则筛选")}</div>${signals(list)}`,
      download("alerts", "本月全部信号"),
      "同项目可命中多条规则，影响额可能重叠。选择一条信号，核对记录、填写证据并跟进。",
    ) +
    section(
      "演示规则",
      meta(Object.fromEntries(Object.values(D.rules).map((v) => [v[1], v[2]]))),
      "",
      "缺少参照或基准为零时不触发比例规则。项目超支与内部人力偏离随对比版本变化。",
    )
  );
}
function data() {
  return (
    section(
      "本机账本快照",
      table(
        ["版本", "名称", "记录数", "创建时间", "操作"],
        D.snapshots.map((s) => [
          "V" + s.version,
          snapshotName(s),
          s.count,
          dateTime(s.at),
          s.active ? tag("当前使用", "green") : btn("activate", "切换到此版", s.version),
        ]),
      ),
      `<div class="row">${download("source", "导出完整账本")}${D.roster_months.length ? download("roster", "导出应报名单") : ""}</div>`,
      "切换后重新计算全部页面。复核记录按版本分开保留，每次切换都会开启新对话。",
    ) +
    section(
      "导入完整 CSV",
      `<form id="importForm"><div class="row"><input name="name" aria-label="快照名称" placeholder="快照名称" maxlength="80" required><input aria-label="选择 CSV" name="file" type="file" accept=".csv,text/csv" required></div><p>使用 UTF-8，表头顺序与模板一致，最多 2,000 行。每个项目每月一行，金额单位为美元，缺失留空。请只使用授权且去标识的数据。</p><details class="roster"><summary>附加月度应报名单（可选）</summary><p>表头用 month,project。逐行列出该月全部应到项目及共享资源。未列月份仅检查上月有、本月缺失的项目。</p><input aria-label="应报名单" name="roster" type="file" accept=".csv,text/csv"></details><button class="primary">导入并启用</button></form>`,
      download("template", "下载模板"),
      "每份文件是完整账本。导入成功后切换到新版本，原版本可随时恢复。模板含两个月、两个项目。",
    )
  );
}
