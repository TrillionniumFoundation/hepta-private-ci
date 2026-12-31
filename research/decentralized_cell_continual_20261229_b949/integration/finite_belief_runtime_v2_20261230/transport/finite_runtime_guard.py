"""Runtime-only single activation and bounded original-byte retention.

Control modes contain no qualification import, fixture construction or update.
The original qualification remains a separate isolated process in this exact
Runtime-owned process group. A 90-second alarm kills the whole original group.
"""
import time
START = time.monotonic()
import argparse
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import traceback

TRANSPORT = Path(__file__).resolve(strict=True).parent
ROOT = TRANSPORT.parent
sys.path.insert(0, str(TRANSPORT))
import finite_runtime_common as common

PYTHON = "/home/qian-qi/.hepta-kaggle-adoption-releases/sdk-20261109-v1/venv/bin/python"
INTERPRETER_SHA = "52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41"
FREEZE_SHA = "2b1a24363ef39d49be046b4e9a3e0388d740b3a8e0aa361f1109e16d32bce201"
WHOLE_SECONDS = 90


def kill_original_group(signum, frame):
    # The Runtime created this session/group; no unrelated group is signalled.
    if os.getpid() != os.getpgrp() or os.getpid() != os.getsid(0):
        os._exit(125)
    try:
        os.set_blocking(2, False)
        os.write(2, (json.dumps({"event": "whole_group_deadline", "seconds": WHOLE_SECONDS,
            "elapsed_seconds": time.monotonic() - START, "pid": os.getpid(),
            "pgid": os.getpgrp()}) + "\n").encode())
    except OSError:
        pass
    finally:
        os.killpg(os.getpgrp(), signal.SIGKILL)
    os._exit(125)


def arm_whole_deadline():
    common.require(time.monotonic() - START < WHOLE_SECONDS, "whole deadline already elapsed")
    signal.signal(signal.SIGALRM, kill_original_group)
    signal.setitimer(signal.ITIMER_REAL, WHOLE_SECONDS - (time.monotonic() - START))


def runtime_identity():
    common.require(sys.platform == "linux" and sys.version_info >= (3, 12)
        and sys.flags.isolated and sys.dont_write_bytecode, "isolated Linux Python")
    common.require(sys.executable == PYTHON, "fixed interpreter entry")
    common.require(os.getpid() == os.getpgrp() == os.getsid(0), "original Runtime session leader")
    actual = Path(sys.executable).resolve(strict=True)
    raw = common.read_regular(actual, 16 * 1024 * 1024)
    common.require(common.digest(raw) == INTERPRETER_SHA, "actual interpreter bytes")
    return {"executable": sys.executable, "real_executable": str(actual),
            "interpreter_sha256": common.digest(raw), "python": sys.version,
            "pid": os.getpid(), "ppid": os.getppid(), "pgid": os.getpgrp(),
            "sid": os.getsid(0), "started_monotonic": START}


def probe(mode):
    actual = runtime_identity()
    if mode == "probe90":
        arm_whole_deadline()
    else:
        # Deliberately exercise the Runtime's actual TERM-to-KILL fallback.
        # The scientific path never installs this handler.
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
    child_code = """import json,os,signal,time
from pathlib import Path
signal.signal(signal.SIGTERM, signal.SIG_IGN)
forked=os.fork()
info=Path('/proc/self/stat').read_text().rsplit(')',1)[1].split()
print(json.dumps({'event':'non_scientific_waiter','pid':os.getpid(),'ppid':os.getppid(),
 'pgid':os.getpgrp(),'sid':os.getsid(0),'start_ticks':info[19],
 'boot_id':Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
 'fork_result':forked,'candidate_imports':0,'update_calls':0}),flush=True)
while True:signal.pause()
"""
    child = subprocess.Popen([PYTHON, "-I", "-B", "-c", child_code],
                             cwd=ROOT, start_new_session=False)
    common.require(os.getpgid(child.pid) == os.getpgrp(), "control child original group")
    print(json.dumps({"event": "supervision_control_started", "mode": mode,
        "identity": actual, "child_pid": child.pid, "scientific_execution": False}), flush=True)
    child.wait()
    raise RuntimeError("control ended without the required supervisor termination")


