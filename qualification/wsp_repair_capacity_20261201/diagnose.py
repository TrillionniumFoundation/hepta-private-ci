"""Frozen-data capacity and information-boundary diagnostic, without new fits."""
from fractions import Fraction as F
import gzip
import hashlib
import json
import math
from pathlib import Path
import sys
import time

import numpy as np
from scipy.optimize import linprog
from scipy.sparse import csr_matrix, eye, hstack


TERMINAL = (0, 4, 5)
TAU = F(1, 2**30)


def exact_dp(graph, choices=None, terminal_choice=None):
    values = [F(0)] * len(graph["states"])
    qs = [None] * len(values)
    optima = [None] * len(values)
    for i in reversed(graph["order"]):
        row = [None] * 6
        for a, legal in enumerate(graph["masks"][i]):
            if not legal:
                continue
            row[a] = F(graph["terminal"][i][a]) if a in TERMINAL else sum(
                (F(p)*(values[j]-F(fee)) for p, j, fee in graph["edges"][i][a-1]), F(0))
        if choices is not None:
            values[i] = row[int(choices[i])]
        else:
            allowed = [a for a, q in enumerate(row) if q is not None and
                       (terminal_choice is None or a not in TERMINAL or a == terminal_choice[i])]
            values[i] = max(row[a] for a in allowed)
            optima[i] = [a for a in allowed if row[a] == values[i]]
        qs[i] = row
    return values, qs, optima


def occupied(graph, actions):
    mass = [F(0)] * len(actions)
    mass[graph["initial"]] = F(1)
    for i in graph["order"]:
        action = int(actions[i])
        if action not in TERMINAL:
            for p, child, fee in graph["edges"][i][action-1]:
                mass[child] += mass[i] * F(p)
    return mass


def floor_float(value):
    x = float(value)
    if F(x) > value:
        x = float(np.nextafter(x, -np.inf))
    return x


def build_rows(hidden, row_states, desired, other, indices):
    data, columns, offsets = [], [], [0]
    for k in indices:
        h = hidden[row_states[k]]
        for action, sign in ((int(desired[k]), 1), (int(other[k]), -1)):
            if action in (1, 2, 3):
                data.extend(sign*h)
                columns.extend(range((action-1)*49, action*49))
        offsets.append(len(data))
    return csr_matrix((data, columns, offsets), shape=(len(indices), 147))


def check_dual(hidden, row_states, desired, other, lower, ids, weights, radius_sq):
    nonzero = [(int(k), F(float(max(0.0, w)))) for k, w in zip(ids, weights) if w > 0]
    total = F(0)
    vector = [F(0)]*147
    for k, weight in nonzero:
        total += weight*F(float(lower[k]))
        h = hidden[row_states[k]]
        for action, sign in ((int(desired[k]), 1), (int(other[k]), -1)):
            if action in (1, 2, 3):
                for j, v in enumerate(h):
                    vector[(action-1)*49+j] += sign*weight*F(float(v))
    norm_sq = sum((v*v for v in vector), F(0))
    excluded = total > 0 and total*total > radius_sq*norm_sq
    lower_sq = None if norm_sq == 0 else total*total/norm_sq
    serial = lambda v: {"numerator":str(v.numerator), "denominator":str(v.denominator)}
    return {"excludes_shared_ball": excluded, "nonzero_weights":len(nonzero),
            "b_dot_lambda":float(total), "transpose_norm":math.sqrt(float(norm_sq)),
            "minimum_radius_lower_bound":math.sqrt(float(lower_sq)) if total > 0 and lower_sq is not None else None,
            "farkas_exact_infeasible":total > 0 and norm_sq == 0,
            "exact_b_dot_lambda":serial(total), "exact_transpose_norm_squared":serial(norm_sq),
            "exact_shared_radius_squared":serial(radius_sq),
            "exact_gap":serial(total*total-radius_sq*norm_sq),
            "row_ids":[k for k,w in nonzero], "weights":[float(w) for k,w in nonzero]}


