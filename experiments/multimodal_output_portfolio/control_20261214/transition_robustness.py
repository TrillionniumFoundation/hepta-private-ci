#!/usr/bin/env python3
"""Exact fixed-support TV sensitivity of frozen finite controllers."""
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

ROOT = Path(__file__).resolve().parent
PIN = "b0f089a2fbf0076825795d78ec1a5a218f48aae5f8cdd68b65874ae7c29194df"
MARKER = "<!-- ROBUSTNESS_MEASURED_RESULTS -->"
ROW_ERRORS = {"mass": 0., "nonnegative": 0., "TV": 0.}


def persist(path, obj):
    raw = (json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False)+"\n").encode()
    assert len(raw) < 512000, "Do not discard records to conceal the size limit"
    temporary = path.with_suffix(".json.tmp"); temporary.write_bytes(raw); os.replace(temporary, path)


def extreme(p, values, delta, maximum):
    q = p.copy(); direction = 1 if maximum else -1
    order = np.argsort(direction*values, kind="stable"); high = order[-1]; remaining = delta
    for low in order[:-1]:
        if remaining <= 0 or direction*(values[high]-values[low]) <= 0: break
        mass = min(remaining, q[low], max(1-q[high], 0.))
        q[low] -= mass; q[high] += mass; remaining -= mass
    ROW_ERRORS["mass"] = max(ROW_ERRORS["mass"], abs(float(q.sum())-1))
    ROW_ERRORS["nonnegative"] = max(ROW_ERRORS["nonnegative"], float(np.maximum(-q, 0).max()))
    ROW_ERRORS["TV"] = max(ROW_ERRORS["TV"], max(float(np.abs(q-p).sum()/2)-delta, 0.))
    return float(q @ values), q


def row_checks(env, p, rows):
    for context, state, action in p["row_checks"]["rows"]:
        support = np.flatnonzero(env["kernel"][context, action, state] > 0)
        nominal = env["kernel"][context, action, state, support]; n = len(support)
        values = ((7*support % 17)-8)/8
        inequality = np.vstack([np.c_[np.eye(n), -np.eye(n)], np.c_[-np.eye(n), -np.eye(n)], np.r_[np.zeros(n), np.ones(n)]])
        for delta in p["deltas"]:
            for maximum in (False, True):
                optimum, witness = extreme(nominal, values, delta, maximum)
                result = linprog(np.r_[(-1 if maximum else 1)*values, np.zeros(n)], A_ub=inequality,
                                 b_ub=np.r_[nominal, -nominal, 2*delta], A_eq=[np.r_[np.ones(n), np.zeros(n)]],
                                 b_eq=[1.], bounds=(0, None), method="highs-ds", options=p["row_checks"]["solver_options"])
                record = {"row": [context, state, action], "support": support.tolist(), "delta": delta, "maximum": maximum,
                          "p": nominal.tolist(), "values": values.tolist(), "waterfill_q": witness.tolist(), "waterfill_value": optimum,
                          "solver_status": int(result.status), "solver_message": result.message}
                rows.append(record); assert result.success
                record.update(lp_q=result.x[:n].tolist(), lp_value=float(result.x[:n] @ values),
                              objective_error=abs(float(result.x[:n] @ values)-optimum))
                assert record["objective_error"] <= p["row_checks"]["tolerance"]


def children(node, action, kernel, g):
    counts, state = g["nodes"][node]; counts = list(counts); counts[action] += 1
    support = np.flatnonzero(kernel[action, state] > 0)
    ids = [g["lookup"][(tuple(counts), int(s))] for s in support]
    return ids, kernel[action, state, support]


