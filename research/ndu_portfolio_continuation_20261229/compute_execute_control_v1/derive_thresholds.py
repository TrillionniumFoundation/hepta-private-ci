"""Exact arithmetic reuse of sealed results; no NDU/model/native evaluation."""
import argparse
from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path

POLICY = "priority_speech_image_text_video"


def original(row):
    path = Path(row["path"])
    if not path.is_absolute() or path.is_symlink() or not 0 < path.stat().st_size <= 1048576:
        raise ValueError("bounded original artifact required")
    raw = path.read_bytes()
    if len(raw) != row["bytes"] or hashlib.sha256(raw).hexdigest() != row["sha256"]:
        raise ValueError("original artifact identity changed")
    return raw


def exact(value):
    if type(value) is not float or not math.isfinite(value):
        raise ValueError("finite recorded binary64 endpoint required")
    return Fraction.from_float(value)


def interval(values):
    if len(values) != 2:
        raise ValueError("two endpoints required")
    lo, hi = map(exact, values)
    if lo > hi:
        raise ValueError("reversed interval")
    return lo, hi


def ceil_fraction(value):
    return -((-value.numerator) // value.denominator)


def derive(documents):
    q, v, c = (json.loads(documents[k]) for k in
               ("qualification", "value_comparison", "common_problem"))
    if q["schema"] != "hepta.four-baseline-complete-setup-evaluation.v1" or q["passed"] is not True:
        raise ValueError("original completed qualification required")
    if (q["values"] != v or v["schema"] != "hepta.four-baseline-full-setup-values.v1"
            or q["native_deployment_calls"] != 0 or q["original_A_rerun"] is not False):
        raise ValueError("original value report relation changed")
    f = c["explicit_fields"]
    expected_words = ["3ff0000000000000", "3f947ae147ae147b", "3f747ae147ae147b",
                      "3fb999999999999a", "4010000000000000", "3f947ae147ae147b"]
    if (f["profile_f64_words"] != expected_words or f["horizon"] != 36
            or f["ticks_per_cu"] != 10**10 or f["setup_base_ticks"] != 10**7
            or f["native_work_price_ticks"] != 1
            or f["hard_limits"] != dict(dense_macs=4726272, neural_calls=28,
                                      events=619, output_bytes=68688)):
        raise ValueError("different payoff/feasibility/price profile")
    rows = {r["policy"]: r for r in v["intervals"]}
    if len(rows) != 27 or len(v["intervals"]) != 27:
        raise ValueError("all 27 original policies required")
    nlo, nhi = interval(rows["ndu"]["generation"])
    blo, bhi = interval(rows[POLICY]["generation"])
    best_full = interval(rows[POLICY]["full_setup"])
    if any(best_full[0] <= interval(r["full_setup"])[1]
           for name, r in rows.items() if name not in ("ndu", POLICY)):
        raise ValueError("named comparator not strictly strongest recorded baseline")
    gap = exact(q["original_A"]["original_generation_gap"])
    work = q["original_A"]["original_native_work"]
    if type(work) is not int or work < 0 or gap < 0:
        raise ValueError("original nonnegative work and gap required")
    scale = Fraction(f["ticks_per_cu"])
    low, high = nlo-bhi, nhi-blo
    sufficient, necessary = ceil_fraction(scale*low)-1, ceil_fraction(scale*high)-1
    any_policy = ceil_fraction(scale*(high+gap))-1
    net = [low-Fraction(work, 10**10), high-Fraction(work, 10**10)]
    original_difference = list(map(Fraction, v["ndu_minus_best_baseline"]["exact_fraction_bounds"]))
    if not (sufficient == necessary == any_policy == 416211
            and work == 2313211 and net[1] < 0 and original_difference[1] < 0):
        raise ValueError("preregistered arithmetic conclusion differs")
    return dict(schema="hepta.compute-control-sealed-thresholds.v1",
        comparator=POLICY, generation_gain_exact=list(map(str, (low, high))),
        strict_sufficient_max_extra_work=sufficient,
        strict_necessary_max_extra_work=necessary,
        any_policy_necessary_max_extra_work_under_original_gap=any_policy,
        observed_work=work, reduction_to_sufficient_integer=work-sufficient,
        net_setup_input_difference_exact=list(map(str, net)),
        original_complete_difference_exact=list(map(str, original_difference)),
        conditional_on_original_same_model_optimality_gap=True,
        new_model_calls=0, new_native_calls=0, new_solver_runs=0,
        hardware_speedup_claim=False)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--identities", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    identity_raw = args.identities.read_bytes()
    manifest = json.loads(identity_raw)
    if manifest["schema"] != "hepta.compute-control-original-inputs.v1":
        raise ValueError("frozen original identities required")
    documents = {name: original(row) for name, row in manifest["source_artifacts"].items()}
    result = derive(documents)
    result["input_identities_sha256"] = hashlib.sha256(identity_raw).hexdigest()
    raw = (json.dumps(result, indent=2, sort_keys=True, allow_nan=False)+"\n").encode()
    with args.output.open("xb") as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    print(json.dumps(dict(path=str(args.output), bytes=len(raw),
                          sha256=hashlib.sha256(raw).hexdigest())))


if __name__ == "__main__":
    main()