def execute(request_path, expected_sha):
    arm_whole_deadline()
    actual = runtime_identity()
    request_path = Path(request_path).absolute()
    common.require(request_path == ROOT / "APPROVED_RUN.json", "exact reviewed request location")
    raw = common.read_regular(request_path, 65536)
    common.require(common.digest(raw) == expected_sha, "externally frozen RUN bytes")
    request = json.loads(raw)
    common.require(request["schema"] == "hepta.finite-belief.runtime-run.v1"
        and request["run_admitted"] is True
        and request["root"] == str(ROOT)
        and request["freeze_sha256"] == FREEZE_SHA
        and request["whole_tree_seconds"] == 90
        and request["provider_outer_budget_seconds"] == 120
        and request["runtime_timeout_seconds"] == 110
        and request["native_termination_grace_seconds"] == 8,
        "reviewed single-run contract")
    common.require(set(request["transport_sources"]) == {
        "finite_runtime_guard.py", "finite_runtime_common.py"}, "transport source roster")
    for name, sha in request["transport_sources"].items():
        common.require(common.digest(common.read_regular(TRANSPORT / name)) == sha,
                       "frozen transport source bytes")
    before = common.verify_source(ROOT, request)
    source = ROOT / "source"
    output = ROOT / "science-output-r1"
    common.require(not output.exists() and not output.is_symlink(), "fresh scientific output")
    argv = [PYTHON, "-I", "-B",
        str(source / "science_repo/exact_finite_belief_qualification_v1/qualify_belief.py"),
        "--output", str(output), "--source-freeze", str(source / "SOURCE_FREEZE_V2.json"),
        "--freeze-sha256", FREEZE_SHA]
    common.require(request["scientific_argv"] == argv, "exact reviewed scientific argv")
    common.new_json(ROOT / "SCIENCE_LAUNCH_INTENT.json", {
        "request_sha256": expected_sha, "argv": argv, "cwd": str(ROOT),
        "identity": actual, "source_before": before,
        "event": "single_launch_intent_before_popen", "update_calls_observed": None})
    child = None
    try:
        with (ROOT / "RAW_STDOUT.log").open("xb") as stdout, (ROOT / "RAW_STDERR.log").open("xb") as stderr:
            child = subprocess.Popen(argv, cwd=ROOT,
                env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8"},
                stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
                start_new_session=False)
            common.require(os.getpgid(child.pid) == os.getpgrp(), "scientific child original group")
            rc = child.wait()
            stdout.flush(); os.fsync(stdout.fileno())
            stderr.flush(); os.fsync(stderr.fileno())
        common.new_json(ROOT / "PROCESS_EXIT.json", {"child_pid": child.pid,
            "process_exit_code": rc, "elapsed_seconds": time.monotonic() - START,
            "request_sha256": expected_sha})
        after = common.verify_source(ROOT, request)
        common.require(before == after, "source changed across original execution")
        retained = common.collect_output(ROOT, output, request, rc)
        logs = {}
        for name in ("RAW_STDOUT.log", "RAW_STDERR.log"):
            body = common.read_regular(ROOT / name)
            logs[name] = {"bytes": len(body), "sha256": common.digest(body)}
        result = {"schema": "hepta.finite-belief.runtime-supervision-result.v1",
            "request_sha256": expected_sha, "source_before": before, "source_after": after,
            "process_exit_code": rc, "retention": retained, "logs": logs,
            "elapsed_seconds_after_archive": time.monotonic() - START,
            "whole_group_deadline_seconds": 90, "runtime_identity": actual,
            "intake_passed": retained["intake_passed"],
            "requires_actual_runtime_exit_zero": True}
        common.require(time.monotonic() - START < 90, "post-archive whole deadline")
        common.new_json(ROOT / "SUPERVISOR_RESULT.json", result)
        common.require(time.monotonic() - START < 90, "post-report whole deadline")
        print(json.dumps({"event": "supervisor_result_retained", "intake_passed": result["intake_passed"],
            "process_exit_code": rc, "elapsed_seconds": time.monotonic() - START}), flush=True)
        return 0 if result["intake_passed"] else 1
    except BaseException as error:
        try:
            common.new_json(ROOT / "SUPERVISOR_FAILURE.json", {
                "type": type(error).__name__, "message": str(error)[:1024],
                "traceback": traceback.format_exc()[-8192:],
                "child_pid": None if child is None else child.pid,
                "request_sha256": expected_sha, "scientific_retry_allowed": False,
                "elapsed_seconds": time.monotonic() - START})
        finally:
            if child is not None and child.poll() is None:
                # Also terminate any still-running inherited descendants.
                os.killpg(os.getpgrp(), signal.SIGKILL)
        raise


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("probe90", "probeouter", "run"), required=True)
    parser.add_argument("--request")
    parser.add_argument("--request-sha256")
    args = parser.parse_args()
    if args.mode != "run":
        common.require(args.request is None and args.request_sha256 is None, "control has no RUN")
        return probe(args.mode)
    common.require(args.request is not None and args.request_sha256 is not None, "explicit RUN required")
    return execute(args.request, args.request_sha256)


if __name__ == "__main__":
    raise SystemExit(main())
