import json
from fractions import Fraction as F
from pathlib import Path

NAMES = ("∅", "M", "P", "MP", "C", "MC", "PC", "MPC")


def table(report):
    for task in ("all", "tool"):
        wins = {k: [0, 0, 0] for k in ("all", "chosen", "vs_same", "vs_independent")}
        print("| 域 / 目标 | 选中 | 原头 | 联合全块 | 独立全块 | 同数量 | 所选 |")
        print("|---|---|---:|---:|---:|---:|---:|")
        for name, fold in report.items():
            selected, other = fold["selected"], fold["same_count"]
            values = [F(fold[task]["rates"][str(k)]) for k in (0, 7, "independent", other, selected)]
            print("|", name, "|", NAMES[selected], "|",
                  " | ".join(f"{float(v*100):.2f}" for v in values), "|")
            for k, (a, b) in zip(wins, ((1, 0), (4, 0), (4, 3), (1, 2)), strict=True):
                wins[k][1 + (values[a]<values[b]) - (values[a]>values[b])] += 1
        print(wins)
        print()
    print("| 域 / 目标 | 原头不同状态 / 冲突 | 原上限 | 扩展上限 | 完整历史上限 |")
    print("|---|---:|---:|---:|---:|")
    for name, fold in report.items():
        caps = fold["bounds"]
        base = caps["base"]
        values = [F(caps[k]["best"]) for k in ("base", "extended", "trace")]
        print(f"| {name} | {base['distinct']} / {base['conflicting']} |",
              " | ".join(f"{float(v*100):.2f}" for v in values), "|")


if __name__ == "__main__":
    table(json.loads(Path(__file__).with_name("history_score.json").read_bytes())["folds"])
