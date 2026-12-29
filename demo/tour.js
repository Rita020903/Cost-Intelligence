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
          "The other projects offset $6,700. Ask “Why?” in the same chat. Check Seabreeze via View source rows."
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
          "其余项目合计抵消 6,700 美元。接着追问“为什么？”，点「查底表」核对海风字幕的账目。"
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
  steps.firstElementChild.append(locate);
  tour.append(summary, steps);
  document.querySelector("main").prepend(tour);

  function translate() {
    const english = window.Lang?.en !== false;
    const content = english ? copy.en : copy.zh;
    label.textContent = english ? "60-second tour" : "60 秒上手";
    title.textContent = content.title;
    Array.from(steps.children).forEach((item, i) => {
      const [heading, instruction] = content.steps[i];
      item.children[0].textContent = heading;
      item.children[1].textContent = instruction;
    });
    locate.textContent = content.locate + " ↓";
  }
  window.addEventListener("langchange", translate);
  translate();

  locate.addEventListener("click", () => {
    const target = document.querySelector(".lead-query") || document.querySelector("#heading [data-act=\"chat\"]");
    if (!target) return;
    target.classList.add("demo-spotlight");
    target.addEventListener("blur", () => target.classList.remove("demo-spotlight"), { once: true });
    target.focus({ preventScroll: true });
    target.scrollIntoView({ block: "center", inline: "nearest" });
  });
})();
