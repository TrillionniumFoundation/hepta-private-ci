"""Predeclared exact-rational simultaneous intervals for fixed paired outcomes."""
import argparse
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path

LABELS = (
    "trained_q_trained_b", "trained_q_compiled_b", "derived_q_trained_b",
    "derived_q_compiled_b", "compiled_q_trained_b", "compiled_q_compiled_b",
    "derived_q_gradient_b", "gradient_q_compiled_b",
)
CONTRASTS = tuple((label, LABELS[0]) for label in LABELS[1:]) + (
    ("derived_q_gradient_b", "derived_q_compiled_b"),
    ("gradient_q_compiled_b", "compiled_q_compiled_b"),
)
CHARGE_CAP = {"iid": Fraction(616, 1000), "ood": Fraction(1201, 1000)}
SQRT_LOG_BOUND = Fraction(165359457, 500000000)


def f(value):
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        raise ValueError("finite real number required")
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("non-finite input")
        return Fraction(value)
    # Strings may preserve exact rational/fixed-decimal interval endpoints.
    return Fraction(value)


def interval(value):
    assert isinstance(value, dict) and set(value) == {"lo", "hi"}
    lo, hi = f(value["lo"]), f(value["hi"])
    assert lo <= hi
    return lo, hi


def rational(value):
    return str(value)


def band(lo, hi):
    assert lo <= hi
    return {"lo_exact": rational(lo), "hi_exact": rational(hi),
            "lo_float_diagnostic": float(lo), "hi_float_diagnostic": float(hi)}


def proof_constants():
    assert len(CONTRASTS) == 9 and 2 * len(CONTRASTS) == 18
    assert SQRT_LOG_BOUND**2 > Fraction(7, 64)
    exp7_lower = sum(Fraction(7**k, math.factorial(k)) for k in range(11))
    assert exp7_lower > 720  # positive tail proves exp(7)>720, hence log(720)<7.
    n_iid, n_ood = 3 * 48**6, 3 * 72**6
    lost_bound = 512 * 32 * (Fraction(1, n_iid - 17076 - 31) + Fraction(1, n_ood - 17076 - 31))
    return {"familywise_error": "1/20", "simultaneous_contrasts": 18,
            "n_per_domain": 32, "log_argument": 720, "log_upper_bound": 7,
            "exp7_positive_series_lower_bound": str(exp7_lower),
            "square_root_upper_bound": str(SQRT_LOG_BOUND),
            "collision_bound_for_documented_512_lost_exact": str(lost_bound),
            "collision_bound_float_diagnostic": float(lost_bound),
            "collision_bound_is_conditional_not_exclusion_proof": True,
            "support_counts": {"iid": n_iid, "ood": n_ood}}


