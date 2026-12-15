#!/usr/bin/env python3
"""Frozen finite-model quality reachability; no training or new inference sample."""
import json
import os
from pathlib import Path
import platform
import resource
import time
import traceback
from fractions import Fraction

import numpy as np
import learned_control as base

ROOT = Path(__file__).resolve().parent
PIN = "926ecca53bbbfea7314c1f6455145f7ac5264d757d2276490de38f1c4fbb7231"


def persist(path, value):
    raw = (json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)+"\n").encode()
    assert len(raw) < 512000, "Results size exceeds registered ceiling; do not discard records"
    temporary = path.with_suffix(".json.tmp"); temporary.write_bytes(raw); os.replace(temporary, path)


def quality_percent(cfg):
    bits = (np.arange(16)[:, None] >> np.arange(4)) & 1
    return cfg["single_bit"]*bits.sum(1)+cfg["pair"]*sum(bits[:, i]*bits[:, j] for i, j in cfg["pairs"])+cfg["all_four"]*bits.prod(1)


def reachability(env, event, horizon):
    n = len(env["context"])
    value = np.empty((n, horizon+1, 16)); value[:, 0] = event
    actions = np.empty((n, horizon, 16), dtype=np.uint8)
    for h in range(horizon):
        q = np.empty((n, 16, 5)); q[:, :, 0] = event
        q[:, :, 1:] = np.einsum("cask,ck->csa", env["kernel"], value[:, h])
        actions[:, h] = q.argmax(-1); value[:, h+1] = q.max(-1)
    return value, actions


def evaluate(pi, env, event, initial):
    n, horizon = pi.shape[:2]
    backward = np.broadcast_to(event, (n, 16)).copy()
    for h in range(horizon):
        q = np.empty((n, 16, 5)); q[:, :, 0] = event
        q[:, :, 1:] = np.einsum("cask,ck->csa", env["kernel"], backward)
        backward = (pi[:, h]*q).sum(-1)
    alive = np.zeros((n, 16)); alive[:, initial] = 1
    terminal, work_mass = np.zeros_like(alive), np.zeros((n, horizon+2))
    for elapsed in range(horizon):
        selected = alive[:, :, None]*pi[:, horizon-elapsed-1]
        stopped = selected[:, :, 0]; terminal += stopped
        work_mass[:, elapsed+1] += stopped.sum(1)
        alive = np.einsum("csa,cask->ck", selected[:, :, 1:], env["kernel"])
    terminal += alive; work_mass[:, horizon+1] += alive.sum(1)
    probability = terminal @ event
    checks = {"backward_forward_error": float(np.max(np.abs(probability-backward[:, initial]))),
              "terminal_mass_error": float(np.max(np.abs(terminal.sum(1)-1))),
              "work_mass_error": float(np.max(np.abs(work_mass.sum(1)-1)))}
    supported = int(np.flatnonzero(work_mass.sum(0) > 0)[-1])
    assert supported <= horizon+1
    return probability, work_mass @ np.arange(horizon+2), supported, checks


def summarize(probability, work, supported, oracle, label, cap, threshold, p):
    tolerance = p["verification"]["comparison_tolerance"]; counts = {}
    for target in p["chance_probability_thresholds"]:
        delta = probability-target
        counts[str(target)] = {"feasible": int((delta > tolerance).sum()),
                               "infeasible": int((delta < -tolerance).sum()),
                               "boundary": int((np.abs(delta) <= tolerance).sum())}
    return {"policy": label, "cap": cap, "quality_threshold": threshold["label"],
            "minimum_integer_percent": threshold["minimum_integer_percent"],
            "mean_probability": float(probability.mean()), "minimum_probability": float(probability.min()),
            "maximum_probability": float(probability.max()), "chance_counts": counts,
            "mean_gap_to_reachability_oracle": float((oracle-probability).mean()),
            "mean_modeled_work": float(work.mean()), "maximum_supported_modeled_work": supported,
            "modeled_budget_violation_probability": 0.0, "per_context_success_probability": probability.tolist()}


