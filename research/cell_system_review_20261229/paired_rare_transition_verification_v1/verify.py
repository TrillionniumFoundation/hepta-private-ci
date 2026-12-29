#!/usr/bin/env python3
"""Exact, predeclared paired rare-transition instance; standard library only."""
from __future__ import annotations

import argparse
from fractions import Fraction as F
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import platform
import sys
import time


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(path):
    raw = path.read_bytes()
    return {
        "bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest(),
    }


def load_utilities(path, expected):
    actual = identity(path)
    require(actual["sha256"] == expected["sha256"], "frozen utility SHA-256")
    require(actual["git_blob"] == expected["git_blob"], "frozen utility Git blob")
    spec = importlib.util.spec_from_file_location("frozen_paired_math", path)
    require(spec is not None and spec.loader is not None, "utility module loader")
    utility = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(utility)
    return utility, actual


def validate_input(data):
    require(data["schema"] == "hepta.paired-rare-transition.finite-input.v1", "schema")
    require(data["parameters"] == {
        "M": "1", "beta": "1/10", "kappa": "1/64", "time_step": "1/64",
        "exit_rate_upper": "1", "continuation_drift": "1/20",
    }, "predeclared parameters")
    require(data["contract"] == {
        "n_per_action": 128, "J_complete_pairs": 2, "alpha": "1/100",
        "rational_threshold": "1/200", "sqrt_precision_bits": [32, 64, 96],
        "no_jump_state": 0, "original_action_laws_unchanged": True,
        "common_samples_for_old_and_new": True,
        "current_batch_independent_of_frozen_tables": True,
    }, "predeclared statistical contract")
    require(data["old_continuation"] == ["-17/20", "-17/20", "-3/20", "-3/20"],
            "fixed old values")
    require(data["new_continuation"] == ["-9/10", "-4/5", "-1/5", "-1/10"],
            "fixed new values")
    require(data["actions"] == {
        "A": {"probability_numerators": [378, 1, 2, 3], "probability_denominator": 384,
              "generator_row": ["-1", "1/6", "1/3", "1/2"]},
        "B": {"probability_numerators": [378, 3, 2, 1], "probability_denominator": 384,
              "generator_row": ["-1", "1/2", "1/3", "1/6"]},
    }, "fixed physical laws")
    require(data["other_generator_rows"] == "zero (absorbing states)", "remaining Q rows")
    require(data["experiment"] == {
        "exact_enumeration": True, "random_sampling": False, "seed": None,
        "training": False, "new_policy_improvement_claim": False,
        "continuous_time_limit_claim": False, "one_stage_terminal_value_pairs": True,
    }, "experiment scope")
    f0, f1 = [F(x) for x in data["old_continuation"]], [F(x) for x in data["new_continuation"]]
    require(all(-1 <= x <= 0 for x in f0 + f1), "complete value range")
    require(max(abs(y - x) for x, y in zip(f0, f1)) == F(1, 20), "full-support drift")
    h = F(data["parameters"]["time_step"])
    for action in data["actions"].values():
        q = [F(x) for x in action["generator_row"]]
        p = [F(x, action["probability_denominator"]) for x in action["probability_numerators"]]
        require(sum(q) == 0 and all(x >= 0 for x in q[1:]), "generator row")
        require(sum(p) == 1 and min(p) >= 0, "physical probability")
        require(p == [1 + h * q[0]] + [h * x for x in q[1:]], "p = I + hQ")
        require(p[0] == 1 - h, "no-jump mass")
    return f0, f1


