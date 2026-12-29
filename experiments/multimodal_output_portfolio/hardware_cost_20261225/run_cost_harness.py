"""Bounded, sequential first qualification or timing; failures remain terminal."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time
from cost_environment import LOCK, admit, environment

ROOT = Path(__file__).resolve().parent


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


def run_child(output, label, command):
    commands = output / "commands"
    commands.mkdir(exist_ok=True)
    started, cpu0 = time.perf_counter(), resource.getrusage(resource.RUSAGE_CHILDREN)
    stamp = datetime.now(timezone.utc).isoformat()
    timed_out, code, launch_error = False, None, None
    with (commands / (label + ".stdout")).open("xb") as stdout, (commands / (label + ".stderr")).open("xb") as stderr:
        try:
            child = subprocess.Popen(command, stdout=stdout, stderr=stderr, start_new_session=True)
        except OSError as error:
            launch_error = str(error)
        else:
            try:
                code = child.wait(timeout=570)
            except subprocess.TimeoutExpired:
                timed_out = True
                os.killpg(child.pid, signal.SIGKILL)
                code = child.wait()
    cpu1 = resource.getrusage(resource.RUSAGE_CHILDREN)
    receipt = {"label": label, "started_utc": stamp, "finished_utc": datetime.now(timezone.utc).isoformat(),
               "exit_code": code, "timeout": timed_out, "launch_error": launch_error,
               "wall_seconds": time.perf_counter()-started,
               "child_user_cpu_seconds": cpu1.ru_utime-cpu0.ru_utime,
               "child_system_cpu_seconds": cpu1.ru_stime-cpu0.ru_stime,
               "command": command, "cap_seconds": 570, "retry": False}
    for kind in ("stdout", "stderr"):
        path = commands / (label + "." + kind)
        receipt[kind] = {"bytes": path.stat().st_size, "sha256": sha(path)}
    write(commands / (label + ".private.json"), receipt)
    if code != 0 or timed_out:
        raise RuntimeError("First child failed; retained prefix is terminal: " + label)
    return receipt


def source_admission(manifest_path):
    raw = Path(manifest_path).read_bytes()
    manifest = json.loads(raw)
    repository = ROOT.parents[2]
    for name, expected in manifest["repository_files"].items():
        path = repository / name
        if Path(name).is_absolute() or ".." in Path(name).parts or path.is_symlink():
            raise ValueError("Unsafe cost source member")
        if {"bytes": path.stat().st_size, "sha256": sha(path)} != expected:
            raise ValueError("Published cost harness source differs: " + name)
    return hashlib.sha256(raw).hexdigest()


def main(args):
    if args.phase not in ("qualify", "measure"):
        raise ValueError("Unknown cost phase")
    if LOCK["cpu"] not in os.sched_getaffinity(0):
        raise ValueError("Published measurement CPU is unavailable")
    os.sched_setaffinity(0, {LOCK["cpu"]})
    actual_environment = environment()
    for name in ("RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS", "RUSTC_WRAPPER"):
        if os.environ.get(name):
            raise ValueError("Undeclared compiler/measurement wrapper")
    package, manifest = admit(args.package, args.manifest_sha256)
    source_sha = source_admission(args.source_manifest)
    publication = json.loads(Path(args.publication).read_bytes())
    if (publication.get("publication_verified") is not True
            or publication.get("source_manifest_sha256") != source_sha
            or len(publication.get("commit", "")) != 40):
        raise ValueError("Root publication receipt for this source is required")
    binary = Path(args.binary).resolve()
    build = json.loads(Path(args.build_receipt).read_bytes())
    if (build.get("binary_sha256") != sha(binary) or build.get("source_manifest_sha256") != source_sha
            or build.get("profile") != "release" or build.get("new_admission_tests_passed") != 2
            or build.get("old_qualification_repeated") is not False):
        raise ValueError("Qualified release harness binary and source identities required")
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=False)
    write(output / "ENVIRONMENT.json", actual_environment)
    write(output / "BINDINGS.json", {"input_manifest_sha256": args.manifest_sha256,
          "source_manifest_sha256": source_sha, "publication": publication,
          "binary_sha256": sha(binary), "build_receipt_sha256": sha(args.build_receipt),
          "phase": args.phase, "model_dispatch_authority": "research-only; no external dispatch"})
    panels = json.loads((package / "SCHEDULE.json").read_bytes())["python_panel_order"]
    if panels != manifest["python_panels"]:
        raise ValueError("Panel ordering differs")
    if args.phase == "qualify":
        if args.qualification is not None:
            raise ValueError("First qualification cannot accept prior results")
        reference = output
    else:
        if args.qualification is None:
            raise ValueError("Timing requires the original complete qualification")
        reference = Path(args.qualification).resolve()
        seal = json.loads((reference / "QUALIFICATION_SEAL.json").read_bytes())
        if (seal["input_manifest_sha256"] != args.manifest_sha256 or seal["source_manifest_sha256"] != source_sha
                or seal["binary_sha256"] != sha(binary) or seal["environment"] != actual_environment):
            raise ValueError("Qualification identity or same-host environment differs")
        for name, expected in seal["files"].items():
            if sha(reference / name) != expected:
                raise ValueError("Retained qualification member changed")
    native_out = output / "native"
    native_reference = reference / "native"
    native_command = [str(binary), args.phase, str(package), args.manifest_sha256, str(native_out),
                      "none" if args.phase == "qualify" else str(native_reference / "rows.jsonl")]
    run_child(output, "native_" + args.phase, native_command)
    native_sha = sha(native_reference / "rows.jsonl")
    for panel in panels:
        command = [sys.executable, str(ROOT / "cost_python_panel.py"), "--phase", args.phase,
                   "--package", str(package), "--manifest-sha256", args.manifest_sha256,
                   "--panel", panel, "--output", str(output / panel)]
        if args.phase == "qualify":
            command += ["--native-qualification", str(native_reference), "--native-sha256", native_sha]
        else:
            command += ["--qualification", str(reference / panel)]
        run_child(output, panel + "_" + args.phase, command)
    files = {}
    for directory in ["native", *panels]:
        for name in ("rows.jsonl", "COMPLETE.json"):
            relative = directory + "/" + name
            files[relative] = sha(output / relative)
    receipt = {"schema": "hepta.cost.phase-seal.v2", "phase": args.phase, "complete": True,
               "input_manifest_sha256": args.manifest_sha256, "source_manifest_sha256": source_sha,
               "binary_sha256": sha(binary), "environment": actual_environment, "files": files,
               "old350_or1024_repeated": False, "model_or_price_updates": 0,
               "external_model_dispatch": 0, "confirmation_rows": 0}
    write(output / ("QUALIFICATION_SEAL.json" if args.phase == "qualify" else "MEASUREMENT_SEAL.json"), receipt)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for option in ("phase", "package", "manifest-sha256", "source-manifest", "publication", "binary",
                   "build-receipt", "output"):
        parser.add_argument("--" + option, required=True)
    parser.add_argument("--qualification")
    main(parser.parse_args())