def summarize(schedules, results):
    constants = proof_constants()
    worlds = schedules["worlds"]
    assert len(worlds) == 64
    expected = {(w["domain"], w["ordinal"]): w for w in worlds}
    assert set(expected) == {(d, i) for d in ("iid", "ood") for i in range(32)}
    assert results["execution_freeze_sha256"] == schedules["execution_freeze_sha256"]
    rows = results["worlds"]
    assert len(rows) == 64
    actual = {(w["domain"], w["ordinal"]): w for w in rows}
    assert set(actual) == set(expected) and len(actual) == len(rows)
    for key, row in actual.items():
        assert row["schedule13_sha256"] == expected[key]["schedule13_sha256"]
        assert row["public_json_sha256"] == expected[key]["public_json_sha256"]
        assert set(row["root_values"]) == set(LABELS)
        assert row["all_requested_models_evaluated"] is True
        assert row["independent_environment_law_verified"] is True
        for values in row["root_values"].values():
            lo, hi = interval(values)
            # The interval may extend beyond a semantic range by small numeric
            # enclosure slack; reject impossible disjoint ranges, never truncate
            # an individual uncertain outcome to improve its reported result.
            assert lo <= 1 and hi >= -1 - CHARGE_CAP[key[0]]
    output = {"schema": "hepta-fit53-new-schedule-fixed-statistics-v1",
              "execution_freeze_sha256": results["execution_freeze_sha256"],
              "constants": constants, "estimand": "Uniform public schedules in each original marginal support after fixed known-history exclusion.",
              "all_512_lost_history_excluded": False, "parameter_selection": False,
              "models": list(LABELS), "domain_results": {}}
    for domain in ("iid", "ood"):
        D = 2 + CHARGE_CAP[domain]
        radius = 2 * D * SQRT_LOG_BOUND
        contrasts = []
        for proposed, base in CONTRASTS:
            paired = []
            for ordinal in range(32):
                row = actual[(domain, ordinal)]
                a, b = interval(row["root_values"][proposed]), interval(row["root_values"][base])
                lo, hi = a[0] - b[1], a[1] - b[0]
                paired.append((lo, hi))
            mean_lo = sum(lo for lo, _ in paired) / 32
            mean_hi = sum(hi for _, hi in paired) / 32
            ci_lo, ci_hi = max(-D, mean_lo - radius), min(D, mean_hi + radius)
            assert ci_lo <= ci_hi
            per_world = [{"ordinal": i, "gain": band(lo, hi),
                          "definitely_negative": hi < 0,
                          "certified_nonnegative": lo >= 0,
                          "unresolved_sign": lo < 0 <= hi}
                         for i, (lo, hi) in enumerate(paired)]
            contrasts.append({"candidate": proposed, "baseline": base,
                              "paired_mean": band(mean_lo, mean_hi),
                              "simultaneous_95_percent_finite_population_CI": band(ci_lo, ci_hi),
                              "confidence_half_width_exact": str(radius),
                              "definitely_negative_worlds": sum(x["definitely_negative"] for x in per_world),
                              "certified_nonnegative_worlds": sum(x["certified_nonnegative"] for x in per_world),
                              "unresolved_sign_worlds": sum(x["unresolved_sign"] for x in per_world),
                              "positive_mean_lower_confidence_bound": ci_lo > 0,
                              "all_32_world_gains": per_world})
        output["domain_results"][domain] = {"count": 32, "return_lower_bound_exact": str(-1-CHARGE_CAP[domain]),
                                             "return_upper_bound_exact": "1", "difference_radius_exact": str(D),
                                             "contrasts": contrasts}
    primary = [next(x for x in output["domain_results"][d]["contrasts"]
                    if x["candidate"] == "compiled_q_compiled_b" and x["baseline"] == LABELS[0])
               for d in ("iid", "ood")]
    output["primary_mean_benefit_qualified_both_domains"] = all(x["positive_mean_lower_confidence_bound"] for x in primary)
    output["full_state_preservation_is_a_separate_native_gate"] = True
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--constants-only", action="store_true")
    parser.add_argument("--schedules", type=Path)
    parser.add_argument("--results", type=Path)
    parser.add_argument("--expected-results-sha256")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.constants_only:
        print(json.dumps(proof_constants(), indent=2, sort_keys=True))
        return
    if not all((args.schedules, args.results, args.expected_results_sha256, args.output)):
        parser.error("evaluation statistics require schedules/results/expected SHA/output")
    root = Path(__file__).resolve().parent
    seal_raw = (root / "DESIGN_SEAL.json").read_bytes()
    seal = json.loads(seal_raw)
    for name, pin in seal["files"].items():
        content = (root / name).read_bytes()
        assert len(content) == pin["bytes"] and hashlib.sha256(content).hexdigest() == pin["sha256"]
    bindings = json.loads((root / "INPUT_BINDING.json").read_bytes())
    raw = args.results.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == args.expected_results_sha256
    schedule_raw = args.schedules.read_bytes()
    records, schedules = json.loads(raw), json.loads(schedule_raw)
    assert records["fully_completed"] is True
    assert records["schedule_manifest_sha256"] == hashlib.sha256(schedule_raw).hexdigest()
    assert schedules["design_seal_sha256"] == hashlib.sha256(seal_raw).hexdigest()
    assert records["model_sha256"] == bindings["model_sha256"]
    assert records["environment_reference_sha256"] == bindings["artifacts"]["environment_reference"]["sha256"]
    result = summarize(schedules, records)
    result["results_sha256"] = hashlib.sha256(raw).hexdigest()
    result["schedules_sha256"] = hashlib.sha256(schedule_raw).hexdigest()
    with args.output.open("x") as stream:
        json.dump(result, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    main()
