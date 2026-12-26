"""Fixed pure qualification draft. Importing this file does not run it.

A later frozen executor must supply durable retain(tag, data), deadlines and
complete source/environment identities. This draft has no bank/model runner.
"""
from dataclasses import replace
from fractions import Fraction as Q
from itertools import product
import math

from text_replace_distance import ASCII, replacement_table
from text_replace_cohort import Row, admit_rows, prepare_scores
from text_replace_proposal import choose_moments, propose
from text_replace_head_plan import constant_head_plan


def _full_matrix(source, target):
    """Independent ordinary two-dimensional edit grid; no split formula."""
    grid = [[0] * (len(target) + 1) for _ in range(len(source) + 1)]
    for i in range(len(source) + 1):
        grid[i][0] = i
    for k in range(len(target) + 1):
        grid[0][k] = k
    for i in range(1, len(source) + 1):
        for k in range(1, len(target) + 1):
            grid[i][k] = min(grid[i - 1][k] + 1, grid[i][k - 1] + 1,
                             grid[i - 1][k - 1] +
                             int(source[i - 1] != target[k - 1]))
    return {"source": source, "target": target,
            "matrix": tuple(tuple(row) for row in grid),
            "distance": grid[-1][-1], "cells": len(source) * len(target)}


def run(retain):
    if not callable(retain):
        raise TypeError("A synchronous complete-retention callback is required")
    stats = {"distance_returns": 0, "reference_returns": 0,
             "exp_returns": 0, "fsum_returns": 0,
             "refusals": 0, "expected_sink_failures": 0}
    groups = []

    def keep(tag, data):
        if tag == "levenshtein_return":
            stats["distance_returns"] += 1
        if tag == "primitive_return":
            stats[data["role"] + "_returns"] += 1
        retain("nested." + tag, data)

    def call(name, operation, kind=None):
        retain("call_intent", {"name": name, "kind": kind})
        try:
            value = operation()
        except Exception as exc:
            retain("call_exception", {"name": name,
                    "exception_type": type(exc).__name__, "message": str(exc)})
            raise
        if kind is not None:
            stats[kind + "_returns"] += 1
        retain("call_return", {"name": name, "kind": kind, "value": value})
        return value

    def check(name, passed, details):
        retain("check", {"name": name, "passed": bool(passed), "details": details})
        if not passed:
            raise AssertionError(name)

    def reference(name, source, target):
        return call(name, lambda: _full_matrix(source, target), "reference")

    def refused(name, operation, expected):
        retain("refusal_intent", {"name": name, "expected": expected.__name__})
        try:
            value = operation()
        except Exception as exc:
            retain("refusal_exception", {"name": name,
                    "exception_type": type(exc).__name__, "message": str(exc)})
            check(name, type(exc) is expected, {"actual": type(exc).__name__})
            stats["refusals"] += 1
        else:
            retain("unexpected_refusal_return", {"name": name, "value": value})
            raise AssertionError("Expected refusal: " + name)

    # G01: 34 (source,position) pairs times15 targets, three byte replacements.
    alphabet = (33, 65)
    targets = tuple(bytes(word) for length in range(4)
                    for word in product(alphabet, repeat=length))
    contexts = comparisons = 0
    for length in (1, 2, 3):
        for word in product(alphabet, repeat=length):
            source = bytes(word)
            for position in range(length):
                for target in targets:
                    case = "G01." + str(contexts)
                    table = call(case + ".table",
                                 lambda: replacement_table(source, target, position),
                                 "distance")
                    old_ref = None
                    for byte in (33, 65, 66):
                        edited = source[:position] + bytes((byte,)) + source[position + 1:]
                        result = reference(case + ".byte" + str(byte), edited, target)
                        check(case + ".distance" + str(byte),
                              table["distances"][byte - 33] == result["distance"],
                              {"table": table["distances"][byte - 33],
                               "reference": result["distance"]})
                        if byte == source[position]:
                            old_ref = result["distance"]
                        comparisons += 1
                    check(case + ".incumbent",
                          table["incumbent_distance"] == old_ref,
                          {"table": table["incumbent_distance"], "reference": old_ref})
                    check(case + ".work",
                          table["work"]["dp_cells"] == (len(source) - 1) * len(target),
                          table["work"])
                    contexts += 1
    check("G01.counts", (contexts, comparisons) == (510, 1530),
          {"contexts": contexts, "comparisons": comparisons})
    groups.append({"name": "G01_exhaustive_small_grid", "passed": True,
                   "contexts": contexts, "comparisons": comparisons})

    boundaries = ((b"A", b"", 0), (b"ABA", b"AAA", 0),
                  (b"ABA", b"ABABA", 2), (b"\xc3\xa9A", b"\xc3\xa9", 2))
    comparisons = 0
    for index, (source, target, position) in enumerate(boundaries):
        name = "G02." + str(index)
        table = call(name + ".table", lambda: replacement_table(source, target, position),
                     "distance")
        for byte in ASCII:
            edited = source[:position] + bytes((byte,)) + source[position + 1:]
            result = reference(name + ".byte" + str(byte), edited, target)
            check(name + ".distance" + str(byte),
                  table["distances"][byte - 33] == result["distance"],
                  {"table": table["distances"][byte - 33],
                   "reference": result["distance"]})
            comparisons += 1
    check("G02.counts", comparisons == 376, {"comparisons": comparisons})
    groups.append({"name": "G02_boundaries_all94", "passed": True,
                   "contexts": 4, "comparisons": comparisons})

    # G03 is synthetic, including multibyte hidden TARGET characters. It is not
    # a recovered natural bank, an authenticated owner, or an actual codec run.
    target_texts = ("ABCD", "AECD", "AZCF", "A\u00e9CD",
                    "A\u4e2dC?", "A!C!", "A~C~", "AACB")
    others = ((Q(1),) * 3, (Q(1, 2), Q(3, 4), Q(7, 8)),
              (Q(1, 4), Q(1, 2), Q(3, 4)), (Q(9, 10),) * 3,
              (Q(1, 2),) * 3, (Q(1),) * 3,
              (Q(3, 4),) * 3, (Q(1, 3), Q(2, 3), Q(1)))
    rows = []
    for index, text in enumerate(target_texts):
        target = text.encode("utf-8")
        result = reference("G03.baseline" + str(index), b"A!C?", target)
        q = 1 - Q(result["distance"], max(4, len(target)))
        rows.append(Row(b"A_C_", b"A!C?", target, q, others[index], Q(1, 64)))
    rows = tuple(rows)
    result = call("G03.proposal",
                  lambda: propose(rows, 1, exp=math.exp, fsum=math.fsum, retain=keep))
    exact = result["exact_cohort"]
    check("G03.complete_menu",
          tuple(s["code"] for s in exact["scores"]) == (None, *ASCII),
          {"codes": tuple(s["code"] for s in exact["scores"])})
    comparisons = 0
    for score in exact["scores"]:
        for index, (row, returned) in enumerate(zip(rows, score["exact_rows"])):
            code = score["code"]
            payload = (row.current if code is None else
                       row.current[:1] + bytes((code,)) + row.current[2:])
            ref = reference("G03." + str(score["ordinal"]) + "." + str(index),
                            payload, row.target)
            q = 1 - Q(ref["distance"], max(1, len(payload), len(row.target)))
            qualities = (q, *row.other_q)
            joint = sum(qualities, Q()) / 8 + min(qualities) / 2
            check("G03.exact_row", (
                returned["text_payload"] == payload and
                returned["text_distance"] == ref["distance"] and
                returned["text_q"] == q and returned["other_q"] == row.other_q and
                returned["joint"] == joint and returned["fee"] == row.fee and
                returned["net"] == joint - row.fee and
                returned["exp_argument_exact"] == -4 * (joint - row.fee)),
                {"ordinal": score["ordinal"], "row": index,
                 "expected_joint": joint, "expected_q": q})
            comparisons += 1
    selected = 0
    for index in range(1, 95):
        if result["f64_scores"][index]["moment"] < result["f64_scores"][selected]["moment"]:
            selected = index
    check("G03.selection", result["selected_ordinal"] == selected,
          {"expected": selected, "returned": result["selected_ordinal"]})
    check("G03.counts", comparisons == 760 and
          result["primitive_counts"] == {"exp_attempts": 760, "exp_returns": 760,
                                         "fsum_attempts": 95, "fsum_returns": 95},
          {"comparisons": comparisons, "counts": result["primitive_counts"]})
    groups.append({"name": "G03_full8_exact_and_f64_proposal", "passed": True,
                   "candidate_rows": comparisons, "real_bank_rows": 0})

    ties = ((1.0,) * 95,
            (1.0, 0.5, 0.5) + (1.0,) * 92,
            (1.0, 1.0, 0.25) + (1.0,) * 91 + (0.25,))
    for index, (moments, expected) in enumerate(zip(ties, (0, 1, 2))):
        value = call("G04." + str(index), lambda: choose_moments(moments))
        check("G04.tie", value == expected,
              {"index": index, "value": value, "expected": expected})
    groups.append({"name": "G04_incumbent_then_ascii_ties", "passed": True,
                   "cases": 3, "exp_calls": 0})

    for position, code in ((1, 33), (62, 126)):
        value = call("G05." + str(code), lambda: constant_head_plan(position, code))
        check("G05.plan", len(value["rows"]) == 94 and
              value["planned_parameter_words"] == 1598 and
              all(row["weight16"] == (0.0,) * 16 and
                  row["bias"] == (4.0 if row["ascii"] == code else -4.0) and
                  row["flattened_output_row"] == position * 257 + row["ascii"]
                  for row in value["rows"]),
              {"position": position, "code": code,
               "words": value["planned_parameter_words"]})
    groups.append({"name": "G05_constant_head_descriptors", "passed": True,
                   "cases": 2, "actual_head_calls": 0})

    def replace_first(**changes):
        return (replace(rows[0], **changes), *rows[1:])

    refusals = (
        ("K_empty", lambda: replacement_table(b"", b"", 0), ValueError),
        ("K_bool", lambda: replacement_table(b"A", b"A", True), ValueError),
        ("K_negative", lambda: replacement_table(b"A", b"A", -1), ValueError),
        ("K_end", lambda: replacement_table(b"A", b"A", 1), ValueError),
        ("K_type", lambda: replacement_table(bytearray(b"A"), b"A", 0), TypeError),
        ("K_source_cap", lambda: replacement_table(b"A" * 64, b"A", 0), ValueError),
        ("K_target_cap", lambda: replacement_table(b"A", b"A" * 64, 0), ValueError),
        ("C_count", lambda: admit_rows(rows[:-1], 1), ValueError),
        ("C_visible_position", lambda: admit_rows(rows, 0), ValueError),
        ("C_visible_changed",
         lambda: admit_rows(replace_first(current=b"B!C?"), 1), ValueError),
        ("C_non_ascii_missing",
         lambda: admit_rows(replace_first(current=b"A C?"), 1), ValueError),
        ("C_corruption",
         lambda: admit_rows(replace_first(target=b"BBCD"), 1), ValueError),
        ("C_old_quality", lambda: prepare_scores(replace_first(text_q=Q(0)), 1,
                                                 retain=keep), ValueError),
        ("C_fraction_type", lambda: admit_rows(replace_first(text_q=0.5), 1), TypeError),
        ("C_fraction_bits",
         lambda: admit_rows(replace_first(fee=Q(1, 1 << 256)), 1), ValueError),
        ("C_fee_range", lambda: admit_rows(replace_first(fee=Q(2)), 1), ValueError),
        ("H_ascii", lambda: constant_head_plan(1, 127), ValueError),
        ("H_position", lambda: constant_head_plan(63, 33), ValueError),
        ("S_count", lambda: choose_moments((1.0,) * 94), ValueError),
        ("S_nonpositive", lambda: choose_moments((0.0,) + (1.0,) * 94), ValueError),
    )
    for name, operation, expected in refusals:
        refused("G06." + name, operation, expected)
    check("G06.counts", stats["refusals"] == 20, {"refusals": stats["refusals"]})
    groups.append({"name": "G06_contract_refusals", "passed": True, "cases": 20})

    seen = []
    def fail_after_one_return(tag, data):
        keep(tag, data)
        seen.append(tag)
        if tag == "levenshtein_return":
            raise OSError("fixed synthetic sink failure after complete return record")

    retain("sink_failure_intent", {"case": "G07", "phase": "first_table_return"})
    try:
        value = prepare_scores(rows, 1, retain=fail_after_one_return)
    except OSError as exc:
        retain("sink_failure_observed", {"exception_type": type(exc).__name__,
                "message": str(exc), "seen_tags": tuple(seen)})
        check("G07.prefix", seen.count("levenshtein_return") == 1 and
              "exact_candidate_return" not in seen and
              "exact_cohort_return" not in seen, {"seen_tags": tuple(seen)})
        stats["expected_sink_failures"] += 1
    else:
        retain("unexpected_sink_failure_return", value)
        raise AssertionError("Expected sink exception")
    groups.append({"name": "G07_return_prefix_failure", "passed": True,
                   "cases": 1, "durable_filesystem_fault_test": False})

    expected_stats = {"distance_returns": 524, "reference_returns": 2674,
                      "exp_returns": 760, "fsum_returns": 95,
                      "refusals": 20, "expected_sink_failures": 1}
    check("all_fixed_counts", stats == expected_stats,
          {"actual": dict(stats), "expected": expected_stats})
    result = {
        "schema": "natural400.fixed-text-coordinate.pure-qualification.v1",
        "status": "passed", "groups": tuple(groups), "counts": dict(stats),
        "exhaustive_distance_comparisons": 1530,
        "boundary_distance_comparisons": 376, "cohort_exact_comparisons": 760,
        "model_calls": 0, "codec_calls": 0, "bank_reads": 0,
        "real_generation_or_owner_validation": False,
        "real_position_selected": False, "old37_repeated": False,
        "continuous_exp_accuracy_or_real_argmin_proved": False,
    }
    retain("qualification_return", result)
    return result
