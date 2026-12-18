"""Frozen-policy, descriptive finite-model cost frontiers; never trains a policy."""

import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import sys
import time
import traceback

import numpy as np

ROOT = Path(__file__).resolve().parent
PIN = "d9c372529fd88d6568f25a2d10227d8b1af58689b9ed34971d32d3073e939c1d"
METRICS = ("expected_net_utility", "expected_terminal_joint_utility",
           "expected_registered_utility_cost", "expected_modeled_work")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def persist(path, value):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")
    os.replace(temporary, path)


def baseline_policies(env, horizon):
    count = len(env["context"])
    shape = (count, horizon, 16, 5)
    oracle, fixed = np.zeros(shape), np.zeros(shape)
    myopic = np.zeros(shape)
    value = np.broadcast_to(env["utility"] - env["emit"], (count, 16)).copy()
    for h in range(horizon):
        q = np.concatenate([np.broadcast_to((env["utility"] - env["emit"])[None, :, None], (count, 16, 1)),
            np.einsum("cask,ck->csa", env["kernel"], value) - env["context"][:, None, 8:]], axis=-1)
        oracle[:, h] = np.eye(5)[q.argmax(axis=-1)]
        if h == 0:
            myopic[:] = oracle[:, :1]
        value = q.max(axis=-1)
        fixed[:, h, :, horizon-h] = 1
    return {"exact_bellman": oracle, "myopic_then_emit": myopic,
            "fixed_round_robin": fixed, "uniform_including_emit": np.full(shape, 0.2)}


def forward_metrics(pi, env, initial_state, cap):
    """Propagate all surviving path masses and charge every actual action."""
    count, horizon = pi.shape[:2]
    alive = np.zeros((count, 16)); alive[:, initial_state] = 1
    terminal, cost = np.zeros(count), np.zeros(count)
    distribution = np.zeros((count, cap+1))
    for elapsed in range(horizon):
        selected = alive[:, :, None] * pi[:, horizon-elapsed-1]
        stopped = selected[:, :, 0]
        terminal += stopped @ env["utility"]
        cost += stopped.sum(axis=1) * env["emit"]
        distribution[:, elapsed+1] += stopped.sum(axis=1)
        cost += np.einsum("csa,ca->c", selected[:, :, 1:], env["context"][:, 8:])
        alive = np.einsum("csa,cask->ck", selected[:, :, 1:], env["kernel"])
    terminal += alive @ env["utility"]
    cost += alive.sum(axis=1) * env["emit"]
    distribution[:, horizon+1] += alive.sum(axis=1)
    mass_error = float(np.max(np.abs(distribution.sum(axis=1)-1)))
    work = distribution @ np.arange(cap+1)
    assert mass_error < 1e-12 and np.max(work) <= cap+1e-12
    return np.column_stack((terminal-cost, terminal, cost, work)), {
        "terminal_mass_error": mass_error,
        "modeled_budget_violation_probability": 0.0,
        "maximum_supported_work": int(np.flatnonzero(distribution.sum(axis=0)>0)[-1]),
    }


def upper_hull(points, metric):
    ordered = sorted(points, key=lambda q: (q["mean"][METRICS[3]], -q["mean"][metric], q["id"]))
    unique = []
    for point in ordered:
        vertex = {"point": point["id"], "work": point["mean"][METRICS[3]], "utility": point["mean"][metric]}
        if not unique or vertex["work"] != unique[-1]["work"]:
            unique.append(vertex)
    hull = []
    for vertex in unique:
        while len(hull) >= 2:
            left, middle = hull[-2:]
            cross = ((middle["work"]-left["work"])*(vertex["utility"]-middle["utility"])
                     - (middle["utility"]-left["utility"])*(vertex["work"]-middle["work"]))
            if cross < 0:
                break
            hull.pop()
        hull.append(vertex)
    return hull


def interpolate(hull, work):
    if work < hull[0]["work"] or work > hull[-1]["work"]:
        return None
    if work == hull[0]["work"]:
        return {"utility": hull[0]["utility"], "mixture": [{"point": hull[0]["point"], "weight": 1.0}]}
    for left, right in zip(hull, hull[1:]):
        if left["work"] <= work <= right["work"]:
            weight = (work-left["work"])/(right["work"]-left["work"])
            return {"utility": (1-weight)*left["utility"]+weight*right["utility"],
                    "mixture": [{"point": left["point"], "weight": 1-weight},
                                {"point": right["point"], "weight": weight}]}
    raise ValueError("No enclosing hull segment")


