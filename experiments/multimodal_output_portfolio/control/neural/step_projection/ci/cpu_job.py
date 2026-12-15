#!/usr/bin/env python3
"""Bounded CPU engineering fixture transport; no scientific job submission."""
import argparse
import ast
import datetime
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import subprocess
import sys
import time
import traceback

PREFIX = Path("experiments/multimodal_output_portfolio/control/neural/step_projection")
MANIFEST_SHA = "12710d79c2158bbd1a8c2fb129adcb83fd87a4f9410e8cfcc0153e48d3d66ea7"
DRIVER_SHA = "641da7afdbaed90f78054b749dc2e189f03d402776f9401bdabb8f9567598c7e"

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def write_new(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")

def admission(args):
    path = Path(args.admission).resolve()
    if sha(path) != args.expected_admission_sha256:
        raise ValueError("admission hash mismatch")
    value = json.loads(path.read_text())
    if value["source_manifest_sha256"] != MANIFEST_SHA or value["driver_sha256"] != DRIVER_SHA:
        raise ValueError("source identity differs from frozen fixture")
    if sha(__file__) != value["cpu_job_sha256"]:
        raise ValueError("CPU supervisor source hash mismatch")
    if value["torch"] != "2.14.1+cpu" or value["numpy"] != "2.4.6":
        raise ValueError("dependency pin mismatch")
    if sys.version_info[:2] != (3, 12):
        raise ValueError("CPython 3.12 required")
    if os.environ.get("GITHUB_RUN_ATTEMPT") != "1":
        raise ValueError("only the first workflow attempt is admitted")
    if os.environ.get("GITHUB_REF") != "refs/heads/" + value["branch"]:
        raise ValueError("unexpected branch")
    return value

def check_bundle(bundle):
    if sha(bundle / "source_manifest.json") != MANIFEST_SHA:
        raise ValueError("bundle manifest mismatch")
    manifest = json.loads((bundle / "source_manifest.json").read_text())
    rows = []
    for role, row in manifest["sources"].items():
        path = bundle / row["file"]
        if Path(row["file"]).name != row["file"]:
            raise ValueError("source basename required")
        data = path.read_bytes()
        git_blob = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
        if len(data) != row["bytes"] or sha(path) != row["sha256"] or git_blob != row["git_blob"]:
            raise ValueError("bundle source identity mismatch: " + role)
        if path.suffix == ".py":
            ast.parse(data.decode(), filename=row["file"])
        rows.append(dict(role=role, **row))
    if sha(bundle / "run_cpu_preflight.py") != DRIVER_SHA:
        raise ValueError("driver identity mismatch")
    return rows

def prepare(args, config, root):
    workspace = Path(args.workspace).resolve()
    bundle, artifacts = root / "bundle", root / "artifacts"
    bundle.mkdir(parents=True, exist_ok=False)
    artifacts.mkdir(parents=True, exist_ok=True)
    manifest_path = workspace / PREFIX / "source_manifest.json"
    if sha(manifest_path) != MANIFEST_SHA:
        raise ValueError("repository manifest mismatch")
    manifest = json.loads(manifest_path.read_text())
    for row in manifest["sources"].values():
        source = (workspace / row["repository_path"]).resolve()
        if not source.is_relative_to(workspace):
            raise ValueError("source outside checkout")
        shutil.copyfile(source, bundle / row["file"])
    shutil.copyfile(manifest_path, bundle / "source_manifest.json")
    shutil.copyfile(workspace / PREFIX / "run_cpu_preflight.py", bundle / "run_cpu_preflight.py")
    requirements = workspace / PREFIX / "ci" / "requirements_cpu.lock"
    if sha(requirements) != config["requirements_sha256"]:
        raise ValueError("requirements lock mismatch")
    shutil.copyfile(requirements, artifacts / "requirements_cpu.lock")
    shutil.copyfile(args.admission, artifacts / "admission.json")
    shutil.copyfile(__file__, artifacts / "cpu_job.py")
    write_new(artifacts / "source_preflight.json", {
        "complete": True, "sources": check_bundle(bundle),
        "driver_sha256": DRIVER_SHA, "cpu_job_sha256": sha(__file__),
        "source_manifest_sha256": MANIFEST_SHA,
        "github_commit": os.environ.get("GITHUB_SHA"),
        "github_run_id": os.environ.get("GITHUB_RUN_ID"),
        "scientific_training_executed": False, "torch_imports": 0})
    print(json.dumps({"source_preflight_complete": True, "source_roles": len(manifest["sources"])}))

def execute(args, config, root):
    bundle, artifacts = root / "bundle", root / "artifacts"
    check_bundle(bundle)
    if sha(artifacts / "admission.json") != args.expected_admission_sha256:
        raise ValueError("prepared admission mismatch")
    if sha(artifacts / "requirements_cpu.lock") != config["requirements_sha256"]:
        raise ValueError("prepared requirements mismatch")
    output, receipt_path = artifacts / "cpu_preflight.json", artifacts / "execution.json"
    if output.exists():
        raise ValueError("fixture output already exists")
    affinity = min(os.sched_getaffinity(0))
    receipt = {
        "complete": False, "scope": "CPU optimizer engineering fixtures only",
        "scientific_training_executed": False, "scientific_data_or_checkpoints_opened": False,
        "started_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "github_commit": os.environ.get("GITHUB_SHA"), "github_run_id": os.environ.get("GITHUB_RUN_ID"),
        "github_run_attempt": os.environ.get("GITHUB_RUN_ATTEMPT"),
        "python": sys.version, "torch_expected": config["torch"], "numpy_expected": config["numpy"],
        "cpu_affinity": [affinity], "cpu_soft_seconds": 120, "cpu_hard_seconds": 121,
        "address_space_limit_bytes": 4 * 1024**3, "outer_wall_seconds_limit": 180,
        "source_manifest_sha256": MANIFEST_SHA, "driver_sha256": DRIVER_SHA}
    write_new(receipt_path, receipt)
    command = [sys.executable, str(bundle / "run_cpu_preflight.py"),
               "--bundle", str(bundle), "--source-manifest-sha256", MANIFEST_SHA,
               "--expected-torch", config["torch"], "--expected-numpy", config["numpy"],
               "--output", str(output)]
    def limits():
        os.sched_setaffinity(0, {affinity})
        resource.setrlimit(resource.RLIMIT_CPU, (120, 121))
        resource.setrlimit(resource.RLIMIT_AS, (4 * 1024**3, 4 * 1024**3))
    started = time.perf_counter()
    try:
        with (artifacts / "fixture.stdout").open("x") as stdout, (artifacts / "fixture.stderr").open("x") as stderr:
            run = subprocess.run(command, stdout=stdout, stderr=stderr, timeout=180,
                                 preexec_fn=limits, check=False)
        receipt["returncode"] = run.returncode
        result = json.loads(output.read_text()) if output.is_file() else {}
        receipt["complete"] = (run.returncode == 0 and result.get("complete") is True
                               and result.get("scientific_training_executed") is False
                               and result.get("scientific_data_or_checkpoints_opened") is False)
    except Exception:
        receipt["error"] = traceback.format_exc()
    receipt["outer_wall_seconds"] = time.perf_counter() - started
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    receipt["child_cpu_seconds"] = usage.ru_utime + usage.ru_stime
    receipt["child_max_rss_bytes"] = usage.ru_maxrss * 1024
    receipt["ended_utc"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
    receipt_path.write_text(json.dumps(receipt, indent=2, sort_keys=True, allow_nan=False) + "\n")
    members = []
    for path in sorted(root.rglob("*")):
        if path.is_file():
            members.append({"path": str(path.relative_to(root)), "bytes": path.stat().st_size,
                            "sha256": sha(path)})
    write_new(artifacts / "artifact-manifest.json", {
        "complete": receipt["complete"], "scope": receipt["scope"], "files": members})
    print(json.dumps({"complete": receipt["complete"], "scope": receipt["scope"],
                      "outer_wall_seconds": receipt["outer_wall_seconds"]}))
    return 0 if receipt["complete"] else 4

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=("prepare", "execute"))
    parser.add_argument("--workspace", required=True)
    parser.add_argument("--root", required=True)
    parser.add_argument("--admission", required=True)
    parser.add_argument("--expected-admission-sha256", required=True)
    options = parser.parse_args()
    config = admission(options)
    destination = Path(options.root).resolve()
    if options.stage == "prepare":
        prepare(options, config, destination)
    else:
        raise SystemExit(execute(options, config, destination))
