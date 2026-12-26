#!/usr/bin/env python3
"""Single source admission/emission check for STOPPING_THRESHOLD, with zero arithmetic calls."""
import argparse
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

FIXED_NUMERIC_CONTRACT = {'function': 'first_stopping_threshold_rn64', 'input_bytes': 40, 'output_bytes': 16, 'buffer_kinds': ['readbuf', 'mutbuf'], 'word_order': ['u_binary64', 'bias_binary64', 'terminal_binary64', 'strict_u64', 'scale_exponent_u64'], 'output_words': ['first_nonnegative_f64_parameter_word', 'actual_predicate_query_count_u64'], 'wire_encoding': 'u64 little endian, canonical lowercase byte hex', 'domain': 'finite u,b,T; strict in {0,1}; e in [0,1020]; abs(u),abs(b)<=2^e; T in [0,1]', 'signed_zero': 'u,b,T may have either zero sign; comparisons use real-zero equality; output t is canonical nonnegative', 'last_parameter_word': 'K=(e+1026)<<52 is 8*2^e, and K<2^63', 'predicate': 'strict=1: RN64(u+RN64(b-t))<T; strict=0: RN64(u+RN64(b-t))<=T', 'rounding': 'original qualified f64_add_word twice, round-to-nearest ties-to-even with gradual underflow', 'algorithm': 'query K once, then unsigned word-order lower_bound bisection; not constant-time direct inversion', 'maximum_middle_queries': 63, 'maximum_total_queries': 64, 'status_priority': ['extent:3', 'nonfinite in first three words:1', 'strict/e/magnitude/T domain:4'], 'normal_refusals': [1, 3, 4], 'internal_status_2': 'Impossible arithmetic/endpoint/query invariant failure; no valid oracle case expects it.', 'all_refusals_preserve_complete_output': True, 'input_read_only': True, 'workspace_bytes': 0, 'borrowed_buffers_separately_allocated': True, 'maximum_fixture_single_buffer_bytes': 41, 'source_inherited_helpers': ['shr_jam64', 'round_pack64', 'f64_add_word', 'load_word64']}


def need(value, message):
    if not value:
        raise ValueError(message)

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()