def verify_hull(hull, points, metric, targets):
    """Independent two-support LP enumeration checks upper-hull geometry."""
    pairs = [(q["mean"][METRICS[3]], q["mean"][metric]) for q in points]
    checks, maximum = 0, 0.0
    for work in sorted(set(targets + [x for x, _ in pairs])):
        predicted = interpolate(hull, work)
        if predicted is None:
            continue
        feasible = [y for x, y in pairs if x == work]
        for x0, y0 in pairs:
            for x1, y1 in pairs:
                if x0 < x1 and x0 <= work <= x1:
                    fraction = (work-x0)/(x1-x0)
                    feasible.append((1-fraction)*y0+fraction*y1)
        error = abs(max(feasible)-predicted["utility"])
        assert error < 1e-12
        maximum = max(maximum, error); checks += 1
    return checks, maximum


def compare(left, right, targets, tolerance):
    low, high = max(left[0]["work"], right[0]["work"]), min(left[-1]["work"], right[-1]["work"])
    knots = sorted({low, high} | {v["work"] for h in (left, right) for v in h if low <= v["work"] <= high})
    rows = [{"work": x, "difference": interpolate(left, x)["utility"]-interpolate(right, x)["utility"]} for x in knots]
    lengths, crossings, area = {"positive": 0.0, "negative": 0.0, "tie": 0.0}, [], 0.0
    for a, b in zip(rows, rows[1:]):
        x0, x1, y0, y1 = a["work"], b["work"], a["difference"], b["difference"]
        area += (x1-x0)*(y0+y1)/2
        splits = [x0, x1]
        if y0 != y1:
            for level in (-tolerance, 0.0, tolerance):
                crossing = x0+(level-y0)*(x1-x0)/(y1-y0)
                if x0 < crossing < x1:
                    splits.append(crossing)
                    if level == 0:
                        crossings.append(crossing)
        for start, end in zip(sorted(splits), sorted(splits)[1:]):
            value = y0+((start+end)/2-x0)*(y1-y0)/(x1-x0)
            sign = "positive" if value > tolerance else "negative" if value < -tolerance else "tie"
            lengths[sign] += end-start
    fixed = []
    for work in targets:
        first, second = interpolate(left, work), interpolate(right, work)
        fixed.append({"work": work, "comparable": first is not None and second is not None,
                      "learned": first, "baseline": second,
                      "difference": None if first is None or second is None else first["utility"]-second["utility"]})
    differences = [q["difference"] for q in rows]
    return {"common_work_interval": [low, high], "knots": rows, "zero_crossings": crossings,
            "minimum_gain": min(differences), "maximum_gain": max(differences),
            "gain_integral": area, "uniform_work_average_gain": area/(high-low) if high>low else 0.0,
            "work_interval_lengths": lengths,
            "weak_dominance_with_tolerance": min(differences)>=-tolerance and max(differences)>tolerance,
            "fixed_work_targets": fixed}


