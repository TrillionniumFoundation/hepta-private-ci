"""Validate the retained T4 sweep and regenerate its Markdown tables."""
from itertools import product
import json
import math
from pathlib import Path
from statistics import mean, median

import numpy as np


def require(condition, label):
    if not condition:
        raise ValueError(label)


def validate(raw, previous):
    """Check the exact order and compare outcomes with the prior independent run."""
    require(raw["train_steps"] == 690 and raw["test_n"] == 360, "training protocol")
    require(raw["profile_fields"] == [
        "wall_us", "forward_event_us", "backward_event_us", "extra_bytes"], "profiling fields")
    require(raw["train_fields"] == [
        "wall_us", "extra_bytes", "chosen", "val_ce", "hits", "test_ce"], "training fields")
    require(max(raw[k + "_grad_and_logits_max"] for k in ("digits", "long")) < 2e-5,
            "fixed-state parity")
    rng = np.random.default_rng(raw["order_seed"])

    def order(tags):
        return "".join(rng.permutation(list(tags)))

    train = raw["train"]
    require([row["seed"] for row in train] == [13, 41, 97], "training seeds")
    earlier = {(r["seed"], r["method"]): r for r in previous["runs"]}
    for row in train:
        require(row["order"] == order("FEAB"), "training order mismatch")
        require(row["mismatches"] == 0 and row["weights_max"] < 2e-6
                and row["logits_max"] < 1e-5, "HX final prediction or parameter drift")
        for k, method in (("F", "hx"), ("E", "hx"), ("A", "wide"), ("B", "transformer")):
            elapsed, peak, epoch, val, hits, test_ce = row[k]
            baseline = earlier[row["seed"], method]
            require(elapsed > 0 and 0 < peak < raw["allocator_cap"] and math.isfinite(test_ce)
                    and epoch == baseline["chosen"] and hits == baseline["hits"]
                    and abs(val - baseline["val"]) < 2e-6, f"prior fit check {method}")
    shapes = list(product((8, 32), (64, 256, 1024, 4096)))
    expected = [shapes[i] for i in rng.permutation(len(shapes))]
    require([(p["b"], p["t"]) for p in raw["profile"]] == expected, "shape order")
    for row in raw["profile"]:
        # One unrecorded dispatch probe and one unrecorded warm-up.
        order("FAB")
        order("FAB")
        require(not row["skip"] and row["orders"] == [order("FAB") for _ in range(5)],
                "missing measurement or wrong timing order")
        for k in "FAB":
            require(row["policy"][k] == ("hx" if k == "F" else "efficient_or_flash"),
                    "unexpected kernel policy")
            require(len(row[k]) == 5 and all(len(trial) == 4 and min(trial) > 0
                    and trial[3] < raw["allocator_cap"] for trial in row[k]), "invalid samples")


def paired(row, tag):
    ratios = [x[0] / f[0] for x, f in zip(row[tag], row["F"])]
    return f"{median(ratios):.2f} [{min(ratios):.2f}, {max(ratios):.2f}]"


def tables(raw):
    probes = sorted(raw["profile"], key=lambda row: (row["b"], row["t"]))
    print("### 固定权重的前向和反向总耗时\n")
    print("前三个耗时列为同步墙钟中位数，单位毫秒。比值列将同轮注意力耗时除以融合 HX 耗时，"
          "报告五个比值的中位数和最小、最大值。比值超过 1 说明 HX 在该口径下耗时更短。\n")
    print("| 批量 | 序列长度 | F | A | B | A/F | B/F |")
    print("|---:|---:|---:|---:|---:|---:|---:|")
    for r in probes:
        wall = " | ".join(f"{median(v[0] for v in r[k])/1000:.3f}" for k in "FAB")
        print(f"| {r['b']} | {r['t']:,} | {wall} | {paired(r, 'A')} | {paired(r, 'B')} |")
    print("\n### CUDA 事件和新增分配峰值\n")
    print("每个模型列按“前向毫秒 / 反向毫秒”排列。最后一列依次为 F、A、B 的新增分配峰值，"
          "单位 MiB。每项均取五次测量的中位数。\n")
    print("| 批量 | 序列长度 | F | A | B | 峰值 F / A / B |")
    print("|---:|---:|---:|---:|---:|---:|")
    for r in probes:
        values = {k: list(map(median, zip(*r[k]))) for k in "FAB"}
        elapsed = " | ".join(f"{v[1]/1000:.3f} / {v[2]/1000:.3f}" for v in values.values())
        memory = " / ".join(f"{v[3]/2**20:.2f}" for v in values.values())
        print(f"| {r['b']} | {r['t']:,} | {elapsed} | {memory} |")
    print("\n### Digits 三个种子的训练与测试\n")
    print("每个种子列按“完整拟合秒数 / 测试命中数 / 选中轮次”排列。单次测试集为 360 条。"
          "准确率和交叉熵取三次拟合的均值，时间比取三个同种子耗时比的中位数。\n")
    print("| 模型 | 种子 13 | 种子 41 | 种子 97 | 准确率 | 测试交叉熵 | 时间比（相对 F） |")
    print("|---|---:|---:|---:|---:|---:|---:|")
    for k, title in (("F", "F 融合 HX"), ("E", "E 逐步 HX"), ("A", "A 全宽"), ("B", "B 压缩")):
        runs = [row[k] for row in raw["train"]]
        cost = " | ".join(f"{r[0]/1e6:.3f} / {r[4]} / {r[2]}" for r in runs)
        acc = mean(r[4] for r in runs) / raw["test_n"]
        ce = mean(r[5] for r in runs)
        ratio = median(row[k][0]/row["F"][0] for row in raw["train"])
        print(f"| {title} | {cost} | {acc:.2%} | {ce:.6f} | {ratio:.2f} |")


if __name__ == "__main__":
    base = Path(__file__).resolve().parent
    result = json.loads((base / "colab_sweep.json").read_text())
    validate(result, json.loads((base / "colab_compare.json").read_text()))
    tables(result)
