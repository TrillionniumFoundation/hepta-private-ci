#!/usr/bin/env python3
"""Finite precommitment chance-constrained expected and entropic control."""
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
from scipy.sparse import coo_matrix, csr_matrix
import learned_control as base

ROOT = Path(__file__).resolve().parent
PIN = "21ef3354eb110aaf297635c61eb06e551742c4e6b85d9cfee153941fbafe5cca"


def persist(path, value):
    raw = (json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)+"\n").encode()
    temporary = path.with_suffix(".json.tmp"); temporary.write_bytes(raw); os.replace(temporary, path)


def graph(horizon):
    nodes, lookup, columns, groups, edges = [((0, 0, 0, 0), 0)], {((0, 0, 0, 0), 0): 0}, [], [], []
    index = 0
    while index < len(nodes):
        counts, state = nodes[index]; group = []
        for action in range(1 if sum(counts) == horizon else 5):
            group.append(len(columns)); columns.append((index, action)); destinations = []
            if action:
                a = action-1; nxt = list(counts); nxt[a] += 1; nxt = tuple(nxt)
                for hit in (0, 1):
                    for erase in (0, 1):
                        target = state | (1 << a) if hit else state
                        if erase: target &= ~(1 << ((a+1) % 4))
                        key = (nxt, target)
                        if key not in lookup: lookup[key] = len(nodes); nodes.append(key)
                        destinations.append((lookup[key], hit, erase))
            edges.append(destinations)
        groups.append(group); index += 1
    assert all(dst > columns[j][0] for j, es in enumerate(edges) for dst, _, _ in es)
    return {"nodes": nodes, "lookup": lookup, "columns": columns, "groups": groups, "edges": edges}


def system(g, context, quality, emit, threshold, eta):
    rows, cols, data = [], [], []
    for j, (source, action) in enumerate(g["columns"]):
        rows.append(source); cols.append(j); data.append(1.)
        if action:
            a = action-1; success, disruption = context[a], context[4+a]
            for destination, hit, erase in g["edges"][j]:
                probability = (success if hit else 1-success)*(disruption if erase else 1-disruption)
                rows.append(destination); cols.append(j); data.append(-probability)
    matrix = coo_matrix((data, (rows, cols)), shape=(len(g["nodes"]), len(g["columns"]))).tocsr()
    initial = np.zeros(len(g["nodes"])); initial[0] = 1
    reward, moment, good = np.zeros(len(g["columns"])), np.zeros(len(g["columns"])), np.zeros(len(g["columns"]))
    for j, (node, action) in enumerate(g["columns"]):
        if action == 0:
            counts, state = g["nodes"][node]
            reward[j] = quality[state]/100-float(np.dot(counts, context[8:]))-emit
            moment[j] = math.exp(-eta*reward[j]); good[j] = quality[state] >= threshold
    return matrix, initial, good, {"expected": -reward, "entropic": moment}


def solve(cost, matrix, initial, good, rho, protocol):
    return linprog(cost, A_ub=csr_matrix(-good[None, :]), b_ub=[-rho], A_eq=matrix, b_eq=initial,
                   bounds=(0, None), method=protocol["solver"]["method"], options=protocol["solver"]["options"])


def residuals(result, cost, matrix, initial, good, rho):
    x, z, y, lower = result.x, result.eqlin.marginals, float(result.ineqlin.marginals[0]), result.lower.marginals
    slack = float(good @ x-rho); dual = float(initial @ z-rho*y)
    checks = {"flow_equality": float(np.max(np.abs(matrix @ x-initial))),
              "primal_nonnegativity": float(np.maximum(-x, 0).max()), "quality_inequality": max(-slack, 0.),
              "dual_sign": max(y, float(np.maximum(-lower, 0).max()), 0.),
              "stationarity": float(np.max(np.abs(cost-matrix.T @ z+good*y-lower))),
              "dual_objective_gap": abs(float(cost @ x)-dual),
              "complementarity_lower": float(np.max(np.abs(x*lower))),
              "complementarity_quality": abs(y*slack),
              "solver_objective_error": abs(float(cost @ x)-float(result.fun))}
    return checks, {"dual_objective": dual, "quality_multiplier_in_min_objective_units": -y,
                    "flow_dual_sha256": base.digest(np.asarray(z).tobytes())}