def run(candidates, confirmation, output):
    output.mkdir(exist_ok=False)
    start = time.process_time()
    protocol = json.loads((Path(__file__).parent/"PROTOCOL.json").read_text())
    observations = [json.loads(s) for s in (confirmation/"OBSERVATIONS.jsonl").read_text().splitlines()]
    assert len(observations) == protocol["input_worlds"]
    seal = json.loads((candidates/"CANDIDATE_SEAL.json").read_text())
    norm_info = seal["results"]["REPAIR_EDIT"]["exact_radius"]
    radius_sq = F(int(norm_info["radius_squared"]["numerator"]), int(norm_info["radius_squared"]["denominator"]))
    radius = float(np.nextafter(math.sqrt(float(radius_sq)), np.inf))
    assert F(radius)**2 >= radius_sq and radius < 1
    model = json.loads(gzip.decompress((candidates/"KEEP.MODEL.json.gz").read_bytes()))
    base = np.c_[np.asarray(model["network"]["w2"]), np.asarray(model["network"]["b2"])]
    gamma = F(100, 2**53-100)
    max_sum = max(sum((abs(F(float(w))) for w in row), F(0)) for row in base[:3]) + 49*F(radius)
    rounding_bound = 4*(gamma*max_sum + F(100, 2**1075))
    assert rounding_bound < TAU
    hidden_parts, row_states, desired, other, lower, row_contexts = [], [], [], [], [], []
    worlds, harmful, collision_groups = [], [], {}
    state_offset = 0
    exact_passes = 0
    for obs in observations:
        ordinal = obs["ordinal"]
        folder = confirmation/f"world_{ordinal:03}"
        raw = gzip.decompress((folder/"graph.private.json.gz").read_bytes())
        assert hashlib.sha256(raw).hexdigest() == obs["graph_sha256"]
        graph = json.loads(raw)
        with np.load(folder/"arrays.private.npz", allow_pickle=False) as arrays:
            hidden = arrays["hidden"]
            assert hashlib.sha256(hidden.tobytes()).hexdigest() == obs["hidden_sha256"]
            assert np.isfinite(hidden).all() and np.max(np.abs(hidden)) <= 1
            keep_actions = arrays["KEEP_actions"]
            keep_scores = arrays["KEEP_scores"]
            masks = np.asarray(graph["masks"], dtype=bool)
            term = np.asarray(TERMINAL)[np.where(masks[:,TERMINAL], keep_scores[:,TERMINAL], -np.inf).argmax(1)]
            keep_values, keep_q, _ = exact_dp(graph, choices=keep_actions)
            upper_values, upper_q, optima = exact_dp(graph, terminal_choice=term)
            optimum, _, _ = exact_dp(graph)
            exact_passes += 3
            initial = graph["initial"]
            gap = optimum[initial]-upper_values[initial]
            assert gap >= 0 and upper_values[initial] >= keep_values[initial]
            deadline_bad = 0
            for i, state in enumerate(graph["states"]):
                if state["tick"] == 6 and F(graph["terminal"][i][term[i]]) < max(F(v) for a,v in enumerate(graph["terminal"][i]) if masks[i,a]):
                    deadline_bad += 1
                key = hashlib.sha256(hidden[i].tobytes()+masks[i].tobytes()).hexdigest()
                bucket = collision_groups.setdefault(key, [])
                bucket.append({"world":ordinal, "state":i, "optimal_actions":optima[i], "terminal_action":int(term[i])})
                if len(optima[i]) != 1:
                    continue
                action = optima[i][0]
                for opponent, legal in enumerate(masks[i]):
                    if not legal or opponent == action:
                        continue
                    bound = F(float(keep_scores[i,opponent])) - F(float(keep_scores[i,action])) - TAU
                    if action in TERMINAL and opponent in TERMINAL:
                        assert bound <= 0
                        continue
                    row_states.append(state_offset+i); desired.append(action); other.append(opponent)
                    lower.append(floor_float(bound)); row_contexts.append((ordinal,i,action,opponent))
            for arm in ("REPAIR_EDIT", "REPAIR_GD128_EIGHTH"):
                actions = arrays[arm+"_actions"]
                mass = occupied(graph, actions)
                for i, action in enumerate(actions):
                    action = int(action)
                    advantage = keep_q[i][action]-keep_values[i]
                    if mass[i] > 0 and advantage < 0:
                        harmful.append({"world":ordinal,"domain":obs["domain"],"state":i,"tick":graph["states"][i]["tick"],
                            "arm":arm,"incumbent":int(keep_actions[i]),"action":action,
                            "exact_advantage":float(advantage),"exact_occupancy":float(mass[i]),
                            "weighted_negative_advantage":float(mass[i]*advantage),
                            "head_margin_over_keep":float(arrays[arm+"_scores"][i,action]-arrays[arm+"_scores"][i,keep_actions[i]]),
                            "hidden_sha256":hashlib.sha256(hidden[i].tobytes()).hexdigest()})
            worlds.append({"ordinal":ordinal,"domain":obs["domain"],"states":len(hidden),
                "KEEP":float(keep_values[initial]),"free_continuation_fixed_B49_upper":float(upper_values[initial]),
                "unrestricted_own_optimum":float(optimum[initial]),"unavoidable_gap_with_fixed_B49":float(gap),
                "maximum_possible_gain_over_KEEP_with_fixed_B49":float(upper_values[initial]-keep_values[initial]),
                "wrong_terminal_deadline_states":deadline_bad})
            hidden_parts.append(hidden.copy())
            state_offset += len(hidden)
        if (ordinal+1)%16 == 0:
            print(json.dumps({"diagnosed_worlds":ordinal+1,"cpu":time.process_time()-start}),flush=True)
    H = np.concatenate(hidden_parts)
    del hidden_parts
    rs = np.asarray(row_states,dtype=np.int64); da = np.asarray(desired,dtype=np.int8); ot = np.asarray(other,dtype=np.int8); b = np.asarray(lower)
    np.savez_compressed(output/"LINEAR_INPUT.private.npz",hidden=H,row_states=rs,desired=da,other=ot,lower=b,row_contexts=np.asarray(row_contexts,dtype=np.int64))
    duplicates = {k:v for k,v in collision_groups.items() if len(v)>1}
    conflicts = {k:v for k,v in duplicates.items() if not set.intersection(*(set(row["optimal_actions"]) for row in v))}
    selected = list(range(min(256,len(b))))
    history, certificate = [], None
    for iteration in range(24):
        matrix = build_rows(H,rs,da,ot,selected)
        expanded = hstack((-matrix,-np.ones((len(selected),1))),format="csr")
        result = linprog(np.r_[np.zeros(147),1.0],A_ub=expanded,b_ub=-b[selected],bounds=[(-radius,radius)]*147+[(0,None)],method="highs")
        assert result.success
        witness = check_dual(H,rs,da,ot,b,selected,-result.ineqlin.marginals,radius_sq)
        x = result.x[:147].reshape(3,49)
        modifications = np.zeros((len(H),6))
        modifications[:,1:4] = H @ x.T
        slack = modifications[rs,da]-modifications[rs,ot]-b
        history.append({"round":iteration,"active_rows":len(selected),"uniform_lp_slack":float(result.x[-1]),
            "global_minimum_slack":float(slack.min()),"dual_support":witness["nonzero_weights"],
            "exact_certificate_excludes_radius":witness["excludes_shared_ball"],
            "radius_lower_bound":witness["minimum_radius_lower_bound"]})
        if witness["excludes_shared_ball"]:
            certificate = witness
            break
        already = set(selected)
        additions = [int(k) for k in np.argsort(slack,kind="stable") if slack[k] < -1e-8 and int(k) not in already][:256]
        if not additions:
            break
        selected += additions
    (output/"DUAL_CERTIFICATE.private.json").write_text(json.dumps(certificate,indent=2)+"\n")
    (output/"STATEWISE_DETAILS.private.json").write_text(json.dumps({"worlds":worlds,"harmful":harmful,"collisions":duplicates,"conflicts":conflicts},indent=2)+"\n")
    by_domain = {}
    for domain in ("IID","OOD"):
        rows = [r for r in worlds if r["domain"]==domain]
        by_domain[domain] = {"n":len(rows),"fixed_B49_unavoidable_positive_gap_worlds":sum(r["unavoidable_gap_with_fixed_B49"]>0 for r in rows),
            "mean_fixed_B49_unavoidable_gap":math.fsum(r["unavoidable_gap_with_fixed_B49"] for r in rows)/len(rows),
            "maximum_fixed_B49_unavoidable_gap":max(r["unavoidable_gap_with_fixed_B49"] for r in rows),
            "mean_maximum_possible_gain_over_KEEP":math.fsum(r["maximum_possible_gain_over_KEEP_with_fixed_B49"] for r in rows)/len(rows),
            "wrong_terminal_deadline_states":sum(r["wrong_terminal_deadline_states"] for r in rows)}
    result = {"status":"COMPLETE_DIAGNOSTIC","worlds":128,"states":len(H),"necessary_linear_constraints":len(b),
        "new_random_worlds":0,"new_candidates":0,"exact_policy_or_optimal_DP_passes":exact_passes,
        "original_shared_radius":math.sqrt(float(radius_sq)),"float_comparison_relaxation":float(TAU),
        "proved_maximum_float_comparison_error":float(rounding_bound),
        "duplicate_H49_and_mask_groups":len(duplicates),"duplicate_rows":sum(len(v) for v in duplicates.values()),
        "incompatible_restricted_optimal_action_groups":len(conflicts),"domains":by_domain,
        "harmful_occupied_changes":{a:{"states":sum(r["arm"]==a for r in harmful),"worlds":len({r["world"] for r in harmful if r["arm"]==a}),
            "minimum_exact_advantage":min((r["exact_advantage"] for r in harmful if r["arm"]==a),default=0)} for a in ("REPAIR_EDIT","REPAIR_GD128_EIGHTH")},
        "capacity_rounds":history,"capacity_certificate":None if certificate is None else {k:certificate[k] for k in ("excludes_shared_ball","nonzero_weights","b_dot_lambda","transpose_norm","minimum_radius_lower_bound","farkas_exact_infeasible")},
        "capacity_scope":protocol["capacity_scope"],"cpu_seconds":time.process_time()-start,
        "conditional_on_own_law":True,"original_adoption_decision_changed":False}
    (output/"RESULT.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result),flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]),Path(sys.argv[2]),Path(sys.argv[3]))
