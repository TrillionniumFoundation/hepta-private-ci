"""Prepare a frozen source snapshot and run only synthetic zero-world checks."""
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import subprocess
import sys
import time

START, CPU = time.monotonic(), time.process_time()
OWNED = False
OUT = None
RECEIPTS = []

def require(value, text):
    if not value:
        raise RuntimeError(text)

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def pin(raw):
    return {"bytes": len(raw), "sha256": digest(raw)}

def save(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    require(path.read_bytes() == raw, "source-stage exact write/readback")

def dump(path, value):
    save(path, (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode())

def command(name, argv, cwd, cap):
    remaining = 95.0 - (time.monotonic() - START)
    require(remaining > 0, "source-stage cooperative budget")
    wall, cpu = time.monotonic(), time.process_time()
    row = {"name": name, "argv": argv, "requested": True, "returncode": None}
    RECEIPTS.append(row)
    try:
        result = subprocess.run(argv, cwd=cwd, capture_output=True, timeout=min(cap, remaining), check=False)
        row.update(returncode=result.returncode, stdout_bytes=len(result.stdout), stderr_bytes=len(result.stderr))
        save(OUT / (name + ".stdout"), result.stdout)
        save(OUT / (name + ".stderr"), result.stderr)
        require(result.returncode == 0, name + " failed")
        return result
    except subprocess.TimeoutExpired as exc:
        save(OUT / (name + ".partial.stdout"), exc.stdout or b"")
        save(OUT / (name + ".partial.stderr"), exc.stderr or b"")
        row["timed_out"] = True
        raise
    finally:
        row["wall_seconds"] = time.monotonic()-wall
        row["parent_CPU_seconds"] = time.process_time()-cpu

def main():
    global OUT, OWNED
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--input-sha256", required=True)
    parser.add_argument("--source-sha256", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    require(sys.flags.isolated == 1 and sys.dont_write_bytecode and sys.pycache_prefix == "/dev/null",
            "isolated metadata interpreter")
    require(digest(Path(__file__).read_bytes()) == args.source_sha256, "stage source exact bytes")
    source = Path(args.input)
    require(source.is_file() and not source.is_symlink() and source.stat().st_size <= 1048576, "bounded source payload")
    payload_raw = source.read_bytes()
    require(digest(payload_raw) == args.input_sha256, "whole payload SHA")
    payload = json.loads(payload_raw)
    OUT = Path(args.output)
    OUT.mkdir()
    OWNED = True
    dump(OUT / "INPUT_SEAL.json", {"source_sha256": args.source_sha256,
         "payload_pin": pin(payload_raw), "science_candidate_git": payload["science_candidate_git"],
         "new_models_before_seal": 0, "new_worlds_before_seal": 0})
    fmt = OUT / "format_repo"
    fmt.mkdir()
    (fmt / "codex-rs").mkdir()
    for name, row in payload["formatter"].items():
        data = row["text"].encode()
        require(pin(data) == row["pin"] and ".." not in Path(name).parts and not Path(name).is_absolute(),
                "original formatter source")
        save(fmt / name, data)
    git = shutil.which("git")
    just = shutil.which("just")
    require(git and just, "existing git and just tools; no installation")
    command("git_init", [git, "init"], fmt, 10)
    command("git_add_formatter_baseline", [git, "add", "justfile", "scripts/format.py", "scripts/just-shell.py"], fmt, 10)
    command("git_commit_formatter_baseline",
            [git, "-c", "user.name=Hepta Research Agent", "-c", "user.email=research-agent@localhost",
             "-c", "commit.gpgSign=false", "commit", "-m", "Original formatter baseline for source-only scope"], fmt, 10)
    relative = Path("qualification/wsp_babyai_single_job_cohort430_20261202")
    candidate = fmt / relative
    before = {}
    for name, row in payload["files"].items():
        require("/" not in name and "\\" not in name and name not in ("", ".", ".."), "source basename")
        data = row["text"].encode()
        require(pin(data) == row["pin"], "candidate source pin")
        save(candidate / name, data)
        before[name] = pin(data)
        if name.endswith(".py"):
            ast.parse(data, filename=str(candidate / name))
    metadata = OUT / "metadata_inputs"
    for name, row in payload["metadata_inputs"].items():
        data = row["text"].encode()
        require("/" not in name and "\\" not in name and pin(data) == row["pin"], "metadata source pin")
        save(metadata / name, data)
    changed = command("git_changed_inputs", [git, "ls-files", "--others", "--exclude-standard"], fmt, 10)
    expected_paths = {str(relative / name) for name in payload["files"]}
    require(set(changed.stdout.decode().splitlines()) == expected_paths, "only declared source inputs are untracked")
    formatted = command("original_just_fmt_default", [just, "fmt"], fmt, 25)
    after = {}
    for name in before:
        data = (candidate / name).read_bytes()
        after[name] = pin(data)
        require(after[name] == before[name], "frozen source changed during formatter dispatch")
        if name.endswith(".py"):
            ast.parse(data, filename=str(candidate / name))
    checks = command("synthetic_single_job_checks",
         [sys.executable, "-I", "-B", "-X", "pycache_prefix=/dev/null", str(candidate / "single_job_fixtures.py"),
          "--source", str(candidate), "--inputs", str(metadata), "--output", str(OUT / "synthetic_checks")], OUT, 40)
    check_raw = (OUT / "synthetic_checks" / "RESULT.json").read_bytes()
    report = json.loads(check_raw)
    require(report["status"] == "SYNTHETIC_SOURCE_CHECKS_PASS" and report["case_count"] == 24
            and all(report[key] == 0 for key in ("new_model_forwards", "new_activations", "new_worlds",
                                                "new_optimizer_steps", "actual_cgroup_capture_calls")),
            "complete bounded source checks")
    require(not any(name == "torch" or name.startswith("torch.") or name == "gymnasium"
                    or name.startswith("gymnasium.") for name in sys.modules), "metadata parent did not load models")
    child = resource.getrusage(resource.RUSAGE_CHILDREN)
    result = {"schema": "hepta.babyai.fresh_cohort.source_preparation.v1", "status": "SOURCE_PREPARATION_PASS",
        "science_candidate_git": payload["science_candidate_git"], "source_pins": after, "AST_parse_pass": True,
        "original_formatter_source_git": payload["formatter_source_git"],
        "original_just_fmt": {"returncode": formatted.returncode,
             "stdout": formatted.stdout.decode(), "stderr": formatted.stderr.decode(),
             "scope_note": "The original formatter does not assign qualification/ Python to a Python formatter; this is the actual default dispatch, not a Python style-validation claim."},
        "synthetic_check_result_pin": pin(check_raw), "synthetic_checks": report["case_count"],
        "new_model_forwards": 0, "new_worlds": 0, "new_activations": 0, "new_fit_calls": 0,
        "commands": RECEIPTS, "CPU_seconds": time.process_time()-CPU,
        "children_CPU_seconds": child.ru_utime+child.ru_stime, "wall_seconds": time.monotonic()-START,
        "parent_max_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "largest_child_rss_kib": child.ru_maxrss, "source_sha256": args.source_sha256,
        "input_payload_pin": pin(payload_raw)}
    dump(OUT / "RESULT.json", result)
    print(json.dumps({"status": result["status"], "result": pin((OUT / "RESULT.json").read_bytes()),
                      "synthetic_checks": result["synthetic_checks"], "new_worlds": 0}), flush=True)

if __name__ == "__main__":
    try:
        main()
    except BaseException as exc:
        if OWNED:
            dump(OUT / "FAILURE.json", {"status": "SOURCE_PREPARATION_FAILED", "type": type(exc).__name__,
                 "message": str(exc), "commands": RECEIPTS, "CPU_seconds": time.process_time()-CPU,
                 "wall_seconds": time.monotonic()-START, "no_models_or_worlds_in_source_stage": True})
        raise
