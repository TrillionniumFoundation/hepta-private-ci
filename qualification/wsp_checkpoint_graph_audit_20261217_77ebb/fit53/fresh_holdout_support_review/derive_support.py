"""Source-bound rational support checks; no Actor, data, RNG or world generation.

This validates arithmetic used by the accompanying proof.  Counting legal READ,
REPAIR and tick transitions remains an explicit source-level proof, not a claim
that this short checker formally verifies Python program semantics.
"""
import argparse
from collections import defaultdict
from fractions import Fraction as F
import hashlib
import itertools
import json
from pathlib import Path
import sys


PINS = {
    "original_sources/joint_task.py": "51139ba57004f2a5d69381af2f781b3717404318f122d8b6bec8416004efffa5",
    "original_sources/joint_protocol.json": "1c6ffc51d8d9df8f57bb350dd9d80a264b889a14882da553c63e60c547a18606",
    "original_sources/planning.py": "2fbd9b00861d3ff932c81b975b60e39dc9d4e9138e160a99222e6fdc6eb0a687",
    "original_sources/run_audit.py": "a6f4fb24c706c989ae716a95a619b032b7bb3f08840dd41cea48492fe0012821",
    "original_sources/run_kaggle_holdout.py": "841aad7bf946dd5485760b1883df2ffb6d3a081e56dff9958584f4e23166c484",
    "vendor/fixed_value_core.py": "b98f3c44bbb181f348d9e25e593ad2d160afbfb6a9ccd1af3d6e3c328e4e1314",
    "vendor/common.py": "eff0bd00828c21a093569d0c12cd5a3f40c0af97503a4fbe0818b8db00cb625f",
    "run_experiment.py": "216eb7c6b3db086ac328823103dc96f594900d2919d7ddebf17168e80cb29964",
}


def need(condition, message):
    if not condition:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob_sha1": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}


def ln2_enclosure(terms=64):
    """atanh(1/3) series; the omitted denominators are at least 2N+1."""
    need(type(terms) is int and terms >= 1, "positive fixed number of terms")
    lower = sum((F(2, (2*j + 1)*3**(2*j + 1)) for j in range(terms)), F(0))
    tail = F(9, 4*(2*terms + 1)*3**(2*terms + 1))
    return lower, lower + tail


def fixed_hoeffding_positive(mean, span, n=64, alpha_bits=7):
    """Conservative LCB>0 predicate; supplied mean must be exact Fraction.

    D is bounded in [-span, span].  No floating logarithm/square root is used.
    This is arithmetic qualification only, not a registered quality gate.
    """
    need(type(mean) is F and type(span) is F, "exact-rational statistics")
    need(type(n) is int and n >= 1 and type(alpha_bits) is int and alpha_bits >= 1,
         "valid fixed sample count and alpha")
    need(span > 0 and -span <= mean <= span, "mean lies in declared support")
    _lower, upper = ln2_enclosure()
    return mean > 0 and n*mean*mean > 2*span*span*alpha_bits*upper