def report(a, p):
    rows = ["# 冻结有限模型的质量可行性诊断", "",
            "本报告精确求和已知有限模型中的终端质量达标概率，评估保存策略；没有训练更新、真实媒体生成或新增泛化置信区间。", "",
            f"状态：**{a['status']}**。冻结协议 SHA-256：{PIN}。", "",
            "## 定义与证明", "",
            "终端质量是未扣动作/emit效用费用的联合质量；使用整数百分数 8×bit数量 + 16×两组互补pair + 36×全四bit。其可取值为 0、8、16、32、40、100。正质量事件用整数值≥1，其他阈值用≥16/32/40/100，故0.4边界没有浮点谓词歧义。", "",
            "对阈值q，V_0(s)=1{G(s)≥q}；V_h(s)=max(1{G(s)≥q}, max_a Σ_s' K_a(s,s')V_(h−1)(s'))。归纳时，任意首动作随机化都是条件后续值的凸组合，不能超过最大值；取达到最大值的动作即可实现。Markov状态充分、转移已知，故此Bellman递推给出包括历史依赖随机策略在内的最大达标概率。", "",
            "每个cap B只允许H=B−1次refinement，最后emit占一个单位。oracle可在已达标时停止，因此中间干扰不会被错误地忽略；每个阈值有自己的最优策略。", "",
            "**全四bit上界。** 初始全零，每次动作最多新增一个bit。H<4不可能得到质量1；H=4达标必须四次目标设置都成功，不能有净新增bit的损失。每次条件成功率≤0.95，迭代条件期望给出概率≤0.95⁴=0.81450625，跨模态干扰只会进一步降低。因此所有cap≤5的质量1、成功概率≥0.9或1要求都不可行。", "",
            "**正质量的逐路径保证不可行。** 任意策略的所有目标设置都可能失败；每次失败条件概率≥0.05。H次以内一直失败的概率至少0.05^H>0，初始零bit在该事件中保持为零。提前emit不能消除这个失败事件。因此P(G>0)≤1−0.05^H<1，所有正阈值的概率1保证均不可行。H=0时达标概率为零。", "",
            "## 计数语义", "",
            "沿用已使用过的128个context。表格内四个整数依次为达到成功概率 **0.5 / 0.75 / 0.9 / 1.0** 的context数量；每个context单独判定，不能用总体平均成功率替代逐context要求。1e-12内的概率边界另存，既不自动计为可行，也不计为不可行；终端质量谓词则为精确整数。", "",
            "oracle计数描述模型内是否存在满足这个概率门槛的策略。三个greedy计数只描述相应冻结checkpoint是否满足；它们原先优化期望净效用，没有针对这些质量约束重新训练。", ""]
    if a["status"] == "complete":
        lookup = {(r["quality_threshold"], r["cap"], r["policy"]): r for r in a["rows"]}
        def counts(r):
            return " / ".join(str(r["chance_counts"][str(t)]["feasible"]) for t in p["chance_probability_thresholds"])
        for threshold in p["quality"]["thresholds"]:
            label = threshold["label"]
            rows += [f"## 质量阈值 {label}", "", "| Cap | Oracle平均概率 | Oracle计数 | Seed11计数 | Seed29计数 | Seed47计数 |",
                     "|---:|---:|---|---|---|---|"]
            for cap in p["caps"]:
                r = lookup[(label, cap, "reachability_oracle")]
                cells = [counts(lookup[(label, cap, f"seed{s}_greedy")]) for s in p["saved_policies"]["seeds"]]
                rows.append(f"| {cap} | {r['mean_probability']:.9f} | {counts(r)} | "+" | ".join(cells)+" |")
            rows.append("")
        rows += ["## Cap=5 的概率差距", "", "| 质量阈值 | Oracle最小/平均/最大概率 | Seed11平均概率 | Seed29平均概率 | Seed47平均概率 |",
                 "|---|---|---:|---:|---:|"]
        for t in p["quality"]["thresholds"]:
            q = t["label"]; r = lookup[(q, 5, "reachability_oracle")]
            fields = [f"{lookup[(q, 5, f'seed{s}_greedy')]['mean_probability']:.9f}" for s in p["saved_policies"]["seeds"]]
            rows.append(f"| {q} | {r['minimum_probability']:.9f} / {r['mean_probability']:.9f} / {r['maximum_probability']:.9f} | "+" | ".join(fields)+" |")
        rows += ["", "## 数值核验", "", "所有阈值、cap、策略和逐context概率均保留于QUALITY_RESULTS.json。检查包括独立向前终端分布与向后policy DP、oracle策略见证、预算、概率质量、cap/阈值单调性和上述解析上界。", ""]
        for key, value in a["checks"].items():
            rows.append(f"- {key}：{value}")
    rows += ["", "## 结论边界", "",
             "达标概率最大化解决可行性判定，不同时最大化NDU、净效用或性价比。若还要求在质量概率约束下最大化某个效用，需另做带终端失败事件约束的constrained MDP/occupation LP，或相应风险预算状态与递归控制；不能把本oracle的概率最优性改称质量受约束NDU全局最优。", "",
             "B=1对所有正质量阈值均不合格，因此之前包含B=1的平均工作量前沿不能用于承诺每请求最低质量。即使删除B=1，概率1保证仍由全失败路径证明不可行。概率低于1的要求须按本报告的具体阈值、cap和context检查；一般真实模型还要验证转移及质量指标本身。", "",
             f"实际wall seconds：{a.get('wall_seconds', 0):.6f}；process CPU seconds：{a.get('cpu_seconds', 0):.6f}；训练更新：0。结果文件字节数：{(ROOT/'QUALITY_RESULTS.json').stat().st_size}。", "",
             "复现：在本目录执行 python quality_feasibility.py。重执行追加attempt；所有原始学习参数、协议和结果保持原bytes。结果的资源单位为modeled work，不是实际延迟。", ""]
    if "error" in a:
        rows += ["## 保留的失败", "", a["error"], ""]
    (ROOT/"QUALITY_REPORT_ZH.md").write_text("\n".join(rows))


