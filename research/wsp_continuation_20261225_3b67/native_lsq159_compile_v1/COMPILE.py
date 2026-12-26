#!/usr/bin/env python3
"""Single source admission/emission check for LDL159, with zero arithmetic calls."""
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import signal
import stat
import sys
import time
import traceback
sys.dont_write_bytecode = True

def need(value, message):
    if not value:
        raise ValueError(message)

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()

def checked(path, expected):
    path = Path(path)
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and
         path.resolve(strict=True) == path and not before.st_mode & 0o022,
         "ordinary immutable source: " + str(path))
    raw = path.read_bytes()
    after = path.lstat()
    need((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) ==
         (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
         "source changed while read")
    need(pin(raw) == expected, "source pin differs: " + str(path))
    return raw

def package_identity(root):
    inventory = {}
    for path in sorted((root / "hepta").rglob("*")):
        need(not path.is_symlink() and "__pycache__" not in path.parts and path.suffix != ".pyc",
             "immutable compiler package")
        if path.is_dir():
            continue
        raw = path.read_bytes()
        inventory[str(path.relative_to(root))] = hashlib.sha256(raw).hexdigest()
    return len(inventory), hashlib.sha256(canonical(inventory)).hexdigest()

def main():
    need(sys.flags.isolated and sys.flags.no_site and len(sys.argv) == 1, "isolated exact invocation")
    os.umask(0o077)
    here = Path(__file__).resolve().parent
    raw_protocol = (here / "PROTOCOL.json").read_bytes()
    p = json.loads(raw_protocol)
    need(p["schema"] == "hepta.ldl159.compile-only-protocol.v1" and p["approved"] is True,
         "frozen compile-only protocol")
    output = here / "run_q1"
    output.mkdir(mode=0o700, exist_ok=False)
    start, cpu = time.monotonic(), time.process_time()
    result = {"schema": "hepta.ldl159.compile-only-result.v1", "passed": False,
              "operation_key": p["operation_key"], "protocol": pin(raw_protocol),
              "oracle_cases": 0, "matrix_generation": 0, "Core_executions": 0,
              "native_executions": 0, "model_forwards": 0, "backward_calls": 0,
              "numeric_qualification": False, "production_adoption": False, "phase": "preflight"}
    journal = service = program = None
    sources = {}
    def write(name, value):
        raw = value if isinstance(value, bytes) else canonical(value) + b"\n"
        need(len(raw) <= 8 << 20, "bounded output")
        with (output / name).open("xb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        return pin(raw)
    def expire(*_):
        raise TimeoutError("fixed compile-only main deadline")
    signal.signal(signal.SIGALRM, expire)
    signal.alarm(p["resource"]["alarm_seconds"])
    resource.setrlimit(resource.RLIMIT_CPU, (90, 95))
    resource.setrlimit(resource.RLIMIT_AS, (1 << 30, 1 << 30))
    try:
        need(not any(name.startswith("HEPTA_HIA_") for name in os.environ), "no ambient native selector")
        source = Path(p["hepta_source"])
        need(package_identity(source) == (p["hepta_package_file_count"], p["hepta_package_sha256"]),
             "original 310-file compiler snapshot")
        for name, expected in p["new_sources"].items():
            sources[str(here / name)] = checked(here / name, expected)
        for name, expected in p["hepta_support_sources"].items():
            sources[str(source / name)] = checked(source / name, expected)
        for name, expected in p["original_evidence"].items():
            sources[name] = checked(name, expected)
        dep = p["dependencies"]
        inventory_raw = checked(dep["inventory"], dep["inventory_identity"])
        inventory = json.loads(inventory_raw)
        need(sys.executable == "/usr/bin/python3" and sys.version == inventory["python"],
             "original compiler interpreter")
        dep_root = Path(dep["root"])
        names = set()
        for path in dep_root.rglob("*"):
            need(not path.is_symlink(), "unlinked dependencies")
            if path.is_file():
                names.add(str(path.relative_to(dep_root)))
        need(names == set(dep["active_files"]), "exact dependency closure")
        for name in sorted(names):
            sources[str(dep_root / name)] = checked(dep_root / name,
                {key: inventory["files"][name][key] for key in ("bytes", "sha256")})
        linker = p["expected_linker"]
        selected = shutil.which("ld")
        need(selected is not None and str(Path(selected).resolve()) == linker["path"],
             "original linker selection")
        need(hashlib.sha256(Path(linker["path"]).read_bytes()).hexdigest() == linker["sha256"],
             "original linker bytes")
        temporary = output / "tmp"
        temporary.mkdir(mode=0o700)
        os.environ["TMPDIR"] = str(temporary)
        import tempfile
        need(Path(tempfile.gettempdir()) == temporary, "private compile scratch")
        sys.path[:0] = [str(dep_root), str(source)]
        from hepta.hia_agent_service import HIAAgentService
        from tools.hia_agent_native_qualification import Session, ToolClient
        service = HIAAgentService(output / "service", artifact_roots=(str(output),))
        need(all(getattr(service, field) is None for field in (
            "producer", "scalar_call_execution", "hosted_scalar", "typed_workspace",
            "complete_pipeline_source")), "original source producer")
        journal = (output / "JOURNAL.jsonl").open("xb")
        def record(value):
            journal.write(canonical(value) + b"\n")
            journal.flush()
            os.fsync(journal.fileno())
        client = ToolClient(service.call, validate=True, journal=record)
        program = Session(client, prefix=p["operation_key"])
        # This descriptor only supplies a typed ABI context. It is never run.
        workload = {"schema": "hepta.hia.agent.workload.v2",
            "foreign_buffer_exports": [{"function": "ldl159_rne", "max_buffer_bytes": 68696}],
            "cases": [{"function": "ldl159_rne", "arguments": [
                {"byte_length": 0, "fill_byte": 0}, {"byte_length": 0, "fill_byte": 0},
                {"byte_length": 0, "fill_byte": 0}]}],
            "warmup_iterations": 0, "repetitions": 1}
        write("COMPILE_CONTEXT_WORKLOAD.json", workload)
        program.freeze(workload, budget=p["context_budget"])
        result["phase"] = "compile"
        candidate = program.import_program((here / "LDL159.hia").read_text(), format="hia-asm.v1")
        verified = program.verify(candidate)
        result["core_admission"] = write("CORE_VERIFICATION.json", verified)
        built = program.emit(candidate, receipts=[verified["verification_receipt"]])
        result["build"] = write("BUILD.json", built)
        encoded = program.encoding(candidate, built)
        result["encoding"] = write("ENCODING.json", encoded)
        need(all(row["status"] == "proved" for row in encoded["checks"]), "complete encoding rederivation")
        build_record = program.read_json(built["build_receipt"])
        result["build_receipt"] = write("BUILD_RECEIPT.json", build_record)
        need(build_record["native_build"]["status"] == "native_emitted_not_executed"
             and build_record["native_build"]["claims"]["native_execution_qualified"] is False,
             "compile is not execution evidence")
        need(build_record["native_build"]["toolchain"] == linker, "actual linker differs")
        result["compile_counts"] = {"candidate_import": 1, "Core_admission": 1,
                                   "native_emission": 1, "encoding_rederivation": 1}
        result["native_artifact"] = built.get("native_artifact")
        result["phase"] = "completed"
        result["passed"] = True
    except BaseException as exc:
        result["error"] = {"type": type(exc).__name__, "message": str(exc),
                           "traceback": traceback.format_exc()}
    finally:
        signal.alarm(0)
        try:
            for path, raw in sources.items():
                checked(path, pin(raw))
            need((here / "PROTOCOL.json").read_bytes() == raw_protocol, "protocol after unchanged")
            need(package_identity(Path(p["hepta_source"])) ==
                 (p["hepta_package_file_count"], p["hepta_package_sha256"]), "compiler after unchanged")
            result["all_source_bytes_unchanged"] = True
            result["source_files_rechecked"] = len(sources)
        except BaseException as exc:
            result["passed"] = False
            result["after_error"] = {"type": type(exc).__name__, "message": str(exc)}
        if journal is not None:
            journal.close()
        result["process_cpu_seconds"] = time.process_time() - cpu
        result["wall_seconds"] = time.monotonic() - start
        result["max_rss_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        result["process_limits"] = {"AS": list(resource.getrlimit(resource.RLIMIT_AS)),
                                    "CPU": list(resource.getrlimit(resource.RLIMIT_CPU))}
        result_pin = write("RESULT.json", result)
    print(json.dumps({"passed": result["passed"], "result": str(output / "RESULT.json"),
                      "identity": result_pin, "Core_executions": 0, "native_executions": 0}))
    return 0 if result["passed"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