def threshold_proof(u):
    e_head = sum(F(1, math.factorial(k)) for k in range(6))
    e_tail = F(1, 720) / (1 - F(1, 7))
    require(e_head + e_tail == F(11743, 4320) < F(87, 32), "rational exponential upper")
    require(sum(F(1, math.factorial(k)) for k in range(4)) == F(8, 3), "strict e lower")
    require(87 ** 7 < 1600 * 32 ** 7 and 8 ** 8 > 1600 * 3 ** 8, "7 < log1600 < 8")
    K = 2 + 3 * F(1, 10) + F(5, 16) * F(1, 10) / F(1, 64)
    require(K == F(43, 10), "K with kappa = h")
    rare_lower, rare_upper, hoeffding_lower = F(43, 6400), F(559, 38400), F(43, 1600)
    require(F(1, 200) < rare_lower < rare_upper < hoeffding_lower < F(1, 10), "radii separation")
    require(F(43, 200) * F(3, 16) < F(1, 10), "Hoeffding cap inactive")
    return {
        "K": u.qtext(K), "log_1600_strict_interval": ["7", "8"],
        "rare_a_strict_interval": ["1/32", "13/192"],
        "rare_radius_strict_interval": [u.qtext(rare_lower), u.qtext(rare_upper)],
        "hoeffding_radius_strict_lower": u.qtext(hoeffding_lower),
        "r": "1/200", "r_strictly_below_rare_radius": True,
        "rare_radius_strictly_below_hoeffding_radius": True,
        "kappa_equals_h": True, "continuous_time_rate_conclusion": False,
        "log_exp_or_float_calls": 0,
    }


def true_intervals(data, f0, f1, bits, u):
    scale = 1 << bits
    out, moment_records = {}, {}
    for name, action in data["actions"].items():
        w, den = action["probability_numerators"], action["probability_denominator"]
        m0, v0 = u.exact_moments(f0, w, den)
        m1, v1 = u.exact_moments(f1, w, den)
        t0, t1 = 1 + 64 * v0, 1 + 64 * v1
        lo0, hi0 = u.sqrt_bounds(t0.numerator, t0.denominator, bits)
        lo1, hi1 = u.sqrt_bounds(t1.numerator, t1.denominator, bits)
        mean = 640 * (m1 - m0) * 3 * scale
        require(mean.denominator == 1, "exact true-mean scaling")
        out[name] = (mean.numerator - 3 * (hi1 - lo0), mean.numerator - 3 * (lo1 - hi0))
        moment_records[name] = {
            "old_mean": u.qtext(m0), "new_mean": u.qtext(m1),
            "old_variance": u.qtext(v0), "new_variance": u.qtext(v1),
            "true_increment_interval": u.interval_record(F(out[name][0], 640 * 3 * scale),
                                                         F(out[name][1], 640 * 3 * scale)),
        }
    return out, moment_records


