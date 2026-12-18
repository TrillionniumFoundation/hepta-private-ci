#!/usr/bin/env python3
"""Public root-lottery repair in a frozen finite controller pool; no training."""
import json
import math
import os
from pathlib import Path
import platform
import resource
import time
import traceback
import numpy as np
import scipy
from scipy.optimize import linprog
import learned_control as base
import constrained_generation as original
import transition_robustness as tv

ROOT = Path(__file__).resolve().parent
PIN = "2c489c8fe9241e78a79658397d205a555c94518d701b1a067da021845131d454"
MARKER = "<!-- ROBUST_POOL_MEASURED_RESULTS -->"


def json_scalar(value):
    if isinstance(value, np.generic): return value.item()
    raise TypeError(f"Unsupported JSON value: {type(value).__name__}")


def persist(path, obj):
    raw = (json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False, default=json_scalar)+"\n").encode()
    assert len(raw) < 512000, "Retain records: do not silently truncate to meet artifact limit"
    tmp = path.with_suffix(".json.tmp"); tmp.write_bytes(raw); os.replace(tmp, path)


def candidate(pi, context, kernel, g, quality, emit, delta, eta):
    n = len(g["nodes"])
    bad = np.array([quality[s] < 40 for _, s in g["nodes"]], dtype=float)
    reward = np.array([quality[s]/100-np.dot(counts, context[8:])-emit for counts, s in g["nodes"]])
    terminal = np.array([bad, reward, np.exp(-eta*reward)]).T
    value = np.zeros((n, 3)); witnesses = [{}, {}, {}]
    for i in range(n-1, -1, -1):
        value[i] = pi[i, 0]*terminal[i]
        for action in range(1, 5):
            if pi[i, action] == 0: continue
            ids, nominal = tv.children(i, action-1, kernel, g)
            for k in range(3):
                v, q = tv.extreme(nominal, value[ids, k], delta, k != 1)
                value[i, k] += pi[i, action]*v; witnesses[k][i, action] = (ids, q)
    targets, error, max_work = [], 0., 0
    for k, witness in enumerate(witnesses):
        reach = np.zeros(n); reach[0] = 1.; total = np.zeros(3); work = np.zeros(6)
        for i, (counts, _) in enumerate(g["nodes"]):
            stop = reach[i]*pi[i, 0]; total += stop*terminal[i]; work[sum(counts)+1] += stop
            for action in range(1, 5):
                if pi[i, action]:
                    ids, q = witness[i, action]; reach[ids] += reach[i]*pi[i, action]*q
        targets.append(float(total[k])); error = max(error, abs(work.sum()-1), abs(total[k]-value[0, k]))
        max_work = max(max_work, int(np.flatnonzero(work > 0)[-1]))
    return {"F": float(value[0, 0]), "L": float(value[0, 1]), "M": float(value[0, 2]),
            "forward_targets": targets, "forward_error": float(error), "maximum_supported_work": max_work}


def vertices(F, budget, tolerance):
    output = [np.eye(len(F))[i] for i in range(len(F)) if F[i] <= budget+tolerance]
    for i in range(len(F)):
        for j in range(i+1, len(F)):
            if F[i] == F[j]: continue
            t = (F[j]-budget)/(F[j]-F[i])
            if 0 <= t <= 1:
                w = np.zeros(len(F)); w[i], w[j] = t, 1-t
                if F @ w <= budget+tolerance: output.append(w)
    return output


