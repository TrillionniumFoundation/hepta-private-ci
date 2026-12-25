"""R4 development-only revision after R3 qualification; reuse its scientific pipeline."""
import argparse
import json
import os
from pathlib import Path
import platform
import sys
import time
import traceback

import experiment_metro_r3 as r3

R3_MANIFEST = "results/metro_r3_source_freeze.json"
R3_MANIFEST_SHA = "4d478a44f1546abff5f0c9cd476b03dcaebaec5f4c34b4770f9224d31a84f422"
OFFICIAL_ARCHIVE_SHA = "b99aeabcbd6cc86f642da3a79d90883425798f58abd3b3302da2fa19dda73768"
EXPECTED_COUNTS = {"fit": 466, "selection": 426, "final": 1866}
EXPECTED_ROWS = {"source_rows": 48204, "canonical_rows": 40575,
                 "duplicate_rows_merged": 7629, "gaps": 2588}
PARENT_RECORDS = ("run.json", "source_access.json", "qualification.json", "canonicalization.json")
REAL_PARENT_SHA = {
    "run.json": "09d76fa66b895dc9dfbfb3e8247da36fb17f60bd36ef6a43da4eb43154ab8516",
    "source_access.json": "e728371ce2973d9d0f20daad19ddbf6fdc42d4e646a7d32f918e0631b52d543b",
    "qualification.json": "5edadefb86f0ccf2f64702cdb6aa42127e23a2d2c08ada6ad7ab83c9a7d71f05",
    "canonicalization.json": "8b6d348ee4fd4b0a9bea0620c7f46928c9081aa02c085d315257902bfeed1fec",
}
NO_SCORED_PARENT_FILES = ("fit.json", "selection.json", "predictions.npz", "FINAL_SCORE_ONCE.json", "final.json")


def verify_sources(root, args):
    if r3.digest(args.source_manifest) != args.expected_manifest_sha256:
        raise ValueError("R4 source manifest identity mismatch")
    if r3.digest(root / R3_MANIFEST) != R3_MANIFEST_SHA:
        raise ValueError("the original R3 source manifest changed")
    parent = json.loads((root / R3_MANIFEST).read_text())
    manifest = json.loads(Path(args.source_manifest).read_text())
    names = set(parent["files"]) | {R3_MANIFEST, "build.py", "experiment_metro_r4.py", "PRED_DEVELOPMENT_R4_ZH.md"}
    if set(manifest["files"]) != names or manifest.get("r3_source_manifest_sha256") != R3_MANIFEST_SHA:
        raise ValueError("R4 freeze must bind the complete R3 closure and R4 additions")
    if manifest.get("r3_result_sha256") != REAL_PARENT_SHA:
        raise ValueError("R4 freeze must bind the preserved real R3 small records")
    if len(parent["files"]) != 14:
        raise ValueError("unexpected R3 source closure")
    for name, expected in manifest["files"].items():
        if r3.digest(root / name) != expected:
            raise ValueError(f"frozen source changed: {name}")
    if any(manifest["files"][name] != expected for name, expected in parent["files"].items()):
        raise ValueError("R4 attempted to replace an original R3 source identity")
    if r3.digest(root / "NEXT_PRED_PROTOCOL_ZH.md") != r3.R2_SHA:
        raise ValueError("the original R2 bytes changed")
    return manifest, parent


def read_parent(args, parent_manifest):
    directory = Path(args.r3_results).resolve()
    records, hashes = {}, {}
    for name in PARENT_RECORDS:
        payload = (directory / name).read_bytes()
        hashes[name] = r3.sha256(payload).hexdigest()
        records[name] = json.loads(payload)
    execution = records["run.json"]
    if (execution.get("outcome") != "data_eligibility_failed"
            or any(execution.get(flag) is not False for flag in ("fit_started", "selection_scored", "final_scored"))
            or execution.get("synthetic_fixture") is not args.synthetic_fixture
            or execution.get("source_manifest_sha256") != R3_MANIFEST_SHA
            or execution.get("source_files") != parent_manifest["files"]
            or any((directory / name).exists() for name in NO_SCORED_PARENT_FILES)):
        raise ValueError("R3 parent is not the preserved pre-fit qualification failure")
    source = records["source_access.json"]
    required_kind = "synthetic_contract_check" if args.synthetic_fixture else "public_prospective_development"
    if source.get("source_kind") != required_kind:
        raise ValueError("R3 source kind and requested run mode disagree")
    if not args.synthetic_fixture:
        if hashes != REAL_PARENT_SHA:
            raise ValueError("the original real R3 record bytes changed")
        if source.get("archive_sha256") != OFFICIAL_ARCHIVE_SHA or source.get("metadata_url") != r3.PAGE:
            raise ValueError("R3 official source identity mismatch")
    if records["qualification.json"].get("eligible") is not False:
        raise ValueError("R4 requires the original failed R3 qualification")
    return directory, records, hashes


