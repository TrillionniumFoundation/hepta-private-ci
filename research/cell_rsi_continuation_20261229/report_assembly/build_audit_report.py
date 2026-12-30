"""Assemble the current Chinese audit from explicit, pinned local inputs."""
import argparse
import hashlib
from pathlib import Path


def section(text, start, end):
    if text.count(start) != 1 or text.count(end) != 1:
        raise ValueError("ambiguous section boundary")
    return text.split(start, 1)[1].split(end, 1)[0].strip()


def lower_headings(text):
    return "\n".join("#" + line if line.startswith("#") else line
                     for line in text.splitlines())


def main():
    parser = argparse.ArgumentParser()
    for name in ("continuation", "first-stage", "hia-plan", "budget-proof", "error-proof", "output"):
        parser.add_argument("--" + name, required=True, type=Path)
    args = parser.parse_args()
    inputs = {name: getattr(args, name).read_text(encoding="utf-8") for name in
              ("continuation", "first_stage", "hia_plan", "budget_proof", "error_proof")}
    initial = inputs["first_stage"]
    inventory = section(initial, "## 审计范围", "## 七类细胞的当前状态")
    # Retain the complete initial inventory scope, while the continuation carries later cuts.
    literature = section(initial, "## 12 篇主要原始来源", "## 可落实的 stem 与分化原则")
    plan = inputs["hia_plan"]
    # Preserve the complete plan: common contracts, cost accounting, evaluation
    # protocol, and reference definitions are part of the deliverable.
    full_plan = lower_headings(plan.split("\n", 1)[1].lstrip())
    current = inputs["continuation"].split("\n", 1)[1].lstrip()
    parts = [
        "# Hepta 细胞式 RSI：全仓审计、已实施改动与 HIA 开发方案\n\n"
        "本报告以当前继续审计为正文，保留初轮全仓清点、原始文献和明确的数学/实现范围。"
        "主线原有实验、本轮新实验、代码测试与当前安装能力分别报告。"
        "最新推送、CI 与文件身份以交付观察文件为准。\n\n" + current,
        "## 附录 A：初轮全仓清点及审阅范围\n\n" + inventory,
        "## 附录 B：十二篇主要原始研究及工程映射\n\n"
        "以下生物学与算法结果来自原始论文；对 Hepta 的映射是本次设计建议。"
        "K 表示独立实例数，功能分类数量的消融需另固定职责和共享映射。\n\n" + literature,
        "## 附录 C：完整 HIA 路线与七类细胞开发合同\n\n"
        "以下保留共同状态/端口合同、逐族机制、强基线、完整费用、实现顺序、"
        "改进器协议及全部引用。其撰写时点与 source bindings 保持；"
        "正文第五节补充随后审阅的主线进展，第八节补充明确的四格交叉对照。\n\n" + full_plan,
        "## 附录 D：保持约束下最小编辑预算的完整推导\n\n" + lower_headings(inputs["budget_proof"]),
        "## 附录 E：持续执行误差包络与适用条件\n\n" + lower_headings(inputs["error_proof"]),
        "## 报告组成文件身份\n\n| 组成部分 | SHA-256 |\n| --- | --- |\n" +
        "\n".join("| " + name + " | `" + hashlib.sha256(text.encode()).hexdigest() + "` |"
                    for name, text in inputs.items()),
    ]
    data = ("\n\n".join(part.rstrip() for part in parts) + "\n").encode("utf-8")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(data)
    print({"output": str(args.output), "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})


if __name__ == "__main__":
    main()