def fixed_policy(encoded, context, kernel, g, quality, emit, delta):
    pi = original.decode_policy(encoded, g); count = len(g["nodes"])
    bad = np.array([quality[s] < 40 for _, s in g["nodes"]], dtype=float)
    reward = np.array([quality[s]/100-float(np.dot(n, context[8:]))-emit for n, s in g["nodes"]])
    failure, utility, witnesses = np.zeros(count), np.zeros(count), [{}, {}]
    for node in range(count-1, -1, -1):
        failure[node], utility[node] = pi[node, 0]*bad[node], pi[node, 0]*reward[node]
        for action in range(1, 5):
            if pi[node, action] == 0: continue
            ids, nominal = children(node, action-1, kernel, g)
            f, qf = extreme(nominal, failure[ids], delta, True)
            u, qu = extreme(nominal, utility[ids], delta, False)
            failure[node] += pi[node, action]*f; utility[node] += pi[node, action]*u
            witnesses[0][node, action], witnesses[1][node, action] = (ids, qf), (ids, qu)
    forward = []
    for witness in witnesses:
        reach = np.zeros(count); reach[0] = 1; f = u = 0.; work = np.zeros(6)
        for node, (counts, _) in enumerate(g["nodes"]):
            stopped = reach[node]*pi[node, 0]; f += stopped*bad[node]; u += stopped*reward[node]; work[sum(counts)+1] += stopped
            for action in range(1, 5):
                if pi[node, action]:
                    ids, q = witness[node, action]; reach[ids] += reach[node]*pi[node, action]*q
        forward.append({"failure": float(f), "expected_return": float(u), "work": float(work @ np.arange(6)),
                        "mass_error": abs(float(work.sum())-1), "maximum_supported_work": int(np.flatnonzero(work > 0)[-1])})
    digest = lambda w: base.digest(json.dumps([[i, a, ids, q.tolist()] for (i, a), (ids, q) in w.items()], separators=(",", ":")).encode())
    roots = lambda w: [{"action": a, "child_nodes": ids, "q": q.tolist()} for (i, a), (ids, q) in w.items() if i == 0]
    return {"worst_failure": float(failure[0]), "guaranteed_success": float(1-failure[0]), "worst_expected_return": float(utility[0]),
            "failure_adversary": forward[0], "return_adversary": forward[1], "adversary_sha256": [digest(w) for w in witnesses],
            "initial_row_witnesses": [roots(w) for w in witnesses],
            "forward_error": max(abs(forward[0]["failure"]-failure[0]), abs(forward[1]["expected_return"]-utility[0]), *(x["mass_error"] for x in forward))}


def robust_reachability(env, quality, delta, p):
    count, horizon = len(env["context"]), p["horizon"]; good = (quality >= p["quality_percent_threshold"]).astype(float)
    value = np.zeros((count, horizon+1, 16)); value[:, 0] = good
    actions = np.zeros((count, horizon, 16), dtype=np.uint8)
    chosen = np.zeros((count, horizon, 16, 16))
    for c in range(count):
        for h in range(horizon):
            for state in range(16):
                best, action, witness = good[state], 0, np.zeros(16)
                for a in range(4):
                    support = np.flatnonzero(env["kernel"][c, a, state] > 0)
                    candidate, q = extreme(env["kernel"][c, a, state, support], value[c, h, support], delta, False)
                    if candidate > best:
                        best, action, witness = candidate, a+1, np.zeros(16); witness[support] = q
                value[c, h+1, state], actions[c, h, state], chosen[c, h, state] = best, action, witness
    error, mass_error = 0., 0.
    for c in range(count):
        alive = np.zeros(16); alive[0] = 1; success = stopped = 0.
        for h in range(horizon-1, -1, -1):
            nxt = np.zeros(16)
            for state in range(16):
                if actions[c, h, state] == 0: success += alive[state]*good[state]; stopped += alive[state]
                else: nxt += alive[state]*chosen[c, h, state]
            alive = nxt
        success += alive @ good; stopped += alive.sum()
        error = max(error, abs(success-value[c, -1, 0])); mass_error = max(mass_error, abs(stopped-1))
    probability = value[:, -1, 0]; tolerance = p["checks"]["chance_tolerance"]
    return {"delta": delta, "probabilities": probability.tolist(), "actions": actions.tolist(),
            "feasible_contexts": np.flatnonzero(probability >= p["success_requirement"]-tolerance).tolist(),
            "mean_guaranteed_success": float(probability.mean()), "forward_error": error, "mass_error": mass_error,
            "adversarial_witness_sha256": base.digest(chosen.tobytes())}


