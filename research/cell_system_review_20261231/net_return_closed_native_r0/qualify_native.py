"""One frozen official HIA compilation and one isolated fixed native batch."""
import base64
import hashlib
import io
import zipfile
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time
import traceback

START = time.monotonic()
CPU = time.process_time()
OUT = None
CALLS = {}


def need(value, message):
    if not value:
        raise ValueError(message)


def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       allow_nan=False) + "\n").encode()


def identity(path):
    data = path.read_bytes()
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def save(name, value):
    with (OUT / name).open("xb") as stream:
        stream.write(encode(value))
        stream.flush()
        os.fsync(stream.fileno())


def guard(pins):
    actual = {path: identity(Path(path)) for path in pins}
    need(actual == pins, "frozen input identities")
    return actual


def deadline(signum, frame):
    raise TimeoutError("whole execution wall budget")


def environment():
    paths = {}
    for mod in tuple(sys.modules.values()):
        name = getattr(mod, "__file__", None)
        if name:
            path = Path(name).resolve()
            if path.is_file():
                paths[str(path)] = identity(path)
    return {"python": str(Path(sys.executable).resolve()), "version": sys.version,
            "platform": sys.platform, "affinity": sorted(os.sched_getaffinity(0)),
            "files": paths, "ambient_selector_names":
            sorted(k for k in os.environ if k.startswith("HEPTA_HIA_") and k.endswith("_MANIFEST"))}


