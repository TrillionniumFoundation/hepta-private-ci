"""One bounded environment-only observation, before any prior-migration official/native call."""
import time
START = time.monotonic()
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import shutil
import sys
import traceback

OUT = None
C = None


def expire(signum, frame):
    raise TimeoutError("environment-only wall deadline")


def main():
    global OUT, C
    resource.setrlimit(resource.RLIMIT_CPU, (10, 12))
    resource.setrlimit(resource.RLIMIT_AS, (512 * 1024 * 1024, 512 * 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_FSIZE, (4 * 1024 * 1024, 4 * 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    signal.signal(signal.SIGALRM, expire)
    signal.signal(signal.SIGXCPU, signal.SIG_DFL)
    signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGALRM, signal.SIGXCPU})
    signal.setitimer(signal.ITIMER_REAL, max(.001, 20 - (time.monotonic() - START)))
    root = Path(sys.argv[1])
    plan_path = Path(sys.argv[2])
    raw = plan_path.read_bytes()
    if len(raw) > 1024 * 1024 or hashlib.sha256(raw).hexdigest() != sys.argv[3]:
        raise ValueError("environment plan identity")
    plan = json.loads(raw)
    common = (root / "source/native_common.py").read_bytes()
    wanted = plan["files"]["source/native_common.py"]
    if len(common) != wanted["bytes"] or hashlib.sha256(common).hexdigest() != wanted["sha256"]:
        raise ValueError("common source pin before import")
    sys.path.insert(0, str(root / "source"))
    import native_common as common_module
    C = common_module
    OUT = Path(plan["output"])
    OUT.mkdir(mode=0o700)
    C.need(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode,
           "actual isolated interpreter")
    C.check_namespace(root, plan["files"])
    before = {}
    for name, expected in plan["files"].items():
        before[name] = C.file_pin(root / name)
        C.need(before[name] == expected, "preparation input pin")
    inventory = C.read_regular(root / "inputs/COMPILER_SOURCE_INVENTORY.json")
    compiler = Path(plan["compiler_source_root"])
    compiler_before = C.guard_compiler(compiler, inventory)
    forbidden = {"assemble_program", "verify_program", "emit_program_machine",
                 "compile_program_machine", "build_program_machine",
                 "_sealed_native_functions", "run_native_batch"}
    entries = []
    def observe(frame, event, argument):
        if (event == "call" and frame.f_code.co_name in forbidden and
                frame.f_globals.get("__name__", "").startswith("hepta.")):
            entries.append(frame.f_code.co_name)
            raise ValueError("official/candidate call during environment-only observation")
    C.need(sys.getprofile() is None and sys.gettrace() is None, "no ambient instrumenter")
    sys.setprofile(observe)
    try:
        C.preload_official(compiler)
        standard = C.stdlib_inventory()
        observation = C.environment_snapshot()
        linker_path = Path(shutil.which("ld") or "")
        C.need(linker_path.is_absolute(), "existing ordinary GNU ld path")
        linker_path = linker_path.resolve()
        linker = {"path": str(linker_path), **C.file_pin(linker_path, 64 * C.MiB)}
        pidfd = os.pidfd_open(os.getpid(), 0)
        try:
            signal.pidfd_send_signal(pidfd, 0)
        finally:
            os.close(pidfd)
    finally:
        sys.setprofile(None)
    C.need(not entries, "environment preparation has zero official calls")
    C.need(compiler_before == C.guard_compiler(compiler, inventory), "compiler before/after")
    after = {name: C.file_pin(root / name) for name in plan["files"]}
    C.need(after == before, "all source inputs before/after")
    C.check_namespace(root, plan["files"])
    result = {"schema": "fee-act.native-frozen-environment.r0",
              "status": "observed", "observation": observation, "stdlib": standard,
              "stdlib_scope": "All ordinary files below the actual stdlib root, including bytecode; only named excluded directories omitted. Later loaded files must be from this frozen catalog, the250 pinned official sources, or the frozen controller closure.",
              "linker": linker, "official_inventory": C.pin(inventory),
              "input_before_after": before, "pidfd_self_zero_signal": True,
              "official_function_entries": entries, "candidate_imports": 0,
              "native_calls": 0, "VM_calls": 0, "new_samples": 0,
              "wall_seconds": time.monotonic() - START,
              "CPU_seconds": time.process_time(),
              "maximum_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    C.save(OUT / "FROZEN_ENVIRONMENT_R1.private.json", result)
    C.save(OUT / "CLOSED.json", {"result": C.file_pin(OUT / "FROZEN_ENVIRONMENT_R1.private.json"),
                               "official_calls": 0, "native_calls": 0})
    C.fsync_directory(OUT)
    C.need(time.monotonic() - START < 20, "environment final wall")
    print(C.encode({"status": "observed",
                    "result": C.file_pin(OUT / "FROZEN_ENVIRONMENT_R1.private.json"),
                    "official_calls": 0, "native_calls": 0}).decode(), end="", flush=True)


if __name__ == "__main__":
    try:
        main()
    except BaseException as error:
        sys.setprofile(None)
        if C is not None and OUT is not None:
            try:
                C.save(OUT / "FAILURE.json", {"type": type(error).__name__,
                       "message": str(error), "traceback": traceback.format_exc()})
            except BaseException:
                pass
        traceback.print_exc()
        raise SystemExit(1)
