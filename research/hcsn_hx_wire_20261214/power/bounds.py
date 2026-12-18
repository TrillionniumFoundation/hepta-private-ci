"""Paired robustness envelopes for aggregate Digits training windows."""
from math import inf
from statistics import mean, median


def fmt(x):
    return "∞" if x == inf else f"{x:.3f}"


def interval(pair):
    if pair is None:
        return "分母可为零"
    return "[" + ", ".join(map(fmt, pair)) + "]"


def energy(d, key):
    """Observed instrument hull, in joules. No assumed calibration accuracy."""
    e = [d[key]]
    if d["integrated_J"] and d["power_changes"] is not None:
        e.append(d["integrated_J"])
    if (d["counter_J"] or 0) > 0 and not d["resets"] and d["counter_changes"] >= 2:
        e.append(d["counter_J"])
    return min(e), max(e)


def bounds(a, f, key, idle_max=0.0, retries=False):
    """Bounds for a/F in one time block under a common idle-power offset."""
    require_n = len(a["fits"])
    if require_n != len(f["fits"]):
        raise ValueError("different fit counts within block")
    x, y = energy(a, key), energy(f, key)
    if min(y) <= f["seconds"] * idle_max:
        return None
    paid = []
    for baseline in (0.0, idle_max):
        ax = [max(0., v - a["seconds"] * baseline) for v in x]
        fy = [v - f["seconds"] * baseline for v in y]
        lo = 0. if retries and not all(r[-1] for r in f["fits"]) else ax[0] / fy[1]
        hi = inf if retries and not all(r[-1] for r in a["fits"]) else ax[1] / fy[0]
        paid.append((lo, hi))
    return min(v[0] for v in paid), max(v[1] for v in paid)


def paired(rows, mode, tag, key, idle_max=0.0):
    bins = [bounds(rows[mode, b, tag], rows[mode, b, "F"], key, idle_max, mode == "goal")
            for b in range(3)]
    if None in bins:
        return None, None
    low, high = zip(*bins)
    return (median(low), median(high)), (min(low), max(high))


def flip(pair):
    """Relative error radius needed to null the gross paired median ordering."""
    if pair[0] <= 1 <= pair[1]:
        return 0.0
    r = pair[0] if pair[0] > 1 else pair[1]
    return abs(r - 1.) / (r + 1.)


def per_seed(rows, mode, tag, seed_index):
    return [fit for block in range(3)
            for fit in rows[mode, block, tag]["fits"][seed_index::3]]


def summarize_bounds(rows, key, critical):
    print("### 测试质量与所需非劣容差\n")
    print("| 协议 | 对照 | 准确率差 F−对照，百分点 | 测试 CE 差 F−对照 | "
          "准确率容差，百分点 | CE 容差 |")
    print("|---|---|---:|---:|---:|---:|")
    for mode in ("fixed", "goal"):
        for tag in "BA":
            delta_acc, delta_ce = [], []
            for s in range(3):
                fx, tx = per_seed(rows, mode, "F", s), per_seed(rows, mode, tag, s)
                delta_acc.append((mean(r[3] for r in fx) - mean(r[3] for r in tx)) / 3.6)
                delta_ce.append(mean(r[4] for r in fx) - mean(r[4] for r in tx))
            print(f"| {mode} | {tag} | {mean(delta_acc):+.3f} | {mean(delta_ce):+.5f} | "
                  f"{max(0., -min(delta_acc)):.3f} | {max(0., max(delta_ce)):.5f} |")
    print()
    if critical or not key:
        print("未通过整卡计量核验，不计算配对能量界。\n")
        return
    idle_max = max(energy(d, key)[1] / d["seconds"]
                   for (m, _, _), d in rows.items() if m == "idle")
    print("### 对照整卡能量除以 F 整卡能量\n")
    print(f"基线敏感性检查的上端点为 {idle_max:.2f} W。若某一拟合未达标，"
          "goal 只对含重试的总支付成本给出界，未观测的后续支付不设上限。\n")
    print("| 协议 | 对照 | 整卡配对中位数界 | 整卡所有区组范围 | "
          "中位数反转误差半径 | 共同基线下中位数界 |")
    print("|---|---|---:|---:|---:|---:|")
    for mode in ("fixed", "goal"):
        for tag in "BA":
            gross, spread = paired(rows, mode, tag, key)
            net, _ = paired(rows, mode, tag, key, idle_max)
            print(f"| {mode} | {tag} | {interval(gross)} | {interval(spread)} | "
                  f"{flip(gross):.2%} | {interval(net)} |")
    print()
