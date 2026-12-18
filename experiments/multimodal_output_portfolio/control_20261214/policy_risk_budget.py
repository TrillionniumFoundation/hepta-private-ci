#!/usr/bin/env python3
"""Export and independently check dynamic failure budgets for saved controllers."""
import json
import math
import os
from pathlib import Path
import platform
import resource
import time
import traceback
import numpy as np
import learned_control as base

ROOT = Path(__file__).resolve().parent
PIN = "5feca1174925ea4738395bc56c9ec8de0e844cc9fc8190efdc0f628552d5d07a"
MARKER = "<!-- DYNAMIC_MEASURED_RESULTS -->"


def persist(path, value):
    raw = (json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)+"\n").encode()
    assert len(raw) <= 512000, "Retained budget records exceed the registered result ceiling"
    temporary = path.with_suffix(".json.tmp"); temporary.write_bytes(raw); os.replace(temporary, path)


def decode(encoded, nodes, horizon):
    policy = np.zeros((len(nodes), 5)); policy[:, 0] = 1
    for node, action in encoded["overrides"]:
        policy[node] = np.eye(5)[action] if isinstance(action, int) else action
    assert np.max(np.abs(policy.sum(1)-1)) < 1e-12 and np.min(policy) >= 0
    assert all(policy[i, 0] == 1 for i, row in enumerate(nodes) if sum(row[:4]) == horizon)
    return policy


def successor_indices(row, action, kernel, lookup):
    counts = list(row[:4]); counts[action] += 1
    states = np.flatnonzero(kernel[action, row[4]] > 0)
    return [lookup[(tuple(counts), int(s))] for s in states], kernel[action, row[4], states]


def backward(nodes, policy, kernel, quality, lookup, p):
    n = len(nodes); failure = (quality[nodes[:, 4]] < p["quality_integer_percent_threshold"]).astype(float)
    continuation, actions = np.zeros(n), np.zeros((n, 5)); actions[:, 0] = failure
    for node in range(n-1, -1, -1):
        if sum(nodes[node, :4]) < p["horizon"]:
            for action in range(4):
                children, weights = successor_indices(nodes[node], action, kernel, lookup)
                assert all(child > node for child in children)
                actions[node, action+1] = weights @ continuation[children]
        continuation[node] = policy[node] @ actions[node]
    return continuation, actions, failure


def raw_children(row, action, context, lookup):
    counts, state = list(row[:4]), int(row[4]); counts[action] += 1
    for hit in (0, 1):
        for erase in (0, 1):
            target = state | (1 << action) if hit else state
            if erase: target &= ~(1 << ((action+1) % 4))
            probability = (context[action] if hit else 1-context[action])*(context[4+action] if erase else 1-context[4+action])
            if probability > 0: yield lookup[(tuple(counts), target)], float(probability)


def enumerate_paths(nodes, lookup, policy, context, quality, emit, continuation, p):
    """Enumerate unmerged raw event paths; no kernel matrix or backward probabilities."""
    reach, joint_failure = np.zeros(len(nodes)), np.zeros(len(nodes))
    work, expected_budget = np.zeros(p["cap"]+1), np.zeros(p["cap"]+1)
    out = {"terminal_mass": 0., "terminal_failure": 0., "expected_net_utility": 0.,
           "full_path_exponential_moment": 0., "positive_probability_leaves": 0}
    def visit(node, weight, path):
        row = nodes[node]; assert len(path) == sum(row[:4])+1
        for action in np.flatnonzero(policy[node] > 0):
            mass = weight*policy[node, action]
            if action == 0:
                failed = int(quality[row[4]] < p["quality_integer_percent_threshold"])
                reward = quality[row[4]]/100-float(row[:4] @ context[8:])-emit
                reach[path] += mass; joint_failure[path] += mass*failed; work[len(path)] += mass
                budgets = [p["initial_failure_budget"]]+[float(continuation[j]) for j in path[1:]]+[failed]
                budgets += [failed]*(p["cap"]+1-len(budgets))
                expected_budget[:] += mass*np.array(budgets)
                out["terminal_mass"] += mass; out["terminal_failure"] += mass*failed
                out["expected_net_utility"] += mass*reward
                out["full_path_exponential_moment"] += mass*math.exp(-p["risk_aversion"]*reward)
                out["positive_probability_leaves"] += 1
            else:
                for child, probability in raw_children(row, int(action)-1, context, lookup):
                    visit(child, mass*probability, path+[child])
    visit(0, 1., [0])
    out.update(work_distribution=work.tolist(), expected_modeled_work=float(work @ np.arange(p["cap"]+1)),
               maximum_supported_work=int(np.flatnonzero(work > 0)[-1]), expected_budget_by_step=expected_budget.tolist())
    return reach, joint_failure, out