def extract_policy(x, g):
    overrides, clipped = [], np.maximum(x, 0)
    for node, group in enumerate(g["groups"]):
        total = clipped[group].sum()
        if total == 0: continue
        probability = np.zeros(5)
        for j in group: probability[g["columns"][j][1]] = clipped[j]/total
        support = np.flatnonzero(probability > 0)
        if len(support) == 1:
            if support[0] != 0: overrides.append([node, int(support[0])])
        else: overrides.append([node, probability.tolist()])
    return {"default_action": 0, "overrides": overrides}


def decode_policy(encoded, g):
    policy = np.zeros((len(g["nodes"]), 5)); policy[:, 0] = 1
    for node, item in encoded["overrides"]:
        if isinstance(item, int): policy[node] = np.eye(5)[item]
        else: policy[node] = item
    assert np.max(np.abs(policy.sum(1)-1)) < 1e-12 and np.min(policy) >= 0
    assert all(policy[i, 1:].sum() == 0 for i, (counts, _) in enumerate(g["nodes"]) if sum(counts) == 4)
    return policy


def forward(policy, g, context, quality, emit, threshold, eta, cap):
    """Use raw independent hit/erase events, never the LP matrix or objective."""
    alive = np.zeros(len(g["nodes"])); alive[0] = 1
    occupations, work = np.zeros(len(g["columns"])), np.zeros(cap+1)
    success = expected = moment = terminal_quality = terminal_charge = action_charge = 0.
    for node, (counts, state) in enumerate(g["nodes"]):
        for j in g["groups"][node]:
            action = g["columns"][j][1]; mass = alive[node]*policy[node, action]; occupations[j] = mass
            if action == 0:
                charge = float(sum(counts[a]*context[8+a] for a in range(4)))+emit
                reward = quality[state]/100-charge
                success += mass*(quality[state] >= threshold); expected += mass*reward
                moment += mass*math.exp(-eta*reward); terminal_quality += mass*quality[state]/100
                terminal_charge += mass*charge; action_charge += mass*emit
                work[sum(counts)+1] += mass
            elif mass:
                a = action-1; nxt = list(counts); nxt[a] += 1; nxt = tuple(nxt)
                action_charge += mass*context[8+a]
                for hit in (0, 1):
                    for erase in (0, 1):
                        target = state | (1 << a) if hit else state
                        if erase: target &= ~(1 << ((a+1) % 4))
                        weight = (context[a] if hit else 1-context[a])*(context[4+a] if erase else 1-context[4+a])
                        alive[g["lookup"][(nxt, target)]] += mass*weight
    metrics = {"quality_success_probability": float(success), "expected_net_utility": float(expected),
               "full_path_exponential_moment": float(moment), "entropic_utility": -math.log(moment)/eta,
               "expected_terminal_quality": float(terminal_quality), "expected_registered_charge": float(action_charge),
               "expected_modeled_work": float(work @ np.arange(cap+1)), "work_distribution": work.tolist(),
               "maximum_supported_work": int(np.flatnonzero(work > 0)[-1]), "modeled_budget_violation_probability": 0.}
    checks = {"forward_terminal_mass": abs(float(work.sum())-1), "charge_accounting": abs(terminal_charge-action_charge),
              "return_accounting": abs(expected-terminal_quality+action_charge)}
    return metrics, occupations, checks


