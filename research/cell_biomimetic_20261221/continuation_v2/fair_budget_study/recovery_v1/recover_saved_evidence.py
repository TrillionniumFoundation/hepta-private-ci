"""Recover metadata from a completed scientific table set after tail failure.

Never import the training implementation, generate random data, call solve, or
invoke native. Original run/source/evidence files are opened read-only. A separate
symlink view combines untouched raw files with explicitly recovered metadata.
"""
import os
for _name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_name] = "1"
import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import sys
import time
import numpy as np

FROZEN_SHA = "361b718992128f3d90cf4fdfca97b7faafe66bc6e8898fabc5d00855d72916bd"
FAILED_ARCHIVE_SHA = "d9ba9e25e777936ed83de257bed0bd5e7209d153e2c8a8dd4ba14a8771d08394"
DECLARED_PRIMARY = "pred6_mem2; fixed 8 numeric slots, with reduced PRED basis and explicit metadata/costs"
PRIMARY_ID = "pred6_mem2"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def timestamp():
    return datetime.now(timezone.utc).isoformat()


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n")


def rows(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def manifest(directory):
    return {str(p.relative_to(directory)): {"sha256": sha(p), "bytes": p.stat().st_size}
            for p in sorted(directory.rglob("*")) if p.is_file()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--original-run", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--analysis-script", type=Path, required=True)
    args = parser.parse_args()
    wall, cpu, started = time.perf_counter_ns(), time.process_time_ns(), timestamp()
    original, out = args.original_run.resolve(), args.output.resolve()
    source, raw = original / "source", original / "evidence_v1"
    if raw in out.parents or source in out.parents or out == raw or out == source:
        raise ValueError("Recovery must not write into original evidence or source")
    out.mkdir(parents=True, exist_ok=False)
    metadata, view = out / "metadata", out / "view"
    metadata.mkdir()
    view.mkdir()
    source_before, raw_before = manifest(source), manifest(raw)
    if sha(source / "SOURCE_FREEZE.json") != FROZEN_SHA:
        raise AssertionError("Wrong frozen scientific run")
    freeze = json.loads((source / "SOURCE_FREEZE.json").read_text())
    for name, expected in freeze["files"].items():
        if sha(source / name) != expected:
            raise AssertionError("Original source changed " + name)
    original_status = json.loads((original / "CAPSULE_RESULT.json").read_text())
    if original_status["status"] != "FAILED_OR_INCOMPLETE" or original_status["stages"][0]["returncode"] != 1:
        raise AssertionError("Recovery is for the documented failed capsule only")
    stderr = (original / "stage_0.stderr.txt").read_text()
    if "ValueError: max() iterable argument is empty" not in stderr:
        raise AssertionError("Unexpected original failure")
    archives = list(original.parent.glob("EVIDENCE.tar.gz"))
    if not archives:
        archives = list(original.parent.glob("*.tar.gz"))
    archive_checks = [{"name": p.name, "bytes": p.stat().st_size, "sha256": sha(p)} for p in archives]
    if not any(r["sha256"] == FAILED_ARCHIVE_SHA for r in archive_checks):
        raise AssertionError("Original failed archive not found or changed")
    cfg = json.loads((source / "PROTOCOL.json").read_text())
    if cfg["primary_candidate"] != DECLARED_PRIMARY:
        raise AssertionError("Description-to-ID repair must match the frozen declaration exactly")
    candidate_ids = [m["name"] for m in cfg["candidates"]]
    if candidate_ids.count(PRIMARY_ID) != 1:
        raise AssertionError("Frozen candidate identifier not unique")
    all_metrics, fits = [], []
    for seed in cfg["seeds"]:
        directory = raw / ("seed_" + str(seed))
        current = rows(directory / "metrics.csv")
        if len(current) != 1600:
            raise AssertionError("Incomplete per-seed metric table")
        all_metrics.extend(current)
        current_fits = json.loads((directory / "fit_costs.json").read_text())
        if sorted(r["model"] for r in current_fits) != sorted(candidate_ids):
            raise AssertionError("Incomplete original fit records")
        fits.extend(current_fits)
    if len(all_metrics) != 12800 or sum(r["fit_calls"] for r in fits) != 80:
        raise AssertionError("Do not reconstruct a partially trained experiment")
    selected = [r for r in all_metrics if r["model"] == PRIMARY_ID
                and int(r["events"]) > cfg["train_events"] and r["target"] in cfg["targets"][3:]]
    if len(selected) != 256:
        raise AssertionError("Unexpected predeclared primary condition count")
    paired = rows(raw / "paired_contrasts.csv")
    dynamic = []
    for record in paired:
        if record["scope"] == "all_long" and record["candidate"] == PRIMARY_ID and record["baseline"] == "pred8" and record["target"] in cfg["targets"][:3]:
            r = dict(record)
            for key in ("paired_mean_difference", "paired_difference_seed_sd"):
                r[key] = float(r[key])
            for key in ("seeds_strictly_better", "seeds"):
                r[key] = int(r[key])
            dynamic.append(r)
    if len(dynamic) != 3:
        raise AssertionError("Missing frozen dynamic comparisons")
    decisions = {"status": "RECOVERED_METADATA", "original_process_status": "FAILED_AFTER_COMPLETE_METRIC_TABLES",
        "primary_candidate": PRIMARY_ID, "original_primary_description": DECLARED_PRIMARY,
        "selection_changed": False, "cue_threshold": 1e-4, "cue_conditions_checked": len(selected),
        "all_seed_long_condition_cue_threshold_pass": all(float(r["nmse"]) < 1e-4 for r in selected),
        "largest_primary_cue_nmse": max(float(r["nmse"]) for r in selected),
        "dynamic_tolerance": 0.01, "descriptive_only_not_population_noninferiority": True,
        "dynamic_paired_differences": dynamic}
    write_json(metadata / "PREDECLARED_DECISIONS.json", decisions)
    checks, fast_error, trace_events = [], 0.0, 0
    for seed in cfg["seeds"]:
        directory = raw / ("seed_" + str(seed))
        for family in cfg["test_families"]:
            for trace in rows(directory / (family + "__memory_trace.csv")):
                if trace["first_present"] != trace["latest_present"]:
                    raise AssertionError("Saved flag trace mismatch")
                trace_events += 1
            for n in cfg["test_events"]:
                with np.load(directory / (family + "__n" + str(n) + ".npz")) as saved:
                    fast_error = max(fast_error, float(np.max(np.abs(saved["pred8__features"] - saved["pred8_mem2__features"][:, :8]))))
                    for candidate in cfg["candidates"]:
                        if candidate["memory"]:
                            error = float(np.max(np.abs(saved[candidate["name"] + "__features"][:, -2:] - saved["labels"][:, 3:])))
                            if error != 0:
                                raise AssertionError("Stored cue value mismatch")
                            checks.append({"seed": seed, "family": family, "events": n,
                                "model": candidate["name"], "memory_value_max_error": error,
                                "valid_rows": int(saved["present"].sum()), "rows": len(saved["present"])})
    if fast_error != 0:
        raise AssertionError("MEM sidecar changed saved PRED fast state")
    write_json(metadata / "MEM_INVARIANTS.json", {"status": "RECOVERED_FROM_SAVED_ARRAYS",
        "finite_checked_prefixes": len(checks), "all_memory_values_match_saved_labels": True,
        "first_and_latest_valid_flags_equal_in_saved_traces": True,
        "saved_trace_events": trace_events, "pred8_vs_pred8_mem2_fast_state_max_error": fast_error,
        "gate_learning": False, "independent_event_selection": "subsequently checked by unchanged frozen verifier",
        "records": checks})
    write_json(metadata / "PROTOCOL_USED.json", cfg)
    (metadata / "SOURCE_FREEZE_USED.json").write_bytes((source / "SOURCE_FREEZE.json").read_bytes())
    result = {"schema": "hepta.fair-budget-persistent-memory.recovered-results.v1",
        "status": "RECOVERED_POSTPROCESSING", "original_process_status": "FAILED_OR_INCOMPLETE",
        "original_returncode": 1, "original_error": "primary candidate description compared as exact model ID",
        "execution": "Original CPU NumPy scientific rows retained unchanged; no scientific rerun in recovery",
        "execution_location_operator_label": original_status["execution_location_operator_label"],
        "source_freeze_sha256": FROZEN_SHA, "started_utc": None, "completed_utc": None,
        "original_outer_failed_capsule_wall_seconds_reported_by_parent": 2.6335,
        "outer_wall_scope": "failed outer capsule, not recovered pipeline or scientific main CPU time",
        "wall_ns": None, "cpu_ns": None, "process_peak_rss_bytes": None,
        "unrecoverable_fields": "Original process did not write its tail environment/wall/CPU/RSS; do not infer them from recovery",
        "seeds": cfg["seeds"], "fits": len(fits), "metric_rows": len(all_metrics),
        "deployment_ledger_rows": sum(len(rows(raw / ("seed_" + str(s)) / "deployment_costs.csv")) for s in cfg["seeds"]),
        "native_calls": 0, "kernel_updates": 0, "gate_learning": False, "test_selected_weights": False,
        "recovery_fits": 0, "recovery_random_data_generated": False,
        "statistics_unit": "seed; horizons share prefixes and families share input values",
        "provider_attestation": "Original remote execution receipt retained by root; not inferred from NumPy or operator label"}
    write_json(metadata / "RESULT.json", result)
    provenance = {"schema": "hepta.fair-budget.recovery-provenance.v1", "started_utc": started,
        "original_run": str(original), "original_failed_archive_sha256": FAILED_ARCHIVE_SHA,
        "archive_observations": archive_checks, "original_capsule_result_sha256": sha(original / "CAPSULE_RESULT.json"),
        "original_stderr_sha256": sha(original / "stage_0.stderr.txt"), "original_source_freeze_sha256": FROZEN_SHA,
        "recovery_source_sha256": sha(Path(__file__)), "analysis_source_sha256": sha(args.analysis_script),
        "canonical_primary_id": PRIMARY_ID, "primary_resolution": "literal frozen description and candidate-table identity; no test ranking",
        "recovery_environment": {"python": platform.python_version(), "numpy": np.__version__, "platform": platform.platform()},
        "original_cpu_wall_rss": "unknown; original tail never wrote them", "new_fits": 0,
        "new_random_data": False, "native_calls": 0,
        "view_semantics": "absolute symlinks to immutable originals and separate recovered metadata; do not commit view symlinks"}
    write_json(metadata / "RECOVERY_PROVENANCE.json", provenance)
    write_json(out / "ORIGINAL_RAW_MANIFEST.json", {"files": raw_before})
    write_json(out / "ORIGINAL_SOURCE_MANIFEST.json", {"files": source_before})
    for origin in (raw, metadata):
        for name in manifest(origin):
            target = view / name
            if target.exists():
                raise AssertionError("Recovery must not replace an existing raw artifact")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.symlink_to((origin / name).resolve())
    combined = manifest(view)
    if any(record["bytes"] >= cfg["max_committed_file_bytes"] for record in combined.values()):
        raise AssertionError("Blob cap exceeded")
    write_json(metadata / "MANIFEST.json", {"schema": "hepta.fair-budget.recovered-view-manifest.v1",
        "files": combined, "total_payload_bytes": sum(r["bytes"] for r in combined.values()),
        "recovery_notice": "Original data plus separately reconstructed metadata; original capsule failed",
        "excludes": ["MANIFEST.json", "INDEPENDENT_CHECK.json"]})
    (view / "MANIFEST.json").symlink_to((metadata / "MANIFEST.json").resolve())
    command = [sys.executable, "-B", str(source / "verify_fair_budget.py"), "--evidence", str(view),
               "--expected-freeze-sha256", FROZEN_SHA, "--report", str(metadata / "INDEPENDENT_CHECK.json")]
    done = subprocess.run(command, capture_output=True, text=True, check=False)
    (out / "frozen_verifier.stdout.txt").write_text(done.stdout)
    (out / "frozen_verifier.stderr.txt").write_text(done.stderr)
    if done.returncode != 0:
        raise RuntimeError("Unchanged frozen verifier failed; preserve this recovery directory")
    (view / "INDEPENDENT_CHECK.json").symlink_to((metadata / "INDEPENDENT_CHECK.json").resolve())
    analysis = subprocess.run([sys.executable, "-B", str(args.analysis_script), "--evidence", str(view),
                                "--output", str(out / "analysis")], capture_output=True, text=True, check=False)
    (out / "analysis.stdout.txt").write_text(analysis.stdout)
    (out / "analysis.stderr.txt").write_text(analysis.stderr)
    if analysis.returncode != 0:
        raise RuntimeError("Saved-data report failed; science and verification preserved")
    if manifest(raw) != raw_before or manifest(source) != source_before:
        raise AssertionError("Original source or raw artifact changed during recovery")
    final = {"status": "RECOVERY_AND_INDEPENDENT_AUDIT_PASS", "original_process_status": "FAILED_OR_INCOMPLETE",
        "original_source_unchanged": True, "original_raw_unchanged": True,
        "original_raw_files": len(raw_before), "original_raw_bytes": sum(r["bytes"] for r in raw_before.values()),
        "original_fits_retained": len(fits), "original_metric_rows_retained": len(all_metrics),
        "new_fits": 0, "new_random_data": False, "native_calls": 0,
        "recovery_wall_ns": time.perf_counter_ns() - wall, "recovery_cpu_ns": time.process_time_ns() - cpu,
        "recovery_completed_utc": timestamp(), "output": str(out)}
    write_json(out / "RECOVERY_RESULT.json", final)
    print(json.dumps(final), flush=True)
    print(json.dumps(decisions), flush=True)
    print(done.stdout, end="", flush=True)


if __name__ == "__main__":
    main()