def solve_pool(metrics, available, mode, p):
    F, L, M = (np.array([metrics[i][key] for i in available]) for key in ("F", "L", "M"))
    cost = -L if mode == "expected" else M; budget = p["failure_budget"]
    options = vertices(F, budget, p["enumeration"]["feasibility_tolerance"])
    result = linprog(cost, A_ub=[F], b_ub=[budget], A_eq=[np.ones(len(F))], b_eq=[1.],
                     bounds=(0, None), method=p["independent_solver"]["method"].split()[-1],
                     options=p["independent_solver"]["options"])
    record = {"status": "unknown", "solver_status": int(result.status), "vertices": len(options)}
    if not options:
        record["status"] = "infeasible" if result.status == 2 else "unknown"
        if record["status"] == "unknown": record["solver_message"] = result.message
        return record
    if not result.success:
        record["solver_message"] = result.message
        return record
    w = options[0]
    for option in options[1:]:
        if cost @ option < cost @ w-1e-12: w = option
    weights = np.zeros(3); weights[available] = w
    y, z = float(result.ineqlin.marginals[0]), float(result.eqlin.marginals[0])
    reduced = np.asarray(result.lower.marginals); dual = budget*y+z
    checks = {"enumeration_LP_objective": abs(float(cost @ w-result.fun)),
              "primal": max(abs(float(w.sum()-1)), float(max(-w.min(), 0)), float(max(F @ w-budget, 0))),
              "LP_primal": max(abs(float(result.x.sum()-1)), float(max(-result.x.min(), 0)), float(max(F @ result.x-budget, 0))),
              "dual_feasibility": float(max(y, max(-reduced.min(), 0))),
              "stationarity": float(np.max(np.abs(cost-F*y-z-reduced))),
              "complementarity": float(max(np.abs(reduced*w).max(), abs(y*(budget-F @ w)))),
              "duality_gap": abs(float(cost @ w-dual))}
    record.update(status="optimal", weights=weights.tolist(), F=float(F @ w), L=float(L @ w), M=float(M @ w),
                  CE=-math.log(float(M @ w))/p["eta"],
                  LP={"weights_available": result.x.tolist(), "y_le0": y, "z_free": z,
                      "reduced_costs": reduced.tolist(), "dual_minimization_objective": dual}, checks=checks)
    return record


def write_report(a, p, prefix):
    text = [prefix+MARKER, "", "## 实际执行结果", "", f"状态：**{a['status']}**；协议 SHA-256：`{PIN}`。", ""]
    text += [f"本 attempt 前的保留状态：{a.get('previous_attempt_statuses', [])}。首次执行的 numpy scalar 序列化失败保留在 JSON；修复只转换 JSON 标量，未改模型、协议或优化数值。", ""]
    if "summaries" in a:
        text += ["| δ | 可行 context/128 | expected 修复数 | entropic 修复数 | expected 平均修复代价 | entropic 平均 CE 修复代价 |",
                 "|---:|---:|---:|---:|---:|---:|"]
        for s in a["summaries"]:
            cost = lambda mode: "无可行点" if s[mode]["mean_repair_cost"] is None else f"{s[mode]['mean_repair_cost']:.9f}"
            text.append(f"| {s['delta']} | {len(s['feasible_contexts'])} | {s['expected']['repaired']} | {s['entropic']['repaired']} | {cost('expected')} | {cost('entropic')} |")
        text += ["", "修复数：原对应 profile 的保存策略在该 δ 下违反质量约束，但本候选库的组合满足该约束的 context 数。平均修复代价在该半径全部可行 context 上计算；原策略的最坏效用减组合最坏效用，保留负数。它不是仅对需修复 context 的均值。", "",
                 "### δ=0.001 的逐 context 权重与代价", "",
                 "| Context | 目标 | expected 权重 | entropic 权重 | quality 权重 | 最坏成功概率 | 修复代价 | 对名义最优的总损失 |",
                 "|---:|---|---:|---:|---:|---:|---:|---:|"]
        for row in a["rows"]:
            if row["delta"] != .001: continue
            for mode in ("expected", "entropic"):
                r = row[mode]
                if r["status"] != "optimal": continue
                w = r["weights"]
                text.append(f"| {row['context']} | {mode} | {w[0]:.9f} | {w[1]:.9f} | {w[2]:.9f} | {1-r['F']:.12f} | {r['repair_cost']:.9f} | {r['total_nominal_cost']:.9f} |")
    text += ["", "### 数值核验", ""]
    for name, value in a["checks"].items(): text.append(f"- {name}：{value:.3e}")
    text += ["", f"实际 wall {a['wall_seconds']:.6f} 秒；process CPU {a['cpu_seconds']:.6f} 秒；peak RSS {a['peak_process_rss_kib']} KiB。运行时为本地 Python/NumPy/SciPy CPU；没有使用 GPU 或远端运行时。", "",
             "每个最优解保存可执行 episode 权重、候选不可变引用、三个最坏指标与全部小 LP 对偶残差。不同指标的 nature 分别优化，未拼接成一个共同最坏轨迹。结果全表保存 128×4 个 pool；缺失旧策略明确标记 unavailable。没有重训、没有重求原 occupancy LP、没有为未达质量的 context 换评价口径。", "",
             "这里是带固定支持、规定 TV 半径、公开 ID、固定候选库的数值最优结果；容差核验不是区间算术证书。固定 η=2 完整终端 CE 也不是后来变化 η/discount 的 MONOTONE 递归 profile。尚未处理漏支持、学习出的转移置信半径、全策略稳健 NDU 优化或真实多模态生成。", ""]
    if a.get("error"): text += ["```text", a["error"], "```", ""]
    (ROOT/"ROBUST_POOL_ZH.md").write_text("\n".join(text))