def checked_file(path, expected):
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
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--protocol', type=Path, required=True)
    parser.add_argument('--protocol-sha256', required=True)
    parser.add_argument('--approval', type=Path, required=True)
    parser.add_argument('--approval-sha256', required=True)
    parser.add_argument('--approval-bytes', type=int, required=True)
    args = parser.parse_args()
    need(sys.flags.isolated and sys.flags.no_site, "isolated exact invocation")
    os.umask(0o077)
    here = Path(__file__).resolve().parent
    raw_protocol = args.protocol.read_bytes()
    p = json.loads(raw_protocol)
    need(p["schema"] == "hepta.stopping-threshold.compile-only-protocol.v1" and p["status"] == "frozen_not_run",
         "frozen compile-only protocol")
    need(args.protocol.resolve(strict=True) == here / 'COMPILE_PROTOCOL.json', 'fixed protocol path')
    need(hashlib.sha256(raw_protocol).hexdigest() == args.protocol_sha256, 'exact entry protocol pin')
    need(args.approval.resolve(strict=True) == here / 'ROOT_COMPILE_APPROVAL.json', 'fixed independent approval path')
    approval_raw = checked_file(args.approval, {'bytes': args.approval_bytes, 'sha256': args.approval_sha256})
    approval = json.loads(approval_raw)
    need(approval.get('schema') == 'hepta.native-stopping-threshold.compile-approval.v1' and approval.get('approved') is True and approval.get('operation_key') == p['operation_key']
         and approval.get('protocol') == pin(raw_protocol)
         and approval.get('runner') == p['new_sources']['COMPILE.py'], 'independent exact entry approval')
    need(canonical(p["numeric_contract"]) == canonical(FIXED_NUMERIC_CONTRACT), "exact finite two-add threshold contract")
    output = here / "compile_q1"
    output.mkdir(mode=0o700, exist_ok=False)
    start, cpu = time.monotonic(), time.process_time()
    result = {"schema": "hepta.stopping-threshold.compile-only-result.v1", "passed": False,
              "operation_key": p["operation_key"], "protocol": pin(raw_protocol),
              "oracle_cases": 0, "matrix_generation": 0, "Core_executions": 0,
              "native_executions": 0, "model_forwards": 0, "backward_calls": 0,
              "numeric_qualification": False, "production_adoption": False, "phase": "preflight"}
    journal = service = program = None
    linker = None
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
    resource.setrlimit(resource.RLIMIT_CPU, (p["resource"]["cpu_soft_seconds"], p["resource"]["cpu_hard_seconds"]))
    resource.setrlimit(resource.RLIMIT_AS, (p["resource"]["address_space_bytes"],) * 2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (p["resource"]["per_file_limit_bytes"],) * 2)
    try:
        need(not any(name.startswith("HEPTA_HIA_") for name in os.environ), "no ambient native selector")
        source = Path(p["hepta_source"])
        need(package_identity(source) == (p["hepta_package_file_count"], p["hepta_package_sha256"]),
             "qualified 311-file research compiler snapshot")
        for name, expected in p["new_sources"].items():
            sources[str(here / name)] = checked_file(here / name, expected)
        for name, expected in p["hepta_support_sources"].items():
            sources[str(source / name)] = checked_file(source / name, expected)
        for name, expected in p["original_evidence"].items():
            sources[name] = checked_file(name, expected)
        dep = p["dependencies"]
        inventory_raw = checked_file(dep["inventory"], dep["inventory_identity"])
        sources[dep["inventory"]] = inventory_raw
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
            sources[str(dep_root / name)] = checked_file(dep_root / name,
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
        service = HIAAgentService(output / "service", artifact_roots=(str(output),),
                                  core_step_profile=p["core_step_profile"])
        need(service.identities == p["expected_research_installation"], "actual research installation")
        result["installation"] = dict(service.identities)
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
            "foreign_buffer_exports": [{"function": "first_stopping_threshold_rn64", "max_buffer_bytes": 41}],
            "cases": [{"function": "first_stopping_threshold_rn64", "arguments": [
                {"byte_length": 0, "fill_byte": 0}, {"byte_length": 0, "fill_byte": 0}]}],
            "warmup_iterations": 0, "repetitions": 1}
        write("COMPILE_CONTEXT_WORKLOAD.json", workload)
        program.freeze(workload, budget=p["context_budget"])
        result["phase"] = "compile"
        candidate = program.import_program(sources[str(here / "STOPPING_THRESHOLD.hia")].decode("utf-8"), format="hia-asm.v1")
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
        result["native_image"] = write("STOPPING_THRESHOLD.so", program.read(built["native_artifact"]))
        result["phase"] = "completed"
        result["passed"] = True
    except BaseException as exc:
        result["error"] = {"type": type(exc).__name__, "message": str(exc),
                           "traceback": traceback.format_exc()}
    finally:
        signal.alarm(0)
        try:
            for path, raw in sources.items():
                checked_file(path, pin(raw))
            need(args.protocol.read_bytes() == raw_protocol, "protocol after unchanged")
            need(package_identity(Path(p["hepta_source"])) ==
                 (p["hepta_package_file_count"], p["hepta_package_sha256"]), "compiler after unchanged")
            need(checked_file(args.approval, pin(approval_raw)) == approval_raw, "approval unchanged")
            if linker is not None:
                need(hashlib.sha256(Path(linker["path"]).read_bytes()).hexdigest() == linker["sha256"], "linker unchanged")
            result["all_source_bytes_unchanged"] = True
            result["source_files_rechecked"] = len(sources)
        except BaseException as exc:
            result["passed"] = False
            result["after_error"] = {"type": type(exc).__name__, "message": str(exc)}
        for name, handle in (("service", service), ("journal", journal)):
            if handle is not None:
                try:
                    handle.close()
                except BaseException as exc:
                    result["passed"] = False
                    result.setdefault("cleanup_errors", []).append({"handle": name, "type": type(exc).__name__, "message": str(exc)})
        result["final_artifact_gate_required"] = True
        result["artifact_cap_scope"] = "Pre-RESULT sanity only; full acceptance requires independent post-RESULT directory gate."
        result["artifact_bytes_before_result"] = sum(f.stat().st_size for f in output.rglob("*") if f.is_file())
        if result["artifact_bytes_before_result"] > p["resource"]["artifact_limit_bytes"]:
            result["passed"] = False
            result["artifact_limit_exceeded"] = True
        result["process_cpu_seconds"] = time.process_time() - cpu
        result["wall_seconds"] = time.monotonic() - start
        result["max_rss_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        result["process_limits"] = {"AS": list(resource.getrlimit(resource.RLIMIT_AS)),
                                    "CPU": list(resource.getrlimit(resource.RLIMIT_CPU)),
                                    "FSIZE": list(resource.getrlimit(resource.RLIMIT_FSIZE))}
        result_pin = write("RESULT.json", result)
    print(json.dumps({"passed": result["passed"], "result": str(output / "RESULT.json"),
                      "identity": result_pin, "Core_executions": 0, "native_executions": 0}))
    return 0 if result["passed"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