def main():
    raw = (ROOT/"QUALITY_PROTOCOL.json").read_bytes(); assert base.digest(raw) == PIN
    p = json.loads(raw); before = {name: base.digest((ROOT/name).read_bytes()) for name in p["dependencies"]}
    assert before == p["dependencies"]
    bp = json.loads((ROOT/"LEARNING_PROTOCOL.json").read_text())
    prior = json.loads((ROOT/"LEARNING_RESULTS.json").read_text())["attempts"][p["saved_policies"]["source_attempt"]]
    assert prior["status"] == "complete"
    output = ROOT/"QUALITY_RESULTS.json"
    archive = json.loads(output.read_text()) if output.exists() else {"schema": "hepta.research.quality-feasibility.results.v1", "attempts": []}
    wall, cpu = time.perf_counter(), time.process_time()
    a = {"status": "running", "protocol_sha256": PIN, "source_sha256": base.digest(Path(__file__).read_bytes()),
         "input_sha256": before, "runtime": {"python": platform.python_version(), "numpy": np.__version__}, "rows": [], "training_updates": 0}
    archive["attempts"].append(a); persist(output, archive)
    try:
        cp, tol = p["contexts"], p["verification"]["numeric_tolerance"]
        env = base.environment(bp, cp["count"], cp["seed"])
        a["context_sha256"] = base.digest(env["context"].tobytes()); assert a["context_sha256"] == cp["expected_sha256"]
        quality = quality_percent(p["quality"]); assert set(quality.tolist()) == {0, 8, 16, 32, 40, 100}
        assert (quality[3], quality[5], quality[7], quality[15]) == (32, 16, 40, 100)
        error = float(np.max(np.abs(quality/100-env["utility"]))); assert error <= tol
        assert np.max(env["context"][:, :4]) <= 0.95
        a["quality_integer_percent_by_state"] = quality.tolist(); a["checks"] = {"quality_float_definition_error": error}
        saved, a["parameter_sha256"] = {}, {}
        for seed in p["saved_policies"]["seeds"]:
            theta = np.array(next(r["final_parameters"] for r in prior["seeds"] if r["seed"] == seed))
            a["parameter_sha256"][str(seed)] = base.digest(theta.tobytes())
            saved[f"seed{seed}_greedy"] = base.one_hot(base.forward(theta, env, bp)[0].argmax(-1))
        starts = []
        for threshold in p["quality"]["thresholds"]:
            event = (quality >= threshold["minimum_integer_percent"]).astype(float)
            optimal, actions = reachability(env, event, max(p["caps"])-1)
            starts.append(optimal[:, :, p["initial_state"]].T)
            a["checks"]["oracle_cap_all_state_violation"] = max(a["checks"].get("oracle_cap_all_state_violation", 0.), float(np.maximum(-np.diff(optimal, axis=1), 0).max()))
            for cap in p["caps"]:
                horizon = cap-1; oracle = optimal[:, horizon, p["initial_state"]]
                policies = {"reachability_oracle": base.one_hot(actions[:, :horizon])} | {name: pi[:, :horizon] for name, pi in saved.items()}
                for label, pi in policies.items():
                    probability, work, supported, checks = evaluate(pi, env, event, p["initial_state"])
                    for key, val in checks.items(): a["checks"][key] = max(a["checks"].get(key, 0.), val)
                    violation = max(float(np.maximum(probability-oracle, 0).max()), float(np.maximum(-probability, 0).max()), float(np.maximum(probability-1, 0).max()))
                    a["checks"]["oracle_and_probability_violation"] = max(a["checks"].get("oracle_and_probability_violation", 0.), violation)
                    if label == "reachability_oracle":
                        a["checks"]["oracle_witness_error"] = max(a["checks"].get("oracle_witness_error", 0.), float(np.max(np.abs(probability-oracle))))
                    a["rows"].append(summarize(probability, work, supported, oracle, label, cap, threshold, p))
        starts = np.array(starts)
        a["checks"]["threshold_monotonicity_violation"] = float(np.maximum(np.diff(starts, axis=0), 0).max())
        bound = float(Fraction(19, 20)**4)
        a["checks"]["four_quality_before_four_steps"] = float(np.max(np.abs(starts[-1, :4])))
        a["checks"]["four_quality_upper_bound_violation"] = float(np.maximum(starts[-1, -1]-bound, 0).max())
        upper = np.array([1-float(Fraction(1, 20)**(cap-1)) for cap in p["caps"]])
        a["checks"]["positive_quality_upper_bound_violation"] = float(np.maximum(starts[0]-upper[:, None], 0).max())
        assert max(a["checks"].values()) <= tol
        a["boundary_count_total"] = sum(c["boundary"] for r in a["rows"] for c in r["chance_counts"].values())
        a["analytic_bounds"] = {"full_quality_probability_upper_bound": bound, "positive_quality_upper_bounds_by_cap": upper.tolist()}
        assert len(a["rows"]) == 100 and all(r["chance_counts"]["1.0"]["feasible"] == 0 for r in a["rows"])
        assert all(r["chance_counts"]["0.9"]["feasible"] == 0 for r in a["rows"] if r["quality_threshold"] == "1.0")
        assert before == {name: base.digest((ROOT/name).read_bytes()) for name in p["dependencies"]}
        a["status"] = "complete"
    except Exception:
        a["status"], a["error"] = "failed", traceback.format_exc()
    finally:
        a.update(wall_seconds=time.perf_counter()-wall, cpu_seconds=time.process_time()-cpu,
                 peak_process_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        persist(output, archive); report(a, p)
    print(json.dumps({"status": a["status"], "wall_seconds": a["wall_seconds"], "cpu_seconds": a["cpu_seconds"],
                      "rows": len(a["rows"]), "results_bytes": output.stat().st_size, "checks": a.get("checks"), "error": a.get("error")}))
    if a["status"] != "complete": raise SystemExit(1)


if __name__ == "__main__":
    main()