def finite_rejection_identity():
    """Exhaust 3^4 synthetic proposal tapes, not task worlds or pseudorandom data."""
    p = {"reject": F(1, 2), "b": F(1, 3), "c": F(1, 6)}
    mass = defaultdict(F)
    success = F(0)
    sequences = 0
    for tape in itertools.product(tuple(p), repeat=4):
        sequences += 1
        probability = F(1)
        for item in tape:
            probability *= p[item]
        accepted = tuple(item for item in tape if item != "reject")
        if len(accepted) >= 2:
            mass[accepted[:2]] += probability
            success += probability
    need(success == F(11, 16), "exact finite-cap success probability")
    expected = {("b", "b"): F(4, 9), ("b", "c"): F(2, 9),
                ("c", "b"): F(2, 9), ("c", "c"): F(1, 9)}
    need({k: v/success for k, v in mass.items()} == expected,
         "accepted prefix remains iid conditional on fixed-cap success")
    return {"proposal_sequences_exhausted": sequences, "success_mass": str(success),
            "conditional_two_sample_masses": {"".join(k): str(v) for k, v in expected.items()},
            "scope": "Finite exact illustration; the general result is proved in the note."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    need(sys.float_info.radix == 2 and sys.float_info.mant_dig == 53
         and sys.float_info.rounds == 1, "binary64 nearest-rounding host profile")
    inputs = {}
    raw = {}
    for name, expected in PINS.items():
        raw[name] = (args.source_root/name).read_bytes()
        ident = identity(raw[name])
        need(ident["sha256"] == expected, "source byte identity: " + name)
        inputs[name] = ident
    real = json.loads(raw["original_sources/joint_protocol.json"], parse_float=F)
    stored = json.loads(raw["original_sources/joint_protocol.json"])
    u, envelope = F(1, 2**53), F(1, 2**48)
    need(u <= F(1, 240), "range for rational geometric majorant")
    need((1+u)**15 <= 1/(1-15*u) <= 1+16*u,
         "exact rational rounding-factor majorant")
    domains = {}
    for name, key, expected_cost in (("iid", "train_domain", F(21, 40)),
                                     ("ood", "ood_domain", F(21, 20))):
        d, f = real[key], stored[key]
        for field in ("prices", "durations"):
            need(len(d[field]) == len(f[field]), "same finite parameter extent")
            for x, y in zip(d[field], f[field]):
                need(x > 0 and abs(F(y)-x) <= u*x, "binary64 input word enclosure")
                if field == "durations":
                    need(F(y) == x, "duration is exactly representable")
        for field in ("latency_price", "repair_price"):
            need(d[field] > 0 and abs(F(f[field])-d[field]) <= u*d[field],
                 "binary64 fee parameter enclosure")
        cost = 3*max(d["prices"]) + 3*d["repair_price"] + 6*max(d["durations"])*d["latency_price"]
        need(cost == expected_cost and cost < 2, "semantic path cost and finite bound")
        charge_upper = cost*(1+u)**14
        path_fee_upper = cost*(1+u)**15
        need(charge_upper < 2, "all nonnegative charge intermediates remain below two")
        # Every latency term is normal.  For a final addition with exact result
        # below two, absolute roundoff is at most 2u.  Nonnegative event-price
        # additions cannot reduce the already representable previous charge.
        fee_gap_lower = min(d["durations"])*d["latency_price"]*(1-u)**2 - 2*u
        need(fee_gap_lower > F(1, 256), "positive normal charge difference")
        need(path_fee_upper - cost < envelope, "proved dyadic outward fee enclosure")
        span = 2 + cost + envelope
        need(not fixed_hoeffding_positive(F(0), span), "zero mean never passes")
        need(not fixed_hoeffding_positive(-span, span), "negative mean never passes")
        need(fixed_hoeffding_positive(span, span), "maximal positive example at n64")
        domains[name] = {"semantic_max_cost": str(cost),
            "charge_bound_before_fee_subtraction": str(charge_upper),
            "stored_fee_sum_bound": str(path_fee_upper),
            "positive_charge_difference_lower_bound": str(fee_gap_lower),
            "outward_allowance": str(envelope),
            "exact_value_lower": str(-1-cost-envelope), "exact_value_upper": "1",
            "paired_difference_support_radius": str(span),
            "support_applies_to": "Exact Fraction recurrence over validated full-state DAGs, with original binary64 fee words and a fixed legal policy."}
    lo, hi = ln2_enclosure()
    need(hi-lo < F(1, 10**62), "fixed logarithm enclosure width")
    result = {"schema": "fit53-independent-support-and-sampling-review-v1",
        "status": "source_identity_and_rational_checks_passed",
        "checker": identity(Path(__file__).read_bytes()), "inputs": inputs,
        "unit_roundoff": str(u), "rounding_factor_exponent": 15,
        "source_proof_counts": {"read_max": 3, "repair_max": 3,
            "nonterminal_steps_max": 6, "charge_additions_max": 12},
        "source_proof_is_not_machine_verified_python_semantics": True,
        "domains": domains, "ln2_enclosure": {"terms": 64, "lower": str(lo), "upper": str(hi)},
        "rejection_sampling_exact_illustration": finite_rejection_identity(),
        "planned_primary_family": {"domains": 2, "laws_per_domain": 2,
            "n_worlds_per_domain": 64, "endpoints": 4,
            "alpha_each": "1/128", "alpha_family_union_bound": "1/32",
            "predicate": "mean>0 and n*mean^2 > 2*R^2*7*ln2_upper",
            "not_a_frozen_experiment_protocol": True},
        "fresh_entropy_draws": 0, "generated_worlds": 0, "actor_calls": 0,
        "scientific_sample_rows_read": 0, "model_quality_measurements": 0,
        "statistical_admission": False,
        "remaining_binding": "The future protocol must pin its proposal sampler, actual numerical profile, fixed candidates, blacklist, domain declarations, complete graph guards, sample count and inference before entropy."}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as out:
        json.dump(result, out, ensure_ascii=False, indent=2)
        out.write("\n")
    print(json.dumps({"status": result["status"], "output": str(args.output),
        "source_files_verified": len(inputs), "exact_proposal_tapes_checked": 81,
        "fresh_entropy_draws": 0, "actor_calls": 0}))


if __name__ == "__main__":
    main()
