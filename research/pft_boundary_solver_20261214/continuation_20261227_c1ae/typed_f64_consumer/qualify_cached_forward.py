"""Frozen 96-row replay only; no fitting, source mutation, or held-out access."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import time
import traceback

import numpy as np


def identity(path):
    path = Path(path)
    return {"bytes": path.stat().st_size, "sha256": hashlib.file_digest(path.open("rb"), "sha256").hexdigest()}


def check(path, expected):
    observed = identity(path)
    if observed != expected:
        raise ValueError(f"identity mismatch for {Path(path).name}: {observed}")
    return observed


def save_json(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


def save_array(path, array):
    with Path(path).open("xb") as stream:
        stream.write(np.asarray(array, dtype="<f8", order="C").tobytes(order="C"))


def main():
    parser = argparse.ArgumentParser()
    for name in ["profile", "profile-sha256", "binary", "binary-sha256", "fit", "peer-0", "peer-1", "central", "out"]:
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    try:
        if any(os.environ.get(name) != "1" for name in ["OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"]):
            raise ValueError("single-thread environment was not set before NumPy import")
        profile_dir = Path(args.profile)
        profile_file = profile_dir / "PROFILE.json"
        if identity(profile_file)["sha256"] != args.profile_sha256:
            raise ValueError("profile SHA mismatch")
        profile = json.loads(profile_file.read_text())
        for name, expected in profile["files"].items():
            check(profile_dir / name, expected)
        if identity(args.binary)["sha256"] != args.binary_sha256:
            raise ValueError("binary SHA mismatch")
        plan = json.loads((profile_dir / "VERIFICATION_PROTOCOL.json").read_text())
        for arg, key in [(args.fit, "fit"), (args.peer_0, "peer_0"), (args.peer_1, "peer_1"), (args.central, "central")]:
            check(arg, plan["inputs"][key]["file"])
        prepared = out / "prepared"
        prepared.mkdir()
        rust_out = out / "rust"
        rust_out.mkdir()
        owner_arrays = []
        for owner, path in enumerate([args.peer_0, args.peer_1]):
            array = np.load(path, allow_pickle=False)
            if array.dtype != np.dtype("<f8") or array.shape != (25152, 9) or not np.all(np.isfinite(array)):
                raise ValueError("checkpoint layout or finite condition rejected")
            raw = prepared / f"owner_{owner}.f64le.bin"
            save_array(raw, array)
            check(raw, plan["inputs"][f"peer_{owner}"]["raw"])
            owner_arrays.append(array)
        central = np.load(args.central, allow_pickle=False)
        if central.dtype != np.dtype("<f8") or central.shape != (50304, 9) or not np.all(np.isfinite(central)):
            raise ValueError("reference checkpoint rejected")
        if not np.array_equal(np.concatenate(owner_arrays, axis=0), central):
            raise ValueError("owner checkpoint differs from original central checkpoint")
        with np.load(args.fit, allow_pickle=False) as archive:
            if set(archive.files) != {f"{split}_{name}" for split in ["train", "protection"] for name in ["z", "phi", "y", "task"]}:
                raise ValueError("FIT_INPUTS member set rejected")
            base_rows, feature_rows = [], []
            for split, rows in [("train", 64), ("protection", 32)]:
                z, phi = archive[f"{split}_z"], archive[f"{split}_phi"]
                if z.shape != (rows, 50304) or z.dtype != np.float32 or phi.shape != (rows, 9) or phi.dtype != np.float64:
                    raise ValueError("frozen cache layout rejected")
                if not np.all(np.isfinite(z)) or not np.all(np.isfinite(phi)):
                    raise ValueError("frozen cache finite condition rejected")
                base_rows.append(z.astype(np.float64))
                feature_rows.append(phi)
            base, phi = np.concatenate(base_rows), np.concatenate(feature_rows)
        save_array(prepared / "base.f64le.bin", base)
        save_array(prepared / "phi.f64le.bin", phi)
        save_json(prepared / "PREPARED.json", {
            "schema": "pft.typed-f64.frozen-cache-conversion.v1",
            "rows": ["train:0..63", "protection:0..31"],
            "source_fit_sha256": plan["inputs"]["fit"]["file"]["sha256"],
            "read_members": ["train_z", "train_phi", "protection_z", "protection_phi"],
            "files": {p.name: identity(p) for p in sorted(prepared.iterdir())},
        })
        preparation_seconds = time.monotonic() - started
        binary = Path(args.binary).resolve()
        invocation = [str(binary), str(profile_dir.resolve()), str(prepared.resolve()), str(rust_out.resolve())]
        rust_started = time.monotonic()
        with (out / "RUST_STDOUT.txt").open("xb") as stdout, (out / "RUST_STDERR.txt").open("xb") as stderr:
            completed = subprocess.run(invocation, stdout=stdout, stderr=stderr, timeout=180, check=False)
        rust_elapsed = time.monotonic() - rust_started
        save_json(out / "RUST_EXECUTION.private.json", {"argv": invocation, "returncode": completed.returncode, "elapsed_seconds": rust_elapsed})
        if completed.returncode != 0:
            raise RuntimeError("Rust qualifier failed; retained stdout and stderr")
        rust_report = json.loads((rust_out / "RUST_REPORT.json").read_text())
        predicted_path = rust_out / "rust_logits.f64le.bin"
        if predicted_path.stat().st_size != 96 * 50304 * 8:
            raise ValueError("Rust logits output length rejected")
        predicted = np.fromfile(predicted_path, dtype="<f8").reshape(96, 50304)
        reference_started = time.monotonic()
        reference = base + phi @ central.T
        reference_seconds = time.monotonic() - reference_started
        save_array(out / "numpy_reference_logits.f64le.bin", reference)
        if not np.all(np.isfinite(predicted)) or not np.all(np.isfinite(reference)):
            raise ValueError("nonfinite comparison output")
        row_max = np.max(np.abs(predicted - reference), axis=1)
        difference = float(np.max(row_max))
        checks = {
            "all_96_rows_and_50304_logits": predicted.shape == (96, 50304),
            "original_central_checkpoint_exact": True,
            "finite_logits": True,
            "max_abs_error_le_frozen_tolerance": difference <= plan["acceptance"]["full_logit_max_abs_error"],
            "all_16_negative_cases_rejected": len(rust_report["rejections"]) == 16 and all(rust_report["rejections"].values()),
            "deny_all_authority": rust_report["authority"] == "DENY_ALL",
        }
        usage = resource.getrusage(resource.RUSAGE_SELF)
        child = resource.getrusage(resource.RUSAGE_CHILDREN)
        result = {
            "schema": "pft.typed-f64.cached-forward-qualification.v1", "status": "completed",
            "checks": checks, "all_checks_passed": all(checks.values()),
            "profile_sha256": args.profile_sha256, "binary_sha256": args.binary_sha256,
            "maximum_absolute_logit_difference": difference,
            "row_max_abs_error": row_max.tolist(), "rows": 96, "vocabulary": 50304,
            "training_rows": 64, "protection_rows": 32, "new_independent_samples": 0,
            "read_validation_or_test": False, "training_executed": False,
            "base_encoder_reexecuted": False, "source_scope": "fixed original base logits and phi cache; correction B only",
            "production_actor_started": False, "registry_changed": False,
            "numpy_version": np.__version__, "preparation_seconds": preparation_seconds,
            "rust_process_elapsed_seconds": rust_elapsed, "numpy_reference_seconds": reference_seconds,
            "elapsed_seconds_before_final_receipt": time.monotonic() - started,
            "self_cpu_seconds": usage.ru_utime + usage.ru_stime,
            "child_cpu_seconds": child.ru_utime + child.ru_stime,
            "self_peak_rss_kib": usage.ru_maxrss, "child_peak_rss_kib": child.ru_maxrss,
            "raw_outputs": {"rust_logits.f64le.bin": identity(predicted_path), "numpy_reference_logits.f64le.bin": identity(out / "numpy_reference_logits.f64le.bin")},
        }
        save_json(out / "RESULTS.json", result)
        if not result["all_checks_passed"]:
            raise RuntimeError("frozen qualification failed")
    except BaseException as error:
        save_json(out / "FAILURE.json", {"schema": "pft.typed-f64.failure.v1", "error_type": type(error).__name__, "message": str(error), "elapsed_seconds": time.monotonic() - started, "traceback": traceback.format_exc()})
        raise
    finally:
        files = {p.relative_to(out).as_posix(): identity(p) for p in sorted(out.rglob("*")) if p.is_file()}
        save_json(out / "MANIFEST.json", {"schema": "pft.typed-f64.execution-files.v1", "files": files})


if __name__ == "__main__":
    main()
