"""Build the current pinned HIA toolchain for the frozen PRED R1 qualification.

This supplemental driver does not edit the compiler, HIA build gates or frozen
PRED sources. It requires an isolated checkout restored from genuine Git objects.
"""
from pathlib import Path
import hashlib
import json
import os
import resource
import subprocess
import sys
import time
import zlib

ROOT = Path(sys.argv[1]).resolve()
WORKSPACE = ROOT / "workspace"
COMPILER = ROOT / "compiler_git_r1"
EVIDENCE = ROOT / "evidence" / "hia_build_r1"
OUTPUT = ROOT / "native193_r1"
REVISION = "dc7c2d68440cc030426054e19665b6f20a85290a"
COMPILER_TREE = "4d61e95c141b8bfe27dc668a64954e0be8e26a41"
FIXED_HEAD = "79e7114083ea185227c98df70ecda2505b87f0f9"
FROZEN_PATCH = {
    "codex-rs/hepta-cell-roles/src/adapter_context.rs": "7b582fca3d6940a3e21ac6d0b341828e76c16118",
    "codex-rs/hepta-cell-roles/src/predictor.rs": "8e00745473b21e1a9a581631aa16c0aeee63407d",
    "codex-rs/hepta-cell-roles/src/predictor_tests.rs": "d7ffe261492a0c397e62a8b3f3898a90fc2b5f48",
    "tools/hcsn/predictor_contract_20270102/qualify_executor.rs": "02aea126c7bab16a50f6e7fbafdb75ef46225df2",
}
EVIDENCE.mkdir(parents=True, exist_ok=False)
if OUTPUT.exists():
    raise RuntimeError("native output must be new")
INVENTORY = json.loads(zlib.decompress((ROOT / "FIXED_ENGINEERING_TREE.json.zlib").read_bytes()))
if INVENTORY["head"] != FIXED_HEAD:
    raise RuntimeError("fixed source head differs")


def identity(data):
    return {
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "git_blob": hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest(),
    }


def save(path, value):
    path.write_text(json.dumps(value, sort_keys=True, indent=2) + "\n")


def git(*args):
    result = subprocess.run(["git", "-C", str(COMPILER), *args], check=True,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30)
    return result.stdout


def snapshot():
    expected = {row["path"]: (row["mode"], row["sha"]) for row in INVENTORY["files"]}
    for path, sha in FROZEN_PATCH.items():
        expected[path] = (expected.get(path, ("100644", None))[0], sha)
    aggregate = hashlib.sha256()
    for relative, (mode, sha) in sorted(expected.items()):
        path = WORKSPACE / relative
        data = os.readlink(path).encode() if mode == "120000" else path.read_bytes()
        current = identity(data)
        if current["git_blob"] != sha:
            raise RuntimeError("frozen source mismatch: " + relative)
        aggregate.update(json.dumps([relative, current], sort_keys=True).encode() + b"\n")
    if git("rev-parse", "HEAD").strip().decode() != REVISION:
        raise RuntimeError("compiler revision mismatch")
    if git("rev-parse", "HEAD^{tree}").strip().decode() != COMPILER_TREE:
        raise RuntimeError("compiler tree mismatch")
    if git("status", "--porcelain=v1", "--untracked-files=all"):
        raise RuntimeError("compiler is not clean")
    compiler_inventory = json.loads((ROOT / "HIA_COMPILER_SOURCE_BEFORE.json").read_bytes())
    compiler_aggregate = hashlib.sha256()
    for row in compiler_inventory["files"]:
        path = COMPILER / row["path"]
        data = os.readlink(path).encode() if row["mode"] == "120000" else path.read_bytes()
        current = identity(data)
        if current["git_blob"] != row["git_blob"] or current["sha256"] != row["sha256"]:
            raise RuntimeError("compiler source mismatch: " + row["path"])
        compiler_aggregate.update(json.dumps([row["path"], current], sort_keys=True).encode() + b"\n")
    return {
        "fixed_head": FIXED_HEAD,
        "checked_fixed_files": len(INVENTORY["files"]),
        "checked_engineering_and_added_files": len(expected),
        "engineering_sha256": aggregate.hexdigest(),
        "compiler_revision": REVISION,
        "compiler_tree": COMPILER_TREE,
        "compiler_files": len(compiler_inventory["files"]),
        "compiler_current_inventory_sha256": compiler_aggregate.hexdigest(),
    }


