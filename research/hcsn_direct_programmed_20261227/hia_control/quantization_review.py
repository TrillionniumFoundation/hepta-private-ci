#!/usr/bin/env python3
"""Exact arithmetic certificate for frozen H3 Q32 coefficients / Q30 beliefs.

Read the frozen binary64 alpha array directly. Prove the winner on every
integer input by checking affine differences at interval endpoints. This
does not execute, inspect, or certify compiled HIA machine instructions.
Default --check recomputes both review artifacts without writing anything.
"""

import argparse
import hashlib
import json
from fractions import Fraction as F
from pathlib import Path

import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SOURCE = HERE.parent / "finite_control_qualification/base/parameters.npz"
S, T = 1 << 30, 1 << 32


def require(condition, message):
    if not condition:
        raise ValueError(message)


def rational(value):
    value = F(value)
    return {"numerator": str(value.numerator),
            "denominator": str(value.denominator), "approx": float(value)}


def value(row, p):
    return row[0] * (1 - p) + row[1] * p


def envelope(rows):
    """Construct the exact upper envelope, independently of expected ranges."""
    lines = sorted((row[1] - row[0], row[0], i)
                   for i, row in enumerate(rows))
    distinct = []
    for line in lines:
        if distinct and line[0] == distinct[-1][0]:
            old = distinct[-1]
            if (line[1], -line[2]) > (old[1], -old[2]):
                distinct[-1] = line
        else:
            distinct.append(line)
    hull = []
    for slope, intercept, index in distinct:
        start = None
        while hull:
            previous = hull[-1]
            start = (previous[1] - intercept) / (slope - previous[0])
            if previous[3] is None or start > previous[3]:
                break
            hull.pop()
        if not hull:
            start = None
        hull.append((slope, intercept, index, start))
    result = []
    for n, line in enumerate(hull):
        lo = max(F(0), line[3]) if line[3] is not None else F(0)
        hi = min(F(1), hull[n + 1][3]) if n + 1 < len(hull) else F(1)
        if lo < hi:
            result.append((lo, hi, line[2]))
    return result


def certify(rows, segments):
    """Strict endpoint gaps certify each unique winner on the whole grid."""
    intervals, boundaries, all_gaps = [], [], []
    continuous_checks = integer_checks = 0
    for n, (lo, hi, winner) in enumerate(segments):
        for p in (lo, hi):
            for other in range(len(rows)):
                if other != winner:
                    require(value(rows[winner], p) >= value(rows[other], p),
                            "continuous envelope endpoint inequality failed")
                    continuous_checks += 1
        if n:
            require((lo * S).denominator != 1,
                    "an envelope boundary lies on the integer grid")
            tied = [i for i, row in enumerate(rows)
                    if value(row, lo) == value(rows[winner], lo)]
            require(tied == sorted([segments[n - 1][2], winner]),
                    "unexpected continuous-boundary top tie")
            boundaries.append({"p": rational(lo), "R_coordinate": rational(lo * S),
                               "tied_policies": tied,
                               "earliest_exact_boundary_policy": min(tied)})
        start = 0 if lo == 0 else (lo * S).numerator // (lo * S).denominator + 1
        stop = S if hi == 1 else (hi * S).numerator // (hi * S).denominator
        require(start <= stop, "empty integer winner interval")
        endpoints = []
        for R in (start, stop):
            p = F(R, S)
            gaps = [(value(rows[winner], p) - value(row, p), i)
                    for i, row in enumerate(rows) if i != winner]
            require(all(gap > 0 for gap, _ in gaps),
                    "integer endpoint winner is not unique")
            integer_checks += len(gaps)
            gap, runner = min(gaps)
            all_gaps.append(gap)
            endpoints.append({"R": R, "nearest_competitor": runner,
                              "minimum_gap": rational(gap)})
        intervals.append({"R_min": start, "R_max": stop,
                          "policy_index": winner, "endpoint_certificates": endpoints})
    require(intervals[0]["R_min"] == 0 and intervals[-1]["R_max"] == S,
            "integer partitions do not cover both domain endpoints")
    require(all(a["R_max"] + 1 == b["R_min"]
                for a, b in zip(intervals, intervals[1:])),
            "integer partitions overlap or leave gaps")
    return {"intervals": intervals, "boundaries": boundaries,
            "continuous_endpoint_inequalities_checked": continuous_checks,
            "strict_integer_endpoint_inequalities_checked": integer_checks,
            "all_integer_inputs_covered": S + 1, "no_top_tie_on_integer_grid": True,
            "minimum_top_two_gap": rational(min(all_gaps))}, min(all_gaps)


