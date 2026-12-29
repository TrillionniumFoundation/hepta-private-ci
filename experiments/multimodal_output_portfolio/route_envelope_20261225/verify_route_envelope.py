"""Prospective synthetic qualification with independent 80-digit arithmetic."""
import argparse
import itertools
import json
from pathlib import Path
import time
import mpmath as mp
import numpy as np
from route_envelope import decompose, root_ce


def fixtures():
    token = (np.arange(210).reshape(3, 7, 10)*3 % 19+1).astype(float)
    token /= token.sum(axis=2, keepdims=True)
    reward = (np.arange(210).reshape(3, 7, 10)*7 % 17)/16
    policy = (np.arange(21).reshape(3, 7)*5 % 11+1).astype(float)
    policy /= policy.sum(axis=1, keepdims=True)
    same_token = np.repeat(token[:, :1], 7, axis=1)
    same_reward = np.repeat(reward[:, :1], 7, axis=1)
    emit = np.zeros_like(reward)
    emit[:, 0] = 1
    varying = np.zeros_like(reward)
    for i in range(3):
        varying[i, i] = 1
    deterministic = np.zeros_like(policy)
    deterministic[:, 0] = 1
    return [("general", token, reward, policy, .0005),
            ("same_outputs", same_token, same_reward, policy, .0005),
            ("emit_dominates", token, emit, policy, .0005),
            ("adaptation_needed", token, varying, policy, .0005),
            ("zero_price", token, reward, policy, 0.),
            ("deterministic_emit", token, reward, deterministic, .0005)]


def reference(token, reward, policy, eta, price, dynamic, static):
    mp.mp.dps = 80
    e, p = mp.mpf(eta), mp.mpf(price)
    n, paths, _ = token.shape
    gross = [[sum(mp.mpf(float(token[i, j, k]))*mp.exp(-e*mp.mpf(float(reward[i, j, k])))
                  for k in range(token.shape[2])) for j in range(paths)] for i in range(n)]
    dynamic_moments = [[gross[i][j]*mp.exp(e*p*int(dynamic[j])) for j in range(paths)] for i in range(n)]
    static_moments = [[gross[i][j]*mp.exp(e*p*int(static[j])) for j in range(paths)] for i in range(n)]
    ce = lambda values: -mp.log(sum(values)/n)/e
    actual = ce([sum(mp.mpf(float(policy[i, j]))*dynamic_moments[i][j] for j in range(paths)) for i in range(n)])
    oracle = ce([min(row) for row in dynamic_moments])
    constant = max(ce([dynamic_moments[i][j] for i in range(n)]) for j in range(paths))
    fixed = max(ce([static_moments[i][j] for i in range(n)]) for j in range(paths))
    return {"oracle_ce": oracle, "actual_controller_ce": actual,
            "same_generator_best_constant_dynamic_tariff_ce": constant,
            "same_generator_best_static_ce": fixed,
            "adaptation_headroom": oracle-constant,
            "controller_regret_to_privileged_ceiling": oracle-actual,
            "actor_tariff_gap": fixed-constant}


def run(output):
    started = time.perf_counter()
    output.mkdir(parents=True, exist_ok=False)
    dynamic = np.asarray([4, 21, 21, 38, 38, 38, 38])
    static = np.asarray([3, 19, 19, 35, 35, 35, 35])
    cases, originals, maximum = [], {}, 0.
    for name, token, reward, policy, price in fixtures():
        for field, value in (("token", token), ("reward", reward), ("policy", policy)):
            originals[name+"__"+field] = value
        for eta in (.25, 1., 4., 12.):
            high = reference(token, reward, policy, eta, price, dynamic, static)
            result, arrays = decompose(token, reward, policy, dynamic, static, eta=eta, price=price,
                                      strong_static_ce=float(high["same_generator_best_static_ce"])+.03125)
            errors = {key: float(abs(mp.mpf(value)-mp.mpf(result[key]))) for key, value in high.items()}
            maximum = max(maximum, *errors.values())
            # Independently enumerate all 7^3 deterministic context maps.
            brute = max(root_ce(np.asarray([arrays["log_dynamic_moment"][i, j]
                        for i, j in enumerate(route)]), eta) for route in itertools.product(range(7), repeat=3))
            if max(errors.values()) > 2e-12 or abs(brute-result["oracle_ce"]) > 2e-12:
                raise AssertionError("Independent arithmetic or exhaustive route ceiling differs")
            if name == "emit_dominates" and (result["privileged_route_counts"] != [3, 0, 0, 0, 0, 0, 0]
                    or np.any(arrays["emit_break_even_price"] != 0)):
                raise AssertionError("Known Emit dominance fixture failed")
            if name == "adaptation_needed" and result["adaptation_headroom"] <= .1:
                raise AssertionError("Known positive adaptation space disappeared")
            if name == "same_outputs" and abs(result["adaptation_headroom"]) > 2e-12:
                raise AssertionError("Identical outputs invented adaptation headroom")
            if price == 0 and abs(result["actor_tariff_gap"]) > 2e-12:
                raise AssertionError("Zero price invented actor tariff gap")
            cases.append({"fixture": name, "eta": eta, "maximum_80_digit_error": max(errors.values()),
                          "deterministic_maps_enumerated": 343, "result": result})
    _, token, reward, policy, price = fixtures()[0]
    invalid = []
    for label in ("token_shape", "token_nan", "policy_sum", "negative_policy",
                  "work_order", "risk_zero", "negative_price", "strong_union_missing"):
        t, r, p, d = token.copy(), reward.copy(), policy.copy(), dynamic.copy()
        options = {"eta": 4., "price": price}
        if label == "token_shape": t = t[:, :, :-1]
        if label == "token_nan": t[0, 0, 0] = np.nan
        if label == "policy_sum": p[0, 0] += .1
        if label == "negative_policy": p[0, 0] = -.1
        if label == "work_order": d[0] = 0
        if label == "risk_zero": options["eta"] = 0.
        if label == "negative_price": options["price"] = -.1
        if label == "strong_union_missing": options["strong_static_ce"] = -100.
        try:
            decompose(t, r, p, d, static, **options)
        except ValueError:
            invalid.append(label)
        else:
            raise AssertionError("Invalid admission accepted: "+label)
    np.savez_compressed(output/"synthetic_inputs.npz", **originals)
    summary = {"schema": "hepta.route-envelope.synthetic-qualification.v1", "status": "passed",
        "cases": cases, "maximum_80_digit_error": maximum, "invalid_inputs_rejected": invalid,
        "complete_context_maps_per_case": 343, "science_wall_seconds": time.perf_counter()-started,
        "model_forwards": 0, "training_or_benchmark_rows": 0, "numpy_version": np.__version__,
        "mpmath_version": mp.__version__, "selection_changes": 0}
    (output/"qualification.json").write_text(json.dumps(summary, indent=2, allow_nan=False)+"\n")
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    print(json.dumps(run(parser.parse_args().output), sort_keys=True, allow_nan=False))
