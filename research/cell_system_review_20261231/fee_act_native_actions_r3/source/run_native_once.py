"""One official hosted-direct ACT compile and one isolated 8,633-call child."""
import time
START = time.monotonic()
CPU = time.process_time()
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import traceback

C = None
OUT = None
ATTEMPT = None
COUNTS = {}
CHILD = None
PIDFD = None
CLEANUP = None
PROTOCOL = None
ROOT = None
PROTO_PIN = None


def expire(signum, frame):
    raise TimeoutError("ACT parent wall deadline")


def bootstrap():
    root = Path(sys.argv[1])
    raw = (root / "PROTOCOL_R0.private.json").read_bytes()
    if len(raw) > 4 * 1024 * 1024 or hashlib.sha256(raw).hexdigest() != sys.argv[2]:
        raise ValueError("original request protocol SHA")
    p = json.loads(raw)
    common = (root / "source/native_common.py").read_bytes()
    wanted = p["files"]["source/native_common.py"]
    if len(common) != wanted["bytes"] or hashlib.sha256(common).hexdigest() != wanted["sha256"]:
        raise ValueError("common source before import")
    sys.path.insert(0, str(root / "source"))
    import native_common
    return root, raw, p, native_common


def stop_original_child(reason):
    global PIDFD, CLEANUP
    if CLEANUP is not None:
        return CLEANUP
    if CHILD is None:
        CLEANUP = {"present": False, "reason": reason}
        return CLEANUP
    outcome = {"present": True, "reason": reason, "pidfd_bound": PIDFD is not None,
               "termination_confirmed": False, "signal": None}
    CLEANUP = outcome
    try:
        # Never signal an old numeric PID/PGID. The original kernel task handle
        # is stable. At most one termination attempt and one3s reap occur.
        if CHILD.returncode is None:
            C.need(PIDFD is not None, "original child pidfd required")
            try:
                signal.pidfd_send_signal(PIDFD, signal.SIGKILL)
                outcome["signal"] = "SIGKILL"
            except ProcessLookupError:
                outcome["signal"] = "original task already exited"
            CHILD.wait(timeout=3)
        outcome["returncode"] = CHILD.returncode
        outcome["termination_confirmed"] = CHILD.returncode is not None
    except BaseException as error:
        outcome["cleanup_error"] = {"type": type(error).__name__, "message": str(error)}
        outcome["returncode"] = CHILD.returncode
    return outcome