def forward_kernel(nodes, policy, kernel, lookup, p):
    reach = np.zeros(len(nodes)); reach[0] = 1
    for node, row in enumerate(nodes):
        if sum(row[:4]) == p["horizon"]: continue
        for action in range(4):
            children, weights = successor_indices(row, action, kernel, lookup)
            reach[children] += reach[node]*policy[node, action+1]*weights
    return reach


def branch_fixture(p):
    probabilities = np.array([.9, .1]); failures = np.array([0., 1.]); rewards = np.array([1., 0.])
    expected = float(probabilities @ rewards)
    moment = float(probabilities @ np.exp(-p["risk_aversion"]*rewards))
    ce = -math.log(moment)/p["risk_aversion"]
    mean_budget = float(probabilities @ failures)
    reset_violation = float(np.max(failures-p["initial_failure_budget"]))
    assert abs(mean_budget-p["initial_failure_budget"]) <= p["verification"]["numeric_tolerance"]
    assert expected > 0 and ce > 0 and reset_violation > 0
    return {"safe_expected_utility": 0., "safe_entropic_utility": 0., "risky_expected_utility": expected,
            "risky_entropic_utility": ce, "risky_failure": mean_budget,
            "correct_successor_budgets": failures.tolist(), "successor_probabilities": probabilities.tolist(),
            "uniform_reset_terminal_violation": reset_violation, "risky_is_initially_feasible_and_optimal": True,
            "risky_violates_uniform_conditional_reset": True}


def check_controller(context_index, label, saved, nodes, lookup, context, kernel, quality, emit, p):
    policy = decode(saved["policy"], nodes, p["horizon"])
    continuation, actions, failures = backward(nodes, policy, kernel, quality, lookup, p)
    reach, joint_failure, traversal = enumerate_paths(nodes, lookup, policy, context, quality, emit, continuation, p)
    propagated = forward_kernel(nodes, policy, kernel, lookup, p)
    budgets = continuation.copy(); budgets[0] = p["initial_failure_budget"]
    positive = reach > 0; observed_conditional = joint_failure[positive]/reach[positive]
    node_residual = (policy*actions).sum(1)-budgets
    action_error, raw_mass_error = 0., 0.
    for node, row in enumerate(nodes):
        if sum(row[:4]) == p["horizon"]: continue
        for action in range(4):
            children = list(raw_children(row, action, context, lookup))
            raw_mass_error = max(raw_mass_error, abs(sum(w for _, w in children)-1))
            value = sum(w*continuation[child] for child, w in children)
            action_error = max(action_error, abs(value-actions[node, action+1]))
    expected_budget = np.array(traversal["expected_budget_by_step"])
    checks = {"node_budget_supermartingale_violation": float(np.maximum(node_residual, 0).max()),
              "action_successor_budget_identity": action_error, "raw_transition_mass": raw_mass_error,
              "terminal_failure_domination": float(np.maximum(failures-actions[:, 0], 0).max()),
              "conditional_failure_from_paths_error": float(np.max(np.abs(observed_conditional-continuation[positive]))),
              "continuation_budget_violation_from_paths": float(np.maximum(observed_conditional-budgets[positive], 0).max()),
              "reach_kernel_vs_paths_error": float(np.max(np.abs(reach-propagated))),
              "initial_failure_from_paths_error": abs(traversal["terminal_failure"]-continuation[0]),
              "initial_saved_failure_error": abs(continuation[0]-(1-saved["metrics"]["quality_success_probability"])),
              "initial_budget_violation": max(traversal["terminal_failure"]-p["initial_failure_budget"], 0.),
              "terminal_mass_error": abs(traversal["terminal_mass"]-1),
              "expected_utility_replay_error": abs(traversal["expected_net_utility"]-saved["metrics"]["expected_net_utility"]),
              "exponential_moment_replay_error": abs(traversal["full_path_exponential_moment"]-saved["metrics"]["full_path_exponential_moment"]),
              "work_distribution_replay_error": float(np.max(np.abs(np.array(traversal["work_distribution"])-saved["metrics"]["work_distribution"]))),
              "expected_budget_increase": float(np.maximum(np.diff(expected_budget), 0).max()),
              "absorbed_budget_vs_terminal_failure": abs(expected_budget[-1]-traversal["terminal_failure"]),
              "initial_budget_expectation_error": abs(expected_budget[0]-p["initial_failure_budget"]),
              "probability_bounds": max(float(np.maximum(continuation-1, 0).max()), float(np.maximum(-continuation, 0).max()), float(np.maximum(actions-1, 0).max()), float(np.maximum(-actions, 0).max()))}
    assert traversal["maximum_supported_work"] <= p["cap"]
    nonterminal = nodes[:, :4].sum(1) < p["horizon"]
    exceeding = np.flatnonzero(positive & nonterminal & (continuation > p["initial_failure_budget"]+p["verification"]["comparison_tolerance"]))
    return {"context_index": context_index, "profile": label, "status": "passed" if max(checks.values()) <= p["verification"]["numeric_tolerance"] else "validation_failed",
            "policy": saved["policy"], "initial_budget": p["initial_failure_budget"], "initial_continuation_failure": float(continuation[0]),
            "initial_slack": float(p["initial_failure_budget"]-continuation[0]), "conditional_failure_by_node": continuation.tolist(),
            "reach_probability_by_node": reach.tolist(),
            "refine_action_budgets": [[int(i), *actions[i, 1:].tolist()] for i in np.flatnonzero(nonterminal)],
            "successor_budget_rule": "At any noninitial child node j use conditional_failure_by_node[j]; emit gets its integer failure indicator.",
            "reachable_nonterminal_nodes_above_uniform_reset": exceeding.tolist(),
            "maximum_reached_nonterminal_failure": float(continuation[positive & nonterminal].max()),
            "traversal": traversal, "checks": checks, "maximum_check_error": max(checks.values())}