def unconstrained(kernel, context, quality, emit, horizon, eta):
    terminal = quality/100-emit; value = terminal.copy(); moment = np.exp(-eta*terminal)
    for _ in range(horizon):
        value = np.maximum(terminal, (np.einsum("ask,k->sa", kernel, value)-context[None, 8:]).max(-1))
        moment = np.minimum(np.exp(-eta*terminal), (np.einsum("ask,k->sa", kernel, moment)*np.exp(eta*context[None, 8:])).min(-1))
    return {"expected_net_utility": float(value[0]), "entropic_utility": -math.log(float(moment[0]))/eta}


def enumeration_fixture(p):
    """Complete two-policy enumeration is independent of the augmented graph."""
    matrix = csr_matrix([[1., 1., 0., 0.], [0., -.8, 1., 0.], [0., -.2, 0., 1.]])
    initial, good = np.array([1., 0., 0.]), np.array([0., 0., 1., 0.])
    costs = {"expected": np.array([0., 0., -.1, .9]),
             "entropic": np.array([1., 0., math.exp(-.2), math.exp(1.8)])}
    candidates = [{"refine_weight": a, "expected_net_utility": -.1*a,
                   "moment": 1-a+a*(.8*math.exp(-.2)+.2*math.exp(1.8))} for a in (.75, 1.)]
    expected = {"expected": .075, "entropic": .25+.6*math.exp(-.2)+.15*math.exp(1.8)}
    out = {"complete_policies": 2, "feasible_mixture_interval": [.75, 1.], "enumerated_endpoints": candidates, "profiles": {}}
    for label, cost in costs.items():
        result = solve(cost, matrix, initial, good, .6, p)
        assert result.success
        check, dual = residuals(result, cost, matrix, initial, good, .6)
        check["enumeration_objective_error"] = abs(float(result.fun)-expected[label])
        check["two_support_mixture_error"] = float(np.max(np.abs(result.x-np.array([.25, .75, .6, .15]))))
        assert max(check.values()) <= p["verification"]["tolerance"]
        out["profiles"][label] = {"objective": float(result.fun), "occupations": result.x.tolist(), "checks": check, "dual": dual}
    impossible = solve(costs["expected"], matrix, initial, good, .9, p)
    assert impossible.status == 2; out["infeasible_case_solver_status"] = int(impossible.status)
    return out


def evaluate_solution(result, cost, matrix, initial, good, context, g, quality, p, emit, upper, all_costs):
    checks, dual = residuals(result, cost, matrix, initial, good, p["minimum_success_probability"])
    encoded = json.loads(json.dumps(extract_policy(result.x, g)))
    metrics, occupancy, independent = forward(decode_policy(encoded, g), g, context, quality, emit,
                                               p["quality_integer_percent_threshold"], p["risk_aversion"], p["cap"])
    checks.update(independent)
    checks["forward_occupation_error"] = float(np.max(np.abs(occupancy-result.x)))
    checks["forward_chance_error"] = abs(metrics["quality_success_probability"]-float(good @ result.x))
    checks["forward_quality_violation"] = max(p["minimum_success_probability"]-metrics["quality_success_probability"], 0.)
    checks["unconstrained_expected_violation"] = max(metrics["expected_net_utility"]-upper["expected_net_utility"], 0.)
    checks["unconstrained_entropic_violation"] = max(metrics["entropic_utility"]-upper["entropic_utility"], 0.)
    checks["forward_lp_objective_error"] = abs(float(cost @ occupancy)-float(result.fun))
    checks["forward_expected_return_error"] = abs(metrics["expected_net_utility"]+float(all_costs["expected"] @ result.x))
    checks["forward_exponential_moment_error"] = abs(metrics["full_path_exponential_moment"]-float(all_costs["entropic"] @ result.x))
    status = "optimal" if max(checks.values()) <= p["verification"]["tolerance"] else "validation_failed"
    return {"status": status, "lp_minimum": float(result.fun), "metrics": metrics, "dual": dual,
            "checks": checks, "maximum_validation_error": max(checks.values()), "policy": encoded,
            "clipped_negative_occupation_l1": float(np.maximum(-result.x, 0).sum())}


