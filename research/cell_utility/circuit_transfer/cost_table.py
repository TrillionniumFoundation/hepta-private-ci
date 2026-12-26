from pathlib import Path
from collections import Counter
import json

from action_cost import COSTS, F, aggregate, loss, TYPES


def get(row, arm):
    return row["panels"][row["arms"][arm]]


def amount(row, arm, c):
    return loss(aggregate(get(row, arm)), c)


def table(inputs):
    rows = list(inputs.values())
    for arm in ("reply", "base", "full", "select", *(f"{c}/{k}" for c in COSTS
                                                    for k in ("base", "full", "select"))):
        counts = [sum(t) for t in zip(*(get(row, arm)[0]+get(row, arm)[1] for row in rows))]
        print(arm, *counts)
    for c in COSTS:
        print("c", c)
        for k in ("base", "full", "reply", str(c)+"/full", str(c)+"/select"):
            changes = [amount(row, str(c)+"/base", c)-amount(row, k, c) for row in rows]
            print(k, [sum(d > 0 for d in changes), sum(d == 0 for d in changes),
                      sum(d < 0 for d in changes)], round(100*float(sum(changes)/len(rows)), 3))
    print("| 目标 | 不加价的损失差 | 错误建议率差 | 持平加价 | c=1 调整原头 | 调整全块 | 调整选块 |")
    print("|---|---:|---:|---:|---:|---:|---:|")
    for name, row in inputs.items():
        a, b, t = row["full_minus_base"]
        switch = f"{float(F(t)):.3f}" if t and F(t) >= 0 else "无"
        cols = " | ".join(f"{float(amount(row, '1/'+k, 1)*100):.2f}"
                          for k in ("base", "full", "select"))
        print(f"| {name} | {float(F(a)*100):+.2f} | {float(F(b)*100):+.2f} | {switch} | {cols} |")


if __name__ == "__main__":
    table(json.loads(Path(__file__).with_name("cost_score.json").read_bytes())["folds"])
