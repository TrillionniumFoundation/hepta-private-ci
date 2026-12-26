"""Render percentages and the edge census from the retained exact report."""
from fractions import Fraction as F
import json
from pathlib import Path


def table(folder):
    lock = json.loads((folder/"teacher_lock.json").read_bytes())
    scores = json.loads((folder/"teacher_scores.json").read_bytes())
    for task in ("all", "tool"):
        print("| 场景及目标 | 位置数 | 恒答 | 校准单源 | 三源 | 分角色 | 选源分角色 | 匹配三源 | 匹配单源均值 | 负边 |")
        print("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
        for d, study in scores["scores"].items():
            for n, sub in study.items():
                choices = lock["domains"][d]["folds"][n]
                names = choices["sources"]
                r = {k: F(v) for k, v in sub[task]["rates"].items()}
                v = [r[k] for k in ("empty", choices["selected_single"], "+".join(names),
                                     "roles", "selector", "matched_mix")]
                v.append(sum(r["matched_"+name] for name in names)/3)
                length = sub["positions" if task == "all" else "tool_positions"]
                values = " | ".join(f"{float(x*100):.2f}" for x in v)
                print(f"| {d} → {n} | {length} | {values} | {sub[task]['marginal_negative_edges']} |")
        print()


if __name__ == "__main__":
    table(Path(__file__).resolve().parent)
