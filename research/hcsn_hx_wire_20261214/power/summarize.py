"""Offline validation, telemetry gates and Markdown tables. Uses no GPU."""
import json
from math import isfinite
from pathlib import Path
from statistics import mean, median
import sys

import numpy as np

if __package__:
    from .bounds import summarize_bounds
else:
    from bounds import summarize_bounds


HERE = Path(__file__).resolve().parent
MODES = ("fixed", "goal")
TAGS = "FBA"
FIELDS = ("seconds", "counter_J", "integrated_J", "samples", "power_changes",
          "max_gap_ms", "util_max", "temp_C_max", "compute_min", "compute_max",
          "graphics_max", "boundary_ms", "resets", "counter_changes")


def require(ok, label):
    if not ok:
        raise ValueError(label)


def validate(raw, archive):
    """Verify raw row order, shape and training invariants before aggregation."""
    require(raw.get("complete") is True, "incomplete run, see device, failure and budget_s")
    require(raw["params"] == {"F": 730, "B": 858, "A": 2522}, "model size")
    require(raw["target_val_ce"] == .45 and raw["test_n"] == 360
            and raw["steps_per_epoch"] == 23 and raw["seeds"] == [13, 41, 97],
            "training protocol")
    require(0 <= raw["grad_logits_max"] <= 2e-5, "HX parity")
    require(raw["fields"] == list(FIELDS) and raw["fits"] == [
        "epochs", "chosen", "val_ce", "hits", "test_ce", "target_reached"], "columns")
    plan = [["load", 0, "-"], ["idle", 0, "-"]]
    rng = np.random.default_rng(3295)
    for ix, mode in enumerate(MODES):
        order = "".join(rng.permutation(list(TAGS)))
        for b in range(3):
            plan.extend([[mode, b, k] for k in order[b:] + order[:b]])
        plan.append(["idle", ix + 1, "-"])
    require([r[:3] for r in raw["rows"]] == plan, "unpaired, missing or reordered windows")
    prior = {r["seed"]: r for r in archive["train"]}
    rows, warnings = {}, set()
    for mode, block, tag, samples, fits in raw["rows"]:
        require(len(samples) == len(FIELDS)
                and all(v is None or isfinite(v) for v in samples), "telemetry fields")
        data = dict(zip(FIELDS, samples))
        key = (mode, block, tag)
        require(data["seconds"] > 0 and data["samples"] >= 2, "missing timing")
        rows[key] = data
        if mode not in MODES:
            require((fits is None if mode == "idle" else fits > 0), "control output")
            continue
        require(len(fits) == (3 if mode == "fixed" else 6), "fit count")
        data["fits"] = fits
        for i, entry in enumerate(fits):
            epoch, chosen, val, hits, ce, hit = entry
            require(1 <= chosen <= epoch <= 30 and 0 <= hits <= 360
                    and isfinite(val) and isfinite(ce) and min(val, ce) >= 0, "fit values")
            require(hit in (0, 1) and (val <= .45000001 if hit else val >= .44999999),
                    "target flag")
            if mode == "fixed":
                require(epoch == 30, "not fixed budget")
                ref = prior[raw["seeds"][i]][tag]
                if (chosen != ref[2] or hits != ref[4] or abs(val-ref[3]) > 2e-5
                        or abs(ce-ref[5]) > 2e-5):
                    warnings.add(f"{tag}_prior_fit_drift")
            else:
                require((epoch == chosen if hit else epoch == 30), "early stop")
            if entry != rows[mode, 0, tag]["fits"][i % 3]:
                warnings.add(f"{mode}_{tag}_repeat_drift")
    return rows, sorted(warnings)


def meter_choice(rows):
    """Use one common measurement source across all windows, including controls."""
    def counter(d):
        return (d["counter_J"] is not None and d["counter_J"] > 0
                and not d["resets"] and d["counter_changes"] >= 2)

    def integral(d):
        return (d["integrated_J"] is not None and d["integrated_J"] > 0
                and d["max_gap_ms"] <= 350 and d["samples"] >= 12)

    if all(counter(d) for d in rows.values()):
        return "counter_J"
    if all(integral(d) for d in rows.values()):
        return "integrated_J"
    return None


def diagnostics(rows, key):
    critical, caveats = set(), set()
    if key is None:
        critical.add("no_common_meter")
    for (mode, block, tag), d in rows.items():
        prefix = f"{mode}{block}{tag}/"
        if d["seconds"] < 2 or d["boundary_ms"] > 20 * d["seconds"]:
            critical.add(prefix + "short_or_boundary")
        if d["samples"] < 12 or d["max_gap_ms"] > 350:
            critical.add(prefix + "polling_gap")
        if d["resets"]:
            critical.add(prefix + "meter_reset")
        if (d["compute_max"] or 0) > 1 or (d["graphics_max"] or 0) > 0:
            critical.add(prefix + "other_process")
        if d["compute_min"] != 1 or d["graphics_max"] is None:
            caveats.add("process_visibility_incomplete")
        if d["util_max"] is None:
            caveats.add("util_unobserved")
        elif mode == "idle" and d["util_max"] > 5:
            critical.add(prefix + "idle_gpu_busy")
        if d["temp_C_max"] is not None and d["temp_C_max"] >= 80:
            caveats.add("hot_device")
        if mode != "idle" and d["power_changes"] in (0, 1):
            (critical if key == "integrated_J" else caveats).add(prefix + "stale_power")
        c, p = d["counter_J"], d["integrated_J"]
        if c and p and c > 0 and d["counter_changes"] >= 2:
            if abs(c - p) > .15*c:
                critical.add(prefix + "counter_power_gap")
        elif key == "counter_J":
            caveats.add("no_power_crosscheck")
    if key:
        watt = lambda d: d[key] / d["seconds"]
        idle = [watt(rows["idle", i, "-"]) for i in range(3)]
        load = watt(rows["load", 0, "-"])
        if load < max(idle) + 5:
            critical.add("no_load_response")
        if max(idle)-min(idle) > max(3, .2 * median(idle)):
            caveats.add("idle_drift")
        if any(watt(d) <= max(idle) for (m, _, _), d in rows.items() if m in MODES):
            caveats.add("weak_training_signal")
    return sorted(critical), sorted(caveats)


