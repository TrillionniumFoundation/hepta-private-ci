"""Execute the frozen Phase process qualification only inside its CI checkout."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import traceback
import xml.etree.ElementTree as ET

BASE = "d10cb2a86fcf6ee10514ae9a62abb18f582a4bf9"
MANIFEST_SHA = "8d9270e06b2152bde5f22e16d52153b4692a4b4d575e70136b2366776d013d82"
CASE = "phase_parent_and_shadow_children_recover_in_fresh_os_processes"
CAPSULE = Path(__file__).resolve().parent
MODE, BASE_DIR, OUTPUT, PUBLISHER = sys.argv[1:]
BASE_DIR = Path(BASE_DIR).resolve()
OUTPUT = Path(OUTPUT).resolve()
OUTPUT.mkdir(parents=True, exist_ok=True)


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def save(name, value):
    (OUTPUT / name).write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def git(*args):
    return subprocess.check_output(["git", "-C", str(BASE_DIR), *args])


def changed_paths():
    return sorted(set(git("ls-files", "-m", "-o", "--exclude-standard", "-z")
                      .decode().rstrip("\0").split("\0")) - {""})


def manifest():
    path = CAPSULE / "FIXTURE_MANIFEST.json"
    if sha(path) != MANIFEST_SHA:
        raise ValueError("fixture manifest identity mismatch")
    value = json.loads(path.read_text())
    if value["base_commit"] != BASE or value["production_api_modified"]:
        raise ValueError("invalid frozen scope")
    return value


def snapshot(label, records):
    result = {}
    for record in records:
        relative = record["path"]
        source = BASE_DIR / relative
        destination = OUTPUT / label / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, destination)
        result[relative] = {"sha256": sha(source), "bytes": source.stat().st_size}
    save(label.upper() + "_MANIFEST.json", result)
    return result


def run(label, argv):
    receipt = {"argv": argv, "cwd": str(BASE_DIR / "codex-rs"),
               "started_unix": time.time(), "status": "started"}
    save(label + ".receipt.json", receipt)
    print(json.dumps({"command_started": label, "argv": argv}), flush=True)
    with (OUTPUT / (label + ".stdout.log")).open("wb") as out:
        with (OUTPUT / (label + ".stderr.log")).open("wb") as err:
            completed = subprocess.run(argv, cwd=BASE_DIR / "codex-rs",
                                       stdout=out, stderr=err, check=False)
    receipt.update(exit_code=completed.returncode, finished_unix=time.time(), status="finished")
    save(label + ".receipt.json", receipt)
    print(json.dumps({"command_finished": label, "exit_code": completed.returncode}), flush=True)
    if completed.returncode != 0:
        raise RuntimeError(f"{label} failed with exit code {completed.returncode}")


def process_evidence(label):
    parsed = {"worker_io": [], "evidence": [], "binaries": []}
    prefixes = {"PHASE_WORKER_IO=": "worker_io", "PHASE_PROCESS_EVIDENCE=": "evidence",
                "PHASE_PROCESS_BINARY=": "binaries"}
    for stream in ["stdout", "stderr"]:
        text = (OUTPUT / f"{label}.{stream}.log").read_text(errors="replace")
        for line in text.splitlines():
            for prefix, key in prefixes.items():
                if line.strip().startswith(prefix):
                    value = line.strip()[len(prefix):]
                    parsed[key].append(value if key == "binaries" else json.loads(value))
    save(label + ".process_evidence.json", parsed)
    if tuple(map(len, [parsed["worker_io"], parsed["evidence"], parsed["binaries"]])) != (2, 2, 1):
        raise ValueError("expected one complete process case; inspect retries and raw logs")
    producer, consumer = parsed["evidence"]
    for io, evidence, phase in zip(parsed["worker_io"], parsed["evidence"], ["producer", "consumer"]):
        if (io["phase"], evidence["phase"], io["exit_code"], io["stdin"]) != (phase, phase, 0, None):
            raise ValueError("worker phase/exit/stdin mismatch")
        if io["pid"] != evidence["pid"]:
            raise ValueError("worker PID mismatch")
    if producer["pid"] == consumer["pid"] or producer["after"] != consumer["before"]:
        raise ValueError("fresh-process recovery evidence mismatch")
    if producer["binding"] != consumer["binding"] or producer["receipts"] != consumer["replayed"]:
        raise ValueError("binding/replay evidence mismatch")
    if consumer["stale_prepare_error"] != "CommitConflict":
        raise ValueError("stale parent capability was not rejected")
    executable = Path(parsed["binaries"][0]).resolve()
    target = Path(os.environ["CARGO_TARGET_DIR"]).resolve()
    if not executable.is_relative_to(target) or not executable.is_file():
        raise ValueError("unexpected process test binary path")
    save(label + ".binary.json", {"path": str(executable), "sha256": sha(executable),
                                  "bytes": executable.stat().st_size})


def retain_junit(label, previous):
    path = Path(os.environ["CARGO_TARGET_DIR"]) / "nextest/local/junit.xml"
    if path.is_file():
        current = (path.stat().st_mtime_ns, path.stat().st_size)
        if current == previous:
            save(label + ".junit_status.json", {"fresh_for_command": False})
            return
        shutil.copyfile(path, OUTPUT / (label + ".junit.xml"))
        root = ET.parse(path).getroot()
        save(label + ".junit_summary.json", {
            "root": root.attrib,
            "suites": [node.attrib for node in root.iter("testsuite")],
            "retry_records": sum(1 for node in root.iter() if "rerun" in node.tag.lower()),
        })


def prepare(value):
    if git("rev-parse", "HEAD").decode().strip() != BASE or changed_paths():
        raise ValueError("base checkout is not the clean fixed commit")
    if len(PUBLISHER) != 40 or any(ch not in "0123456789abcdef" for ch in PUBLISHER):
        raise ValueError("invalid publisher commit")
    if sha(BASE_DIR / value["numeric_fixture"]) != value["numeric_sha256"]:
        raise ValueError("numeric fixture identity mismatch")
    for record in value["files"]:
        source = CAPSULE / record["fixture"]
        target = BASE_DIR / record["path"]
        if sha(source) != record["sha256"] or source.stat().st_size != record["bytes"]:
            raise ValueError("frozen test fixture identity mismatch")
        if record["preimage_sha256"] is None:
            if target.exists():
                raise ValueError("new test path already exists at baseline")
        elif not target.is_file() or sha(target) != record["preimage_sha256"]:
            raise ValueError("test registration preimage mismatch")
    for record in value["files"]:
        target = BASE_DIR / record["path"]
        if target.exists():
            original = OUTPUT / "preimage" / record["path"]
            original.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(target, original)
        shutil.copyfile(CAPSULE / record["fixture"], target)
    shutil.copyfile(CAPSULE / "FIXTURE_MANIFEST.json", OUTPUT / "FIXTURE_MANIFEST.json")
    shutil.copyfile(Path(__file__), OUTPUT / "executed_qualify_ci.py")
    identities = {}
    for path in ["AGENTS.md", "justfile", "codex-rs/Cargo.lock", "codex-rs/Cargo.toml",
                 "codex-rs/rust-toolchain.toml", "codex-rs/.config/nextest.toml",
                 "codex-rs/.cargo/config.toml", "scripts/run-nextest.py", "scripts/format.py"]:
        identities[path] = {"sha256": sha(BASE_DIR / path),
                            "git_blob": git("rev-parse", f"HEAD:{path}").decode().strip()}
    save("BASE_IDENTITY.json", {"baseline": BASE, "publisher": PUBLISHER,
         "files": identities, "fixture_manifest_sha256": MANIFEST_SHA,
         "driver_sha256": sha(__file__), "production_api_modified": False})
    snapshot("tested_source", value["files"])
    save("PREPARED.json", {"ready": True, "source_changes": changed_paths()})


def qualify(value):
    if not (OUTPUT / "PREPARED.json").is_file():
        raise ValueError("prepare receipt missing")
    for record in value["files"]:
        if sha(BASE_DIR / record["path"]) != record["sha256"]:
            raise ValueError("test source drift before execution")
    for label, extra in [("targeted", ["-E", f"test({CASE})"]), ("crate", [])]:
        junit = Path(os.environ["CARGO_TARGET_DIR"]) / "nextest/local/junit.xml"
        previous = (junit.stat().st_mtime_ns, junit.stat().st_size) if junit.is_file() else None
        try:
            run(label, ["just", "test", "--locked", "-p", "codex-hepta-neuron",
                        *extra, "--success-output", "immediate"])
        finally:
            retain_junit(label, previous)
        process_evidence(label)
    after = snapshot("after_tests_source", value["files"])
    before = json.loads((OUTPUT / "TESTED_SOURCE_MANIFEST.json").read_text())
    if before != after or set(changed_paths()) != {r["path"] for r in value["files"]}:
        raise ValueError("unexpected source change during tests")
    save("QUALIFICATION.json", {"status": "tests_passed", "commands": ["targeted", "crate"],
         "fixture_cases": 1, "same_case_executed_twice": True,
         "normal_exit_same_binary_platform_only": True})


def format_source(value):
    if not (OUTPUT / "QUALIFICATION.json").is_file():
        raise ValueError("successful qualification receipt missing")
    try:
        run("fix", ["just", "fix", "--locked", "-p", "codex-hepta-neuron"])
        run("fmt", ["just", "fmt"])
    finally:
        after = snapshot("final_source", value["files"])
        before = json.loads((OUTPUT / "TESTED_SOURCE_MANIFEST.json").read_text())
        (OUTPUT / "final_tracked_diff.patch").write_bytes(git("diff", "--binary", "HEAD"))
        paths = changed_paths()
        save("FINAL_SOURCE_STATUS.json", {"source_changes": paths,
             "tested_equals_final": before == after, "tests_rerun_after_fix_fmt": False})
    if set(paths) != {r["path"] for r in value["files"]}:
        raise ValueError("fix/fmt changed paths outside the frozen test slice")
    save("COMPLETE.json", {"tests": "passed", "fix": "passed", "fmt": "passed",
         "tested_equals_final": before == after, "final_bytes_tested": before == after,
         "no_production_admission_claim": True})


try:
    config = manifest()
    {"prepare": prepare, "qualify": qualify, "format": format_source}[MODE](config)
except Exception as error:
    save(MODE.upper() + "_FAILURE.json", {"error": str(error), "traceback": traceback.format_exc(),
         "status": "failed_or_incomplete", "no_success_claim": True})
    traceback.print_exc()
    sys.exit(1)
