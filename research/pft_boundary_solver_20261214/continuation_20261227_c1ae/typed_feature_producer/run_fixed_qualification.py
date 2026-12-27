"""One frozen hidden-cache qualification, with source and outer-process receipts."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time
import traceback


def identity(path):
    path = Path(path)
    with path.open("rb") as stream:
        return {"bytes": path.stat().st_size, "sha256": hashlib.file_digest(stream, "sha256").hexdigest()}


def save(path, data):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(data, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def actual_resources():
    paths = [line.split(":", 2)[2] for line in Path("/proc/self/cgroup").read_text().splitlines() if line.startswith("0::")]
    if len(paths) != 1:
        raise ValueError("one cgroup-v2 resource scope required")
    directory = Path("/sys/fs/cgroup") / paths[0].lstrip("/")
    result = {name: (directory / name).read_text().strip() for name in ["cpu.max", "memory.max", "memory.peak"]}
    result["affinity"] = sorted(os.sched_getaffinity(0))
    return result


def main():
    parser = argparse.ArgumentParser()
    for name in ["source-root", "source-commit", "profile-sha256", "protocol-sha256", "binary", "binary-sha256", "build-receipt", "build-receipt-sha256", "fit", "peer-0", "peer-1", "central", "reference-logits", "out"]:
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    started = time.monotonic_ns()
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=False)
    source = Path(args.source_root).resolve()
    bundle = Path(__file__).resolve().parent
    child_elapsed = None
    returncode = None
    operations = []
    try:
        resources_before = actual_resources()
        quota, period = resources_before["cpu.max"].split()
        if quota == "max" or int(quota) != 2 * int(period) or resources_before["memory.max"] != str(1073741824):
            raise ValueError("actual CPUQuota=200% and MemoryMax=1 GiB required")
        for argv in [["git", "rev-parse", "HEAD"], ["git", "status", "--porcelain"]]:
            completed = subprocess.run(argv, cwd=source, capture_output=True, text=True, timeout=30, check=False)
            operations.append({"argv": argv, "returncode": completed.returncode, "stdout": completed.stdout, "stderr": completed.stderr})
            if completed.returncode != 0:
                raise RuntimeError("frozen Git identity check failed")
        if operations[0]["stdout"].strip() != args.source_commit or operations[1]["stdout"].strip():
            raise ValueError("frozen source must have exact commit and clean working tree")
        manifest_path = bundle / "SOURCE_MANIFEST.json"
        manifest = json.loads(manifest_path.read_text())
        for group, root in [("production_files", source), ("crate_files", source / "codex-rs"), ("qualification_files", bundle)]:
            for relative, expected in manifest[group].items():
                if identity(root / relative) != expected:
                    raise ValueError(f"source identity mismatch: {group}/{relative}")
        for path, expected in [(bundle / "profile/PROFILE.json", args.profile_sha256), (bundle / "profile/VERIFICATION_PROTOCOL.json", args.protocol_sha256), (Path(args.binary), args.binary_sha256), (Path(args.build_receipt), args.build_receipt_sha256)]:
            if identity(path)["sha256"] != expected:
                raise ValueError(f"frozen execution identity mismatch: {path.name}")
        build = json.loads(Path(args.build_receipt).read_text())
        plan = json.loads((bundle / "profile/VERIFICATION_PROTOCOL.json").read_text())
        if build["source_manifest"] != identity(manifest_path) or build["binary"] != identity(args.binary):
            raise ValueError("exact compiled source or binary binding rejected")
        if build["native_producer_schema_sha256"] != plan["native_producer_schema_sha256"] or build["effective_rustflags"] != "" or build["effective_cargo_encoded_rustflags"] != "":
            raise ValueError("native arithmetic build binding rejected")
        save(out / "SOURCE_PREFLIGHT.json", {"schema": "pft.typed-hidden.frozen-preflight.v1", "source_commit": args.source_commit, "source_manifest": identity(manifest_path), "build_receipt": identity(args.build_receipt), "binary": identity(args.binary), "compiler": build["rustc_verbose"], "cargo": build["cargo_version"], "binary_built_before_git_freeze": build["reviewed_draft_before_git_freeze"], "exact_source_bytes_equal_compiled_manifest": True, "native_producer_schema_sha256": plan["native_producer_schema_sha256"], "resources": resources_before})
        argv = [sys.executable, "-B", "-u", str(bundle / "qualify_hidden_forward.py"), "--profile", str(bundle / "profile"), "--profile-sha256", args.profile_sha256, "--binary", str(Path(args.binary).resolve()), "--binary-sha256", args.binary_sha256, "--fit", args.fit, "--peer-0", args.peer_0, "--peer-1", args.peer_1, "--central", args.central, "--hidden", str(bundle / "cache/hidden.f32le.bin"), "--reference-logits", args.reference_logits, "--out", str(out / "qualification")]
        environment = os.environ.copy()
        environment.update({name: "1" for name in ["OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"]})
        save(out / "INVOCATION.private.json", {"argv": argv, "scientific_runs_permitted": 1, "retry_permitted": False, "blas_threads": 1})
        child_started = time.monotonic_ns()
        with (out / "QUALIFIER_STDOUT.txt").open("xb") as stdout, (out / "QUALIFIER_STDERR.txt").open("xb") as stderr:
            completed = subprocess.run(argv, env=environment, stdout=stdout, stderr=stderr, timeout=240, check=False)
        child_elapsed = (time.monotonic_ns() - child_started) / 1e9
        returncode = completed.returncode
        if returncode != 0:
            raise RuntimeError("fixed qualification failed; retain original evidence without retry")
    except BaseException as error:
        save(out / "OUTER_FAILURE.private.json", {"type": type(error).__name__, "message": str(error), "traceback": traceback.format_exc()})
        raise
    finally:
        own, children = resource.getrusage(resource.RUSAGE_SELF), resource.getrusage(resource.RUSAGE_CHILDREN)
        save(out / "OUTER_MEASUREMENT.json", {"schema": "pft.typed-hidden.outer-measurement.v1", "child_returncode": returncode, "child_launch_to_exit_seconds": child_elapsed, "entry_to_receipt_seconds": (time.monotonic_ns() - started) / 1e9, "clock": "same-controller time.monotonic_ns", "self_cpu_seconds": own.ru_utime + own.ru_stime, "children_cpu_seconds": children.ru_utime + children.ru_stime, "self_peak_rss_kib": own.ru_maxrss, "max_child_peak_rss_kib": children.ru_maxrss, "rss_scope": "separate process maxima; cgroup memory.peak is aggregate", "resources_after": actual_resources(), "new_backbone_calls": 0, "training_runs": 0, "new_independent_samples": 0})
        save(out / "GIT_CHECKS.private.json", {"operations": operations})
        save(out / "OUTER_MANIFEST.json", {"schema": "pft.typed-hidden.outer-files.v1", "files": {p.relative_to(out).as_posix(): identity(p) for p in sorted(out.rglob("*")) if p.is_file()}})


if __name__ == "__main__":
    main()
