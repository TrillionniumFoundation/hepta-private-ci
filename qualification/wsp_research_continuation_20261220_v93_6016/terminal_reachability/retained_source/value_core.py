"""Exact same-law evaluation of the previously frozen residual policy.

This script does no fitting and never calls a model.  It evaluates the complete
saved action policy, retaining the original terminal/edge-fee semantics.
"""
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path
import gzip
import hashlib
import json
import math
import os
import resource
import signal
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parents[1]
COUNTS = defaultdict(int)
TERMINAL = (0, 4, 5)
MAX_BITS = 16384


def need(ok, message):
    if not ok:
        raise ValueError(message)


def bounded(value):
    need(abs(value.numerator).bit_length() <= MAX_BITS and
         value.denominator.bit_length() <= MAX_BITS, "fraction cap")
    return value


def word(value):
    need(type(value) in (int, float) and math.isfinite(value), "finite word")
    f = float(value)
    need(type(value) is not int or int(f) == value, "exact integer conversion")
    COUNTS["stored_numeric_words"] += 1
    return bounded(F(f))


def jwrite(name, value):
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2,
                      allow_nan=False) + "\n").encode()
    COUNTS["output_bytes"] += len(raw)
    need(COUNTS["output_bytes"] <= 20 * 1024 * 1024, "output cap")
    path = ROOT / "actual" / name
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def scalar(value):
    return {"exact": str(value), "display": float(value)}


def parse_law(raw, states, masks):
    n = len(states)
    need(set(raw) == {"posterior", "terminal_rewards", "edges",
                      "probability_sum_error_max"}, "original law keys")
    need(all(len(raw[k]) == n for k in ("posterior", "terminal_rewards", "edges")),
         "complete law")
    word(raw["probability_sum_error_max"])
    rewards, edges = [], []
    for i in range(n):
        need(0 <= word(raw["posterior"][i]) <= 1, "posterior domain")
        need(type(states[i]["tick"]) is int and 0 <= states[i]["tick"] <= 6,
             "original clock")
        need(len(masks[i]) == 6 and all(type(x) is bool for x in masks[i])
             and any(masks[i]), "complete mask")
        need(len(raw["terminal_rewards"][i]) == 6 and len(raw["edges"][i]) == 3,
             "original action axes")
        rewards.append([word(v) for v in raw["terminal_rewards"][i]])
        row_edges = [None] * 6
        for action in (1, 2, 3):
            row = raw["edges"][i][action - 1]
            if not masks[i][action]:
                need(not row, "illegal action edges")
                continue
            need(0 < len(row) <= 64, "bounded nonempty continuation")
            decoded = []
            for mass, child, fee in row:
                need(type(child) is int and i < child < n
                     and states[child]["tick"] == states[i]["tick"] + 1, "strict DAG")
                mass, fee = word(mass), word(fee)
                need(mass >= 0 and fee >= 0, "nonnegative edge values")
                decoded.append((mass, child, fee))
            total = bounded(sum((mass for mass, _, _ in decoded), F(0)))
            need(total > 0, "positive row mass")
            row_edges[action] = [(bounded(mass / total), child, fee)
                                 for mass, child, fee in decoded]
            need(sum((p for p, _, _ in row_edges[action]), F(0)) == 1, "normalized law")
            COUNTS["normalized_rows"] += 1
            COUNTS["normalized_edges"] += len(decoded)
        edges.append(row_edges)
    COUNTS["laws_validated"] += 1
    return {"n": n, "rewards": rewards, "edges": edges, "masks": masks}


def evaluate_policy(law, actions, changed):
    """One backward pass computes value, exposure and two duration conventions."""
    n = law["n"]
    value, hit, calls, continuation = ([F(0)] * n for _ in range(4))
    for i in range(n - 1, -1, -1):
        action = actions[i]
        need(0 <= action < 6 and law["masks"][i][action], "legal complete policy")
        calls[i] = F(1)
        if action in TERMINAL:
            value[i] = law["rewards"][i][action]
        else:
            continuation[i] = F(1)
            for probability, child, fee in law["edges"][i][action]:
                value[i] = bounded(value[i] + probability * (value[child] - fee))
                hit[i] = bounded(hit[i] + probability * hit[child])
                calls[i] = bounded(calls[i] + probability * calls[child])
                continuation[i] = bounded(continuation[i] + probability * continuation[child])
                COUNTS["backward_selected_edges"] += 1
        if i in changed:
            hit[i] = F(1)
        COUNTS["backward_states"] += 1
    COUNTS["combined_backward_passes"] += 1
    return value, hit, calls, continuation