def report(a, p, prefix):
    rows = [prefix+MARKER, "", "## 7. 导出与独立验证结果", "",
            f"状态：**{a['status']}**。协议SHA-256：{PIN}。", "",
            f"原LP的{len(a.get('infeasible_context_indices', []))}个不可行context未生成控制器，完整编号仍保留在结果文件。此次检查所有保存的可行expected/entropic控制器，没有新优化或训练。", ""]
    if "fixture" in a:
        f = a["fixture"]
        rows += [f"分支反例：risky期望收益{f['risky_expected_utility']:.9f}，CE={f['risky_entropic_utility']:.9f}，失败概率{f['risky_failure']}；正确后继预算为0与1，而统一重置0.1的终端违反量为{f['uniform_reset_terminal_violation']}。", ""]
    rows += ["| Context | Profile | 初始实际失败 | 初始预算余量 | 可达非终端r>0.1节点数 | 最大非终端r | 枚举叶子数 |",
             "|---:|---|---:|---:|---:|---:|---:|"]
    for c in a["controllers"]:
        if "error" in c: continue
        rows.append(f"| {c['context_index']} | {c['profile']} | {c['initial_continuation_failure']:.9f} | {c['initial_slack']:.9f} | {len(c['reachable_nonterminal_nodes_above_uniform_reset'])} | {c['maximum_reached_nonterminal_failure']:.9f} | {c['traversal']['positive_probability_leaves']} |")
    if "check_maxima" in a:
        rows += ["", "所有控制器的检查最大值：", ""]
        for k, value in a["check_maxima"].items(): rows.append(f"- {k}：{value:.3e}")
    rows += ["", "DYNAMIC_RISK_RESULTS.json保存每个节点的延续失败概率、到达概率、完整稀疏策略、全部非终端refine动作预算，以及每步吸收后预算的期望。成功执行的每个controller都已检查到达节点后继续原策略的条件失败不超过其分支预算。", "",
             "节点风险高于0.1是当前保存策略不满足“到每个节点都重新承诺0.1”的证据，并不表示任何替代延续策略都不可能达到0.1。模型内初始承诺由预算分配和超鞅核验保证；极小反例另行证明统一重置确实可能排除原问题的最优策略。", "",
             "此次导出的r使用浮点精确有限求和；所列误差是数值检查，不是区间算术证明。理论等价性以实数模型陈述；未知实际转移、真实媒体质量、一般NDU或在线改变模型不在该保证内。", "",
             f"实际wall seconds：{a.get('wall_seconds',0):.6f}；process CPU seconds：{a.get('cpu_seconds',0):.6f}；新优化求解：0；训练更新：0。结果字节数：{(ROOT/'DYNAMIC_RISK_RESULTS.json').stat().st_size}。", "",
             "复现：在本目录执行 python policy_risk_budget.py；重复执行追加attempt，不覆盖原LP记录。", ""]
    if "error" in a: rows += ["### 保留的失败", "", a["error"], ""]
    (ROOT/"DYNAMIC_RISK_BUDGET_ZH.md").write_text("\n".join(rows))


