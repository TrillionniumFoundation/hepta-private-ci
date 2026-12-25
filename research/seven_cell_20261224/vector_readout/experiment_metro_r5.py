"""R5 guarded entry: archive reuse, fixed qualification, then two-arm science."""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import sys
import time
import traceback

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import numpy as np

import experiment_metro_r3 as io
from freeze_metro_r5 import digest, verify_manifest
from metro_analysis import iso_week
from metro_r5_science import scientific_run
from metro_state import load_archive, windows
from pinned_image import load_pinned_readout

OFFICIAL_ARCHIVE_SHA = "b99aeabcbd6cc86f642da3a79d90883425798f58abd3b3302da2fa19dda73768"
OFFICIAL_CANONICAL_SHA = "498d2e4f391b5fc406f20e899cfaf2f55845f0d0f5e8a9dcd334fe2a46e02368"
REAL_COUNTS = {"fit": 466, "selection": 426, "final": 1866}


def run(args):
    started = time.perf_counter()
    if io._ARTIFACT_IO_SECONDS != 0:
        raise RuntimeError("R5 requires a fresh scientific process")
    root = Path(__file__).resolve().parent
    manifest = verify_manifest(root, args.source_manifest, args.expected_manifest_sha256)
    timings = {"source_verification_seconds": time.perf_counter() - started, "download_seconds": 0.0}
    out = Path(args.output).resolve()
    out.mkdir(parents=True, exist_ok=False)
    progress = {"revision": "R5", "started_utc": datetime.now(timezone.utc).isoformat(),
        "release_commit": args.release_commit, "synthetic_fixture": args.synthetic_fixture,
        "post_R4_exposure_development": True, "independent_project_unseen_confirmation": False,
        "fit_started": False, "selection_scored": False, "final_scored": False,
        "source_manifest_sha256": args.expected_manifest_sha256, "source_files": manifest["files"],
        "python": platform.python_version(), "numpy": np.__version__, "machine": platform.machine(),
        "thread_environment": {name: os.environ.get(name) for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")}}
    io.save(out / "run_started.json", progress)
    try:
        args.native, args.source_manifest = Path(args.native).resolve(strict=True), Path(args.source_manifest).resolve(strict=True)
        receipt_bytes = Path(args.build_receipt).read_bytes()
        receipt = json.loads(receipt_bytes)
        if (receipt["source_sha256"] != digest(root / "readout_signed.hepta")
                or receipt["foreign_export"] != "readout_signed" or receipt["profile"] != "signed-affine-q24-v1"):
            raise ValueError("R5 native receipt is not the frozen signed readout profile")
        tick = time.perf_counter()
        reader = load_pinned_readout(args.native, selected_image_sha256=receipt["image_sha256"],
                                    selected_process_image_sha256=args.process_image_sha256,
                                    export="readout_signed")
        timings["image_bootstrap_seconds"] = time.perf_counter() - tick
        if receipt["image_bytes"] != reader.image_observation["primary_image_bytes"]:
            raise ValueError("R5 image extent differs from accepted build receipt")
        progress["build"], progress["image_observation"] = receipt, reader.image_observation
        io.save(out / "source_identity.json", {"manifest_sha256": args.expected_manifest_sha256,
            "manifest": manifest, "build_receipt_sha256": sha256(receipt_bytes).hexdigest(),
            "build": receipt, "image_observation": reader.image_observation})
        tick = time.perf_counter()
        archive_sha = digest(args.archive)
        if (not args.synthetic_fixture and archive_sha != OFFICIAL_ARCHIVE_SHA) or (args.synthetic_fixture and archive_sha == OFFICIAL_ARCHIVE_SHA):
            raise ValueError("R5 archive identity and synthetic/real mode disagree")
        timings["archive_reuse_verification_seconds"] = time.perf_counter() - tick
        io.save(out / "source_access.json", {"archive_sha256": archive_sha, "download_performed": False,
            "source_kind": "synthetic_contract_check" if args.synthetic_fixture else "post_R4_exposure_official_archive_reuse"})
        tick = time.perf_counter()
        rows, clock, canonical = load_archive(args.archive)
        timings["parse_canonicalize_seconds"] = time.perf_counter() - tick
        if canonical["archive_sha256"] != archive_sha:
            raise ValueError("R5 archive bytes changed between admission and canonicalization")
        if args.synthetic_fixture and canonical["canonical_sha256"] == OFFICIAL_CANONICAL_SHA:
            raise ValueError("the official canonical data cannot be classified as synthetic")
        if not args.synthetic_fixture and (canonical["canonical_sha256"] != OFFICIAL_CANONICAL_SHA or len(rows) != 40575):
            raise ValueError("R5 real canonical data changed")
        io.save(out / "canonicalization.json", canonical)
        n = len(rows)
        bounds = {"fit": [0, int(.4 * n)], "selection": [int(.4 * n) + 174, int(.6 * n)],
                  "final": [int(.6 * n) + 174, n]}
        ends = {name: windows(clock, *limits) for name, limits in bounds.items()}
        counts = {name: len(value) for name, value in ends.items()}
        weeks = sorted({iso_week(clock[t]) for t in ends["final"]})
        eligible = counts["fit"] >= 400 and counts["selection"] >= 256 and counts["final"] >= 512 and len(weeks) >= 12
        if not args.synthetic_fixture and (counts != REAL_COUNTS or len(weeks) != 85):
            raise ValueError("R5 must reproduce the same real endpoints and 85 weeks")
        io.save(out / "qualification.json", {"bounds": bounds, "endpoint_counts": counts,
            "final_iso_weeks": weeks, "eligible": eligible, "fixed_real_counts_verified": not args.synthetic_fixture,
            "uses_only_timestamps_and_completeness": True})
        io.save_npz(out / "indices.npz", **ends)
        if not eligible:
            timings["parent_result_write_compress_hash_seconds_before_summary"] = io._ARTIFACT_IO_SECONDS
            io.save(out / "run.json", {**progress, "outcome": "data_eligibility_failed", "counts": counts,
                                       "timings": timings, "total_seconds": time.perf_counter() - started})
            return 3
        return scientific_run(rows, clock, bounds, ends, args, out, reader, progress, timings, started)
    except BaseException as error:
        io.save(out / "failure.json", {**progress, "error_type": type(error).__name__, "error": str(error),
            "timings": timings, "final_marker_exists": (out / "FINAL_SCORE_ONCE.json").exists()})
        (out / "failure_traceback.txt").write_text(traceback.format_exc())
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("archive", "output", "native", "build-receipt", "process-image-sha256",
                 "source-manifest", "expected-manifest-sha256", "release-commit"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--synthetic-fixture", action="store_true")
    sys.exit(run(parser.parse_args()))
