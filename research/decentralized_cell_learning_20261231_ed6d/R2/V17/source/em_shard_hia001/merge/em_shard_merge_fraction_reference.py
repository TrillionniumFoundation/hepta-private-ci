"""Independent exact Fraction oracle; primary results must be sealed first."""
from fractions import Fraction
import hashlib
import json
import re
import time
import traceback

PLAN_BYTES = 29479
PLAN_SHA256 = "0d64e44d2075216b5530bb85b12c9c0ddd4ba43382d3a4ad6faa47f36e141e2c"
Q, R, M = 1048576, 65536, 1048576
H_BOX = (Fraction(1, 64), Fraction(31, 64))
P_BOX = (Fraction(33, 64), Fraction(63, 64))
_USED = False


def need(condition, message):
    if not condition:
        raise ValueError(message)


def nearest_grid(point, denominator):
    """Compare exact distances to neighboring grid points; ties choose up."""
    need(isinstance(point, Fraction) and point >= 0, "nonnegative rational")
    scaled = point * denominator
    floor = scaled.numerator // scaled.denominator
    ceiling = -((-scaled.numerator) // scaled.denominator)
    return min(set((floor, ceiling)),
               key=lambda value: (abs(Fraction(value, denominator) - point), -value))


def decode_case(case, counts):
    need(isinstance(case, dict) and len(case["words"]) == 36, "36 literal words")
    words = []
    for text in case["words"]:
        need(isinstance(text, str)
             and re.fullmatch(r"0|-?[1-9][0-9]*", text) is not None,
             "canonical decimal word")
        value = int(text)
        need(-(1 << 63) <= value < (1 << 63), "signed i64 word")
        words.append(value)
        counts["decoded_words"] += 1
    return words


def rejected(status, stage):
    return {"status": status, "pure_output": [status] + [0] * 9,
            "native_output_written": False, "stage": stage}


def evaluate_numeric(case, counts):
    counts["numeric_entries"] += 1
    w = decode_case(case, counts)
    version, size, old_h, old_p = w[:4]
    slots = [tuple(w[4 + 4 * i:8 + 4 * i]) for i in range(8)]
    if version != 1:
        return rejected(10, "version")
    if not 0 <= size <= 8:
        return rejected(11, "cell count")
    if not 1024 <= old_h <= 31744 or not 33792 <= old_p <= 64512:
        return rejected(12, "old parameter box")
    # Separate full-buffer rounds in the frozen precedence.
    for _, _, transitions, observations in slots:
        counts["domain_slot_checks"] += 1
        if not (0 <= transitions <= M and 0 <= observations <= M):
            return rejected(13, "individual count domain")
    for index, row in enumerate(slots):
        counts["inactive_slot_checks"] += 1
        if index >= size and row != (0, 0, 0, 0):
            return rejected(14, "inactive nonzero slot")
    for _, _, transitions, observations in slots:
        counts["shape_slot_checks"] += 1
        if ((observations == 0 and transitions != 0)
                or (observations > 0 and transitions >= observations)):
            return rejected(15, "complete episode shape")
    for flips, matches, transitions, observations in slots:
        counts["statistic_slot_checks"] += 1
        if not (0 <= flips <= Q * transitions and 0 <= matches <= Q * observations):
            return rejected(16, "quantized statistic domain")
    f = c = t = o = k_t = k_o = 0
    for index, (flips, matches, transitions, observations) in enumerate(slots):
        counts["capacity_slot_checks"] += 1
        if observations > M - o:
            return rejected(20 + index, "capacity slot " + str(index))
        f, c, t, o = f + flips, c + matches, t + transitions, o + observations
        k_t += int(transitions > 0)
        k_o += int(observations > 0)
    if o == 0:
        return rejected(1, "empty valid input/noop")
    # Independent route: exact means -> continuous box optimum -> distance
    # comparison on the Q16 grid; no primary integer rounding expression.
    h_star = (min(H_BOX[1], max(H_BOX[0], Fraction(f, Q * t)))
              if t else Fraction(old_h, R))
    p_star = min(P_BOX[1], max(P_BOX[0], Fraction(c, Q * o)))
    h_raw, p_raw = nearest_grid(h_star, R), nearest_grid(p_star, R)
    counts["nearest_parameter_calls"] += 2
    need(abs(Fraction(h_raw, R) - h_star) <= Fraction(1, 2 * R)
         and abs(Fraction(p_raw, R) - p_star) <= Fraction(1, 2 * R),
         "nearest-grid error")
    need(0 <= f <= 1 << 40 and 0 <= c <= 1 << 40 and 0 <= t <= o <= M,
         "successful aggregate bounds")
    return {"status": 0,
            "pure_output": [0, h_raw, p_raw, f, c, t, o, k_t, k_o, 2 * Q],
            "native_output_written": True, "stage": "accepted arithmetic proposal",
            "continuous_box_point_for_quantized_statistics": [str(h_star), str(p_star)],
            "source_quantization_error_upper": [str(Fraction(k_t, 2 * Q)),
                                                str(Fraction(k_o, 2 * Q))],
            "statistical_E_step_error_included": False,
            "stale_posterior_error_included": False, "production_adoption": False}


def literal_statistics_checks(case, row, counts):
    if "source_exact_counts" not in case:
        return None
    need(row["status"] == 0, "literal source requires arithmetic success")
    entries, words = case["source_exact_counts"], [int(x) for x in case["words"]]
    need(len(entries) == words[1], "one exact source record per original cell")
    exact_f, exact_c, checks = Fraction(0), Fraction(0), []
    for index, entry in enumerate(entries):
        f, c = Fraction(entry["F"]), Fraction(entry["C"])
        q_f, q_c, t, o = words[4 + 4 * index:8 + 4 * index]
        need(0 <= f <= t and 0 <= c <= o, "literal exact count domain")
        target_f, target_c = nearest_grid(f, Q), nearest_grid(c, Q)
        counts["nearest_statistic_calls"] += 2
        need((q_f, q_c) == (target_f, target_c), "literal nearest Q20 differs")
        exact_f, exact_c = exact_f + f, exact_c + c
        checks.append({"index": index, "exact_F": str(f), "exact_C": str(c),
                       "nearest_Fq": str(target_f), "nearest_Cq": str(target_c)})
    out = row["pure_output"]
    f_error, c_error = Fraction(out[3], Q) - exact_f, Fraction(out[4], Q) - exact_c
    need(abs(f_error) <= Fraction(out[7], 2 * Q)
         and abs(c_error) <= Fraction(out[8], 2 * Q), "aggregate quantization budget")
    return {"cells": checks, "total_exact_F": str(exact_f), "total_exact_C": str(exact_c),
            "signed_F_error": str(f_error), "signed_C_error": str(c_error),
            "original_posterior_recomputed": False}


def run_frozen_reference(raw_plan):
    global _USED
    need(not _USED, "reference entry already consumed")
    _USED = True
    need(isinstance(raw_plan, bytes) and len(raw_plan) == PLAN_BYTES
         and hashlib.sha256(raw_plan).hexdigest() == PLAN_SHA256, "frozen literal plan")
    start_wall, start_cpu = time.monotonic_ns(), time.process_time_ns()
    plan = json.loads(raw_plan)
    need(len(plan["numeric_cases"]) == 44 and len(plan["abi_cases"]) == 8
         and len(plan["relations"]) == 5, "fixed roster")
    counts = {name: 0 for name in
              ("numeric_entries", "decoded_words", "domain_slot_checks",
               "inactive_slot_checks", "shape_slot_checks", "statistic_slot_checks",
               "capacity_slot_checks", "nearest_parameter_calls", "nearest_statistic_calls")}
    report = {"schema": "hepta.em-shard-merge.independent-fraction-reference.v1",
              "accepted": False, "plan_sha256": PLAN_SHA256,
              "numeric_cases": [], "relations": [], "primary_source_read": False,
              "HIA_calls": 0, "native_calls": 0, "observations_generated": 0,
              "posterior_computations": 0, "production_adoptions": 0}
    try:
        by_id = {}
        for case in plan["numeric_cases"]:
            need(case["id"] not in by_id, "unique case id")
            item = {"id": case["id"], **evaluate_numeric(case, counts)}
            item["literal_statistics_reference"] = literal_statistics_checks(case, item, counts)
            report["numeric_cases"].append(item)
            by_id[item["id"]] = item
        for relation in plan["relations"]:
            left, right = (by_id[key] for key in relation["cases"])
            a, b = left["pure_output"], right["pure_output"]
            need(left["status"] == 0 and right["status"] == 0, "valid relation inputs")
            kind = relation["kind"]
            if kind in ("central_vs_split_fixed_integer_aggregate", "permutation"):
                passed = all(a[i] == b[i] for i in relation["equal_output_indices"])
                if kind == "central_vs_split_fixed_integer_aggregate":
                    passed = passed and a[7] == 1 and b[7] == 2 and a[8] == 1 and b[8] == 2
            elif kind == "h_tie_vs_one_unit_below":
                passed = a[1] == b[1] + 1 and a[2] == b[2]
            elif kind == "p_tie_vs_one_unit_below":
                passed = a[2] == b[2] + 1 and a[1] == b[1]
            elif kind == "repartition_and_requantization_not_integer_associativity":
                passed = (a[3] != b[3] and a[1:3] == b[1:3]
                          and a[7:9] == [3, 3] and b[7:9] == [1, 1]
                          and left["literal_statistics_reference"]["total_exact_F"]
                          == right["literal_statistics_reference"]["total_exact_F"]
                          and left["literal_statistics_reference"]["total_exact_C"]
                          == right["literal_statistics_reference"]["total_exact_C"])
            else:
                raise ValueError("unknown frozen relation")
            report["relations"].append({"id": relation["id"], "kind": kind,
                                        "passed": passed, "left": a, "right": b})
            need(passed, "declared algebraic relation failed")
        need(counts["numeric_entries"] == 44 and counts["decoded_words"] == 1584,
             "exact finite work count")
        report["accepted"] = True
    except BaseException as error:
        report["error"] = {"type": type(error).__name__, "message": str(error),
                           "traceback": traceback.format_exc()}
    report["actual_work"] = dict(counts)
    report["wall_ns_before_return"] = time.monotonic_ns() - start_wall
    report["process_cpu_ns_before_return"] = time.process_time_ns() - start_cpu
    report["ABI_scope"] = ("Numeric oracle only. Eight pointer/extent/capacity cases require "
                           "actual wrapper execution and allocation/sentinel readback; "
                           "this reference does not simulate borrowed-memory safety.")
    return report
