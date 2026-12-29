import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback

ROOT = Path("/Users/qianqi/hepta-f83-continuation-20261227")
OUT = ROOT / "integration-compile-evidence-v1"
WORK = ROOT / "work-integration-compile"
TARGET = ROOT / "integration-compile-target-v1"
BASE = "ae92131b1a97681f06a7f43464061aa375f513bc"
HELPER = OUT / "execution-v1/owner_execution_v1.py"
HELPER_SHA = "3965bd0240cdde35e0d017b64b737228c50703c249f268da987610bc614d1eea"
helper_raw = HELPER.read_bytes()
if hashlib.sha256(helper_raw).hexdigest() != HELPER_SHA:
    raise RuntimeError("reviewed owned-command helper changed")
spec = importlib.util.spec_from_file_location("integration_compile_owned_execution", HELPER)
helper = importlib.util.module_from_spec(spec)
spec.loader.exec_module(helper)

ENVIRONMENT = {
    "PATH": "/opt/homebrew/opt/rustup/bin:/opt/homebrew/bin:/Users/qianqi/.cargo/bin:/usr/bin:/bin:/usr/sbin:/sbin",
    "CARGO_BUILD_JOBS": "4",
    "CARGO_TARGET_DIR": str(TARGET),
    "RUSTUP_TOOLCHAIN": "1.96.0",
    "PYTHONDONTWRITEBYTECODE": "1",
    "PYTHONOPTIMIZE": "0",
    "GIT_NO_LAZY_FETCH": "1",
    "GIT_TERMINAL_PROMPT": "0",
}
COMMAND = [
    "/opt/homebrew/opt/rustup/bin/cargo", "check", "--locked", "--offline", "--all-targets",
    "-p", "codex-hepta-agentd", "-p", "codex-hepta-intelligence-eval",
    "-p", "codex-hepta-neuron", "--features",
    "codex-hepta-intelligence-eval/direct-pair-memory-host",
]

def git(*args):
    process = subprocess.run(
        ["/usr/bin/git", "-C", str(WORK), *args],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )
    if process.returncode != 0:
        raise RuntimeError({"git": list(args), "exit_code": process.returncode,
                            "stderr": process.stderr.decode("utf-8", "replace")})
    return process.stdout

def source_bytes(row):
    path = WORK / row["path"]
    if row["mode"] == "120000":
        if not path.is_symlink():
            raise RuntimeError("expected source symlink: " + row["path"])
        return os.fsencode(os.readlink(path))
    if path.is_symlink():
        raise RuntimeError("unexpected source symlink: " + row["path"])
    return helper.read_regular(path, single_link=False)[0]

def verify_inputs(plan, source, toolchain):
    for row in plan["bound_files"]:
        helper.checked_file(Path(row["path"]), row)
    helper.checked_file(Path(plan["source_manifest"]["path"]), plan["source_manifest"])
    if git("rev-parse", "HEAD").decode().strip() != BASE:
        raise RuntimeError("private worktree head moved")
    patch = git("diff", "--binary", "HEAD", "--")
    if patch != helper.checked_file(OUT / "FORMAT_OVERLAY.patch", source["format_overlay"]):
        raise RuntimeError("working source diff changed")
    status = git("status", "--short", "--untracked-files=all")
    if status != helper.checked_file(OUT / "POST_FORMAT_STATUS.txt", source["post_format_status"]):
        raise RuntimeError("working source status changed")
    total = 0
    for row in source["source_files"]:
        raw = source_bytes(row)
        if len(raw) != row["bytes"] or helper.digest(raw) != row["sha256"]:
            raise RuntimeError("frozen actual source changed: " + row["path"])
        snapshot = helper.checked_file(OUT / "source-snapshot" / row["path"], row)
        if snapshot != raw:
            raise RuntimeError("frozen source snapshot differs: " + row["path"])
        total += len(raw)
    for name, expected in source["inherited_environment"].items():
        if os.environ.get(name) != expected:
            raise RuntimeError("inherited compiler environment changed: " + name)
    for name in source["external_cargo_configurations_absent"]:
        path = Path(name)
        if path.exists() or path.is_symlink():
            raise RuntimeError("external Cargo configuration appeared")
    for row in toolchain["executables"]:
        if str(Path(row["configured_path"]).resolve(strict=True)) != row["resolved_path"]:
            raise RuntimeError("toolchain launcher target changed")
        raw, actual = helper.read_regular(row["resolved_path"], single_link=False)
        if actual["bytes"] != row["bytes"] or helper.digest(raw) != row["sha256"]:
            raise RuntimeError("toolchain executable bytes changed")
    return {"source_files": len(source["source_files"]), "source_bytes": total,
            "bound_files": len(plan["bound_files"]), "toolchain_executables": len(toolchain["executables"]),
            "git_head": BASE, "source_overlay_bytes": len(patch)}

def main():
    if sys.flags.optimize != 0:
        raise RuntimeError("PYTHONOPTIMIZE must be zero")
    if len(sys.argv) != 1:
        raise RuntimeError("no alternate command arguments permitted")
    run = OUT / "gate-v1"
    run.mkdir(exist_ok=False)
    start = {
        "schema": "integration-compile-gate-start-v1",
        "started_unix_ns": time.time_ns(), "command": COMMAND,
        "cwd": str(WORK / "codex-rs"), "environment_overrides": ENVIRONMENT,
        "base": BASE, "target": str(TARGET), "automatic_retry": False,
        "timeout_seconds": None, "tests_executed": 0, "model_calls": 0,
    }
    helper.write_json(run / "START.json", start)
    finish = {**start, "accepted": False, "before": None, "after": None,
              "command_result": None, "errors": []}
    try:
        plan = helper.unique_json((OUT / "PLAN_BINDING.json").read_bytes())
        source = helper.unique_json(helper.checked_file(Path(plan["source_manifest"]["path"]), plan["source_manifest"]))
        toolchain = helper.unique_json(helper.checked_file(OUT / "TOOLCHAIN.json", plan["toolchain"]))
        if source["base"] != BASE or source["source_count"] != len(source["source_files"]):
            raise RuntimeError("source freeze identity mismatch")
        finish["before"] = verify_inputs(plan, source, toolchain)
        helper.write_json(run / "PRECHECK.json", finish["before"])
        if TARGET.exists() or TARGET.is_symlink():
            raise RuntimeError("new private Cargo target already exists; no automatic reuse")
        TARGET.mkdir()
        finish["command_result"] = helper.natural_command(COMMAND, WORK / "codex-rs", ENVIRONMENT, run / "command")
        finish["after"] = verify_inputs(plan, source, toolchain)
        helper.write_json(run / "POSTCHECK.json", finish["after"])
        finish["accepted"] = helper.command_passed(finish["command_result"])
    except BaseException as error:
        failure = {"type": type(error).__name__, "message": str(error),
                   "traceback": "".join(traceback.format_exception(error))}
        finish["errors"].append(failure)
        print(json.dumps({"integration_compile_error": failure}), file=sys.stderr, flush=True)
    finally:
        finish["ended_unix_ns"] = time.time_ns()
        try:
            helper.write_json(run / "FINISH.json", finish)
        except BaseException as error:
            print(json.dumps({"integration_compile_finish_write_error": str(error), "finish": finish}),
                  file=sys.stderr, flush=True)
            raise
    print(json.dumps({"accepted": finish["accepted"], "receipt": str(run / "FINISH.json"),
                      "command_exit": finish["command_result"]["exit_code"] if finish["command_result"] else None,
                      "tests_executed": 0, "model_calls": 0}, sort_keys=True))
    return 0 if finish["accepted"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