def build_certificate():
    with np.load(SOURCE, allow_pickle=False) as source:
        alpha = source["alpha_3"].copy()
        actions = source["action_3"].copy()
    require(alpha.shape == (128, 2) and alpha.dtype == np.dtype("float64"),
            "expected 128 by 2 binary64 alpha_3")
    require(np.isfinite(alpha).all(), "nonfinite alpha")
    require(actions.shape == (128,), "invalid action table")
    rows = [[F.from_float(float(x)) for x in row] for row in alpha]
    shifted = [[x + 1 for x in row] for row in rows]
    require(all(0 < x < 3 for row in shifted for x in row), "shift bound failed")
    coefficients = [[(x * T).numerator // (x * T).denominator for x in row]
                    for row in shifted]
    quantized = [[F(u, T) - 1 for u in row] for row in coefficients]
    exact_segments, quantized_segments = envelope(rows), envelope(quantized)
    exact, exact_min_gap = certify(rows, exact_segments)
    quant, _ = certify(quantized, quantized_segments)
    partitions = lambda result: [(x["R_min"], x["R_max"], x["policy_index"])
                                 for x in result["intervals"]]
    require(partitions(exact) == [(0, 55658493, 9), (55658494, 899875192, 13),
                                  (899875193, S, 77)], "exact partition changed")
    require(partitions(quant) == [(0, 55658492, 9), (55658493, 899875193, 13),
                                  (899875194, S, 77)], "quantized partition changed")
    differing = []
    for lo, hi, i in partitions(exact):
        for qlo, qhi, j in partitions(quant):
            first, last = max(lo, qlo), min(hi, qhi)
            if first <= last and i != j:
                differing.append((first, last, i, j))
    require(differing == [(55658493, 55658493, 9, 13),
                         (899875193, 899875193, 77, 13)], "mismatch set changed")
    mismatches = []
    for R, _, i, j in differing:
        p = F(R, S)
        scores = [u0 * (S - R) + u1 * R for u0, u1 in coefficients]
        require(max(range(128), key=scores.__getitem__) == j, "integer fixture mismatch")
        fp64 = int(np.argmax(alpha @ np.array([1 - float(p), float(p)])))
        require(fp64 == i, "FP64 fixture mismatch")
        z = (scores[j] + S // 2) >> 30
        mismatches.append({"R": R, "p": rational(p), "exact_policy": i,
                           "fp64_observed_policy": fp64, "integer_policy": j,
                           "exact_action": int(actions[i]), "integer_action": int(actions[j]),
                           "action_changes": bool(actions[i] != actions[j]),
                           "true_utility_regret": rational(value(rows[i], p) - value(rows[j], p)),
                           "integer_best_score": str(scores[j]),
                           "packed_output": str(z * 128 + j),
                           "decoded_utility": rational(F(z, T) - 1)})
    eps, delta = F(1, T), F(1, 2 * S)
    errors = [x + 1 - F(u, T) for row, us in zip(rows, coefficients)
              for x, u in zip(row, us)]
    require(all(0 <= error < eps for error in errors), "coefficient floor error failed")
    slopes = [row[1] - row[0] for row in rows]
    L, D = max(abs(x) for x in slopes), max(slopes) - min(slopes)
    max_u = max(u for row in coefficients for u in row)
    max_score, max_packed = max_u * S, max_u * 128 + 127
    require(max_score + S // 2 < 1 << 64, "u64 score or rounding overflow")
    require(max_packed < 3 * (1 << 39), "packed output overflow")
    require(max_score > 1 << 63, "unsigned comparison requirement no longer exercised")
    u = F(1, 1 << 53)
    fp_error = 3 * u / (1 - 3 * u) * max(abs(x) for row in rows for x in row)
    require(exact_min_gap > 2 * fp_error, "standard FP64 error exceeds grid margin")
    return {
        "schema": "hcsn.h3.q32-q30.quantization-review.v1",
        "source": {"file": str(SOURCE.relative_to(ROOT)),
                   "file_sha256": hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
                   "alpha_3_little_endian_f64_sha256": hashlib.sha256(
                       alpha.astype("<f8", copy=False).tobytes(order="C")).hexdigest(),
                   "shape": [128, 2], "dtype": "float64", "action_codes": {"0": "hold", "1": "emit"}},
        "review_script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "representation": {"belief_scale": S, "coefficient_scale": T, "common_offset": 1,
                           "coefficient_rule": "floor(T * (exact_binary64_alpha + 1))",
                           "score_rule": "U[i,0]*(S-R) + U[i,1]*R",
                           "selection_rule": "first maximum of exact unsigned u64 scores",
                           "packed_rule": "(((best_score + 2^29) >> 30) << 7) | best_index",
                           "decode_rule": "index=P&127; utility=(P>>7)/2^32-1",
                           "input_requirement": "integer R in [0,2^30]; host p finite in [0,1]"},
        "arithmetic": {"alpha_min": rational(min(x for row in rows for x in row)),
                       "alpha_max": rational(max(x for row in rows for x in row)),
                       "U_min": min(u for row in coefficients for u in row), "U_max": max_u,
                       "max_score": str(max_score), "max_score_plus_rounding": str(max_score + S // 2),
                       "packed_upper_bound_inclusive": str(max_packed),
                       "u64_no_overflow": True, "score_exceeds_signed_i64_max": True,
                       "unsigned_score_comparison_required": True,
                       "packed_output_exactly_representable_as_binary64": True},
        "certificate_method": "Every competitor-minus-winner difference is affine. Strictly positive winner gaps at both integer interval endpoints prove a unique winner throughout that interval. Contiguous intervals cover all 2^30+1 inputs. Continuous envelope endpoints are also checked against all 127 competitors.",
        "exact_binary64_coefficient_envelope": exact,
        "integer_specification_envelope": quant,
        "mismatch_grid_point_count": 2, "mismatches": mismatches,
        "bounds": {"coefficient_error_epsilon": rational(eps),
                   "observed_coefficient_error_min": rational(min(errors)),
                   "observed_coefficient_error_max": rational(max(errors)),
                   "host_nearest_Q30_error": rational(delta),
                   "maximum_absolute_policy_slope_L": rational(L),
                   "policy_slope_range_D": rational(D),
                   "grid_policy_regret_strict_upper": rational(eps),
                   "grid_returned_value_error_strict_lower": rational(-3 * eps / 2),
                   "grid_returned_value_error_upper": rational(eps / 2),
                   "arbitrary_p_policy_regret_strict_upper": rational(eps + D * delta),
                   "arbitrary_p_returned_value_error_strict_lower": rational(-3 * eps / 2 - L * delta),
                   "arbitrary_p_returned_value_error_upper": rational(eps / 2 + L * delta)},
        "fp64_reference": {"two_standard_dot_error_bound": rational(2 * fp_error),
                           "whole_grid_equivalence_under_standard_binary64_dot_error_model": True,
                           "whole_grid_fp64_execution_performed": False,
                           "observed_numpy_dot_inputs": [x["R"] for x in mismatches],
                           "assumptions": "Ordinary correctly rounded binary64 two-term dot, no overflow/underflow; both Q30 belief components are exactly representable. Bound uses gamma_3 * max_abs_alpha for each dot."},
        "coverage_limits": {"whole_grid_source_and_integer_specification_proved": True,
                            "all_grid_inputs_enumerated": False,
                            "native_machine_executed_by_this_review": False,
                            "whole_grid_native_machine_verification_performed": False,
                            "HIA_tools_called": False,
                            "weights_json_reference_json_or_native_source_modified": False,
                            "native_code_or_weights_artifacts_consumed": False,
                            "note": "This independently derives the mathematical integer specification from frozen alpha_3. It does not certify generated weights, compiler lowering, runtime u64 semantics, or a whole-grid native execution."}}


def render_markdown(result):
    exact = result["exact_binary64_coefficient_envelope"]
    quant = result["integer_specification_envelope"]
    b, a = result["bounds"], result["arithmetic"]
    lines = ["# Independent H3 Q32 / Q30 quantization review", "",
             "**The specified arithmetic is u64-safe and has exactly two policy mismatches on the complete Q30 grid.** This is an exact source/integer-arithmetic certificate; no native machine code was executed by this review.", "",
             "## Reproduce", "", "Run from the repository root:", "", "```sh",
             "python -B research/hcsn_direct_programmed_20261227/hia_control/quantization_review.py --check",
             "```", "", "`--check` independently recomputes the certificate and requires byte-identical JSON and Markdown. `--write` regenerates only those two review files. NumPy reads the NPZ and checks the two FP64 fixtures; every envelope, inequality, boundary, and error bound uses Python integers and `Fraction`.", "",
             f"Source: `{result['source']['file']}`; tensor `alpha_3`, 128 by 2 float64. Source SHA-256: `{result['source']['file_sha256']}`.", "",
             "## Representation and overflow", "",
             "Set S=2^30, T=2^32, C=1. Form U[i,s]=floor(T*(exact binary64 alpha[i,s]+1)) by converting alpha to Fraction **before** adding 1. For integer 0<=R<=S, score[i]=U[i,0]*(S-R)+U[i,1]*R. Retain the first maximum using strict **unsigned** greater-than on the full, unrounded scores.", "",
             "Return P=(((best_score+2^29)>>30)*128)+index. Decode index=P&127 and utility=(P>>7)/2^32-1. The utility round is nearest with half values rounded upward.", "",
             "| Quantity | Certified value |", "|---|---:|",
             f"| Minimum / maximum U | {a['U_min']:,} / {a['U_max']:,} |",
             f"| Maximum score | {int(a['max_score']):,} |",
             f"| Maximum score plus rounding constant | {int(a['max_score_plus_rounding']):,} |",
             f"| Conservative inclusive packed bound | {int(a['packed_upper_bound_inclusive']):,} |", "",
             "Every shifted alpha is in (0,3), hence U<=3T-1, score<=S*max(U)<3*2^62, and score+S/2<3*2^62<2^64. Each nonnegative product also fits. Packed output is below 3*2^39<2^41 and is exactly representable as binary64. Coefficients require more than 32 bits, and scores exceed 2^63: unsigned comparison is essential. Reject out-of-range R before computing S-R.", "",
             "## Exact whole-grid certificate", "",
             "The script constructs both rational upper envelopes. For each of their three integer winner intervals, it checks the claimed winner against all 127 other lines at both integer endpoints. Every gap is strictly positive. An affine difference cannot become negative or zero between two strictly positive endpoints, so the checks prove uniqueness on every integer in the interval. The intervals are contiguous and cover all 1,073,741,825 inputs. This checks 762 strict inequalities per domain, rather than enumerating the grid. Continuous segment endpoints are also checked against every competitor.", "",
             "| Policy | Exact binary64-coefficient interval R, inclusive | Integer-specification interval R, inclusive |",
             "|---:|---:|---:|"]
    for e, q in zip(exact["intervals"], quant["intervals"]):
        lines.append(f"| {e['policy_index']} | {e['R_min']:,}–{e['R_max']:,} | {q['R_min']:,}–{q['R_max']:,} |")
    lines += ["", "Rational boundaries are probabilities p; none lies on the Q30 integer grid.", "",
              "| Transition | Exact boundary p | Q32 boundary p |", "|---|---|---|"]
    for e, q in zip(exact["boundaries"], quant["boundaries"]):
        i, j = e["tied_policies"]
        er, qr = e["p"], q["p"]
        lines.append(f"| {i} → {j} | {er['numerator']}/{er['denominator']} | {qr['numerator']}/{qr['denominator']} |")
    lines += ["", "Both domains have **no top-score tie at any integer input**. Strict greater-than implements earliest integer maximum generally; it does not promise the original earliest FP64 maximum near a tie.", "",
              "## Exactly two mismatching inputs", "",
              "| R | Exact / observed FP64 policy | Integer policy | Action effect | True utility regret |",
              "|---:|---:|---:|---|---:|"]
    for m in result["mismatches"]:
        effect = "emit → hold" if m["action_changes"] else "hold → hold"
        lines.append(f"| {m['R']:,} | {m['exact_policy']} | {m['integer_policy']} | {effect} | {m['true_utility_regret']['approx']:.16e} |")
    lines += ["", "The complete mismatch set follows by intersecting the two certified partitions. The JSON also records exact rational regrets, integer scores, and packed outputs for these fixtures.", "",
              "## Error and margin bounds", "",
              "Let v_i(p)=alpha[i,0]*(1-p)+alpha[i,1]*p, V(p)=max_i v_i(p), r=R/S, and epsilon=1/T. The quantized utility q_i(r)=score[i]/(TS)-1 equals v_i(r)-e_i(r), where 0<=e_i(r)<epsilon. Thus the selected policy's true utility regret is below epsilon at r. Rounding the output adds at most half a Q32 unit, so -3*epsilon/2 < returned_value-V(r) <= epsilon/2.", "",
              "For arbitrary finite p in [0,1], nearest Q30 rounding gives delta=|r-p|<=1/(2S). With L=max_i|alpha[i,1]-alpha[i,0]| and D=max_i slope_i-min_i slope_i, policy regret is below epsilon+D*delta. Returned-value error is greater than -3*epsilon/2-L*delta and at most epsilon/2+L*delta.", "",
              "| Bound or constant | Value |", "|---|---:|"]
    labels = [("Coefficient epsilon / grid regret strict upper", "coefficient_error_epsilon"),
              ("L", "maximum_absolute_policy_slope_L"), ("D", "policy_slope_range_D"),
              ("Grid returned-value error, strict lower", "grid_returned_value_error_strict_lower"),
              ("Grid returned-value error, upper", "grid_returned_value_error_upper"),
              ("Arbitrary-p policy regret, strict upper", "arbitrary_p_policy_regret_strict_upper"),
              ("Arbitrary-p returned-value error, strict lower", "arbitrary_p_returned_value_error_strict_lower"),
              ("Arbitrary-p returned-value error, upper", "arbitrary_p_returned_value_error_upper")]
    for label, key in labels:
        lines.append(f"| {label} | {b[key]['approx']:.16e} |")
    lines += ["", "An exact top-two margin greater than epsilon guarantees the same policy at r. At arbitrary p, a margin greater than epsilon+D/(2S) guarantees agreement after belief rounding. Smaller margins are near ties and need not disagree. A pair-specific guarantee replaces D by the two policies' absolute slope difference.", "",
              "## FP64 and native coverage limits", "",
              f"The smallest exact top-two grid margin is {exact['minimum_top_two_gap']['approx']:.16e}. The combined error bound for two ordinary binary64 dot products is {result['fp64_reference']['two_standard_dot_error_bound']['approx']:.16e}, using gamma_3*max_abs_alpha per dot. Both Q30 belief components are exactly representable, with no overflow or underflow. Under that standard arithmetic model, exact coefficient and FP64 winners agree on the entire grid. NumPy was actually evaluated only at the two listed mismatch fixtures; no full-grid FP64 execution is claimed.", "",
              "For arbitrary host beliefs, define the baseline as (1-p,p). The existing Belief class also accepts pairs whose sum differs slightly from one; reducing such a pair to ready alone adds a separate normalization difference. FP64-measured margins should include dot/complement error in the threshold.", "",
              "**No HIA calls or whole-grid native machine verification were performed.** The script independently reads frozen source alpha and does not consume or alter weights.json, reference.json, workload.json, selector.hiaasm, or compiler/runtime artifacts. This certificate proves the mathematical source/integer specification. Generated weights, native unsigned operation semantics, compiler lowering, and machine outputs require their own qualification. A native fixture comparison is distinct from executing all 1,073,741,825 inputs.", ""]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--write", action="store_true", help="regenerate the two review artifacts")
    mode.add_argument("--check", action="store_true", help="verify existing artifacts (default)")
    args = parser.parse_args()
    result = build_certificate()
    artifacts = {HERE / "quantization_review.json": json.dumps(result, indent=2, sort_keys=True) + "\n",
                 HERE / "QUANTIZATION_REVIEW.md": render_markdown(result)}
    for path, text in artifacts.items():
        if args.write:
            path.write_text(text, encoding="utf-8")
        else:
            require(path.read_text(encoding="utf-8") == text, f"certificate differs: {path.name}")
    print(json.dumps({"status": "written" if args.write else "verified",
                      "grid_inputs_proved": S + 1, "mismatch_inputs": [55658493, 899875193],
                      "native_machine_executed": False}, sort_keys=True))


if __name__ == "__main__":
    main()