def write_report(a, p):
    rows = ["# 质量概率约束下的有限生成策略优化", "",
            f"状态：**{a['status']}**。冻结协议 SHA-256：{PIN}。", "",
            "固定既有128个context、B=5/H=4、整数终端质量≥40、成功概率≥0.9。对每个context都实际提交expected与eta=2 entropic两个LP，包括全部此前不可行的context。没有重训、新context或新泛化区间。", "",
            "## 为什么这个LP优化了所声明的完整路径目标", "",
            "状态是四个动作累计调用次数n和当前质量bit状态s；sum(n)≤4，累计注册费用为n·price。节点动作occupation x≥0满足流守恒：每个节点的流出减流入等于初始节点的一单位质量，其余为零。emit终端质量达标的occupation之和≥0.9。初始抽签与后续动作随机性均属于完整轨迹分布。", "",
            "emit收益R=G(s)−n·price−emit_price。expected LP终端系数为−R；entropic LP终端系数为exp(−2R)，refine系数为零，因为费用已经通过累计counts在最终收益中扣一次。固定已知context时，CE=−log(E exp(−2R))/2严格随指数矩下降，故矩LP最小化等价于该条件CE最大化。这里没有线性相加单步CE。", "",
            "任意完整策略诱导可行occupation。反向将每个节点的非负occupation按流出量归一化得到随机反馈policy；零流节点默认emit。DAG上的前向归纳恢复这些occupation，所以流LP与允许随机反馈的原始有限策略问题等价。累计counts确保被合并的历史具有相同未来动力学和已支付费用；少了这个状态，entropic目标一般错误。", "",
            "LP强对偶只对这些有限可行线性问题成立；数值最优结论附带本报告的求解器状态和残差容差，不是一般NDU或非凸神经网络训练的全局最优性证明。", "",
            "## 独立完整策略枚举例", "",
            "H=1只有立即emit和refine后emit两个确定完整策略。refine成功率0.8、费用0.9，故收益为0.1或−0.9；立即emit收益0。质量成功率≥0.6要求refine混合权重a≥0.75。expected收益为−0.1a，指数矩为1−a+a(0.8exp(−0.2)+0.2exp(1.8))；两目标都在a=0.75最优。因此expected收益−0.075，矩为0.25+0.6exp(−0.2)+0.15exp(1.8)。独立三节点flow LP与这些手算结果比较；要求成功率0.9时，两个策略及其所有混合都不可行。", "",
            "## 数值结果", ""]
    if "summary" in a:
        rows += [f"全部context分类：{a['summary']}。", "", "| Context | 最大可达质量概率 | Expected状态 | Entropic状态 |",
                 "|---:|---:|---|---|"]
        for row in a["contexts"]:
            rows.append(f"| {row['context_index']} | {row['maximum_quality_probability']:.9f} | {row['profiles']['expected']['status']} | {row['profiles']['entropic']['status']} |")
        rows += ["", "## 可行context的两个最优策略", "", "| Context | E策略期望净效用 | E策略CE | E策略质量概率 | CE策略期望净效用 | CE策略CE | CE策略质量概率 |",
                 "|---:|---:|---:|---:|---:|---:|---:|"]
        for row in a["contexts"]:
            if row["classification"] != "feasible": continue
            e, r = [row["profiles"][s]["metrics"] for s in ("expected", "entropic")]
            rows.append(f"| {row['context_index']} | {e['expected_net_utility']:.9f} | {e['entropic_utility']:.9f} | {e['quality_success_probability']:.9f} | {r['expected_net_utility']:.9f} | {r['entropic_utility']:.9f} | {r['quality_success_probability']:.9f} |")
        rows += ["", f"所有可行解最大验证误差：{a['maximum_validation_error']:.3e}。两个profile的交叉最优性最大违反量：{a['cross_profile_violation']:.3e}。", ""]
    rows += ["## 策略、验证与承诺", "",
             "CONSTRAINED_RESULTS.json包含完整共享状态catalogue和每个可行解的稀疏policy overrides；未列节点为emit。确定override为动作编号，随机override为按emit/text/audio/image/video排列的五个概率。结合固定context及转移定义，可无需再次求解LP直接执行这个完整反馈控制器。", "",
             "提取策略经JSON往返后独立向前传播原始hit/erase分支，不复用LP流矩阵；验证质量概率、期望净效用、完整路径指数矩、动作occupation、每条路径预算、终端概率质量和两种费用记账。另检查LP流守恒、非负性、stationarity、对偶符号、互补松弛、primal-dual gap，并用独立无约束Bellman上界及先前reachability结果交叉核对。", "",
             "**这是初始context的完整policy/precommitment chance constraint。** 路径中某个不利状态的条件失败概率可以高于0.1；不能把初始承诺改说成每一步重新开始都能保证0.9。若中途重新优化，应保持原策略承诺，或显式携带可分配的风险/失败概率预算并证明其递归约束。", "",
             "不可行context没有通过调低阈值、删除记录或换启发式隐藏。它们在当前预算和模型中连最大达标概率都不足0.9；未知/失败状态若出现也完整保留，不能宣称最优。可行解只证明两个注册profile的有限模型结果，不证明真实媒体质量、一般NDU、物理延迟或全模态模型学习。", "",
             f"实际wall seconds：{a.get('wall_seconds', 0):.6f}；process CPU seconds：{a.get('cpu_seconds', 0):.6f}；训练更新：0。结果字节数：{(ROOT/'CONSTRAINED_RESULTS.json').stat().st_size}。", "",
             "复现：在本目录执行 python constrained_generation.py。旧文件保持不变，重复执行追加attempt。", ""]
    if "error" in a: rows += ["## 保留的失败", "", a["error"], ""]
    (ROOT/"CONSTRAINED_REPORT_ZH.md").write_text("\n".join(rows))


