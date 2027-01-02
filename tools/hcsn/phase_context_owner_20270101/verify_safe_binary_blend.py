"""Frozen deterministic binary64 and real log/log1p retention checks."""
import argparse
from datetime import datetime, timezone
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR, localcontext
from fractions import Fraction as F
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import struct
import sys

import numpy as np


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def bits(value):
    return struct.unpack("<Q", struct.pack("<d", value))[0]


def value(pattern):
    return struct.unpack("<d", struct.pack("<Q", pattern))[0]


def put(path, data):
    with path.open("x") as stream:
        json.dump(data, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")


def log_interval(rational):
    if rational == 1:
        return F(0), F(0)
    with localcontext() as context:
        context.prec = 400
        context.rounding = ROUND_FLOOR
        lower = Decimal(rational.numerator)/Decimal(rational.denominator)
        context.rounding = ROUND_CEILING
        upper = Decimal(rational.numerator)/Decimal(rational.denominator)
        return F(lower.ln().next_minus()), F(upper.ln().next_plus())


def scientific(rational):
    with localcontext() as context:
        context.prec = 24
        return str(Decimal(rational.numerator)/Decimal(rational.denominator))


def freeze(args):
    small, largest = value(1), value(0x3FEFFFFFFFFFFFFF)
    cases = [
        ("half_up", .5, .9), ("half_down", .5, .1),
        ("below_half", value(bits(.5)-1), value(bits(.5)+1)),
        ("above_half", value(bits(.5)+1), value(bits(.5)-1)),
        ("min_subnormal_to_near_one", small, largest),
        ("near_one_to_min_subnormal", largest, small),
        ("min_normal_down", value(0x0010000000000000), small),
        ("max_subnormal_up", value(0x000FFFFFFFFFFFFF), .75),
        ("subnormal_grid_down", value(8192), value(8096)),
        ("subnormal_grid_up", value(8192), value(8288)),
        ("tiny_subnormal_grid", value(24), small),
        ("unchanged", .62, .62),
        ("one_step_up", .5, value(bits(.5)+1)),
        ("one_step_down", .5, value(bits(.5)-1)),
        ("small_normal_up", 1e-20, .8),
        ("close_to_one_down", largest, .99),
    ]
    protocol = {"schema": "hepta.binary64.safe-blend.deterministic-protocol.v1",
                "frozen_utc": datetime.now(timezone.utc).isoformat(),
                "sources": {name: sha(Path(__file__).with_name(name)) for name in
                            ("safe_binary_blend.py", "verify_safe_binary_blend.py")},
                "retention_factor_exact": "1999/2000", "clip_scalar": 1e-12,
                "binary64_cases": [{"name": name, "parent_bits": bits(p), "proposal_bits": bits(q)}
                                   for name, p, q in cases],
                "small_grid_exhaustive_cases": ["subnormal_grid_down", "subnormal_grid_up", "tiny_subnormal_grid"],
                "invalid_inputs": ["positive_zero", "negative_zero", "one", "negative", "nan",
                                   "positive_infinity", "negative_infinity", "bool", "int", "string"],
                "controls": ["exact actual scalar retention", "farthest adjacent grid point",
                             "bounded binary search", "actual complement rounding factor",
                             "common clipping at 1e-12", "real np.log/np.log1p loss bound",
                             "finite NumPy/libm difference measured separately", "top-k pointwise implication"],
                "new_random_samples": 0, "new_model_calls": 0, "new_task_labels": 0,
                "old_gate_and_NoUpdate_modified": False}
    put(args.protocol, protocol)
    print(json.dumps({"protocol_sha256": sha(args.protocol), "cases": len(cases)}))


def run(args):
    protocol = json.loads(args.protocol.read_text())
    root = Path(__file__).resolve().parent
    if any(sha(root/name) != expected for name, expected in protocol["sources"].items()):
        raise ValueError("frozen source differs")
    args.output.mkdir(parents=True, exist_ok=False)
    put(args.output/"EXECUTION_FREEZE.json", {"protocol_sha256": sha(args.protocol),
                                            "sources": protocol["sources"]})
    spec = importlib.util.spec_from_file_location("reviewed_safe_binary_blend", root/"safe_binary_blend.py")
    subject = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(subject)
    checks = []

    def check(name, passed):
        checks.append({"name": name, "passed": bool(passed)})
        if not passed:
            put(args.output/"FAILURE.json", {"checks": checks})
            raise AssertionError(name)

    def feasible(q, p):
        return F(q)*2000 >= F(p)*1999 and F(1.0-q)*2000 >= F(1.0-p)*1999

    c, beta, unit = F(1999, 2000), F(1, 1999), F(1, 2**53)
    analytic_upper = F(1, 2000)+F(1, 2*2000*1999)+2*unit/(1-unit)
    check("real_log_log1p_bound_with_rounding_margin", analytic_upper < beta < F(1, 1000) < F(1, 200))
    details, exact_complement_counterexamples, loss_vectors = [], [], []
    largest_libm_difference = F(0)
    for case in protocol["binary64_cases"]:
        name, p, proposal = case["name"], value(case["parent_bits"]), value(case["proposal_bits"])
        q = subject.safe_binary_blend(p, proposal)
        audit = subject.ratio_audit(p, proposal)
        check("actual_scalar_constraints/"+name, feasible(q, p) and audit["probability_plus"] == q
              and F(audit["plus_ratio_exact"]) >= c and F(audit["minus_ratio_exact"]) >= c)
        check("stored_segment_and_search_bound/"+name, min(p, proposal) <= q <= max(p, proposal)
              and audit["binary_search_steps"] <= 62)
        if q == proposal:
            check("maximal_grid_point/"+name, audit["next_bits_toward_proposal"] is None)
        else:
            neighbor = bits(q)+(1 if proposal > p else -1)
            check("maximal_grid_point/"+name, not feasible(value(neighbor), p)
                  and audit["next_bits_toward_proposal"] == neighbor
                  and min(bits(p), bits(proposal)) <= neighbor <= max(bits(p), bits(proposal)))
        if name in protocol["small_grid_exhaustive_cases"]:
            candidates = [b for b in range(min(bits(p), bits(proposal)), max(bits(p), bits(proposal))+1)
                          if feasible(value(b), p)]
            expected = max(candidates) if proposal > p else min(candidates)
            check("independent_small_grid_enumeration/"+name, bits(q) == expected)
        real_ratio = (1-F(q))/(1-F(p))
        check("real_complement_rounding_factor/"+name, real_ratio >= c*(1-unit)/(1+unit))
        if real_ratio < c:
            exact_complement_counterexamples.append({"name": name, "parent_bits": bits(p),
                "selected_bits": bits(q), "mathematical_complement_ratio_below_c": True,
                "actual_rounded_complement_ratio_at_least_c": feasible(q, p)})
        scalar_errors, maximum_loss_upper = [], -F(10**6)
        for clipped in (False, True):
            if clipped:
                lo, hi = protocol["clip_scalar"], 1.0-protocol["clip_scalar"]
                before, after = float(np.clip(p, lo, hi)), float(np.clip(q, lo, hi))
                check("common_clipping_scalar_constraints/"+name, feasible(after, before)
                      and before == min(max(p, lo), hi) and after == min(max(q, lo), hi))
            else:
                before, after = p, q
            for positive in (False, True):
                argument_ratio = F(before)/F(after) if positive else (1-F(before))/(1-F(after))
                exact = log_interval(argument_ratio)
                check(f"real_scoring_loss/{name}/{clipped}/{positive}", exact[1] <= beta)
                if positive:
                    parent_loss, new_loss = -float(np.log(before)), -float(np.log(after))
                else:
                    parent_loss, new_loss = -float(np.log1p(-before)), -float(np.log1p(-after))
                observed_delta = F(new_loss)-F(parent_loss)
                error_upper = max(abs(observed_delta-exact[0]), abs(observed_delta-exact[1]))
                scalar_errors.append(error_upper)
                largest_libm_difference = max(largest_libm_difference, error_upper)
                maximum_loss_upper = max(maximum_loss_upper, exact[1])
                if clipped:
                    loss_vectors.append((parent_loss, new_loss))
        details.append({"name": name, "ratio_audit": audit,
                        "real_loss_difference_upper": scientific(maximum_loss_upper),
                        "observed_numpy_loss_difference_error_upper": scientific(max(scalar_errors))})
    check("rounded_complement_distinction_is_real", len(exact_complement_counterexamples) > 0)
    invalid = {"positive_zero": 0.0, "negative_zero": -0.0, "one": 1.0, "negative": -0.1,
               "nan": float("nan"), "positive_infinity": float("inf"),
               "negative_infinity": -float("inf"), "bool": True, "int": 1, "string": "0.5"}
    for name in protocol["invalid_inputs"]:
        for position in (0, 1):
            pair = [0.5, 0.5]
            pair[position] = invalid[name]
            try:
                subject.safe_binary_blend(*pair)
            except ValueError:
                check(f"invalid_input/{name}/{position}", True)
            else:
                check(f"invalid_input/{name}/{position}", False)
    parent_losses, new_losses = zip(*loss_vectors)
    parent_losses, new_losses = sorted(parent_losses, reverse=True), sorted(new_losses, reverse=True)
    finite_allowance = beta+largest_libm_difference
    for k in (1, 3, len(parent_losses)//2, len(parent_losses)):
        # Exact Fraction sums of already evaluated binary64 loss scalars isolate
        # the top-k implication from any additional floating mean reduction.
        difference = (sum(F(x) for x in new_losses[:k])-sum(F(x) for x in parent_losses[:k]))/k
        check("top_k_actual_loss_scalars/"+str(k), difference <= finite_allowance)
    check("frozen_sources_unchanged", all(sha(root/name) == expected for name, expected in protocol["sources"].items()))
    result = {"schema": "hepta.binary64.safe-blend.deterministic-results.v1",
              "protocol_sha256": sha(args.protocol), "sources": protocol["sources"],
              "all_pass": all(x["passed"] for x in checks), "checks": checks, "cases": details,
              "mathematical_complement_counterexamples": exact_complement_counterexamples,
              "strict_real_log_log1p_bound_exact": str(beta),
              "stronger_rational_upper_before_relaxing": str(analytic_upper),
              "largest_observed_numpy_loss_difference_error_upper": scientific(largest_libm_difference),
              "numpy_version": np.__version__, "python_version": sys.version,
              "new_model_calls": 0, "new_random_samples": 0, "new_task_labels": 0,
              "universal_libm_error_claimed": False, "quality_adoption_claimed": False,
              "old_gate_and_NoUpdate_modified": False}
    put(args.output/"SAFE_BLEND_CONTROL_RESULTS.json", result)
    print(json.dumps({"all_pass": result["all_pass"], "checks": len(checks),
                      "cases": len(details), "counterexamples": len(exact_complement_counterexamples),
                      "largest_numpy_loss_difference_error_upper": scientific(largest_libm_difference)}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("freeze", "run"))
    parser.add_argument("--protocol", required=True, type=Path)
    parser.add_argument("--output", type=Path)
    arguments = parser.parse_args()
    if arguments.stage == "freeze":
        freeze(arguments)
    else:
        if arguments.output is None:
            parser.error("run requires a new output directory")
        run(arguments)
