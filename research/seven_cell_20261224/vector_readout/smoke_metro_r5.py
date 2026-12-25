"""Finite artificial-archive CLI checks; never downloads or opens real Metro data."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from freeze_metro_r5 import digest, write_manifest
from pinned_image import observed_process_image_sha256
from smoke_metro_r3 import fixture


def main():
    parser = argparse.ArgumentParser()
    for name in ("image", "receipt", "workdir"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    work = Path(args.workdir).resolve()
    work.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    manifest = work / "source_freeze.json"
    manifest_sha = write_manifest(root, manifest)
    process_sha = observed_process_image_sha256()
    complete_archive, small_archive = work / "complete_synthetic.zip", work / "small_synthetic.zip"
    fixture(complete_archive, 12400)
    fixture(small_archive, 2000)
    common = {"native": str(Path(args.image).resolve()), "build-receipt": str(Path(args.receipt).resolve()),
              "source-manifest": str(manifest), "expected-manifest-sha256": manifest_sha,
              "process-image-sha256": process_sha, "release-commit": "unpublished-R5-synthetic-only"}
    report = {"synthetic_only": True, "real_data_accessed": False, "real_R5_run_performed": False,
              "source_manifest_sha256": manifest_sha, "source_files": json.loads(manifest.read_text())["files"],
              "image_sha256": digest(args.image), "process_image_sha256": process_sha, "commands": []}
    environment = dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1")

    def command(name, archive, *, output=None, synthetic=True, changes=None):
        options = {**common, "archive": str(archive), "output": str(output or work / name), **(changes or {})}
        argv = [sys.executable, "-B", str(root / "experiment_metro_r5.py")]
        for key, value in options.items():
            argv += ["--" + key, value]
        if synthetic:
            argv.append("--synthetic-fixture")
        tick = time.perf_counter()
        result = subprocess.run(argv, capture_output=True, text=True, timeout=60, check=False, env=environment)
        (work / f"{name}.stdout.txt").write_text(result.stdout)
        (work / f"{name}.stderr.txt").write_text(result.stderr)
        report["commands"].append({"name": name, "exit_code": result.returncode,
            "seconds": time.perf_counter() - tick, "stdout_sha256": digest(work / f"{name}.stdout.txt"),
            "stderr_sha256": digest(work / f"{name}.stderr.txt")})
        return result.returncode

    try:
        if command("complete", complete_archive) != 0:
            raise AssertionError("R5 artificial complete pipeline failed; retain its stderr/failure artifacts")
        complete = work / "complete"
        execution = json.loads((complete / "run.json").read_text())
        final = json.loads((complete / "final.json").read_text())
        checks = json.loads((complete / "checks.json").read_text())
        costs = json.loads((complete / "costs.json").read_text())
        if (execution["outcome"] != "completed" or set(final["scores"]) != {"A", "B", "previous_week"}
                or set(final["float64_same_models"]) != {"A", "B"} or execution["completed_head_solves"] != 4):
            raise AssertionError("R5 artificial pipeline omitted a fixed model or fit")
        if not all(x["all_float_integer_and_final_state_bytes_equal"] for x in checks["recovery"].values()) or set(checks["recovery"]) != {"A", "B"}:
            raise AssertionError("R5 fresh-process recovery checks incomplete")
        for child in (x["child"] for x in checks["recovery"].values()):
            observation = child["image_observation"]
            if (not observation["selected_export_mapping_matches_owned_image"]
                    or observation["primary_image_sha256"] != report["image_sha256"]
                    or observation["process_image_sha256"] != process_sha):
                raise AssertionError("R5 recovery child did not independently pin its accepted image/process")
        if any(set(costs[arm]["complete_stream"]["paths"]) != {"native_batch", "native_scalar", "numpy_float64"} for arm in ("A", "B")):
            raise AssertionError("R5 complete costs omitted a backend")
        frozen = json.loads((complete / "predictions_frozen.json").read_text())
        if any(digest(complete / name) != expected for name, expected in frozen.items()):
            raise AssertionError("R5 protected artifacts changed after their scoring marker")
        final_sha, marker_sha = digest(complete / "final.json"), digest(complete / "FINAL_SCORE_ONCE.json")
        if command("repeat_refused", complete_archive, output=complete) == 0:
            raise AssertionError("R5 allowed an already used output directory")
        if digest(complete / "final.json") != final_sha or digest(complete / "FINAL_SCORE_ONCE.json") != marker_sha:
            raise AssertionError("R5 retry refusal changed the original final or marker")
        if command("small", small_archive) != 3:
            raise AssertionError("R5 small artificial archive did not stop at qualification")
        if any((work / "small" / name).exists() for name in ("fit.json", "selection.json", "FINAL_SCORE_ONCE.json", "final.json")):
            raise AssertionError("R5 qualification failure reached scientific fitting/scoring")
        bad = json.loads(manifest.read_text())
        bad["files"]["metro_r5_state.py"] = "0" * 64
        bad_manifest = work / "bad_source_manifest.json"
        bad_manifest.write_text(json.dumps(bad, sort_keys=True))
        if command("bad_source", complete_archive, changes={"source-manifest": str(bad_manifest),
                "expected-manifest-sha256": digest(bad_manifest)}) == 0 or (work / "bad_source").exists():
            raise AssertionError("R5 wrong source identity was not rejected before output/data access")
        bad_receipt = json.loads(Path(args.receipt).read_text())
        bad_receipt["image_sha256"] = "1" * 64
        receipt_path = work / "bad_receipt.json"
        receipt_path.write_text(json.dumps(bad_receipt, sort_keys=True))
        for name, changes in (("bad_image", {"build-receipt": str(receipt_path)}),
                              ("bad_process", {"process-image-sha256": "1" * 64})):
            if command(name, complete_archive, changes=changes) == 0 or (work / name / "source_access.json").exists():
                raise AssertionError(f"R5 {name} admission did not stop before archive access")
        if command("wrong_real_archive", complete_archive, synthetic=False) == 0 or (work / "wrong_real_archive" / "canonicalization.json").exists():
            raise AssertionError("R5 real mode accepted a generated archive")
        report.update(status="passed", all_two_arms_and_weekly_baseline=True,
            four_head_solves=True, two_independently_pinned_fresh_process_recoveries=True,
            complete_three_path_and_baseline_costs=True, same_output_retry_refused=True,
            insufficient_data_stops_before_fit=True, wrong_source_image_process_archive_refused=True,
            complete_counts=execution["counts"], final_sha256=final_sha,
            final_marker_sha256=marker_sha, run_sha256=digest(complete / "run.json"))
    except BaseException as error:
        report.update(status="failed", error_type=type(error).__name__, error=str(error))
        raise
    finally:
        report["seconds"] = time.perf_counter() - started
        (work / "smoke_summary.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
        print(json.dumps({key: value for key, value in report.items() if key != "source_files"}, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