def main():
    global C, OUT, ATTEMPT, CHILD, PIDFD, PROTOCOL, ROOT, PROTO_PIN
    # Soft CPU termination is unblocked/default throughout. The temporary190
    # hard ceiling is inherited only by the original native child, which then
    # lowers to180. This parent lowers its own hard ceiling to65 immediately
    # after binding that child; it never claims an initial65 hard ceiling.
    resource.setrlimit(resource.RLIMIT_CPU, (60, 190))
    resource.setrlimit(resource.RLIMIT_AS, (1024 * 1024 * 1024, 1024 * 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_FSIZE, (70 * 1024 * 1024, 70 * 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    signal.signal(signal.SIGALRM, expire)
    signal.signal(signal.SIGXCPU, signal.SIG_DFL)
    signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGALRM, signal.SIGXCPU})
    signal.setitimer(signal.ITIMER_REAL, max(0.001, 260 - (time.monotonic() - START)))
    ROOT, raw, PROTOCOL, C = bootstrap()
    PROTO_PIN = C.pin(raw)
    C.need(PROTOCOL["schema"] == "fee-act.native-protocol.r0", "protocol schema")
    C.need(ROOT == Path(PROTOCOL["frozen_root"]), "original frozen input path")
    C.need(PROTOCOL["scope"]["native_calls"] == 8633 and
           PROTOCOL["scope"]["automatic_retries"] == 0, "sole frozen native scope")
    ATTEMPT = Path(PROTOCOL["attempt_root"])
    ATTEMPT.mkdir(mode=0o700)
    OUT = ATTEMPT / "raw"
    OUT.mkdir(mode=0o700)
    C.need(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode,
           "isolated interpreter")
    C.need(sys.getprofile() is None and sys.gettrace() is None and
           signal.getsignal(signal.SIGCHLD) == signal.SIG_DFL,
           "unowned instrumentation or child disposition")
    C.need(hasattr(os, "pidfd_open") and hasattr(signal, "pidfd_send_signal"),
           "Linux original-task handles")
    C.need(os.statvfs(ATTEMPT).f_bavail * os.statvfs(ATTEMPT).f_frsize >= 512 * C.MiB,
           "512MiB free capacity before any official call")
    C.save(OUT / "INTENT.private.json", {"schema": PROTOCOL["schema"],
           "protocol": PROTO_PIN, "operation_key": PROTOCOL["operation_key"],
           "scope": PROTOCOL["scope"], "budgets": PROTOCOL["budgets"]})
    C.save(OUT / "INPUTS_BEFORE.private.json", C.guard_inputs(ROOT, PROTOCOL, PROTO_PIN))
    captured_inputs = OUT / "original_inputs"
    captured_inputs.mkdir(mode=0o700)
    for name in sorted(PROTOCOL["files"]):
        destination = captured_inputs / name
        destination.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        C.write_new(destination, C.read_regular(ROOT / name))
    for name in ("PROTOCOL_R0.private.json", "FROZEN_ENVIRONMENT_R0.private.json"):
        C.write_new(captured_inputs / name, C.read_regular(ROOT / name))
    inventory_raw = C.read_regular(ROOT / "inputs/COMPILER_SOURCE_INVENTORY.json")
    compiler = OUT / "official_compiler"
    C.save(OUT / "COMPILER_BEFORE.private.json",
           C.copy_compiler(PROTOCOL["compiler_source_root"], compiler, inventory_raw))
    frozen_environment = C.strict_json(C.read_regular(ROOT / "FROZEN_ENVIRONMENT_R0.private.json"))
    assembly, program_module, native, runner_module = C.preload_official(compiler)
    C.save(OUT / "ENVIRONMENT_BEFORE.private.json",
           C.audit_environment(frozen_environment, compiler, ROOT, PROTOCOL))
    C.need(C.file_pin(PROTOCOL["linker"]["path"], 64 * C.MiB) ==
           {"bytes": PROTOCOL["linker"]["bytes"], "sha256": PROTOCOL["linker"]["sha256"]},
           "exact frozen linker executable")
    expected = {"assemble_program": 1, "verify_program": 5,
                "emit_program_machine": 2, "compile_program_machine": 1,
                "build_program_machine": 0}
    functions = {assembly.assemble_program.__code__: "assemble_program",
                 program_module.verify_program.__code__: "verify_program",
                 native.emit_program_machine.__code__: "emit_program_machine",
                 native.compile_program_machine.__code__: "compile_program_machine",
                 native.build_program_machine.__code__: "build_program_machine"}
    COUNTS.update({name + suffix: 0 for name in expected
                   for suffix in ("_entered", "_return_event")})
    COUNTS["VM_function_entries"] = 0
    def profile(frame, event, argument):
        if event == "call" and frame.f_globals.get("__name__") == "hepta.hia_program_runtime":
            COUNTS["VM_function_entries"] += 1
            raise ValueError("VM function invocation is outside this experiment")
        if frame.f_code in functions and event in ("call", "return"):
            key = functions[frame.f_code] + ("_entered" if event == "call" else "_return_event")
            COUNTS[key] += 1
    commands = []
    sys.setprofile(profile)
    try:
        program = assembly.assemble_program(C.read_regular(ROOT / "inputs/fee_aware_act.hepta"))
        canonical = C.read_regular(ROOT / "inputs/CANONICAL_CORE.json")
        C.need(program.canonical_bytes == canonical, "original verified canonical Core bytes")
        document = program.as_dict()
        graph = {"functions": len(document["functions"]),
                 "blocks": sum(len(f["blocks"]) for f in document["functions"]),
                 "ops_and_terminators": sum(len(b["ops"]) + 1
                     for f in document["functions"] for b in f["blocks"])}
        C.need(graph == {"functions": 23, "blocks": 173, "ops_and_terminators": 1253},
               "original frozen ACT graph")
        C.need(program.scalar_entrypoints == frozenset(), "no invented scalar exports")
        C.save(OUT / "CORE_REPORT.json", program.report())
        C.write_new(OUT / "CANONICAL_CORE.json", program.canonical_bytes)
        image = native.emit_program_machine(program, foreign_buffer_exports=(("f0", 97),))
        C.save(OUT / "IMAGE_BEFORE_ASSERT.json", {
            "exports": list(image.exports), "profile": image.profile,
            "foreign_buffer_exports": [list(x) for x in image.foreign_buffer_exports],
            "object": C.pin(image.object_bytes), "text": C.pin(image.text_bytes),
            "core_sha256": image.core_sha256, "implementation_sha256": image.implementation_sha256})
        C.need(image.exports == ("f0",) and image.foreign_buffer_exports == (("f0", 97),) and
               image.profile == "hepta.hia.program.direct-linux-x86_64-borrowed-bytes.v1",
               "exact official borrowed ABI")
        C.need(len(image.object_bytes) <= 4 * C.MiB and len(image.text_bytes) <= 4 * C.MiB,
               "emitted object/text cap")
        C.write_new(OUT / "ACT_OBJECT.o", image.object_bytes, 4 * C.MiB)
        artifact = OUT / "ACT_NATIVE.so"
        receipt = native.compile_program_machine(
            image, program=program, output=artifact, kind="shared",
            linker=PROTOCOL["linker"]["path"], command_log=commands,
            parent_death_guard=True, timeout_seconds=35)
        C.save(OUT / "BUILD_RECEIPT.private.json", receipt)
    finally:
        sys.setprofile(None)
        C.save(OUT / "COMPILER_CALLS.json", COUNTS)
        C.save(OUT / "LINK_COMMANDS.private.json", commands, 3 * C.MiB)
    for name, count in expected.items():
        C.need(COUNTS[name + "_entered"] == COUNTS[name + "_return_event"] == count,
               "actual official compiler count: " + name)
    C.need(COUNTS["VM_function_entries"] == 0 and len(commands) == 2 and
           all(x["status"] == "completed" and x["returncode"] == 0 and
               x["stdout_complete"] and x["stderr_complete"] and
               x["process_guard"]["profile"] == "linux-pdeathsig-sigkill-exec-v1"
               for x in commands), "complete two original GNU ld processes")
    C.need(receipt["toolchain"]["mode"] == "gnu-ld" and
           receipt["toolchain"]["path"] == PROTOCOL["linker"]["path"] and
           receipt["toolchain"]["sha256"] == PROTOCOL["linker"]["sha256"],
           "original GNU linker identity")
    artifact_pin = C.file_pin(artifact, 4 * C.MiB)
    C.need(artifact_pin == {"bytes": receipt["artifact_bytes"],
                           "sha256": receipt["artifact_sha256"]}, "artifact receipt")
    C.save(OUT / "COMPILER_AFTER_BUILD.private.json", C.guard_compiler(compiler, inventory_raw))
    C.save(OUT / "INPUTS_AFTER_BUILD.private.json", C.guard_inputs(ROOT, PROTOCOL, PROTO_PIN))
    C.save(OUT / "ENVIRONMENT_AFTER_BUILD.private.json",
           C.audit_environment(frozen_environment, compiler, ROOT, PROTOCOL))
    child_request = {"schema": "fee-act.native-child-request.r0", "frozen_root": str(ROOT),
                     "protocol_sha256": PROTO_PIN["sha256"], "parent_pid": os.getpid(),
                     "compiler_root": str(compiler), "artifact": str(artifact),
                     "artifact_pin": artifact_pin, "output": str(OUT / "child")}
    request_path = OUT / "CHILD_REQUEST.private.json"
    request_pin = C.save(request_path, child_request)
    argv = [sys.executable, "-I", "-S", "-B", str(ROOT / "source/native_child.py"),
            str(request_path), request_pin["sha256"]]
    C.save(OUT / "CHILD_EXECUTION_REQUEST.private.json", {
        "argv": argv, "wall_seconds": 205, "automatic_retries": 0,
        "original_child_cleanup_seconds": 3, "descendant_isolation_qualified": False})
    stdout_path, stderr_path = OUT / "CHILD_STDOUT.txt", OUT / "CHILD_STDERR.txt"
    with stdout_path.open("xb") as stdout, stderr_path.open("xb") as stderr:
        CHILD = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
                                 start_new_session=True)
        child_start = time.monotonic()
        # This leader has not been reaped. Bind the kernel task before polling.
        PIDFD = os.pidfd_open(CHILD.pid, 0)
        resource.setrlimit(resource.RLIMIT_CPU, (60, 65))
        try:
            while CHILD.poll() is None:
                C.need(time.monotonic() - child_start < 205, "parent child deadline")
                C.need(os.fstat(stdout.fileno()).st_size <= C.MiB and
                       os.fstat(stderr.fileno()).st_size <= C.MiB, "child stream caps")
                time.sleep(0.02)
            code = CHILD.returncode
            C.need(os.fstat(stdout.fileno()).st_size <= C.MiB and
                   os.fstat(stderr.fileno()).st_size <= C.MiB, "final child stream caps")
            C.save(OUT / "CHILD_TERMINATION.private.json", {
                "exit_code": code, "reaped": True, "pidfd_bound": True,
                "native_child_only": True, "descendant_isolation_qualified": False,
                "elapsed_seconds": time.monotonic() - child_start})
        except BaseException:
            C.save(OUT / "CHILD_CLEANUP.private.json", stop_original_child("parent exception"))
            raise
        finally:
            stdout.flush(); stderr.flush()
            os.fsync(stdout.fileno()); os.fsync(stderr.fileno())
    C.need(code == 0 and not (OUT / "child/FAILURE.json").exists(),
           "original native child zero exit and no failure marker")
    child_result = C.strict_json(C.read_regular(OUT / "child/RESULT.json"))
    C.need(C.read_regular(stderr_path) == b"" and
           C.strict_json(C.read_regular(stdout_path)) ==
           {"status": "passed", "calls": child_result["calls"]}, "original child complete streams")
    C.need(child_result["calls"] == {"entered": 8633, "completed": 8633, "success": 8591,
           "core_refusal": 39, "abi_extent": 2, "abi_alias": 1, "uncertain": 0, "unexpected": 0},
           "complete actual native counts")
    C.need(C.file_pin(artifact, 4 * C.MiB) == artifact_pin, "artifact unchanged after native")
    C.save(OUT / "INPUTS_AFTER.private.json", C.guard_inputs(ROOT, PROTOCOL, PROTO_PIN))
    C.save(OUT / "COMPILER_AFTER.private.json", C.guard_compiler(compiler, inventory_raw))
    C.save(OUT / "ORIGINAL_COMPILER_AFTER.private.json",
           C.guard_compiler(PROTOCOL["compiler_source_root"], inventory_raw))
    C.save(OUT / "ENVIRONMENT_AFTER.private.json",
           C.audit_environment(frozen_environment, compiler, ROOT, PROTOCOL))
    result = {"schema": "fee-act.native-qualification.r0", "status": "passed",
              "scope": PROTOCOL["scope"], "compiler_revision": C.PACKAGE_REVISION,
              "compiler_route": "official hosted Python direct backend; not B3/native-source",
              "compiler_calls": COUNTS, "graph": graph, "native_calls": child_result["calls"],
              "artifact": artifact_pin, "child_result": C.file_pin(OUT / "child/RESULT.json"),
              "groups": child_result["groups"], "success_modes": child_result["success_modes"],
              "native_elapsed_ns_sum": child_result["native_elapsed_ns_sum"],
              "wall_seconds_before_archive": time.monotonic() - START,
              "parent_CPU_seconds": time.process_time() - CPU,
              "native_child_CPU_seconds": child_result["CPU_seconds"],
              "maximum_parent_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              "environment_and_sources_before_after_equal": True,
              "mathematical_R0_timeout_retained": True, "suffix_R1_dispatches": 0}
    C.save(OUT / "RESULT.json", result)
    C.save(OUT / "CLOSED.json", {"schema": "fee-act.native-candidate-closed.r0",
           "result": C.file_pin(OUT / "RESULT.json"), "native_calls": 8633,
           "requires_original_outer_zero_and_final_and_archive_readback": True})
    archive = C.archive_closed(OUT, ATTEMPT / "CLOSED_RAW.zip")
    C.guard_inputs(ROOT, PROTOCOL, PROTO_PIN)
    C.guard_compiler(compiler, inventory_raw)
    C.audit_environment(frozen_environment, compiler, ROOT, PROTOCOL)
    C.need(time.monotonic() - START < 260 and not (OUT / "FAILURE.json").exists(),
           "final wall/failure acceptance")
    final = {"schema": "fee-act.native-final.r0", "status": "passed",
             "protocol": PROTO_PIN, "archive": archive,
             "result": C.file_pin(OUT / "RESULT.json"),
             "child_termination": C.file_pin(OUT / "CHILD_TERMINATION.private.json"),
             "wall_seconds": time.monotonic() - START,
             "parent_CPU_seconds": time.process_time() - CPU,
             "actual_native_calls": child_result["calls"],
             "requires_original_tool_exit_code_zero": True}
    C.save(ATTEMPT / "FINAL.json", final)
    C.fsync_directory(ATTEMPT)
    C.need(time.monotonic() - START < 260, "whole-run deadline after final fsync")
    print(C.encode(final).decode(), end="", flush=True)


if __name__ == "__main__":
    try:
        main()
    except BaseException as error:
        sys.setprofile(None)
        cleanup = stop_original_child("top-level failure") if C is not None else None
        if C is not None and OUT is not None:
            try:
                C.save(OUT / "FAILURE.json", {"type": type(error).__name__,
                    "message": str(error), "compiler_calls": COUNTS,
                    "child_cleanup": cleanup, "traceback": traceback.format_exc(),
                    "remaining_original_wall_seconds": max(0, 260 - (time.monotonic() - START)),
                    "archive_not_guaranteed_after_wall_or_byte_failure": True})
                C.fsync_directory(OUT)
            except BaseException:
                pass
        traceback.print_exc()
        raise SystemExit(1)
    finally:
        if PIDFD is not None:
            os.close(PIDFD)