def main():
    raw = (ROOT/"DYNAMIC_RISK_PROTOCOL.json").read_bytes(); assert base.digest(raw) == PIN; p = json.loads(raw)
    before = {name: base.digest((ROOT/name).read_bytes()) for name in p["dependencies"]}; assert before == p["dependencies"]
    bp = json.loads((ROOT/"LEARNING_PROTOCOL.json").read_text())
    prior = json.loads((ROOT/"CONSTRAINED_RESULTS.json").read_text())["attempts"][0]; assert prior["status"] == "complete"
    prefix = (ROOT/"DYNAMIC_RISK_BUDGET_ZH.md").read_text().split(MARKER)[0]
    output = ROOT/"DYNAMIC_RISK_RESULTS.json"
    archive = json.loads(output.read_text()) if output.exists() else {"schema": "hepta.research.dynamic-failure-budget.results.v1", "attempts": []}
    wall, cpu = time.perf_counter(), time.process_time()
    a = {"status": "running", "protocol_sha256": PIN, "source_sha256": base.digest(Path(__file__).read_bytes()),
         "theory_prefix_sha256": base.digest(prefix.encode()), "input_sha256": before,
         "runtime": {"python": platform.python_version(), "numpy": np.__version__}, "controllers": [],
         "new_optimization_solves": 0, "training_updates": 0}
    archive["attempts"].append(a); persist(output, archive)
    try:
        env = base.environment(bp, p["contexts"]["count"], p["contexts"]["seed"])
        a["context_sha256"] = base.digest(env["context"].tobytes()); assert a["context_sha256"] == p["contexts"]["expected_sha256"]
        nodes = np.array(prior["catalogue"]["states"], dtype=int)
        lookup = {(tuple(row[:4]), int(row[4])): i for i, row in enumerate(nodes)}
        assert len(lookup) == len(nodes) and tuple(nodes[0]) == (0, 0, 0, 0, 0)
        bits = (np.arange(16)[:, None] >> np.arange(4)) & 1
        quality = 8*bits.sum(1)+16*(bits[:, 0]*bits[:, 1]+bits[:, 2]*bits[:, 3])+36*bits.prod(1)
        a["catalogue"] = prior["catalogue"]; a["fixture"] = branch_fixture(p)
        a["infeasible_context_indices"] = [r["context_index"] for r in prior["contexts"] if r["classification"] == "infeasible"]
        for row in prior["contexts"]:
            if row["classification"] != "feasible": continue
            index = row["context_index"]
            for label in ("expected", "entropic"):
                try:
                    result = check_controller(index, label, row["profiles"][label], nodes, lookup,
                                              env["context"][index], env["kernel"][index], quality, env["emit"], p)
                except Exception:
                    result = {"context_index": index, "profile": label, "status": "exception", "error": traceback.format_exc()}
                a["controllers"].append(result); persist(output, archive)
        a["check_maxima"] = {}
        for c in a["controllers"]:
            for k, value in c.get("checks", {}).items(): a["check_maxima"][k] = max(a["check_maxima"].get(k, 0.), value)
        assert len(a["controllers"]) == 22 and len(a["infeasible_context_indices"]) == 117
        assert before == {name: base.digest((ROOT/name).read_bytes()) for name in p["dependencies"]}
        a["summary"] = {s: sum(c["status"] == s for c in a["controllers"]) for s in ("passed", "validation_failed", "exception")}
        a["status"] = "complete" if a["summary"]["passed"] == 22 else "complete_with_failures"
    except Exception:
        a["status"], a["error"] = "failed", traceback.format_exc()
    finally:
        a.update(wall_seconds=time.perf_counter()-wall, cpu_seconds=time.process_time()-cpu, peak_process_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        persist(output, archive); report(a, p, prefix)
    print(json.dumps({"status": a["status"], "summary": a.get("summary"), "wall_seconds": a["wall_seconds"],
                      "cpu_seconds": a["cpu_seconds"], "results_bytes": output.stat().st_size, "error": a.get("error")}), flush=True)
    if a["status"] != "complete": raise SystemExit(1)


if __name__ == "__main__":
    main()