def forward_distribution(law, actions, changed):
    """Independent forward summation retains costs along every root path."""
    n = law["n"]
    occupancy = [F(0)] * n
    occupancy[0] = F(1)
    prehit = [F(0)] * n
    prehit[0] = F(1)
    firsthit = {}
    path_mass = [defaultdict(F) for _ in range(n)]
    path_mass[0][F(0)] = F(1)
    payoff = defaultdict(F)
    calls = F(0)
    continuation = F(0)
    for i in range(n):
        action = actions[i]
        calls += occupancy[i]
        if i in changed:
            firsthit[i] = prehit[i]
            prehit[i] = F(0)
        if action in TERMINAL:
            for cost, mass in path_mass[i].items():
                outcome = bounded(law["rewards"][i][action] - cost)
                payoff[outcome] = bounded(payoff[outcome] + mass)
                COUNTS["terminal_path_atoms"] += 1
        else:
            continuation += occupancy[i]
            for probability, child, fee in law["edges"][i][action]:
                occupancy[child] = bounded(occupancy[child] + occupancy[i] * probability)
                prehit[child] = bounded(prehit[child] + prehit[i] * probability)
                for cost, mass in path_mass[i].items():
                    if mass and probability:
                        next_cost = bounded(cost + fee)
                        path_mass[child][next_cost] = bounded(path_mass[child][next_cost] + mass * probability)
                        COUNTS["forward_path_edges"] += 1
                COUNTS["forward_selected_edges"] += 1
        COUNTS["forward_states"] += 1
        need(sum(len(x) for x in path_mass) + len(payoff) <= 10000, "distribution cap")
    need(sum(payoff.values(), F(0)) == 1, "complete root distribution")
    COUNTS["forward_distribution_passes"] += 1
    return occupancy, firsthit, payoff, bounded(calls), bounded(continuation)


def cvar_loss(payoff, beta):
    remaining = F(1) - beta
    total = F(0)
    for reward, mass in sorted(payoff.items()):
        take = min(remaining, mass)
        total += take * -reward
        remaining -= take
        if not remaining:
            break
    need(remaining == 0, "full CVaR tail")
    COUNTS["cvar_evaluations"] += 1
    return bounded(total / (1 - beta))


def compare_risk(old, new):
    thresholds = sorted({-x for x in old} | {-x for x in new})
    rows = []
    for threshold in thresholds:
        a = sum((p * max(-r - threshold, F(0)) for r, p in old.items()), F(0))
        b = sum((p * max(-r - threshold, F(0)) for r, p in new.items()), F(0))
        rows.append({"loss_threshold": str(threshold), "new_minus_old": str(b - a)})
    COUNTS["stoploss_knot_comparisons"] += len(rows)
    return {"new_stoploss_not_larger_all_real_thresholds": all(F(r["new_minus_old"]) <= 0 for r in rows),
            "reason": "piecewise affine stop-loss difference; all union support knots and lower-tail means covered",
            "knots": rows}


def alarm(signum, frame):
    raise TimeoutError("bounded execution deadline")


