"""Seven small fixed source-only cases; only synthetic eight-row fixtures.

The frozen caller must bind score_call to the exact evaluate_code via its
return-retaining Meter, and select_call to the exact select_completed likewise.
Primitive exp/fsum wrappers, actual limits and finalization belong to that
caller. These cases read no bank, model, codec, original training or evaluation.
"""
from dataclasses import replace
from fractions import Fraction as Q
import constant_image_proposal as proposal

D = 3072 * 255 * 255
PIXEL = 792

def _row(old, target, *, missing=True, others=(Q(1), Q(1), Q(1)), fee=Q()):
    return proposal.Row(Q(1) - Q((old-target)**2, D), others,
                        old, target, missing, fee)

def _full_sse_reference(row, code):
    actual = [0] * 3072
    target = [0] * 3072
    actual[PIXEL], target[PIXEL] = row.old_code, row.target_code
    if code is not None and row.missing:
        actual[PIXEL] = code
    sse = sum((a-b)**2 for a, b in zip(actual, target))
    qi = Q(1) - Q(sse, D)
    a = min(row.other_q)
    # Independent piecewise form of sum(q)/8 + min(q)/2.
    fixed = sum(row.other_q, Q()) / 8
    joint = fixed + (5*qi/8 if qi <= a else qi/8+a/2)
    return qi, joint, joint-row.fee

def qualify(*, score_call, select_call, retain, check):
    counts = {"score_requested": 0, "score_returned": 0,
              "selection_requested": 0, "selection_returned": 0,
              "expected_refusals": 0, "cases_returned": 0}
    case_rows = []

    def score(rows, code):
        check()
        counts["score_requested"] += 1
        value = score_call(rows, code)
        counts["score_returned"] += 1
        return value

    def select(table):
        check()
        counts["selection_requested"] += 1
        value = select_call(table)
        counts["selection_returned"] += 1
        return value

    def finish(name, evidence, predicate):
        row = {"name": name, "evidence": evidence, "counts": dict(counts)}
        retain("CASE_RETURN_BEFORE_ASSERT", row)
        if not predicate():
            raise AssertionError(name)
        counts["cases_returned"] += 1
        case_rows.append({"name": name, "passed": True})

    def refusal(name, function, expected_message):
        check()
        try:
            unexpected = function()
        except (TypeError, ValueError) as exc:
            evidence = {"type": type(exc).__name__, "message": str(exc)}
            counts["expected_refusals"] += 1
            finish(name, evidence, lambda: str(exc) == expected_message)
        else:
            finish(name, {"unexpected_return": unexpected}, lambda: False)

    check()
    old = (0, 17, 31, 127, 128, 200, 254, 255)
    target = (0, 31, 127, 255, 128, 7, 225, 19)
    other = (Q(1), Q(1)-Q(1, 6144), Q(1))
    rows = tuple(_row(old[i], target[i], missing=(i % 2 == 0),
                      others=other, fee=Q(i, 1 << 16)) for i in range(8))
    scored = tuple(score(rows, code) for code in (None, 0, 255))
    refs = tuple(tuple(_full_sse_reference(row, code) for row in rows)
                 for code in (None, 0, 255))
    comparisons = []
    for result, reference in zip(scored, refs):
        for got, want in zip(result["exact_rows"], reference):
            comparisons.append((got["image_q"], got["joint"], got["net"]) == want)
    pivot = other[1]
    pivot_sides = (scored[1]["exact_rows"][0]["image_q"] > pivot,
                   scored[2]["exact_rows"][0]["image_q"] < pivot)
    finish("P01_full3072_SSE_masks_endpoints_and_min_switch",
           {"reference": refs, "comparisons": tuple(comparisons),
            "pivot_sides": pivot_sides},
           lambda: len(comparisons) == 24 and all(comparisons) and all(pivot_sides))

    check()
    separated_targets = (32,)*4 + (224,)*4
    separated = tuple(_row(y, y) for y in separated_targets)
    table = tuple(score(separated, code) for code in (None, *range(256)))
    chosen = select(table)
    chosen_score = table[chosen["chosen_score_index"]]
    finish("P02_global_constant_subclass_can_lose_to_incumbent",
           {"selection": chosen, "incumbent_moment": table[0]["moment"],
            "candidate_moment": chosen_score["moment"]},
           lambda: chosen["selected_code"] == 128
             and chosen_score["moment"] > table[0]["moment"]
             and not chosen["saved_F64_moment_strictly_lower"]
             and chosen["status"] == "unadopted_proposal"
             and not chosen["hard_generation_or_acceptance_performed"])

    check()
    adjacent_targets = (127,)*4 + (128,)*4
    adjacent = tuple(_row(y, y) for y in adjacent_targets)
    tie_table = tuple(score(adjacent, code) for code in (None, *range(256)))
    tie = select(tie_table)
    finish("P03_equal_adjacent_minima_choose_lower_code",
           {"selection": tie, "moment127": tie_table[128]["moment"],
            "moment128": tie_table[129]["moment"]},
           lambda: tie["selected_code"] == 127
             and tie_table[128]["moment"] == tie_table[129]["moment"])

    refusal("R01_no_seven_row_substitute", lambda: score(rows[:7], None),
            "Exactly eight ordered rows")
    refusal("R02_bool_is_not_integer_code", lambda: score(rows, True),
            "None is incumbent; otherwise integer code0..255")
    inconsistent = (replace(rows[0], image_q=Q(1)-Q(1, 2*D)), *rows[1:])
    refusal("R03_noninteger_full_SSE", lambda: score(inconsistent, None),
            "Image quality and this coordinate must have integer SSE")
    refusal("R04_no_partial_candidate_table", lambda: select(tie_table[:256]),
            "Incumbent then all256 code scores are required")

    expected = {"score_requested": 520, "score_returned": 517,
                "selection_requested": 3, "selection_returned": 2,
                "expected_refusals": 4, "cases_returned": 7}
    result = {"schema": "natural400.constant-image-code.qualification.v1",
              "status": "passed", "cases": tuple(case_rows),
              "counts": dict(counts), "expected_counts": expected,
              "expected_actual_exp_returns": 4136,
              "expected_actual_fsum_returns": 517,
              "reference_full_image_integer_square_terms": 73728,
              "bank_reads": 0, "models": 0, "codecs": 0,
              "actual_hard_acceptance": 0,
              "scope": "Synthetic eight-row fixtures, not current bank evidence"}
    retain("COMPLETE_MATRIX_BEFORE_ASSERT", result)
    if counts != expected:
        raise AssertionError("Fixed constant-image proposal matrix counts")
    return result