def main():
    global OUT
    root = Path(__file__).resolve().parent
    raw = (root / "PROTOCOL_R0.private.json").read_bytes()
    need(hashlib.sha256(raw).hexdigest() == sys.argv[1], "protocol request identity")
    protocol = json.loads(raw)
    need(protocol["schema"] == "hepta.net-return-closed.native-protocol.r0", "protocol schema")
    OUT = root / "attempt_r0"
    OUT.mkdir(mode=0o700)
    resource.setrlimit(resource.RLIMIT_CPU, (45, 50))
    resource.setrlimit(resource.RLIMIT_AS, (768 * 1024 * 1024, 768 * 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_FSIZE, (8 * 1024 * 1024, 8 * 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    signal.signal(signal.SIGALRM, deadline)
    signal.setitimer(signal.ITIMER_REAL, max(0.001, 60 - (time.monotonic() - START)))
    need(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode, "isolated Python")
    need(not [k for k in os.environ if k.startswith("HEPTA_HIA_") and k.endswith("_MANIFEST")],
         "no ambient native selector; refusing rather than clearing it")
    save("INTENT.json", {"schema": protocol["schema"], "protocol_sha256": sys.argv[1],
                        "scope": protocol["scope"]})
    save("SOURCE_BEFORE.private.json", guard(protocol["inputs"]))
    save("ENVIRONMENT_BEFORE.private.json", environment())
    compiler = Path(protocol["compiler"])
    sys.path.insert(0, str(compiler))
    from hepta.hia_agent_assembly import assemble_program
    from hepta import hia_program, hia_program_native, hia_native_helpers
    need(hia_native_helpers._CORE_ARM64_BINDING is None and
         hia_native_helpers._CORE_ARM64_BUILD is None and
         not hia_native_helpers._manifest_environment(), "unselected hosted compiler route")
    observed = {assemble_program.__code__: "assemble_program",
                hia_program.verify_program.__code__: "verify_program",
                hia_program_native.build_program_machine.__code__: "build_program_machine",
                hia_program_native.emit_program_machine.__code__: "emit_program_machine",
                hia_program_native.compile_program_machine.__code__: "compile_program_machine"}
    def profile(frame, event, argument):
        if frame.f_code in observed and event in ("call", "return"):
            key = observed[frame.f_code] + ("_entered" if event == "call" else "_return_event")
            CALLS[key] = CALLS.get(key, 0) + 1
    need(sys.getprofile() is None and sys.gettrace() is None, "no ambient instrumentation")
    sys.setprofile(profile)
    commands = []
    try:
        program = assemble_program(Path(protocol["candidate"]).read_bytes())
        document = program.as_dict()
        graph = {"functions": len(document["functions"]),
                 "blocks": sum(len(f["blocks"]) for f in document["functions"]),
                 "ops_and_terminators": sum(len(b["ops"]) + 1
                    for f in document["functions"] for b in f["blocks"])}
        need(graph == {"functions":5,"blocks":9,"ops_and_terminators":186}, "frozen HIA graph")
        (OUT / "CANONICAL_CORE.json").write_bytes(program.canonical_bytes)
        save("CORE_REPORT.json", program.report())
        artifact = OUT / "net_return.so"
        receipt = hia_program_native.build_program_machine(
            program, artifact, kind="shared", linker=protocol["linker"],
            command_log=commands, foreign_buffer_exports=(("f0", 113),))
        save("BUILD_RECEIPT.private.json", receipt)
    finally:
        sys.setprofile(None)
        save("COMPILER_CALLS.json", CALLS)
        save("LINK_COMMANDS.private.json", commands)
    expected_calls = {"assemble_program": 1, "build_program_machine": 1,
                      "emit_program_machine": 2, "compile_program_machine": 1}
    for name, wanted in expected_calls.items():
        need(CALLS[name + "_entered"] == CALLS[name + "_return_event"] == wanted,
             "original official call count: " + name)
    save("SOURCE_AFTER_BUILD.private.json", guard(protocol["inputs"]))
    need("hepta.hia_program_runtime" not in sys.modules, "no VM execution")
    image_pin = identity(artifact)
    need(image_pin["sha256"] == receipt["artifact_sha256"], "artifact receipt hash")
    request = {"schema": "hepta.net-return-closed.native-child-request.r0",
               "parent_pid": os.getpid(), "compiler": str(compiler),
               "artifact": str(artifact), "artifact_sha256": image_pin["sha256"],
               "expected": protocol["expected"], "output": str(OUT / "child"),
               "inputs": protocol["inputs"]}
    request_path = OUT / "CHILD_REQUEST.private.json"
    save(request_path.name, request)
    request_pin = identity(request_path)
    command = [sys.executable, "-I", "-S", "-B", str(root / "native_child.py"),
               str(request_path), request_pin["sha256"]]
    save("CHILD_EXECUTION_REQUEST.private.json", {"argv": command, "timeout_seconds": 40,
                                                 "automatic_retries": 0})
    with (OUT / "CHILD_STDOUT.original.txt").open("xb") as stdout, \
            (OUT / "CHILD_STDERR.original.txt").open("xb") as stderr:
        proc = subprocess.Popen(command, stdout=stdout, stderr=stderr)
        # The child remains unreaped until this owner waits. A pidfd binds the
        # original kernel task even if a signal arrives immediately after wait.
        pidfd = os.pidfd_open(proc.pid, 0)
        try:
            try:
                code = proc.wait(timeout=40)
            except BaseException:
                try:
                    signal.pidfd_send_signal(pidfd, signal.SIGKILL, None, 0)
                except ProcessLookupError:
                    pass
                try:
                    code = proc.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    save("CHILD_TERMINATION.json", {"returncode": None,
                         "termination_confirmed": False, "pidfd_kill_requested": True})
                else:
                    save("CHILD_TERMINATION.json", {"returncode": code,
                         "termination_confirmed": True, "pidfd_kill_requested": True})
                raise
        finally:
            os.close(pidfd)
            stdout.flush()
            stderr.flush()
            os.fsync(stdout.fileno())
            os.fsync(stderr.fileno())
    save("CHILD_TERMINATION.json", {"returncode": code, "termination_confirmed": True,
                                   "pidfd_kill_requested": False})
    need(code == 0 and not (OUT / "child/FAILURE.json").exists(), "original native child succeeded")
    child = json.loads((OUT / "child/RESULT.json").read_bytes())
    need(child["calls"]["entered"] == child["calls"]["completed"] == 4095, "native count")
    save("SOURCE_AFTER.private.json", guard(protocol["inputs"]))
    save("ENVIRONMENT_AFTER.private.json", environment())
    result = {"schema": "hepta.net-return-closed.qualification-result.r0",
              "status": "passed", "official_compiler_revision": protocol["compiler_revision"],
              "compiler_scope": "250 upstream package/resource files; hosted direct x86-64 backend",
              "graph": graph, "compiler_calls": CALLS, "native_calls": child["calls"],
              "artifact": image_pin, "canonical_core": identity(OUT / "CANONICAL_CORE.json"),
              "base_records": child["base_records"], "idempotence_records": child["idempotence_records"],
              "abi_records": child["abi_records"], "inputs_before_after_equal": True,
              "wall_seconds": time.monotonic() - START, "cpu_seconds": time.process_time() - CPU,
              "child_cpu_seconds": child["cpu_seconds"],
              "owner_calls": 0, "model_calls": 0, "new_task_samples": 0,
              "selfhost_or_B3_qualification": False, "VM_calls": 0}
    save("RESULT.json", result)
    for path in sorted(OUT.rglob("*")):
        if path.is_file():
            with path.open("rb") as stream:
                os.fsync(stream.fileno())
    for directory in sorted([p for p in OUT.rglob("*") if p.is_dir()], reverse=True) + [OUT]:
        descriptor = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
    need(time.monotonic() - START < 60, "complete wall budget")
    files = {p.relative_to(OUT).as_posix(): identity(p) for p in sorted(OUT.rglob("*"))
             if p.is_file()}
    need(sum(p["bytes"] for p in files.values()) <= 16 * 1024 * 1024, "total output byte budget")
    save("CLOSED.json", {"schema": "hepta.net-return-closed.native-custody.r0", "files": files})
    for directory in (OUT, root):
        descriptor = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
    print(encode(result).decode(), end="", flush=True)


def publish_transport():
    """Return complete original bytes in the same original tool completion."""
    root = Path(__file__).resolve().parent
    frozen_names = ("qualify_native.py", "native_child.py", "candidate.hepta",
                    "EXPECTED_NATIVE.jsonl", "PROTOCOL_R0.private.json", "UPSTREAM_SOURCE_IDENTITIES.json")
    captured = {("frozen/" + name): (root / name).read_bytes() for name in frozen_names}
    if OUT is not None and OUT.is_dir():
        for path in sorted(OUT.rglob("*")):
            need(not path.is_symlink(), "no custody symlink")
            if path.is_file():
                captured["execution/" + path.relative_to(OUT).as_posix()] = path.read_bytes()
    need(sum(len(raw) for raw in captured.values()) <= 20 * 1024**2, "full raw transport bound")
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for name, raw in sorted(captured.items()):
            info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, raw)
    raw = buffer.getvalue()
    need(len(raw) <= 4 * 1024**2, "compressed transport byte bound")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        need(archive.testzip() is None, "complete transport CRC")
        for name, original in captured.items():
            need(archive.read(name) == original, "original transport readback: " + name)
    record = {"schema": "hepta.net-return-closed.original-transport.r0",
              "archive": {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()},
              "members": {name: {"bytes": len(value), "sha256": hashlib.sha256(value).hexdigest()}
                          for name, value in sorted(captured.items())},
              "archive_base64": base64.b64encode(raw).decode(),
              "requires_original_tool_exit_zero_and_saved_independent_review": True}
    print("ORIGINAL_CUSTODY_TRANSPORT " + encode(record).decode().rstrip("\n"), flush=True)


if __name__ == "__main__":
    try:
        main()
        publish_transport()
    except BaseException as error:
        sys.setprofile(None)
        if OUT is not None:
            try:
                save("FAILURE.json", {"type": type(error).__name__, "error": str(error),
                                     "compiler_calls": CALLS, "traceback": traceback.format_exc()})
            except BaseException:
                pass
        traceback.print_exc()
        try:
            publish_transport()
        except BaseException:
            traceback.print_exc()
        raise SystemExit(1)