def main():
    raw = (ROOT/"ROBUST_POOL_PROTOCOL.json").read_bytes(); assert base.digest(raw) == PIN
    p = json.loads(raw); before = {name: base.digest((ROOT/name).read_bytes()) for name in p["dependencies"]}
    assert before == p["dependencies"]
    assert (p["horizon"], p["cap"], p["quality_percent_threshold"], p["eta"]) == (4, 5, 40, 2.)
    bp = json.loads((ROOT/"LEARNING_PROTOCOL.json").read_text())
    prior = json.loads((ROOT/"CONSTRAINED_RESULTS.json").read_text())["attempts"][0]
    robust = json.loads((ROOT/"ROBUSTNESS_RESULTS.json").read_text())["attempts"][0]
    assert prior["status"] == robust["status"] == "complete"
    prefix = (ROOT/"ROBUST_POOL_ZH.md").read_text().split(MARKER)[0]
    output = ROOT/"ROBUST_POOL_RESULTS.json"
    archive = json.loads(output.read_text()) if output.exists() else {"schema": "hepta.research.public-lottery-robust-pool.results.v1", "attempts": []}
    wall, cpu = time.perf_counter(), time.process_time()
    a = {"status": "running", "protocol_sha256": PIN, "source_sha256": base.digest(Path(__file__).read_bytes()),
         "theory_prefix_sha256": base.digest(prefix.encode()), "input_sha256": before,
         "runtime": {"python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__},
         "previous_attempt_statuses": [old_attempt["status"] for old_attempt in archive["attempts"]],
         "candidate_order": p["candidate_order"], "candidate_refs": p["candidate_refs"], "rows": [], "summaries": [], "checks": {},
         "training_updates": 0, "original_LP_resolves": 0, "candidate_evaluations": 0, "small_pool_LPs": 0}
    archive["attempts"].append(a); persist(output, archive)
    def check(name, value): a["checks"][name] = max(a["checks"].get(name, 0.), float(value))
    try:
        env = base.environment(bp, p["contexts"]["count"], p["contexts"]["seed"])
        a["context_sha256"] = base.digest(env["context"].tobytes()); assert a["context_sha256"] == p["contexts"]["sha256"]
        bits = (np.arange(16)[:, None] >> np.arange(4)) & 1
        quality = 8*bits.sum(1)+16*(bits[:, 0]*bits[:, 1]+bits[:, 2]*bits[:, 3])+36*bits.prod(1)
        g = original.graph(p["horizon"]); assert [[*n, s] for n, s in g["nodes"]] == prior["catalogue"]["states"]
        a["original_infeasible_context_indices"] = [r["context_index"] for r in prior["contexts"] if r["classification"] == "infeasible"]
        old = {(r["context_index"], r["profile"], r["delta"]): r for r in robust["controllers"]}
        for delta in p["deltas"]:
            oracle = next(r for r in robust["reachability"] if r["delta"] == delta); batch = []
            for previous in prior["contexts"]:
                c = previous["context_index"]; policies = [None, None, None]
                if previous["classification"] == "feasible":
                    policies[:2] = [original.decode_policy(previous["profiles"][mode]["policy"], g) for mode in ("expected", "entropic")]
                actions = oracle["actions"][c]
                policies[2] = np.eye(5)[[0 if sum(n) == 4 else actions[3-sum(n)][s] for n, s in g["nodes"]]]
                metrics = [None if pi is None else candidate(pi, env["context"][c], env["kernel"][c], g, quality, env["emit"], delta, p["eta"]) for pi in policies]
                available = [j for j, m in enumerate(metrics) if m is not None]; a["candidate_evaluations"] += len(available)
                row = {"context": c, "delta": delta, "availability": [m is not None for m in metrics], "candidates": metrics}
                a["rows"].append(row); batch.append(row)
                check("quality_oracle_replay", abs(metrics[2]["F"]-(1-oracle["probabilities"][c])))
                for j in available:
                    m = metrics[j]; check("candidate_forward", m["forward_error"])
                    check("budget_violation", max(m["maximum_supported_work"]-p["cap"], 0))
                    check("quality_oracle_dominance", max(metrics[2]["F"]-m["F"], 0))
                    if j < 2:
                        mode = ("expected", "entropic")[j]; saved = previous["profiles"][mode]["metrics"]
                        old_m = old[c, mode, delta]
                        check("old_failure_return_replay", max(abs(m["F"]-old_m["worst_failure"]), abs(m["L"]-old_m["worst_expected_return"])))
                        if delta == 0:
                            check("nominal_candidate_moment_replay", abs(m["M"]-saved["full_path_exponential_moment"]))
                for j, mode in enumerate(("expected", "entropic")):
                    r = solve_pool(metrics, available, mode, p); row[mode] = r; a["small_pool_LPs"] += 1
                    expected_feasible = c in oracle["feasible_contexts"]
                    check("pool_feasibility_replay", int((r["status"] == "optimal") != expected_feasible))
                    if r["status"] != "optimal": continue
                    for key, value in r["checks"].items(): check("LP_"+key, value)
                    check("mixed_chance_excess", max(r["F"]-p["failure_budget"], 0))
                    measure = "L" if mode == "expected" else "CE"
                    original_value = metrics[j]["L"] if j == 0 else -math.log(metrics[j]["M"])/p["eta"]
                    nominal_key = "expected_net_utility" if j == 0 else "entropic_utility"
                    nominal_value = previous["profiles"][mode]["metrics"][nominal_key]
                    r["repair_cost"] = original_value-r[measure]
                    r["total_nominal_cost"] = nominal_value-r[measure]
                    r["repairs_old_quality_violation"] = bool(metrics[j]["F"] > p["failure_budget"]+1e-10)
                    if delta == 0: check("delta0_global_optimum_replay", abs(nominal_value-r[measure]))
            summary = {"delta": delta, "feasible_contexts": [r["context"] for r in batch if r["expected"]["status"] == "optimal"],
                       "infeasible": sum(r["expected"]["status"] == "infeasible" for r in batch),
                       "unknown_profile_solves": sum(r[m]["status"] == "unknown" for r in batch for m in ("expected", "entropic"))}
            for mode in ("expected", "entropic"):
                chosen = [r[mode] for r in batch if r[mode]["status"] == "optimal"]
                summary[mode] = {"repaired": sum(r["repairs_old_quality_violation"] for r in chosen),
                                 "two_support": sum(np.count_nonzero(r["weights"]) == 2 for r in chosen),
                                 "mean_repair_cost": float(np.mean([r["repair_cost"] for r in chosen])) if chosen else None,
                                 "mean_total_nominal_cost": float(np.mean([r["total_nominal_cost"] for r in chosen])) if chosen else None,
                                 "mean_quality_weight": float(np.mean([r["weights"][2] for r in chosen])) if chosen else None}
            a["summaries"].append(summary); persist(output, archive); print(json.dumps(summary, default=json_scalar), flush=True)
        for key, value in tv.ROW_ERRORS.items(): check("TV_row_"+key, value)
        assert len(a["rows"]) == 512 and a["candidate_evaluations"] == 600 and a["small_pool_LPs"] == 1024
        assert len(a["original_infeasible_context_indices"]) == 117
        assert not any(s["unknown_profile_solves"] for s in a["summaries"])
        assert max(a["checks"].values()) <= p["independent_solver"]["objective_tolerance"]
        assert max(v for k, v in a["checks"].items() if not k.startswith("LP_")) <= p["verification"]["numeric_tolerance"]
        assert max(a["checks"][k] for k in ("nominal_candidate_moment_replay", "delta0_global_optimum_replay")) <= p["verification"]["nominal_tolerance"]
        assert before == {name: base.digest((ROOT/name).read_bytes()) for name in p["dependencies"]}
        a["status"] = "complete"
    except Exception:
        a["status"], a["error"] = "failed", traceback.format_exc()
    finally:
        a.update(wall_seconds=time.perf_counter()-wall, cpu_seconds=time.process_time()-cpu, peak_process_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        persist(output, archive); write_report(a, p, prefix)
    print(json.dumps({"status": a["status"], "wall_seconds": a["wall_seconds"], "cpu_seconds": a["cpu_seconds"],
                      "results_bytes": output.stat().st_size, "error": a.get("error")}), flush=True)
    if a["status"] != "complete": raise SystemExit(1)


if __name__ == "__main__":
    main()
