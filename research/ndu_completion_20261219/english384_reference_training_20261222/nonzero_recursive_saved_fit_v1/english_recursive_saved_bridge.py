"""Saved-fit bridge to the frozen nonzero recursive objective.
Pure preparation and exact finite-law audit only: no fit, model, file or clock call.
The stable numerical fitter is a separate frozen dependency.
"""
from fractions import Fraction
from english_pair_math import HISTORIES, Q24, Q32, legal, nominal_budget
from english_pair_recursive import (OBJECTIVE, actor_controls, critic_targets,
                                    phi, recursive_catalogue, work_new)

CAPS = {"guards": 100000, "feature_words": 256000, "target_slots": 896,
        "score_words": 1280, "nodes": 320, "risk_atoms": 640,
        "rational_results": 20000, "evaluated_nodes": 640}
BITS = 8192


def meter():
    return {**{k: 0 for k in CAPS}, "phase": "admission",
            "max_bits": 0, "prefix": []}


def charge(w, key, n=1):
    if type(n) is not int or n < 0 or w[key] + n > CAPS[key]:
        raise ValueError("cap:" + key)
    w[key] += n


def need(w, value, rule):
    charge(w, "guards")
    if not value:
        raise ValueError(rule)


def checked(w, value):
    charge(w, "rational_results")
    x = value if isinstance(value, Fraction) else Fraction(value)
    bits = max(abs(x.numerator).bit_length(), x.denominator.bit_length(), 1)
    w["max_bits"] = max(w["max_bits"], bits)
    need(w, bits <= BITS, "rational8192")
    return x


def unpack(w, pair):
    need(w, type(pair) is list and len(pair) == 2 and all(
        type(s) is str and 0 < len(s) <= 2500 for s in pair), "public rational")
    n, d = int(pair[0]), int(pair[1])
    need(w, d > 0, "positive denominator")
    return checked(w, Fraction(n, d))


def public(value):
    return [str(value.numerator), str(value.denominator)]


def failed(out, exc):
    out["complete"] = False
    if out["first_error"] is None:
        out["first_error"] = {"type": type(exc).__name__, "message": str(exc),
                              "phase": out["work"]["phase"]}
    return out


def prepare_fit_problem(rows, labels, task_scores, feature_q24, true_P_states):
    """Exactly the64 original fit atoms. Potential data and labels stay offline.
    Output design is the original320x800 /896 mask, with new recursive targets.
    No old task/P/encoder or numerical fit is rerun.
    """
    w = meter()
    out = {"schema": "hepta.english384.nonzero-fit-problem.v1",
           "complete": False, "first_error": None, "work": w,
           "teacher": None, "feature_rows_q24": [], "target_rows": [],
           "legal_rows": [], "joins": [], "kernel": None,
           "fit_calls": 0, "model_calls": 0, "physical_price": None}
    try:
        need(w, type(rows) is list and len(rows) == 64, "exact64 fit atoms")
        w["phase"] = "original_recursive_teacher"
        teacher = recursive_catalogue(rows, labels, task_scores, feature_q24,
                                      true_P_states, selected=None, mode="recursive")
        out["teacher"] = teacher
        need(w, teacher["complete"] and teacher["first_error"] is None,
             "complete original recursive teacher")
        targets = critic_targets(teacher)
        ids = [row["episode_id"] for row in rows]
        w["prefix"].append({"stage": "teacher", "atoms": 64, "legal_targets": 896})
        w["phase"] = "design"
        for row in rows:
            e = row["episode_id"]
            for history in HISTORIES:
                h = str(history)
                current = [feature_q24[e][side][int(side in history)]
                           for side in (0, 1)]
                c = actor_controls(history, true_P_states[e][h],
                                   nominal_budget(history), len(history), "true-P")
                x = list(current[0]) + list(current[1]) + c
                need(w, len(x) == 800 and all(type(v) is int and abs(v) <= Q24
                                            for v in x), "full800 dyadic features")
                charge(w, "feature_words", len(x))
                y, mask = [], legal(history)
                for value in targets[e][h]["q"]:
                    if value is None:
                        y.append(None)
                    else:
                        charge(w, "target_slots")
                        v = checked(w, Fraction(value[0], value[1]) / 64)
                        need(w, -Fraction(1, 16) <= v <= 0, "same target scale /64")
                        y.append(public(v))
                out["feature_rows_q24"].append(x)
                out["target_rows"].append(y)
                out["legal_rows"].append(mask)
                out["joins"].append({"episode_id": e, "history": list(history),
                    "group": teacher["teacher"][e][h]["group"]})
        need(w, len(out["joins"]) == 320 and w["target_slots"] == 896,
             "complete design")
        w["phase"] = "offline_joint_kernel"
        nodes = {}
        for report in teacher["groups"]:
            charge(w, "nodes")
            gid = str(report["group"])
            need(w, gid not in nodes, "unique observed group")
            history = tuple(report["boundary"]["history"])
            support = report["support"]
            need(w, history in HISTORIES and 0 < len(support) <= 64
                 and len(set(support)) == len(support) and set(support) <= set(ids),
                 "complete positive group support")
            p = report["boundary"]["P_q32"]
            a = checked(w, Fraction(4 * Q32 - sum(p), 256 * Q32))
            L = checked(w, 1 + 4 * a)
            risk = [Fraction(0), Fraction(0)]
            for e in support:
                for side in (0, 1):
                    charge(w, "risk_atoms")
                    error = int(int(task_scores[e][side][int(side in history)] > 0)
                                != labels[e][side])
                    risk[side] = checked(w, risk[side] + Fraction(error, len(support)))
            children = {}
            for action, side in ((1, 0), (2, 1)):
                if side in history:
                    continue
                counts = {}
                for e in support:
                    child = str(teacher["teacher"][e][str(history + (side,))]["group"])
                    counts[child] = counts.get(child, 0) + 1
                children[str(action)] = [[child, count] for child, count in sorted(counts.items())]
            nodes[gid] = {"history": list(history), "P_q32": list(p),
                "support": list(support), "q_star": report["q"], "L": public(L),
                "terminal_risk": {"0": [public(x) for x in risk],
                                  "3": [["1", "1"], ["1", "1"]]},
                "children": children}
        roots = {}
        for e in ids:
            gid = str(teacher["teacher"][e][str(())]["group"])
            roots[gid] = roots.get(gid, 0) + 1
        for node in nodes.values():
            for edges in node["children"].values():
                need(w, sum(n for _, n in edges) == len(node["support"]),
                     "same joint conditional multiplicities")
                need(w, all(child in nodes and len(nodes[child]["history"]) ==
                            len(node["history"]) + 1 for child, _ in edges),
                     "exact adjacent history")
        out["kernel"] = {"nodes": nodes, "roots": [[k, n] for k, n in sorted(roots.items())],
                         "root_denominator": 64,
                         "common_input_pin": teacher["common_input_pin"],
                         "objective": OBJECTIVE, "mode": "recursive",
                         "program": "common-scored-paid",
                         "source_scope": "nominal_complete_catalogue"}
        w["prefix"].append({"stage": "design_and_kernel", "rows": 320,
                           "features": 800, "targets": 896, "nodes": len(nodes)})
        w["phase"] = "complete"
        out["complete"] = True
    except Exception as exc:
        failed(out, exc)
    return out