def limits():
    resource.setrlimit(resource.RLIMIT_CPU, (600, 600))
    resource.setrlimit(resource.RLIMIT_AS, (6 * 1024**3, 6 * 1024**3))
    resource.setrlimit(resource.RLIMIT_FSIZE, (512 * 1024**2, 512 * 1024**2))


result = {
    "schema": "hepta.b4.predictor-hia-build.v1",
    "automatic_retries": 0,
    "qualification": "toolchain build only; Rust HIA producer/adapter/executor run is separate",
    "driver": identity(Path(__file__).read_bytes()),
    "child_limits": {"cpu_seconds": 600, "address_space_bytes": 6 * 1024**3,
                     "file_size_bytes": 512 * 1024**2, "wall_seconds": 840},
}
exit_code = 1
try:
    before = snapshot()
    save(EVIDENCE / "SOURCE_BEFORE.json", before)
    lock = json.loads((WORKSPACE / "hia/toolchain.json").read_bytes())
    if len(lock["modules"]) != 193 or lock["revision"] != REVISION:
        raise RuntimeError("current 193-module lock mismatch")
    argv = [sys.executable, str(WORKSPACE / "hia/build.py"),
            "--hepta-root", str(COMPILER), "--output", str(OUTPUT)]
    result["argv"] = argv
    start = time.monotonic()
    with (EVIDENCE / "build.stdout.log").open("xb") as stdout, (EVIDENCE / "build.stderr.log").open("xb") as stderr:
        completed = subprocess.run(argv, cwd=WORKSPACE, stdout=stdout, stderr=stderr,
                                   preexec_fn=limits, timeout=840, check=False)
    result["elapsed_seconds"] = time.monotonic() - start
    result["build_exit_code"] = completed.returncode
    result["stdout"] = identity((EVIDENCE / "build.stdout.log").read_bytes())
    result["stderr"] = identity((EVIDENCE / "build.stderr.log").read_bytes())
    if completed.returncode != 0:
        raise RuntimeError("original current HIA build failed; raw logs retained")
    report_bytes = (OUTPUT / "build.json").read_bytes()
    report = json.loads(report_bytes)
    if report["status"] != "built" or report["build_mode"] != "native-selfhost":
        raise RuntimeError("native build status mismatch")
    if set(report["modules"]) != set(lock["modules"]):
        raise RuntimeError("native module set mismatch")
    if not report["compiler_fixed_point"] or report["compiler_sha256"] != lock["bootstrap_sha256"]:
        raise RuntimeError("compiler fixed-point mismatch")
    if len(report["bootstrap_generations"]) != 3:
        raise RuntimeError("three bootstrap generations required")
    after = snapshot()
    save(EVIDENCE / "SOURCE_AFTER.json", after)
    if before != after:
        raise RuntimeError("source changed during build")
    result["build_report"] = identity(report_bytes)
    result["module_count"] = len(report["modules"])
    result["platform_component_count"] = len(report["platform_components"])
    result["compiler_sha256"] = report["compiler_sha256"]
    result["bootstrap_generations"] = [
        {"generation": row.get("generation"), "produced_sha256": row["produced_sha256"]}
        for row in report["bootstrap_generations"]
    ]
    result["source_before_equals_after"] = True
    result["status"] = "passed"
    exit_code = 0
except Exception as error:
    result["status"] = "failed"
    result["error"] = {"type": type(error).__name__, "message": str(error)}
    if "before" in locals():
        try:
            after = snapshot()
            save(EVIDENCE / "SOURCE_AFTER.json", after)
            result["source_before_equals_after"] = before == after
        except Exception as after_error:
            result["source_after_error"] = str(after_error)
finally:
    for name in ("build.stdout.log", "build.stderr.log"):
        path = EVIDENCE / name
        if path.exists():
            result[name] = identity(path.read_bytes())
    save(EVIDENCE / "RESULT.json", result)
    print(json.dumps(result, sort_keys=True), flush=True)
raise SystemExit(exit_code)
