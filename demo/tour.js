/* The guide only moves focus. Each change to the sample workspace is a user action. */
(() => {
  "use strict";
  const copy = {
    "en": {
      "title": "Why is one overrun larger than the monthly gap?",
      "steps": [
        [
          "Check October",
          "Compare $308,900 in actual costs with a $300,600 forecast. The difference is $8,300."
        ],
        [
          "Find the largest overrun",
          "Under Investigate the gap, choose “Which project is most over budget?” Seabreeze Subtitles is $15,000 over."
        ],
        [
          "Follow the evidence",
          "Ask “What’s its CPH?” and verify $2,400 per FTE-month. Select View source rows to check Seabreeze."
        ]
      ],
      "locate": "Locate the question"
    },
    "zh": {
      "title": "为什么一个项目的超支比全月净超支还大？",
      "steps": [
        [
          "先核对 10 月",
          "实际成本为 308,900 美元，滚动预算为 300,600 美元。全月净超支 8,300 美元。"
        ],
        [
          "找出最大超支项",
          "在「追查这笔偏差」下点“哪个项目超预算最多？”。海风字幕超支 15,000 美元。"
        ],
        [
          "带着上下文核查",
          "追问“它的 CPH 呢？”，核对每人月 2,400 美元。点「查底表」查看海风字幕的账目。"
        ]
      ],
      "locate": "定位提问入口"
    }
  };
  const tour = document.createElement("details");
  tour.id = "demo-tour";
  tour.setAttribute("translate", "no");
  tour.open = new URLSearchParams(location.search).get("tour") === "1";

  const summary = document.createElement("summary");
  const label = document.createElement("span");
  const title = document.createElement("span");
  summary.append(label, title);
  const steps = document.createElement("ol");
  for (let i = 0; i < copy.en.steps.length; i++) {
    const item = document.createElement("li");
    item.append(document.createElement("strong"), document.createElement("span"));
    steps.append(item);
  }
  const locate = document.createElement("button");
  locate.type = "button";
  const switcher = document.createElement("div");
  const more = document.createElement("button");
  let active = 0;
  let expanded = false;
  more.type = "button";
  switcher.className = "tour-controls";
  switcher.append(locate, more);
  tour.append(summary, steps, switcher);
  function paintStep() {
    const en = window.Lang?.en !== false;
    Array.from(steps.children).forEach((li, i) => {
      li.classList.toggle("current-step", i === active);
      li.dataset.step = String(i + 1).padStart(2, "0");
    });
    tour.classList.toggle("all-steps", expanded);
    more.setAttribute("aria-expanded", String(expanded));
    more.textContent = expanded ? (en ? "Current step" : "只看当前步骤") : (en ? "All steps" : "查看全部步骤");
  }
  more.addEventListener("click", () => { expanded = !expanded; paintStep(); });
  window.addEventListener("cost-question", e => {
    if (tour.open && !e.detail.clarification) {
      active = e.detail.ranked ? 2 : Math.max(active, 1);
      paintStep();
    }
  });
  const study = document.createElement("a");
  study.id = "study-link";
  study.setAttribute("translate", "no");
  document.querySelector("main").prepend(tour, study);

  function translate() {
    const english = window.Lang?.en !== false;
    const content = english ? copy.en : copy.zh;
    study.href = "./docs/study.html?lang=" + (english ? "en" : "zh") + "#H16";
    study.textContent = english ? "Replay Qwen’s answers on this ledger · 40 cases →" : "用这份账本测 Qwen · 回放 40 道题 →";
    label.textContent = english ? "60-second tour" : "60 秒上手";
    title.textContent = content.title;
    Array.from(steps.children).forEach((item, i) => {
      const [heading, instruction] = content.steps[i];
      item.children[0].textContent = heading;
      item.children[1].textContent = instruction;
    });
    locate.textContent = content.locate + " ↓";
    paintStep();
  }
  window.addEventListener("langchange", translate);
  translate();

  locate.addEventListener("click", () => {
    const target = document.querySelector(".lead-query") || document.querySelector("#heading [data-act=\"chat\"]");
    if (!target) return;
    active = Math.max(1, active);
    paintStep();
    target.classList.add("demo-spotlight");
    target.addEventListener("blur", () => target.classList.remove("demo-spotlight"), { once: true });
    target.focus({ preventScroll: true });
    target.scrollIntoView({ block: "center", inline: "nearest" });
  });
})();