def empirical_intervals(terms, n, bits, cache, u):
    dmean, v0, v1 = terms
    scale = 1 << bits
    require(scale % n == 0, "exact empirical-mean scaling")
    key = (v0, bits)
    if key not in cache:
        cache[key] = u.sqrt_bounds(400 * n * n + 64 * v0, 400 * n * n, bits)
    lo0, hi0 = cache[key]
    lo1, hi1 = u.sqrt_bounds(100 * n * n + 64 * v1, 100 * n * n, bits)
    mean = 32 * dmean * (scale // n)
    return mean - (hi1 - lo0), mean - (lo1 - hi0)


def classify(lo, hi, denominator):
    require(lo <= hi, "ordered error interval")
    if 200 * lo > denominator or 200 * hi < -denominator:
        return "bad"
    if 200 * lo >= -denominator and 200 * hi <= denominator:
        return "good"
    return "unresolved"


def independent_moment_checks(f0, f1, u):
    cases = [(128, 0, 0, 0), (0, 128, 0, 0), (0, 0, 128, 0), (0, 0, 0, 128),
             (125, 1, 1, 1), (32, 32, 32, 32), (1, 20, 100, 7), (72, 3, 24, 29)]
    for counts in cases:
        m0, v0 = u.exact_moments(f0, counts, 128)
        m1, v1 = u.exact_moments(f1, counts, 128)
        dmean, v0num, v1num = u.empirical_terms(counts, 128)
        require(F(dmean, 20 * 128) == m1 - m0, "independent mean formula")
        require(F(v0num, 400 * 128 ** 2) == v0, "independent old variance formula")
        require(F(v1num, 100 * 128 ** 2) == v1, "independent new variance formula")
    return {"exact_general_moment_comparisons": len(cases), "all_passed": True}


def enumerate_exact(data, f0, f1, u):
    n = data["contract"]["n_per_action"]
    precisions = data["contract"]["sqrt_precision_bits"]
    total_mass = 384 ** n
    truths, moment_records = {}, None
    for bits in precisions:
        truths[bits], moment_records = true_intervals(data, f0, f1, bits, u)
    cache = {}
    pow2, pow3, pow378 = ([base ** j for j in range(n + 1)] for base in (2, 3, 378))
    choose = [[math.comb(nn, k) for k in range(nn + 1)] for nn in range(n + 1)]
    stats = {
        name: {"mass": {key: 0 for key in ("bad", "good", "unresolved")},
               "vectors": {key: 0 for key in ("bad", "good", "unresolved")},
               "resolved_at_bits": {str(bits): 0 for bits in precisions},
               "unresolved_examples": []}
        for name in data["actions"]
    }
    vector_count = 0
    for c0 in range(n + 1):
        for c1 in range(n - c0 + 1):
            for c2 in range(n - c0 - c1 + 1):
                c3 = n - c0 - c1 - c2
                counts = (c0, c1, c2, c3)
                terms = u.empirical_terms(counts, n)
                labels = {}
                for bits in precisions:
                    lo, hi = empirical_intervals(terms, n, bits, cache, u)
                    den = 640 * 3 * (1 << bits)
                    for name in data["actions"]:
                        if name in labels:
                            continue
                        tlo, thi = truths[bits][name]
                        label = classify(3 * lo - thi, 3 * hi - tlo, den)
                        if label != "unresolved":
                            labels[name] = label
                            stats[name]["resolved_at_bits"][str(bits)] += 1
                    if len(labels) == len(stats):
                        break
                common = (choose[n][c0] * choose[n - c0][c1] * choose[n - c0 - c1][c2]
                          * pow378[c0] * pow2[c2])
                masses = {"A": common * pow3[c3], "B": common * pow3[c1]}
                for name, mass in masses.items():
                    label = labels.get(name, "unresolved")
                    stats[name]["mass"][label] += mass
                    stats[name]["vectors"][label] += 1
                    if label == "unresolved" and len(stats[name]["unresolved_examples"]) < 8:
                        stats[name]["unresolved_examples"].append(list(counts))
                vector_count += 1
    require(vector_count == math.comb(n + 3, 3) == 366145, "all count vectors visited")
    union_upper = F(0)
    unresolved_upper = F(0)
    records = {}
    for name, item in stats.items():
        require(sum(item["mass"].values()) == total_mass, "exact total probability mass")
        require(sum(item["vectors"].values()) == vector_count, "exact vector partition")
        upper = F(item["mass"]["bad"] + item["mass"]["unresolved"], total_mass)
        union_upper += upper
        unresolved_upper += F(item["mass"]["unresolved"], total_mass)
        records[name] = {
            "vectors": item["vectors"], "resolved_at_bits": item["resolved_at_bits"],
            "mass_numerators": {key: str(value) for key, value in item["mass"].items()},
            "common_mass_denominator": str(total_mass),
            "strict_r_tail_interval": u.interval_record(F(item["mass"]["bad"], total_mass), upper),
            "unresolved_examples": item["unresolved_examples"],
            "total_probability_mass_exactly_one": True,
        }
    union_upper = min(F(1), union_upper)
    return {
        "unique_count_vectors": vector_count,
        "action_count_classifications": vector_count * len(stats),
        "per_action": records, "true_moments": moment_records,
        "rare_radius_tail_upper_via_stricter_r": u.probability_record(union_upper),
        "unresolved_union_mass_upper": u.probability_record(min(F(1), unresolved_upper)),
        "fixed_instance_coverage_check_passed": union_upper <= F(data["contract"]["alpha"]),
        "row_batch_independence_required_for_union_bound": False,
        "original_radius_tail_is_exactly_computed": False,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--utility", type=Path, required=True)
    parser.add_argument("--freeze", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    data = json.loads(args.input.read_text())
    freeze = json.loads(args.freeze.read_text())
    require(identity(args.input) == freeze["input"], "pre-execution input identity")
    require(identity(Path(__file__)) == freeze["verifier"], "pre-execution verifier identity")
    u, utility_identity = load_utilities(args.utility, data["frozen_math_utilities"])
    require(utility_identity == freeze["utility"], "pre-execution utility identity")
    require(not args.output.exists(), "new output directory required")
    started = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    wall0, cpu0 = time.perf_counter_ns(), time.process_time_ns()
    f0, f1 = validate_input(data)
    proof = threshold_proof(u)
    moments = independent_moment_checks(f0, f1, u)
    enumeration = enumerate_exact(data, f0, f1, u)
    wall_ns, cpu_ns = time.perf_counter_ns() - wall0, time.process_time_ns() - cpu0
    result = {
        "schema": "hepta.paired-rare-transition.exact-result.v1",
        "new_execution": True, "original_laws_preserved": True,
        "frozen_input_identity": identity(args.input), "verifier_identity": identity(Path(__file__)),
        "utility_identity": utility_identity, "threshold_proof": proof,
        "independent_moment_checks": moments, "enumeration": enumeration,
        "scientific_arithmetic": {"integers": True, "fractions": True,
            "outward_isqrt_intervals": True, "sqrt_calls": u.SQRT_CALLS,
            "floating_point_probability_or_classification": False},
        "execution_counts": {"finite_enumeration_runs": 1, "unique_count_vectors": 366145,
            "action_count_classifications": 732290, "random_sampling_runs": 0,
            "model_training_runs": 0, "native_calls": 0, "HIA_calls": 0,
            "production_adoptions": 0},
        "limits": ["Fixed four-state complete terminal tables, two actual physical laws.",
            "Exact union upper bound via a stricter rational threshold, not the exact theoretical-radius tail.",
            "No policy improvement, natural-input learning, production adoption or general RSI claim.",
            "kappa equals h in this fixed instance; no continuous-time rate is concluded.",
            "This is a new execution; the imported utility does not execute its old experiment."],
    }
    result_text = json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    receipt = {
        "schema": "hepta.paired-rare-transition.run-receipt.v1", "started_utc": started,
        "wall_elapsed_ns": wall_ns, "cpu_elapsed_ns": cpu_ns,
        "python": sys.version, "platform": platform.platform(), "argv": sys.argv,
        "pid": os.getpid(), "input": identity(args.input), "verifier": identity(Path(__file__)),
        "utility": utility_identity, "freeze": identity(args.freeze),
        "result_sha256": hashlib.sha256(result_text.encode()).hexdigest(),
        "result_bytes": len(result_text.encode()), "checks_completed": True,
        "fixed_instance_coverage_check_passed": enumeration["fixed_instance_coverage_check_passed"],
        "host_note": "Actual local Python process; elapsed wall and CPU metadata use clocks.",
    }
    args.output.mkdir(parents=True)
    u.write_new_atomic(args.output / "RESULT.json", result_text)
    u.write_new_atomic(args.output / "RUN_RECEIPT.json",
                       json.dumps(receipt, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"execution_completed": True,
        "coverage_check_passed": enumeration["fixed_instance_coverage_check_passed"],
        "wall_elapsed_ns": wall_ns, "cpu_elapsed_ns": cpu_ns,
        "rare_radius_tail_upper_via_stricter_r": enumeration["rare_radius_tail_upper_via_stricter_r"],
        "unresolved_union_mass_upper": enumeration["unresolved_union_mass_upper"],
        "result_sha256": receipt["result_sha256"], "execution_counts": result["execution_counts"]},
        sort_keys=True))


if __name__ == "__main__":
    main()