def audited_actor(problem, score_rows_q32, selected_rows=None,
                  representation="true-P"):
    """Score rows are actual exact exported-reader outputs, not F64 intervals.
    Default actor is lowest-index legal argmax. Supplied actions are audited,
    including a legacy tie-abstain if requested; their selector error is not zeroed.
    No label, future feature, ID or oracle is an online actor input.
    """
    w = meter()
    out = {"schema": "hepta.english384.nonzero-actor-audit.v1",
           "complete": False, "first_error": None, "work": w,
           "policy": {}, "node_bounds": {}, "candidate": None, "baseline": None,
           "comparison": None, "production_adopted": False,
           "model_calls": 0, "fits": 0, "physical_resource_gate": None,
           "representation": representation}
    try:
        need(w, problem.get("complete") is True and problem.get("first_error") is None
             and len(problem.get("joins", [])) == 320, "complete fixed prepared fit problem")
        need(w, representation in ("true-P", "mask-P"), "representation-only P ablation")
        kernel = problem["kernel"]
        need(w, kernel["objective"] == OBJECTIVE and kernel["mode"] == "recursive"
             and kernel["program"] == "common-scored-paid"
             and kernel["source_scope"] == "nominal_complete_catalogue",
             "fixed nonzero evaluation contract")
        need(w, type(score_rows_q32) is list and len(score_rows_q32) == 320,
             "one complete quantized score table")
        need(w, selected_rows is None or (type(selected_rows) is list
             and len(selected_rows) == 320), "optional complete selected action table")
        nodes = kernel["nodes"]
        need(w, 1 <= len(nodes) <= 320, "bounded observed DAG")
        estimates, actions = {}, {}
        for i, join in enumerate(problem["joins"]):
            raw = score_rows_q32[i]
            need(w, type(raw) is list and len(raw) == 4 and all(
                type(v) is int and abs(v) <= 4 * Q32 for v in raw),
                "four exact final Q32 scores in original exported range")
            charge(w, "score_words", 4)
            gid = str(join["group"])
            need(w, gid in nodes, "exact observed-group join")
            history = tuple(join["history"])
            available = [a for a, ok in enumerate(legal(history)) if ok]
            best = max(raw[a] for a in available)
            action = min(a for a in available if raw[a] == best) if selected_rows is None else selected_rows[i]
            need(w, type(action) is int and action in available, "physical legal actor action")
            need(w, gid not in estimates or estimates[gid] == raw,
                 "scores cannot use hidden within-group identity")
            need(w, gid not in actions or actions[gid] == action,
                 "one observed-history policy")
            estimates[gid], actions[gid] = list(raw), action
        need(w, set(estimates) == set(nodes), "full feasible menu coverage")
        out["policy"] = dict(actions)
        order = sorted(nodes, key=lambda k: (-len(nodes[k]["history"]), int(k)))
        w["phase"] = "signed_target_error_and_selector"
        bound = {}
        for gid in order:
            node, raw, action = nodes[gid], estimates[gid], actions[gid]
            available = [a for a, ok in enumerate(legal(tuple(node["history"]))) if ok]
            qstar = {a: unpack(w, node["q_star"][a]) for a in available}
            delta = max(checked(w, abs(Fraction(raw[a], Q32) - qstar[a])) for a in available)
            alpha = checked(w, Fraction(max(raw[a] for a in available) - raw[action], Q32))
            local = checked(w, 2 * delta + alpha)
            child_bound = Fraction(0)
            if str(action) in node["children"]:
                for child, count in node["children"][str(action)]:
                    child_bound = checked(w, child_bound +
                        Fraction(count, len(node["support"])) * bound[child])
            bound[gid] = checked(w, local + unpack(w, node["L"]) * child_bound)
            out["node_bounds"][gid] = {"absolute_Qstar_error": public(delta),
                "actual_selector_gap": public(alpha), "local_regret_upper": public(local),
                "recursive_gap_upper": public(bound[gid])}
        w["prefix"].append({"stage": "actor", "score_words": 1280,
                           "groups": len(nodes), "selection": "argmax" if selected_rows is None else "supplied"})

        def evaluate(policy, name):
            op_work = work_new()
            values, risks = {}, {}
            report = {"name": name, "complete": False, "operator_work": op_work,
                      "nodes": {}, "root": None}
            out[name] = report
            for gid in order:
                charge(w, "evaluated_nodes")
                node, action = nodes[gid], policy[gid]
                if str(action) in node["children"]:
                    value, risk = Fraction(0), [Fraction(0), Fraction(0)]
                    for child, count in node["children"][str(action)]:
                        mass = Fraction(count, len(node["support"]))
                        value = checked(w, value + mass * phi(
                            op_work, node["P_q32"], values[child], "recursive"))
                        for j in (0, 1):
                            risk[j] = checked(w, risk[j] + mass * risks[child][j])
                else:
                    need(w, action in (0, 3), "terminal action")
                    value = unpack(w, node["q_star"][action])
                    risk = [unpack(w, x) for x in node["terminal_risk"][str(action)]]
                need(w, -4 <= value <= 0 and all(0 <= x <= 1 for x in risk),
                     "common value and independent risk boxes")
                values[gid], risks[gid] = value, risk
                report["nodes"][gid] = {"action": action, "value": public(value),
                                       "risk": [public(x) for x in risk]}
            root_value, root_risk = Fraction(0), [Fraction(0), Fraction(0)]
            for gid, count in kernel["roots"]:
                mass = Fraction(count, 64)
                root_value = checked(w, root_value + mass * values[gid])
                for j in (0, 1):
                    root_risk[j] = checked(w, root_risk[j] + mass * risks[gid][j])
            report["root"] = {"value": public(root_value),
                              "risk": [public(x) for x in root_risk]}
            report["complete"] = True
            return root_value, root_risk

        w["phase"] = "same_law_policy_evaluation"
        candidate_value, candidate_risk = evaluate(actions, "candidate")
        baseline_policy = {gid: (1 if 0 not in node["history"] else
                           (2 if 1 not in node["history"] else 0))
                           for gid, node in nodes.items()}
        baseline_value, baseline_risk = evaluate(baseline_policy, "baseline")
        gap_bound = checked(w, sum(Fraction(count, 64) * bound[gid]
                                  for gid, count in kernel["roots"]))
        oracle = unpack(w, problem["teacher"]["root"]["value"])
        actual_gap = checked(w, oracle - candidate_value)
        need(w, 0 <= actual_gap <= gap_bound, "finite recursive policy-gap bound")
        gain = checked(w, candidate_value - baseline_value)
        risk_delta = [checked(w, candidate_risk[j] - baseline_risk[j]) for j in (0, 1)]
        lower = checked(w, oracle - baseline_value - gap_bound)
        out["comparison"] = {"common_input_pin": kernel["common_input_pin"],
            "same_mu": "uniform original64 fit atoms", "root_law_changed": False,
            "exact_recursive_gain": public(gain), "per_output_risk_delta": [public(x) for x in risk_delta],
            "oracle_minus_policy": public(actual_gap), "gap_upper": public(gap_bound),
            "baseline_relative_gain_lower": public(lower),
            "arithmetic_quality_passed": gain > 0 and all(x <= 0 for x in risk_delta),
            "positive_lower_bound": lower > 0,
            "fit_table_only": True, "population_or_failure_law_claim": False,
            "beats_original_cheap_baseline": None}
        w["phase"] = "complete"
        out["complete"] = True
    except Exception as exc:
        failed(out, exc)
    return out