def main():
    started_wall, started_cpu = time.monotonic(), time.process_time()
    resource.setrlimit(resource.RLIMIT_CPU, (60, 61))
    resource.setrlimit(resource.RLIMIT_AS, (512 * 1024 * 1024,) * 2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (20 * 1024 * 1024,) * 2)
    signal.signal(signal.SIGALRM, alarm)
    signal.alarm(90)
    (ROOT / "actual").mkdir(exist_ok=False)
    protocol_raw = (ROOT / "PROTOCOL.json").read_bytes()
    protocol = json.loads(protocol_raw)
    result = {"schema": "hepta.residual-value-exposure.result.v1", "completed": False,
              "protocol_sha256": hashlib.sha256(protocol_raw).hexdigest(),
              "new_model_forward": 0, "new_training": 0, "new_parameters": 0}
    try:
        inputs = {}
        for name, pin in protocol["inputs"].items():
            raw = (ROOT / "inputs" / name).read_bytes()
            need(len(raw) == pin["bytes"] and hashlib.sha256(raw).hexdigest() == pin["sha256"], "input identity: " + name)
            inputs[name] = raw
        world = json.loads(gzip.decompress(inputs["world.json.gz"]))
        need(len(world["states"]) == 278 and world["root"] == 0, "frozen world")
        model = json.loads(inputs["residual_model.json"])
        need(model["parameters"]["sha256"] == hashlib.sha256(inputs["residual_parameters.f64le"]).hexdigest(), "actual candidate identity")
        full_actions = inputs["residual_actions597.u8"]
        need(len(full_actions) == 597, "complete actual residual actions")
        policies = {"r3": inputs["r3_actions.u8"], "e6": inputs["e6_actions.u8"], "residual": full_actions[319:]}
        need(policies["residual"] == inputs["planned_actions.u8"], "actual policy equals frozen plan")
        changed = set(protocol["fixed_changed_states"])
        need([i for i in range(278) if policies["e6"][i] != policies["residual"][i]] == sorted(changed), "four fixed changes")
        need(all(policies["residual"][i] == policies["r3"][i] for i in changed), "four exact restorations")
        findings = {}
        for name in protocol["fixed_laws"]:
            law = parse_law(world["raw_laws"][name], world["states"], world["masks"])
            outcomes = {}
            for policy_name, actions in policies.items():
                value, hit, calls, continuation = evaluate_policy(law, actions, changed)
                occupancy, firsthit, distribution, forward_calls, forward_continuation = forward_distribution(law, actions, changed)
                expectation = bounded(sum((r * p for r, p in distribution.items()), F(0)))
                need(expectation == value[0], "forward/backward payoff agreement")
                need(sum(firsthit.values(), F(0)) == hit[0], "forward/backward exposure agreement")
                need(forward_calls == calls[0] and forward_continuation == continuation[0], "forward/backward call agreement")
                need(calls[0] == continuation[0] + 1, "one terminal decision")
                summary = {"root_value": scalar(value[0]), "first_hit_changed_probability": scalar(hit[0]),
                           "expected_inclusive_decisions": scalar(calls[0]), "expected_continuation_decisions": scalar(continuation[0]),
                           "root_loss_CVaR95": scalar(cvar_loss(distribution, F(95, 100))),
                           "root_loss_CVaR99": scalar(cvar_loss(distribution, F(99, 100))),
                           "reachable_states": sum(v > 0 for v in occupancy), "distribution_atoms": len(distribution)}
                jwrite(name + "_" + policy_name + ".json", {"summary": summary, "values": list(map(str, value)),
                       "hit": list(map(str, hit)), "calls": list(map(str, calls)), "continuation": list(map(str, continuation)),
                       "occupancy": list(map(str, occupancy)), "first_hit": {str(k): str(v) for k, v in firsthit.items()},
                       "payoff_distribution": [{"payoff": str(r), "mass": str(p)} for r, p in sorted(distribution.items())]})
                outcomes[policy_name] = {"value": value, "hit": hit, "calls": calls, "continuation": continuation,
                                         "distribution": distribution, "summary": summary}
            saved = json.loads(gzip.decompress(inputs["delta_" + name + ".json.gz"]))
            prior_delta = list(map(F, saved["deltas"]["reference_r3"]))
            need([a - b for a, b in zip(outcomes["e6"]["value"], outcomes["r3"]["value"])] == prior_delta,
                 "new exact evaluation reproduces all278 original paired deltas")
            COUNTS["saved_delta_equalities"] += 278
            comparisons = {}
            for baseline in ("r3", "e6"):
                differences = [a - b for a, b in zip(outcomes["residual"]["value"], outcomes[baseline]["value"])]
                comparisons[baseline] = {"root_gain": scalar(differences[0]),
                    "positive_states": [i for i, d in enumerate(differences) if d > 0],
                    "negative_states": [i for i, d in enumerate(differences) if d < 0],
                    "all_state_nonregression": all(d >= 0 for d in differences),
                    "risk": compare_risk(outcomes[baseline]["distribution"], outcomes["residual"]["distribution"])}
            gain = outcomes["residual"]["value"][0] - outcomes["e6"]["value"][0]
            findings[name] = {"policies": {k: v["summary"] for k, v in outcomes.items()}, "comparisons": comparisons,
                 "inclusive_gate_price_break_even_vs_e6": scalar(gain / outcomes["residual"]["calls"][0]),
                 "cost_convention": "one residual gate charged per model decision including the final terminal action decision"}
        for name, raw in inputs.items():
            need((ROOT / "inputs" / name).read_bytes() == raw, "inputs unchanged")
        result.update(completed=True, laws=findings,
                      all_state_value_gate_passed=all(v["comparisons"][b]["all_state_nonregression"] for v in findings.values() for b in ("r3", "e6")),
                      strict_root_improvement_vs_e6_both_laws=all(F(v["comparisons"]["e6"]["root_gain"]["exact"]) > 0 for v in findings.values()),
                      full177_qualified=False, independent_holdout=False, production_NDU_qualified=False)
    except BaseException as exc:
        result["error"] = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}
    finally:
        signal.alarm(0)
        result["counts_before_result"] = dict(COUNTS)
        result["process_cpu_seconds_before_result"] = time.process_time() - started_cpu
        result["wall_seconds_before_result"] = time.monotonic() - started_wall
        result["maxrss_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        jwrite("RESULT.json", result)
    return 0 if result["completed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