def tables(raw, archive):
    rows, warnings = validate(raw, archive)
    key = meter_choice(rows)
    critical, caveats = diagnostics(rows, key)
    print(f"设备 {raw['device']}，PyTorch {raw['torch']}，NVML 状态 {raw['meter']}。"
          f"总用时 {raw['wall_s']:.1f} 秒，融合内核编译加载 {raw['compile_ms']:.1f} 毫秒。"
          f"预热时梯度和 logits 最大差 {raw['grad_logits_max']:.2g}。\n")
    print("训练复核异常 " + (", ".join(warnings) or "无") + "。\n")
    print("计量关键异常 " + (", ".join(critical) or "无") + "。\n")
    print("额外限制 " + (", ".join(caveats) or "未触发") + "。\n")
    vectors = list(rows.values())
    print(f"窗口最短 {min(d['seconds'] for d in vectors):.3f} 秒，"
          f"最少 {min(d['samples'] for d in vectors)} 个读数，"
          f"最大采样间隔 {max(d['max_gap_ms'] for d in vectors):.2f} 毫秒，"
          f"测量端点额外时间占比最大 "
          f"{max(d['boundary_ms'] / (1000*d['seconds']) for d in vectors):.3%}。\n")
    if key:
        def watts(row):
            return row[key] / row["seconds"]
        idle = [watts(rows["idle", n, "-"]) for n in range(3)]
        load = watts(rows["load", 0, "-"])
        print(f"整卡计量列 `{key}`，负载探针 {load:.2f} W，三次空闲功率 "
              + " / ".join(f"{w:.2f}" for w in idle) + " W。\n")
        gaps = [abs(d["counter_J"] - d["integrated_J"]) / d["counter_J"] for d in rows.values()
                if (d["counter_J"] or 0) > 0 and d["integrated_J"] and d["counter_changes"] >= 2]
        if gaps:
            print(f"能量计与功率积分可交叉核对 {len(gaps)} 个窗口，相对差中位数 "
                  f"{median(gaps):.2%}，最大 {max(gaps):.2%}。\n")
    if critical:
        print("计量核验未通过，仅保留原始读数和训练结果，不据此比较节能。\n")
    if "process_visibility_incomplete" in caveats:
        print("进程可见性不完整，不能排除其他负载，所有焦耳值只描述整卡窗口。\n")

    for ix, mode in enumerate(MODES):
        print("### " + ("固定 30 轮" if ix == 0 else "首次验证 CE ≤ 0.45") + "\n")
        print("| 模型 | 达标次数 | 平均轮数 | 测试准确率 | 测试 CE | 秒/拟合 | 整卡 J/拟合 | 扣空闲 J/拟合 |")
        print("|---|---:|---:|---:|---:|---:|---:|---:|")
        summary, all_hit = {}, True
        for tag in TAGS:
            windows = [rows[mode, i, tag] for i in range(3)]
            fits = [f for d in windows for f in d["fits"]]
            n = len(fits) // 3
            wall = [d["seconds"] / n for d in windows]
            gross = net = "—"
            energy = []
            if key and not critical:
                energy = [d[key] / n for d in windows]
                gross = f"{median(energy):.3f}"
                if not ({"idle_drift", "weak_training_signal"} & set(caveats)):
                    baseline = mean(idle[ix:ix+2])
                    net = f"{median(e - baseline*t for e, t in zip(energy, wall)):.3f}"
            summary[tag] = wall, energy
            epochs, _, _, hits, ce, ok = zip(*fits)
            all_hit = all_hit and all(ok)
            print(f"| {tag} | {sum(ok)}/{len(ok)} | {mean(epochs):.2f} | "
                  f"{mean(hits)/360:.2%} | {mean(ce):.5f} | {median(wall):.4f} | {gross} | {net} |")
        print()
        if mode == "goal" and not all_hit:
            print("有拟合在 30 轮内未达标，表中包括这些截尾成本，省略达标成本比。\n")
            continue
        for tag in "BA":
            ratios = []
            for i, label in enumerate(("时间", "整卡能量")):
                if summary[tag][i]:
                    z = [a/b for a, b in zip(summary[tag][i], summary["F"][i])]
                    ratios.append(f"{label} {median(z):.3f} [{min(z):.3f}, {max(z):.3f}]")
            print(f"{tag}/F 的配对比值为 " + "，".join(ratios) + "。\n")


    summarize_bounds(rows, key, critical)


if __name__ == "__main__":
    source = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "result.json"
    require(source.stat().st_size < 11000, "oversize payload")
    tables(json.loads(source.read_text()), json.loads((HERE.parent / "colab_sweep.json").read_text()))