def write_report(attempt, protocol):
    rows = ["# 保存策略的预期工作量前沿诊断", "", "这是固定有限模型上的描述性比较，不是重新训练、新的泛化置信区间或物理计算效率证据。", "",
            f"状态：**{attempt['status']}**。协议 SHA-256：`{PIN}`。", ""]
    if attempt["status"] != "complete":
        rows += ["失败记录保留在 COST_RESULTS.json。", "", "```text", attempt.get("error", ""), "```"]
    else:
        rows += ["## 冻结和核验", "", "先写入并哈希 COST_PROTOCOL.json，再执行本脚本。保存的三个 final checkpoint 均未更新；所有 stochastic/greedy、B=1..5 的点和逐 context 数值完整保留。使用已经评估过的同一组 128 个 context，因此不计算新的泛化 CI。", "",
                 f"核验 B=5 与历史结果的最大误差：{attempt['original_cap5_max_error']:.3e}；凸包与独立两支持点线性规划枚举的最大误差：{attempt['hull_verification']['maximum_error']:.3e}。", "",
                 "## 未随机化的同 cap 点", "", "| B | Greedy均值净效用 | Greedy均值工作量 | Myopic净效用 | Myopic工作量 | Fixed净效用 |", "|---:|---:|---:|---:|---:|---:|"]
        lookup = {point["id"]: point for point in attempt["points"]}
        for cap in protocol["budget_sweep"]["caps"]:
            g, m, f = [lookup[f"{name}:B{cap}"]["mean"] for name in ("seed_uniform_greedy", "myopic_then_emit", "fixed_round_robin")]
            rows.append(f"| {cap} | {g[METRICS[0]]:.9f} | {g[METRICS[3]]:.6f} | {m[METRICS[0]]:.9f} | {m[METRICS[3]]:.6f} | {f[METRICS[0]]:.9f} |")
        rows += ["", "## 在同预期工作量处比较随机化上包络", "", "Baseline pool 包含所有 cap 的 myopic、fixed、uniform 点。主要 learned 曲线先在每个 cap 对三个完整策略均匀随机选择 seed，再跨 cap 做 episode-level 混合；不平均 logits。", ""]
        for metric in protocol["frontier"]["y_objectives"]:
            rows += [f"### {metric}", "", "| Learned family | 共同工作量区间 | 最小差值 | 最大差值 | 区间上平均差值 | 容差内弱支配 |", "|---|---|---:|---:|---:|---|"]
            for family in protocol["frontier"]["primary_comparisons"]:
                c = attempt["comparisons"][metric][family]
                rows.append(f"| {family} | {c['common_work_interval']} | {c['minimum_gain']:.9f} | {c['maximum_gain']:.9f} | {c['uniform_work_average_gain']:.9f} | {c['weak_dominance_with_tolerance']} |")
            rows += ["", "| 精确预期工作量 | Baseline envelope | Greedy均值 envelope | 差值 |", "|---:|---:|---:|---:|"]
            for row in attempt["comparisons"][metric]["seed_uniform_greedy"]["fixed_work_targets"]:
                if row["comparable"]:
                    rows.append(f"| {row['work']:.2f} | {row['baseline']['utility']:.9f} | {row['learned']['utility']:.9f} | {row['difference']:.9f} |")
                else:
                    rows.append(f"| {row['work']:.2f} | — | — | 不在共同可达区间 |")
        rows += ["", "## 解释范围", "", "1. 这里匹配的是固定 context 分布上的平均 modeled work，不是每个 context 的工作量，也不是每条路径用时。每个 episode 仍遵守所抽到的 cap，包含一个单位的最终 emit。", "2. 上包络允许在 episode 开始时按固定权重随机选择完整 policy 与 cap。权重根据已看到的诊断结果形成，并不是预先部署或重新 held-out 验证过的策略。", "3. B=1 的点是立即输出质量低的完整合成 bundle；混合策略可以用一部分立即输出与一部分长细化达到同平均工作量。不能把该分布异质性隐藏成确定的逐请求保证。", "4. 所有点保留在 COST_RESULTS.json；凸包去掉内部点只是几何计算。逐 seed 结果和负差值也保留。前沿是固定候选集的包络，不是所有状态反馈策略的全局受约束最优解。", "5. Oracle 在每个 cap 优化带价格的净效用；它的候选前沿不是 raw quality 或精确预期工作量约束问题的全局 oracle。", "6. 凸组合直接用于期望净效用和期望终端效用；一般 recursive NDU 或 entropic CE 需要对混合终端分布重新计算，不能直接平均 CE。", "7. 原学习结果、协议与参数保持原 bytes 不变；这里没有新增泛化 CI，也不宣称 MAC、GPU 或实际延迟效率。", "",
                 f"实际诊断 wall seconds：{attempt['wall_seconds']:.6f}；process CPU seconds：{attempt['cpu_seconds']:.6f}。训练更新次数：0。", "",
                 "复现：在本目录执行 `python cost_frontier.py`。每次执行追加一个 attempt，保留旧记录。"]
    (ROOT/"COST_REPORT_ZH.md").write_text("\n".join(rows)+"\n")