def write_report(a, p, prefix):
    rows = [prefix+MARKER, "", "## 9. 实际敏感性评价", "", f"状态：**{a['status']}**。协议SHA-256：{PIN}。", ""]
    if "summaries" in a:
        rows += ["| TV半径 | 稳健质量可行context/128 | 原expected策略仍达0.9/11 | 原entropic策略仍达0.9/11 | H=4事件界ε | 充分名义成功率margin |",
                 "|---:|---:|---:|---:|---:|---:|"]
        for s in a["summaries"]:
            rows.append(f"| {s['delta']} | {s['robust_feasible_contexts']} | {s['retained_expected']} | {s['retained_entropic']} | {s['coupling_bound']:.9f} | {0.9+s['coupling_bound']:.9f} |")
        for oracle in a["reachability"]:
            rows += ["", f"δ={oracle['delta']} 的可行context完整编号：{oracle['feasible_contexts']}；其余context也保留在结果的128项概率数组中。"]
        for metric, heading in (("guaranteed_success", "保存控制器的最坏成功概率"), ("worst_expected_return", "保存控制器的最坏期望净收益")):
            rows += ["", f"### {heading}", "", "| Context | 原训练profile | δ=0 | δ=0.001 | δ=0.01 | δ=0.05 |",
                     "|---:|---|---:|---:|---:|---:|"]
            index = {(r["context_index"], r["profile"], r["delta"]): r for r in a["controllers"]}
            for context, profile in sorted({(r["context_index"], r["profile"]) for r in a["controllers"]}):
                cells = [f"{index[context, profile, delta][metric]:.9f}" for delta in p["deltas"]]
                rows.append(f"| {context} | {profile} | "+" | ".join(cells)+" |")
    if "checks" in a:
        rows += ["", "### 数值核验", ""]
        for key, val in a["checks"].items(): rows.append(f"- {key}：{val:.3e}")
    rows += ["", "固定策略的失败极值与收益极值使用各自的adversarial forward witness，不解释为同一个扰动同时达到两个极值。稳健质量oracle只优化质量保证。原来的22个策略参数、反馈规则和LP均未改变；本轮没有稳健NDU训练或受约束效用重优化。", "",
             "ROBUSTNESS_RESULTS.json保留64个独立小support LP检查、每个半径全部128个context的概率和稳健质量动作表、所有固定控制器的负结果与极值见证摘要。δ=0复现和有限浮点误差检查不是未知实际转移落在该歧义集合内的证据。", "",
             "表中的充分margin来自全支持耦合定理；超过1时只说明该充分条件无效，不证明实际不可行。执行中的漏支持、新状态和模型覆盖仍需另作定义与核验。", "",
             f"实际wall seconds：{a.get('wall_seconds',0):.6f}；process CPU seconds：{a.get('cpu_seconds',0):.6f}。训练更新0，原约束LP重解0；独立行LP为代数核验。结果字节数：{(ROOT/'ROBUSTNESS_RESULTS.json').stat().st_size}。", "",
             "复现：在本目录执行 python transition_robustness.py；重复执行追加attempt。", ""]
    if "error" in a: rows += ["### 保留的失败", "", a["error"], ""]
    (ROOT/"TRANSITION_ROBUSTNESS_ZH.md").write_text("\n".join(rows))


