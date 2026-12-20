"""Freeze sources, run unit checks, and validate retained real edit observations."""

import argparse
from datetime import datetime, timezone
from decimal import Context, Decimal, ROUND_CEILING
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tarfile
import time

import enclosed_network as network
from test_enclosed_network import ARCHIVE_SHA256, RAW_SHA256


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")


def replay(cases):
    outputs = []
    for label, case in cases.items():
        if "request" not in case:
            continue
        results = [case["result"]] if "result" in case else case.get("results", [])
        for variant, result in enumerate(results):
            if result.get("accepted"):
                outputs.append((label + "/" + str(variant), case["request"], result))
    validations, pairs = [], []
    upward = Context(prec=128, rounding=ROUND_CEILING)
    tolerance = Decimal.from_float(1e-9)
    failed = []
    for label, request, edited in outputs:
        entries = {}

        def validate(tag, weights, inputs, candidate, required=True):
            value = network.validate(request["physics"], inputs, weights, request["bias"], candidate,
                                     absolute_tolerance=1e-10)
            record = {"case": label, "tag": tag, "required_acceptance": required, "validation": value}
            validations.append(record)
            entries[tag] = value
            if required and not value["accepted"]:
                failed.append(label + ":" + tag)
            return value

        for k, (inputs, desired) in enumerate(zip(request["keep_inputs"], request["keep_boundaries"])):
            validate("old_keep_observation_" + str(k), request["weights"], inputs, desired)
            validate("new_keep_observation_" + str(k), edited["candidate_weights"], inputs, desired)
            validate("before_keep_prediction_" + str(k), request["weights"], inputs, edited["before_keep_predictions"][k])
            validate("after_keep_prediction_" + str(k), edited["candidate_weights"], inputs, edited["after_keep_predictions"][k])
        validate("before_new_prediction", request["weights"], request["new_input"], edited["before_new_prediction"])
        validate("after_new_prediction", edited["candidate_weights"], request["new_input"], edited["after_new_prediction"])
        target = validate("new_target_observation", edited["candidate_weights"], request["new_input"], request["target_boundary"])
        control = validate("old_target_observation_control", request["weights"], request["new_input"], request["target_boundary"], False)
        keep_bounds = []
        for k in range(len(request["keep_inputs"])):
            old, new = entries["old_keep_observation_" + str(k)], entries["new_keep_observation_" + str(k)]
            if old["accepted"] and new["accepted"]:
                value = upward.add(Decimal(old["best_enclosure"]["fixed_point_error_upper"]),
                                   Decimal(new["best_enclosure"]["fixed_point_error_upper"]))
                keep_bounds.append(str(value))
            else:
                keep_bounds.append(None)
        maximum = max((Decimal(x) for x in keep_bounds if x is not None), default=Decimal("Infinity"))
        pair_passed = bool(target["accepted"] and all(x is not None for x in keep_bounds) and maximum <= tolerance)
        pairs.append({"case": label, "old_and_new_true_keep_fixed_point_distance_upper": keep_bounds,
                      "maximum_true_retention_change_upper": str(maximum),
                      "target_error_upper": target["best_enclosure"]["fixed_point_error_upper"] if target["accepted"] else None,
                      "retention_tolerance_exact": str(tolerance), "passed": pair_passed,
                      "old_model_target_control_accepted": control["accepted"], "original_edit_was_no_op": edited["no_op"]})
        if not pair_passed:
            failed.append(label + ":retention_pair_bound")
    return {"source_edit_cases": len(outputs), "validations": validations,
            "retention_and_target_bounds": pairs, "failures": failed}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output")
    args = parser.parse_args()
    started = time.perf_counter()
    target = Path(args.output)
    target.mkdir(parents=True, exist_ok=False)
    directory = Path(__file__).resolve().parent
    snapshots = target / "sources"
    snapshots.mkdir()
    sources = {}
    for name in ("enclosed_boundary.py", "enclosed_network.py", "test_enclosed_network.py", "run_network_development.py"):
        original = directory / name
        shutil.copy2(original, snapshots / name)
        sources[name] = {"bytes": original.stat().st_size, "sha256": digest(original)}
    archive = directory.parent / "constrained_edit_v2/evidence/development_originals_v2.tar.gz"
    if digest(archive) != ARCHIVE_SHA256:
        raise RuntimeError("Frozen edit archive changed")
    with tarfile.open(archive, "r:gz") as bundle:
        data = bundle.extractfile("run_002/RAW_CASES.json").read()
    if hashlib.sha256(data).hexdigest() != RAW_SHA256:
        raise RuntimeError("Frozen edit observations changed")
    (target / "original_edit_RAW_CASES.json").write_bytes(data)
    freeze = {"utc_start": datetime.now(timezone.utc).isoformat(), "sources": sources,
              "edit_archive_sha256": ARCHIVE_SHA256, "edit_raw_sha256": RAW_SHA256,
              "validation_tolerance": 1e-10, "retention_pair_tolerance": 1e-9,
              "precision_digits": [64, 128, 256], "scalar_iteration_budget": 256,
              "environment": {"python": sys.version, "platform": platform.platform()},
              "scope": "Development validation of retained successful edit fixtures; no new edit, optimization or task training"}
    write(target / "SOURCE_INPUT_FREEZE.json", freeze)
    env = os.environ.copy()
    env["HCSN_NETWORK_ENCLOSURE_EVIDENCE"] = str(target / "UNIT_RAW.json")
    unit_start = time.perf_counter()
    completed = subprocess.run([sys.executable, str(directory / "test_enclosed_network.py")],
                               cwd=directory, env=env, capture_output=True)
    unit_seconds = time.perf_counter() - unit_start
    (target / "unittest_stdout.txt").write_bytes(completed.stdout)
    (target / "unittest_stderr.txt").write_bytes(completed.stderr)
    receipt = {"unittest_exit_code": completed.returncode, "unittest_process_seconds": unit_seconds,
               "replay_started": completed.returncode == 0}
    if completed.returncode == 0:
        replay_start = time.perf_counter()
        results = replay(json.loads(data)["cases"])
        replay_seconds = time.perf_counter() - replay_start
        write(target / "REPLAY_RAW.json", results)
        required = [row for row in results["validations"] if row["required_acceptance"]]
        controls = [row for row in results["validations"] if not row["required_acceptance"]]
        summary = {"source_edit_cases": results["source_edit_cases"],
                   "required_validations": len(required),
                   "required_validations_accepted": sum(row["validation"]["accepted"] for row in required),
                   "old_model_target_controls": len(controls),
                   "old_model_target_controls_accepted": sum(row["validation"]["accepted"] for row in controls),
                   "retention_pairs": results["retention_and_target_bounds"], "failures": results["failures"],
                   "maximum_required_fixed_point_error_upper": str(max(Decimal(row["validation"]["best_enclosure"]["fixed_point_error_upper"])
                        for row in required if row["validation"]["accepted"])),
                   "scalar_calls": sum(row["validation"]["counts"]["scalar_enclosure_calls"] for row in results["validations"]),
                   "replay_seconds": replay_seconds, "weight_optimization_steps": 0,
                   "fixed_point_iteration_steps": 0, "new_training_examples": 0,
                   "passed": not results["failures"]}
        write(target / "REPLAY_SUMMARY.json", summary)
        receipt.update({"replay_seconds": replay_seconds, "replay_passed": summary["passed"]})
    receipt["sources_unchanged_after_run"] = all(digest(directory / name) == value["sha256"] for name, value in sources.items())
    receipt["controller_seconds_after_imports"] = time.perf_counter() - started
    receipt["wall_scope"] = "Unit subprocess includes imports; controller timer starts after imports and includes freeze, subprocess, replay and data writes"
    write(target / "EXECUTION.json", receipt)
    write(target / "FILES.json", {str(path.relative_to(target)): {"bytes": path.stat().st_size, "sha256": digest(path)}
                                  for path in sorted(target.rglob("*")) if path.is_file()})
    print(json.dumps(receipt, indent=2))
    return 0 if completed.returncode == 0 and receipt.get("replay_passed") and receipt["sources_unchanged_after_run"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