def run(args):
    root = Path(__file__).resolve().parent
    # The imported helper owns this counter. A fresh process avoids resetting or
    # replacing any parent function, global scientific setting, or prior result.
    if r3._ARTIFACT_IO_SECONDS != 0.0:
        raise RuntimeError("R4 requires a fresh process; a previous run cannot be resumed")
    manifest, parent_manifest = verify_sources(root, args)
    parent_dir, records, record_hashes = read_parent(args, parent_manifest)
    out = Path(args.output).resolve()
    if out == parent_dir or parent_dir in out.parents or out in parent_dir.parents:
        raise ValueError("R4 output must be separate from the preserved R3 result tree")
    receipt = json.loads(Path(args.build_receipt).read_text())
    if receipt["source_sha256"] != r3.digest(root / "readout_signed.hepta"):
        raise ValueError("native build does not match the frozen signed HIA source")
    reader = r3.SignedReadout(args.native, expected_sha256=receipt["image_sha256"])
    out.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    progress = {"revision": "R4", "release_commit": args.release_commit,
                "source_manifest_sha256": r3.digest(args.source_manifest), "source_files": manifest["files"],
                "r3_source_manifest_sha256": R3_MANIFEST_SHA, "r3_record_sha256": record_hashes,
                "r3_release_commit": records["run.json"]["release_commit"],
                "r3_fit_started": False, "r3_selection_scored": False, "r3_final_scored": False,
                "conditional_on_r3_qualification_revision": True, "fit_minimum": 400,
                "build": receipt, "python": platform.python_version(), "numpy": r3.np.__version__,
                "machine": platform.machine(), "synthetic_fixture": args.synthetic_fixture,
                "thread_environment": {k: os.environ.get(k) for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")},
                "fit_started": False, "selection_scored": False, "final_scored": False,
                "independent_project_unseen_confirmation": False}
    r3.save(out / "run_started.json", progress)
    timings = {"download_seconds": 0.0}
    try:
        tick = time.perf_counter()
        archive = Path(args.archive)
        actual_sha = r3.digest(archive)
        if actual_sha != records["source_access.json"]["archive_sha256"]:
            raise ValueError("R4 archive differs from the original R3 archive")
        if args.synthetic_fixture:
            if actual_sha == OFFICIAL_ARCHIVE_SHA:
                raise ValueError("the official archive cannot be marked synthetic")
        elif actual_sha != OFFICIAL_ARCHIVE_SHA:
            raise ValueError("R4 requires the frozen official R3 ZIP")
        timings["archive_reuse_verification_seconds"] = time.perf_counter() - tick
        r3.save(out / "source_access.json", {"source_kind": "synthetic_contract_check" if args.synthetic_fixture
                else "r3_official_archive_reuse_after_qualification_revision", "archive_sha256": actual_sha,
                "download_performed": False, "original_r3_source_access": records["source_access.json"],
                "r3_record_sha256": record_hashes})
        r3.save(out / "parent_r3_records.json", records)
        tick = time.perf_counter()
        rows, clock, canonical = r3.load_archive(archive)
        timings["parse_canonicalize_seconds"] = time.perf_counter() - tick
        if canonical != records["canonicalization.json"]:
            raise ValueError("canonicalization differs from the original R3 record")
        r3.save(out / "canonicalization.json", canonical)
        r3.save_npz(out / "canonical.npz", rows=rows, clock=clock)
        n = len(rows)
        b1, b2 = int(.4 * n), int(.6 * n)
        bounds = {"fit": [0, b1], "selection": [b1 + 174, b2], "final": [b2 + 174, n]}
        ends = {name: r3.windows(clock, *limits) for name, limits in bounds.items()}
        weeks = sorted({r3.iso_week(clock[t]) for t in ends["final"]})
        counts = {name: len(value) for name, value in ends.items()}
        original_eligible = counts["fit"] >= 512 and counts["selection"] >= 256 and counts["final"] >= 512 and len(weeks) >= 12
        original_qualification = {"bounds": bounds, "endpoint_counts": counts, "final_iso_weeks": weeks,
                                  "eligible": original_eligible, "qualification_uses_clocks_and_completeness_only": True}
        if original_qualification != records["qualification.json"] or counts != records["run.json"]["counts"]:
            raise ValueError("R3 qualification could not be reproduced exactly")
        if not args.synthetic_fixture:
            if (counts != EXPECTED_COUNTS or len(weeks) != 85
                    or any(canonical.get(key) != value for key, value in EXPECTED_ROWS.items())):
                raise ValueError("R4 real-data counts, rows or 85 ISO weeks changed")
        eligible = counts["fit"] >= 400 and counts["selection"] >= 256 and counts["final"] >= 512 and len(weeks) >= 12
        r3.save(out / "qualification.json", {**original_qualification, "eligible": eligible,
                "r3_eligible": False, "r3_exact_qualification_reproduced": True,
                "fit_minimum": 400, "r3_fit_minimum": 512, "conditional_on_r3_qualification_revision": True,
                "fixed_real_counts_verified": not args.synthetic_fixture})
        r3.save_npz(out / "indices.npz", **ends)
        if not eligible:
            timings["parent_result_write_compress_hash_seconds_before_run_summary"] = r3._ARTIFACT_IO_SECONDS
            r3.save(out / "run.json", {**progress, "outcome": "data_eligibility_failed", "counts": counts,
                                      "timings": timings, "total_seconds": time.perf_counter() - started})
            return 3
        return r3.scientific_run(rows, clock, bounds, ends, args, out, reader, progress, timings, started)
    except Exception as error:
        r3.save(out / "failure.json", {**progress, "error_type": type(error).__name__, "error": str(error),
                "final_marker_exists": (out / "FINAL_SCORE_ONCE.json").exists(), "timings": timings})
        (out / "failure_traceback.txt").write_text(traceback.format_exc())
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for argument in ("source-manifest", "expected-manifest-sha256", "release-commit", "native", "build-receipt",
                     "archive", "output", "r3-results"):
        parser.add_argument("--" + argument, required=True)
    parser.add_argument("--synthetic-fixture", action="store_true")
    sys.exit(run(parser.parse_args()))