def main():
    raw = (ROOT/"ROBUSTNESS_PROTOCOL.json").read_bytes(); assert base.digest(raw) == PIN; p = json.loads(raw)
    before = {name: base.digest((ROOT/name).read_bytes()) for name in p["dependencies"]}; assert before == p["dependencies"]
    bp = json.loads((ROOT/"LEARNING_PROTOCOL.json").read_text())
    prior = json.loads((ROOT/"CONSTRAINED_RESULTS.json").read_text())["attempts"][0]; assert prior["status"] == "complete"
    old_quality = json.loads((ROOT/"QUALITY_RESULTS.json").read_text())["attempts"][0]
    nominal_oracle = np.array(next(r["per_context_success_probability"] for r in old_quality["rows"]
                                  if r["quality_threshold"] == "0.4" and r["cap"] == 5 and r["policy"] == "reachability_oracle"))
    prefix = (ROOT/"TRANSITION_ROBUSTNESS_ZH.md").read_text().split(MARKER)[0]
    output = ROOT/"ROBUSTNESS_RESULTS.json"
    archive = json.loads(output.read_text()) if output.exists() else {"schema": "hepta.research.transition-robustness.results.v1", "attempts": []}
    wall, cpu = time.perf_counter(), time.process_time()
    a = {"status": "running", "protocol_sha256": PIN, "source_sha256": base.digest(Path(__file__).read_bytes()),
         "theory_prefix_sha256": base.digest(prefix.encode()), "input_sha256": before,
         "runtime": {"python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__},
         "row_checks": [], "reachability": [], "controllers": [], "checks": {}, "training_updates": 0, "original_LP_resolves": 0}
    archive["attempts"].append(a); persist(output, archive)
    try:
        env = base.environment(bp, p["contexts"]["count"], p["contexts"]["seed"])
        a["context_sha256"] = base.digest(env["context"].tobytes()); assert a["context_sha256"] == p["contexts"]["sha256"]
        bits = (np.arange(16)[:, None] >> np.arange(4)) & 1
        quality = 8*bits.sum(1)+16*(bits[:, 0]*bits[:, 1]+bits[:, 2]*bits[:, 3])+36*bits.prod(1)
        g = original.graph(p["horizon"]); assert [[*n, s] for n, s in g["nodes"]] == prior["catalogue"]["states"]
        a["original_infeasible_context_indices"] = [r["context_index"] for r in prior["contexts"] if r["classification"] == "infeasible"]
        row_checks(env, p, a["row_checks"])
        a["checks"]["independent_LP_objective_error"] = max(r["objective_error"] for r in a["row_checks"])
        previous = {}; prior_oracle = None; a["summaries"] = []
        for delta in p["deltas"]:
            oracle = robust_reachability(env, quality, delta, p); a["reachability"].append(oracle)
            probability = np.array(oracle["probabilities"]); epsilon = 1-(1-delta)**p["horizon"]
            if delta == 0:
                a["checks"]["nominal_oracle_replay_error"] = float(np.max(np.abs(probability-nominal_oracle)))
                assert len(oracle["feasible_contexts"]) == 11
            if prior_oracle is not None:
                a["checks"]["oracle_monotonicity"] = max(a["checks"].get("oracle_monotonicity", 0.), float(np.maximum(probability-prior_oracle, 0).max()))
            prior_oracle = probability
            a["checks"]["oracle_forward_error"] = max(a["checks"].get("oracle_forward_error", 0.), oracle["forward_error"], oracle["mass_error"])
            retained = {"expected": 0, "entropic": 0}

            for row in prior["contexts"]:
                if row["classification"] != "feasible": continue
                index = row["context_index"]
                for profile in ("expected", "entropic"):
                    saved = row["profiles"][profile]
                    result = fixed_policy(saved["policy"], env["context"][index], env["kernel"][index], g, quality, env["emit"], delta)
                    result.update(context_index=index, profile=profile, delta=delta, nominal_success=saved["metrics"]["quality_success_probability"],
                                  nominal_expected_return=saved["metrics"]["expected_net_utility"])
                    result["retains_quality_requirement"] = result["guaranteed_success"] >= p["success_requirement"]-p["checks"]["chance_tolerance"]
                    retained[profile] += int(result["retains_quality_requirement"]); a["controllers"].append(result)
                    a["checks"]["fixed_forward_error"] = max(a["checks"].get("fixed_forward_error", 0.), result["forward_error"])
                    if delta == 0:
                        replay = max(abs(result["guaranteed_success"]-result["nominal_success"]), abs(result["worst_expected_return"]-result["nominal_expected_return"]))
                        a["checks"]["nominal_controller_replay_error"] = max(a["checks"].get("nominal_controller_replay_error", 0.), replay)
                    key = (index, profile)
                    if key in previous:
                        last = previous[key]
                        violation = max(last["worst_failure"]-result["worst_failure"], result["worst_expected_return"]-last["worst_expected_return"], 0.)
                        a["checks"]["fixed_monotonicity"] = max(a["checks"].get("fixed_monotonicity", 0.), violation)
                    previous[key] = result
                    a["checks"]["oracle_dominance_violation"] = max(a["checks"].get("oracle_dominance_violation", 0.), result["guaranteed_success"]-probability[index], 0.)
                    a["checks"]["coupling_event_bound_violation"] = max(a["checks"].get("coupling_event_bound_violation", 0.), result["nominal_success"]-result["guaranteed_success"]-epsilon, 0.)
                    assert all(result[k]["maximum_supported_work"] <= p["cap"] for k in ("failure_adversary", "return_adversary"))
            a["summaries"].append({"delta": delta, "robust_feasible_contexts": len(oracle["feasible_contexts"]),
                                  "retained_expected": retained["expected"], "retained_entropic": retained["entropic"], "coupling_bound": epsilon})
            persist(output, archive); print(json.dumps(a["summaries"][-1]), flush=True)
        for key, value in ROW_ERRORS.items(): a["checks"]["extreme_row_"+key] = value
        assert max(v for k, v in a["checks"].items() if k != "independent_LP_objective_error") <= p["checks"]["numeric_tolerance"]
        assert max(a["checks"]["nominal_oracle_replay_error"], a["checks"]["nominal_controller_replay_error"]) <= p["checks"]["nominal_replay_tolerance"]
        assert len(a["row_checks"]) == 64 and len(a["controllers"]) == 88 and len(a["original_infeasible_context_indices"]) == 117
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




