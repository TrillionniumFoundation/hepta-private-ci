#!/usr/bin/env python3
"""Single source admission/emission check for BIAS3_PATCH, with zero arithmetic calls."""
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

FIXED_NUMERIC_CONTRACT = {'function': 'apply_bias3_with_exact_radius', 'buffer_bytes': [56, 32, 32, 3168, 8], 'buffer_kinds': ['readbuf', 'readbuf', 'mutbuf', 'mutbuf', 'mutbuf'], 'buffers_distinct': True, 'word_order': ['old0', 'new0', 'old1', 'new1', 'old2', 'new2', 'radius'], 'word_encoding': 'binary64 bits, u64 little endian, canonical byte hex', 'radius_domain': 'canonical +0 or positive finite; -0 and negative finite rejected', 'parent_matches': 'all four current words bit-equal expected parent, then packet old0..2 match expected0..2', 'status_priority': ['all five extents:3', 'parent index0..3: mismatch:5 then nonfinite:1 at each index', 'packet old words mismatch:5', 'distance: nonfinite:1 then radius sign:4', 'distance internal:2', 'exact outside:6', 'accepted write:0'], 'model_unchanged_on_normal_refusal': [1, 3, 4, 5, 6], 'protected_belief_offset_bytes': 24, 'protected_belief_bytes': 8, 'accepted_output': 'write the three new words iff exact squared distance <= exact radius squared', 'workspace_and_relation_can_change_on_outside': True, 'limbs_per_integer': 132, 'limb_bits': 32, 'storage_bits_per_limb': 64, 'square_lattice_scale': '2^2148', 'no_floating_point_subtraction_or_arithmetic': True, 'internal_status_2': 'Inherited distance invariant failure; model unchanged, partial work allowed.', 'inverse_scope': 'Three independent frozen forward/inverse pairs, all32 model bytes checked; no crash atomicity claim.', 'live_checkpoint_or_production_mutation': False}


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
    need(p["schema"] == "hepta.bias3-patch.compile-only-protocol.v1" and p["status"] == "frozen_not_run",
         "frozen compile-only protocol")
    need(args.protocol.resolve(strict=True) == here / 'COMPILE_PROTOCOL.json', 'fixed protocol path')
    need(hashlib.sha256(raw_protocol).hexdigest() == args.protocol_sha256, 'exact entry protocol pin')
    need(args.approval.resolve(strict=True) == here / 'ROOT_COMPILE_APPROVAL.json', 'fixed independent approval path')
    approval_raw = checked_file(args.approval, {'bytes': args.approval_bytes, 'sha256': args.approval_sha256})
    approval = json.loads(approval_raw)
    need(approval.get('schema') == 'hepta.native-bias3-patch.compile-approval.v1' and approval.get('approved') is True and approval.get('operation_key') == p['operation_key']
         and approval.get('protocol') == pin(raw_protocol)
         and approval.get('runner') == p['new_sources']['COMPILE.py'], 'independent exact entry approval')
    need(canonical(p["numeric_contract"]) == canonical(FIXED_NUMERIC_CONTRACT), "exact parent, write and radius contract")
    output = here / "compile_q1"
    output.mkdir(mode=0o700, exist_ok=False)
    start, cpu = time.monotonic(), time.process_time()
    result = {"schema": "hepta.bias3-patch.compile-only-result.v1", "passed": False,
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
            "foreign_buffer_exports": [{"function": "apply_bias3_with_exact_radius", "max_buffer_bytes": 3168}],
            "cases": [{"function": "apply_bias3_with_exact_radius", "arguments": [
                {"byte_length": 0, "fill_byte": 0}, {"byte_length": 0, "fill_byte": 0},
                {"byte_length": 0, "fill_byte": 0}, {"byte_length": 0, "fill_byte": 0},
                {"byte_length": 0, "fill_byte": 0}]}],
            "warmup_iterations": 0, "repetitions": 1}
        write("COMPILE_CONTEXT_WORKLOAD.json", workload)
        program.freeze(workload, budget=p["context_budget"])
        result["phase"] = "compile"
        candidate = program.import_program(sources[str(here / "BIAS3_PATCH.hia")].decode("utf-8"), format="hia-asm.v1")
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
        result["native_image"] = write("BIAS3_PATCH.so", program.read(built["native_artifact"]))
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