def main():
    data = (ROOT/"COST_PROTOCOL.json").read_bytes(); assert digest(data) == PIN
    protocol = json.loads(data)
    path = ROOT/"COST_RESULTS.json"
    archive = json.loads(path.read_text()) if path.exists() else {"schema": "hepta.research.finite-cost-frontier.results.v1", "attempts": []}
    wall, cpu = time.perf_counter(), time.process_time()
    attempt = {"status": "running", "protocol_sha256": PIN, "source_sha256": digest(Path(__file__).read_bytes()),
               "runtime": {"python": platform.python_version(), "numpy": np.__version__}, "training_updates": 0}
    archive["attempts"].append(attempt); persist(path, archive)
    try:
        before = {name: digest((ROOT/name).read_bytes()) for name in protocol["input_sha256"]}
        assert before == protocol["input_sha256"]
        original = json.loads((ROOT/"LEARNING_RESULTS.json").read_text())["attempts"][protocol["saved_attempt_index"]]
        p = json.loads((ROOT/"LEARNING_PROTOCOL.json").read_text())
        sys.dont_write_bytecode = True
        spec = importlib.util.spec_from_file_location("frozen_learning", ROOT/"learned_control.py")
        learning = importlib.util.module_from_spec(spec); spec.loader.exec_module(learning)
        env = learning.environment(p, protocol["contexts"]["count"], protocol["contexts"]["seed"])
        assert digest(env["context"].tobytes()) == protocol["contexts"]["expected_sha256"]
        full, hashes = {}, {}
        for record in original["seeds"]:
            theta = np.array(record["final_parameters"], dtype=np.float64)
            assert digest(theta.tobytes()) == record["final_parameter_sha256"]
            seed = record["seed"]; hashes[str(seed)] = record["final_parameter_sha256"]
            pi, _ = learning.forward(theta, env, p)
            full[f"seed{seed}_stochastic"], full[f"seed{seed}_greedy"] = pi, np.eye(5)[pi.argmax(axis=-1)]
        assert sorted(int(seed) for seed in hashes) == sorted(protocol["seeds"])
        attempt.update(input_sha256=before, parameter_sha256=hashes, points=[], original_cap5_max_error=0.0)
        for cap in protocol["budget_sweep"]["caps"]:
            horizon = cap-1
            policies = baseline_policies(env, horizon)
            policies.update({label: pi[:, :horizon] for label, pi in full.items()})
            observed, accounting = {}, {}
            for label, pi in policies.items():
                observed[label], accounting[label] = forward_metrics(pi, env, p["initial_state"], cap)
            for mode in ("stochastic", "greedy"):
                label = f"seed_uniform_{mode}"
                observed[label] = np.mean([observed[f"seed{s}_{mode}"] for s in protocol["seeds"]], axis=0)
                accounting[label] = {"modeled_budget_violation_probability": 0.0,
                    "maximum_supported_work": max(accounting[f"seed{s}_{mode}"]["maximum_supported_work"] for s in protocol["seeds"])}
            for label, values in observed.items():
                means = {name: float(values[:, index].mean()) for index, name in enumerate(METRICS)}
                error = float(np.max(np.abs(values[:, 0]-(values[:, 1]-values[:, 2])))); assert error < 1e-12
                attempt["points"].append({"id": f"{label}:B{cap}", "policy": label, "cap": cap,
                    "mean": means, "accounting": accounting[label], "objective_accounting_error": error,
                    "per_context": {name: values[:, index].tolist() for index, name in enumerate(METRICS)}})
                if cap == 5 and label in protocol["base_policy_labels"]:
                    old = original["evaluation"]["heldout"][label]
                    discrepancy = max([abs(means[key]-old[key]) for key in METRICS]
                        + list(abs(values[:, 0]-old["per_context_net_utility"]))
                        + list(abs(values[:, 3]-old["per_context_expected_work"])))
                    assert discrepancy < protocol["checks"]["original_cap5_replay_tolerance"]
                    attempt["original_cap5_max_error"] = max(attempt["original_cap5_max_error"], float(discrepancy))
        cfg = protocol["frontier"]
        attempt.update(frontiers={}, comparisons={}, hull_verification={"checks": 0, "maximum_error": 0.0})
        for metric in cfg["y_objectives"]:
            fronts = {}
            for family, labels in cfg["families"].items():
                candidates = [q for q in attempt["points"] if q["policy"] in labels]
                fronts[family] = upper_hull(candidates, metric)
                count, error = verify_hull(fronts[family], candidates, metric, cfg["fixed_work_targets"])
                attempt["hull_verification"]["checks"] += count
                attempt["hull_verification"]["maximum_error"] = max(attempt["hull_verification"]["maximum_error"], error)
            attempt["frontiers"][metric] = fronts
            attempt["comparisons"][metric] = {family: compare(fronts[family], fronts[cfg["comparator"]], cfg["fixed_work_targets"], cfg["comparison_tolerance"])
                for family in cfg["primary_comparisons"]+cfg["secondary_comparisons"]}
        assert before == {name: digest((ROOT/name).read_bytes()) for name in before}
        attempt.update(status="complete", inputs_unchanged=True, base_policy_context_evaluations=128*5*10)
    except Exception:
        attempt.update(status="failed", error=traceback.format_exc())
    finally:
        attempt.update(wall_seconds=time.perf_counter()-wall, cpu_seconds=time.process_time()-cpu)
        persist(path, archive); write_report(attempt, protocol)
    print(json.dumps({key: attempt.get(key) for key in ("status", "wall_seconds", "base_policy_context_evaluations", "original_cap5_max_error", "hull_verification", "error")}, indent=2))
    if attempt["status"] != "complete":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
