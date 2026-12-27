"""Frozen T1: grouped acquisition vs a bounded Q24 linear value-of-information head."""
import math
import statistics
import time
from frozen_adapter import REFERENCE_OPS as ops, check
Q = 1 << 24
ARMS = ("G0S0","G1S0","G0S1","G1S1","never","always","parent")

def trunc(num, den):
    check(den > 0, "positive denominator")
    return num // den if num >= 0 else -((-num) // den)

def normalized(num, den):
    return min(Q, max(0, (2 * num * Q + den) // (2 * den)))

def features(free, vote, agree, radius, median):
    return [Q, *[normalized(v, 255) for v in free],
            normalized(vote, 7), Q * agree, normalized(radius, 8 * (median + 1))]

def head_score(policy, phi):
    value = trunc(sum(a * b for a, b in zip(policy["weights_q24"], phi)), Q)
    return min(Q, max(-Q, value))

def buy(policy, row):
    if policy["kind"] == "table32":
        return (policy["mask"] >> row["group"]) & 1
    if policy["kind"] == "constant":
        return policy["buy"]
    check(policy["kind"] == "linear_voi_q24", "known policy")
    return int(16 * head_score(policy, row["phi"]) > Q)

def fit_head(rows, protocol):
    x = [row["phi"] for row in rows]
    target = [row["delta_correct"] * Q for row in rows]
    n, d = len(x), len(x[0])
    step = Q // (4 * d)
    weights = [0] * d
    trace = []
    for iteration in range(protocol["head"]["iterations"]):
        errors = [trunc(sum(a * b for a, b in zip(weights, phi)), Q) - truth
                  for phi, truth in zip(x, target)]
        gradient = [trunc(2 * sum(error * phi[j] for error, phi in zip(errors, x)), n * Q)
                    + trunc(weights[j], 8) for j in range(d)]
        weights = [min(4 * Q, max(-4 * Q, w - trunc(step * g, Q)))
                   for w, g in zip(weights, gradient)]
        objective = sum((trunc(sum(a*b for a,b in zip(weights, phi)), Q)/Q - truth/Q)**2
                        for phi, truth in zip(x, target))/n + sum((w/Q)**2 for w in weights)/16
        trace.append({"iteration": iteration + 1, "objective_A": objective, "weights_q24": list(weights)})
    return {"kind": "linear_voi_q24", "weights_q24": weights, "dimension": d,
            "scale": Q, "step_q24": step, "iterations": protocol["head"]["iterations"],
            "price": 1, "reward_correct": 16}, trace

def fit_one(source, arm, neighbors, protocol):
    start_wall, start_cpu = time.perf_counter(), time.process_time()
    queries = {"cheap_A": 0, "full_A": 0, "cheap_B": 0, "full_B": 0}
    calls = {}
    def call(name, *args):
        calls[name] = calls.get(name, 0) + 1
        result = ops[name](*args)
        check(result != (1 << 64) - 1, "valid reference role result")
        return result
    if arm in ("never", "always"):
        policy = {"kind": "constant", "buy": int(arm == "always")}
        record = {"selected": policy, "median": None, "paid_width": source["width"] - source["width"]//2,
                  "selection": "fixed control", "training_paid_rows": 0, "training_paid_bytes": 0}
        return record, [], {"wall_seconds": time.perf_counter()-start_wall,
                            "process_cpu_seconds": time.process_time()-start_cpu,
                            "neighbors": queries, "role_calls": calls}
    bank, cut = source["bank"], source["width"]//2
    a_cheap = [neighbors(bank, x[:cut]) for x, _ in source["a"]]
    queries["cheap_A"] += len(a_cheap)
    median = sorted(row[3] for row in a_cheap)[(len(a_cheap)-1)//2]
    def paired_rows(pairs, cheap_results, split):
        rows, memory = [], [0]*32
        for (x, truth), (cheap, votes, agrees, radius) in zip(pairs, cheap_results):
            full = neighbors(bank, x)[0]
            queries["full_"+split] += 1
            group = call("perceive", votes, agrees, radius, median)
            memory[group] = call("remember", memory[group], cheap, full, truth)
            rows.append({"group":group, "phi":features(x[:cut], votes, agrees, radius, median),
                         "cheap":cheap, "full":full, "truth":truth,
                         "delta_correct":int(full == truth)-int(cheap == truth)})
        return rows, memory
    a, memory_a = paired_rows(source["a"], a_cheap, "A")
    thresholds = [(1 << (4*(j+1)))-1 for j in range(8)]
    def score(memory, mask):
        value = 131072
        for group, packed in enumerate(memory):
            value = call("predict", value, packed, (mask>>group)&1)
        return value
    scores_a = [score(memory_a, mask) for mask in thresholds]
    level = 0
    for i in range(1, 8):
        level = call("control", level, scores_a[level], i, scores_a[i])
    parent = {"kind":"table32", "mask":thresholds[level]}
    proposal = 0
    for group, packed in enumerate(memory_a):
        n, w, loss = [(packed >> offset)&65535 for offset in (0, 16, 32)]
        proposal |= call("local_credit", n, w, loss, (parent["mask"]>>group)&1, 0) << group
    record = {"median":median, "paid_width":source["width"]-cut, "parent":parent,
              "level":level, "training_paid_rows":len(a),
              "training_paid_bytes":len(a)*(source["width"]-cut)}
    if arm == "parent":
        record.update(selected=parent, selection="A threshold control")
        return record, [], {"wall_seconds":time.perf_counter()-start_wall,
                            "process_cpu_seconds":time.process_time()-start_cpu,
                            "neighbors":queries, "role_calls":calls}
    b_cheap = [neighbors(bank, x[:cut]) for x, _ in source["b"]]
    queries["cheap_B"] += len(b_cheap)
    b, memory_b = paired_rows(source["b"], b_cheap, "B")
    record["training_paid_rows"] += len(b)
    record["training_paid_bytes"] += len(b)*(source["width"]-cut)
    history = []
    if arm.startswith("G1"):
        candidate, history = fit_head(a, protocol)
    else:
        candidate = {"kind":"table32", "mask":proposal}
    alternatives = [("never", {"kind":"constant","buy":0}), ("parent",parent), ("proposal",candidate)]
    evaluations = []
    for key, policy in alternatives:
        purchases = [buy(policy, row) for row in b]
        increments = [take*(16*row["delta_correct"]-1) for take,row in zip(purchases,b)]
        mean = statistics.mean(increments)
        standard_error = statistics.stdev(increments)/math.sqrt(len(increments))
        evaluations.append({"name":key, "net_gain_B":sum(increments), "mean_gain_B":mean,
                            "standard_error_B":standard_error, "stable_score":mean-standard_error,
                            "buys_B":sum(purchases)})
    if arm.endswith("S0"):
        old, new = evaluations[1]["net_gain_B"], evaluations[2]["net_gain_B"]
        selected_index = call("verify", 1, old+131072, 2, new+131072)
    else:
        selected_index = min(range(3), key=lambda j:(-evaluations[j]["stable_score"],
                                                     evaluations[j]["buys_B"], j))
    record.update(proposal=candidate, selected=alternatives[selected_index][1],
                  selection=alternatives[selected_index][0], validation_B=evaluations,
                  selector="strict-parent" if arm.endswith("S0") else "one-standard-error-vs-never")
    return record, history, {"wall_seconds":time.perf_counter()-start_wall,
                            "process_cpu_seconds":time.process_time()-start_cpu,
                            "neighbors":queries, "role_calls":calls}
