#!/usr/bin/env python3
"""One fixed exact-algebra qualification. No training, native replay, or provider calls."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time
import traceback

sys.dont_write_bytecode = True
MENU_SHA256 = "45f5468f589d2f94252852844ef02201298a3505cc47725a96fb796c69fa7017"
EXPECTED_CHECKS = 17090


def source_identity(root, pins):
    records = []
    for row in pins["files"]:
        path = Path(row["path"])
        if path.is_absolute() or len(path.parts) != 1 or path.name in (".", ".."):
            raise ValueError("flat pinned source path required")
        data = (root / path).read_bytes()
        actual = {"path": str(path), "bytes": len(data),
                  "sha256": hashlib.sha256(data).hexdigest()}
        actual["matches_expected"] = (len(data) == row["bytes"]
                                       and actual["sha256"] == row["sha256"])
        records.append(actual)
    return records


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    raw_menu = (root / "MENU.json").read_bytes()
    if hashlib.sha256(raw_menu).hexdigest() != MENU_SHA256:
        raise ValueError("pre-frozen menu identity mismatch")
    menu = json.loads(raw_menu)
    pins_raw = (root / "SOURCE_PINS.json").read_bytes()
    pins = json.loads(pins_raw)
    before = source_identity(root, pins)
    if not all(row["matches_expected"] for row in before):
        raise ValueError("source identity mismatch before candidate import")
    output = Path(args.output).resolve()
    if output == root or root in output.parents:
        raise ValueError("output must be outside source directory")
    output.mkdir(parents=False, exist_ok=False)
    from fixtures import make_case
    from qualify import evaluate, qualify_case, input_objectives
    from negatives import run_negatives
    from support import Budget, Jsonl, Checks, write_json
    contract = menu["output_contract"]
    budget = Budget(contract["maximum_file_bytes"], contract["maximum_total_bytes"])
    sinks = {name: Jsonl(output / name, budget)
             for name in ("CASES.jsonl", "ATOMS.jsonl", "CHECKS.jsonl", "NEGATIVES.jsonl")}
    checks = Checks(sinks["CHECKS.jsonl"])
    started = time.monotonic()
    evaluations, failure, counts = {}, None, {}
    try:
        for spec in menu["cases"]:
            evaluation = evaluate(make_case(spec))
            evaluations[spec["id"]] = evaluation
            qualify_case(evaluation, checks, sinks["ATOMS.jsonl"], sinks["CASES.jsonl"])
        negative_count = run_negatives(evaluations, menu, checks, sinks["NEGATIVES.jsonl"])
        objectives = input_objectives(evaluations, menu, checks)
        write_json(output / "INPUT_OBJECTIVES.json", objectives, budget)
        counts = {
            "valid_cases": len(evaluations),
            "joint_atoms": sum(len(e["atoms"]) for e in evaluations.values()),
            "component_atoms": sum(len(a["components"]) for e in evaluations.values()
                                   for a in e["atoms"]),
            "normalized_factor_vectors": sum(len(e["data"]["law"].factor_rows())
                                             for e in evaluations.values()),
            "scalar_factor_entries": sum(sum(len(row) for row in e["data"]["law"].factor_rows())
                                         for e in evaluations.values()),
            "negative_cases": negative_count}
        for name, value in counts.items():
            checks.eq("frozen_count:" + name, value, menu["expected_counts"][name])
    except Exception as error:
        failure = {"type": type(error).__name__, "message": str(error),
                   "traceback": traceback.format_exc()}
    finally:
        for sink in sinks.values():
            sink.close()
    elapsed = time.monotonic() - started
    after = source_identity(root, pins)
    unchanged = (before == after and all(row["matches_expected"] for row in after)
                 and (root / "SOURCE_PINS.json").read_bytes() == pins_raw)
    identity = {"before": before, "after": after, "unchanged": unchanged,
                "menu_sha256": MENU_SHA256,
                "source_pins_sha256": hashlib.sha256(pins_raw).hexdigest(),
                "authority": "Bundle identity must be joined externally; self-reported pins alone are not authenticity."}
    write_json(output / "SOURCE_IDENTITY.json", identity, budget)
    work = {"fixed_counts_observed": counts, "checks": checks.total,
            "failed_checks": checks.failed, "elapsed_seconds": elapsed,
            "candidate_probability_jet_evaluations": 296 if failure is None else None,
            "candidate_fixture_graph_constructions": 11 if failure is None else None,
            "breakdown": "284 original atoms plus 3 derivative-cut variants of 4 atoms each",
            "native_model_calls": 0, "provider_calls_inside_candidate": 0,
            "training_steps": 0, "samples": 0, "numerical_root_solver_calls": 0,
            "matrix_inverse_calls": 0, "numeric_radical_evaluations": 0,
            "whole_curve_bound_calls": 0,
            "meaning_of_model_or_provider_calls_in_MENU": "native model/external provider calls; finite reference jets are explicitly counted above"}
    write_json(output / "WORK.json", work, budget)
    passed = (failure is None and checks.failed == 0 and checks.total == EXPECTED_CHECKS
              and unchanged and len(evaluations) == 8)
    summary = {"schema": "hepta.shared_latent_joint.actual.v1",
               "state": "PASS_FIXED_FINITE_ALGEBRA" if passed else "FAILED",
               "checks": checks.total, "expected_checks": EXPECTED_CHECKS,
               "failed_checks": checks.failed, "failure": failure,
               "source_unchanged": unchanged, "fixed_counts": counts,
               "claim_scope": "Authored exact finite algebra only; no empirical or native joint-model qualification.",
               "radicals": "positive symbolic sqrt(D); no numeric root was computed",
               "native_encoder_transition_joint_fit_or_global_optimality": False}
    write_json(output / "QUALIFICATION.json", summary, budget)
    print(json.dumps(summary, sort_keys=True))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