def main():
    raw = (ROOT/"CONSTRAINED_PROTOCOL.json").read_bytes(); assert base.digest(raw) == PIN; p = json.loads(raw)
    before = {name: base.digest((ROOT/name).read_bytes()) for name in p["dependencies"]}; assert before == p["dependencies"]
    bp = json.loads((ROOT/"LEARNING_PROTOCOL.json").read_text())
    prior = json.loads((ROOT/"QUALITY_RESULTS.json").read_text())["attempts"][-1]; assert prior["status"] == "complete"
    maximum = np.array(next(r["per_context_success_probability"] for r in prior["rows"]
                            if r["quality_threshold"] == "0.4" and r["cap"] == 5 and r["policy"] == "reachability_oracle"))
    output = ROOT/"CONSTRAINED_RESULTS.json"
    archive = json.loads(output.read_text()) if output.exists() else {"schema": "hepta.research.chance-constrained-generation.results.v1", "attempts": []}
    wall, cpu = time.perf_counter(), time.process_time()
    a = {"status": "running", "protocol_sha256": PIN, "source_sha256": base.digest(Path(__file__).read_bytes()), "input_sha256": before,
         "runtime": {"python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__}, "contexts": [], "training_updates": 0}
    archive["attempts"].append(a); persist(output, archive)
    try:
        a["enumeration_fixture"] = enumeration_fixture(p)
        env = base.environment(bp, p["contexts"]["count"], p["contexts"]["seed"])
        a["context_sha256"] = base.digest(env["context"].tobytes()); assert a["context_sha256"] == p["contexts"]["expected_sha256"]
        bits = (np.arange(16)[:, None] >> np.arange(4)) & 1
        quality = 8*bits.sum(1)+16*(bits[:, 0]*bits[:, 1]+bits[:, 2]*bits[:, 3])+36*bits.prod(1)
        assert np.max(np.abs(quality/100-env["utility"])) < 1e-14
        g = graph(p["horizon"])
        a["catalogue"] = {"states": [[*n, s] for n, s in g["nodes"]], "state_coordinates": ["count_text", "count_audio", "count_image", "count_video", "quality_bits_integer"],
                          "state_count": len(g["nodes"]), "lp_variable_count": len(g["columns"]), "default_policy_action": 0}
        a["maximum_validation_error"], a["cross_profile_violation"] = 0., 0.
        assert np.min(np.abs(maximum-p["minimum_success_probability"])) > p["verification"]["reachability_tolerance"]
        for index, context in enumerate(env["context"]):
            matrix, initial, good, costs = system(g, context, quality, env["emit"], p["quality_integer_percent_threshold"], p["risk_aversion"])
            upper = unconstrained(env["kernel"][index], context, quality, env["emit"], p["horizon"], p["risk_aversion"])
            feasible = maximum[index] >= p["minimum_success_probability"]+p["verification"]["reachability_tolerance"]
            row = {"context_index": index, "maximum_quality_probability": float(maximum[index]),
                   "reachability_classification": "feasible" if feasible else "infeasible", "unconstrained": upper, "profiles": {}}
            a["contexts"].append(row)
            for label, cost in costs.items():
                started = time.perf_counter()
                try:
                    result = solve(cost, matrix, initial, good, p["minimum_success_probability"], p)
                    info = {"solver_status": int(result.status), "solver_message": result.message, "solver_iterations": int(result.nit) if result.nit is not None else None}
                    if result.status == 0 and result.success:
                        info.update(evaluate_solution(result, cost, matrix, initial, good, context, g, quality, p, env["emit"], upper, costs))
                        if not feasible: info["status"] = "reachability_conflict"
                        a["maximum_validation_error"] = max(a["maximum_validation_error"], info["maximum_validation_error"])
                    elif result.status == 2: info["status"] = "infeasible" if not feasible else "reachability_conflict"
                    else: info["status"] = "unknown"
                except Exception:
                    info = {"status": "exception", "error": traceback.format_exc()}
                info["wall_seconds"] = time.perf_counter()-started; row["profiles"][label] = info
            statuses = [row["profiles"][s]["status"] for s in ("expected", "entropic")]
            row["classification"] = "feasible" if statuses == ["optimal", "optimal"] else "infeasible" if statuses == ["infeasible", "infeasible"] else "unknown_or_failed"
            if row["classification"] == "feasible":
                e, r = [row["profiles"][s]["metrics"] for s in ("expected", "entropic")]
                violation = max(r["expected_net_utility"]-e["expected_net_utility"], e["entropic_utility"]-r["entropic_utility"], 0.)
                a["cross_profile_violation"] = max(a["cross_profile_violation"], violation)
            if (index+1) % 16 == 0:
                persist(output, archive); print(json.dumps({"completed_contexts": index+1, "wall_seconds": time.perf_counter()-wall}), flush=True)
        a["summary"] = {name: sum(r["classification"] == name for r in a["contexts"]) for name in ("feasible", "infeasible", "unknown_or_failed")}
        assert a["cross_profile_violation"] <= p["verification"]["tolerance"]
        assert before == {name: base.digest((ROOT/name).read_bytes()) for name in p["dependencies"]}
        a["status"] = "complete" if a["summary"]["unknown_or_failed"] == 0 else "complete_with_failures"
    except Exception:
        a["status"], a["error"] = "failed", traceback.format_exc()
    finally:
        a.update(wall_seconds=time.perf_counter()-wall, cpu_seconds=time.process_time()-cpu, peak_process_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        persist(output, archive); write_report(a, p)
    print(json.dumps({"status": a["status"], "summary": a.get("summary"), "wall_seconds": a["wall_seconds"],
                      "cpu_seconds": a["cpu_seconds"], "results_bytes": output.stat().st_size, "error": a.get("error")}), flush=True)
    if a["status"] != "complete": raise SystemExit(1)


if __name__ == "__main__":
    main()

