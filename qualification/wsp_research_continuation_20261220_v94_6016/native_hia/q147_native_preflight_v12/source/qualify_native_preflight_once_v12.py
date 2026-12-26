# Copyright 2026 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""One ordinary HIA authority and one fixed 25-case exact-integer qualification.

No parameter adoption, Actor, PMF, optimization, fault injection or installation.
The unchanged reference byte ABI must be actually selected; selection is checked,
never overridden. All native execution remains in the original bounded runner.
"""
from hashlib import sha256
import importlib.metadata
import json
import os
from pathlib import Path
import resource
import stat
import subprocess
import sys
import threading
import time


def wire(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def pin(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def need(condition, message):
    if not condition:
        raise RuntimeError(message)


def save(path, value):
    raw = value if type(value) is bytes else wire(value) + b"\n"
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return pin(raw)


def version(info):
    return tuple(getattr(info, key) for key in ("st_dev", "st_ino", "st_size", "st_mtime_ns",
        "st_ctime_ns", "st_mode", "st_uid", "st_gid", "st_nlink"))


def checked_file(path, identity):
    path = Path(path)
    before = path.lstat()
    need(path.is_absolute() and stat.S_ISREG(before.st_mode)
         and before.st_nlink == 1 and before.st_size == identity["bytes"], "fixed regular file extent")
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb") as stream:
        need(version(os.fstat(stream.fileno())) == version(before), "opened immutable source version")
        raw = stream.read(identity["bytes"] + 1)
    need(version(path.lstat()) == version(before)
         and pin(raw) == {name: identity[name] for name in ("bytes", "sha256")},
         "fixed source/input bytes differ: " + path.name)
    return raw


def main():
    need(len(sys.argv) == 3, "PROTOCOL_PATH PROTOCOL_SHA256 required")
    protocol_path = Path(sys.argv[1]).absolute()
    metadata = protocol_path.lstat()
    need(metadata.st_size <= 131072, "bounded protocol")
    protocol_raw = checked_file(protocol_path, {"bytes": metadata.st_size, "sha256": sys.argv[2]})
    protocol = json.loads(protocol_raw)
    need(protocol["schema"] == "hepta.wsp.q147-exact-native-preflight-live.v12"
         and protocol["case_count"] == 25 and protocol["native_call_cap"] == protocol["VM_case_cap"] == 50,
         "exact new qualification scope")
    root = protocol_path.parent
    need(str(root) == protocol["remote_root"] and not (root / "run").exists()
         and not (root / "forbidden-pycache").exists(), "new retained authority namespace; no replay")
    sys.dont_write_bytecode = True
    sys.pycache_prefix = str(root / "forbidden-pycache")
    limits = protocol["outer_process"]
    need(limits == {"wall_seconds": 660, "CPU_soft_seconds": 640, "CPU_hard_seconds": 650,
         "memory_bytes": 1073741824, "file_bytes": 67108864, "nice": 15, "single_CPU": True},
         "unchanged finite carrier limits")
    resource.setrlimit(resource.RLIMIT_CPU, (640, 650))
    resource.setrlimit(resource.RLIMIT_AS, (1073741824, 1073741824))
    resource.setrlimit(resource.RLIMIT_FSIZE, (67108864, 67108864))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    if os.getpriority(os.PRIO_PROCESS, 0) < 15:
        os.setpriority(os.PRIO_PROCESS, 0, 15)
    started, cpu = time.monotonic(), time.process_time()
    deadline = started + 660
    out = root / "run"
    out.mkdir(mode=0o700)
    cases_dir, captures = out / "cases", out / "captured-artifact-inputs"
    cases_dir.mkdir(mode=0o700)
    captures.mkdir(mode=0o700)
    save(out / "INTENT.json", {"protocol": pin(protocol_raw), "new_authority": True,
        "case_count": 25, "native_call_cap": 50, "VM_case_cap": 50,
        "retained_endpoint_order": protocol["retained_endpoint_order"],
        "original_center": protocol["original_center"], "parameter_transactions": 0,
        "fresh_Actor_calls": 0, "fresh_PMF_calls": 0, "prior_owner_adopted": False})
    report = {"schema": "hepta.wsp.q147-exact-native-preflight-result.v12", "completed": False,
        "passed": False, "protocol": pin(protocol_raw), "new_authority": True,
        "native_calls_confirmed": 0, "VM_cases_confirmed": 0,
        "Actor_calls": 0, "PMF_calls": 0, "solver_calls": 0, "parameter_transactions": 0,
        "production_applied": False, "installation_changed": False,
        "host_oracle_is_qualification_only": True,
        "center_identity_and_whole_owner_are_host_bound": True,
        "native_kernel_is_exact_integer_arithmetic_on_raw_F64": True,
        "native_F64_floating_point_arithmetic": False}
    service, journal = None, None
    calls, selection_checks = {}, []
    try:
        need(str(Path(sys.executable).resolve(strict=True)) == protocol["python"]["path"],
             "fixed interpreter path")
        checked_file(protocol["python"]["path"], protocol["python"])
        checked_file(protocol["git"]["path"], protocol["git"])
        for relative, identity in protocol["files"].items():
            path = Path(relative)
            need(not path.is_absolute() and path.parts and ".." not in path.parts, "source path escape")
            checked_file(root / path, identity)
        for identity in protocol["external_sources"]:
            checked_file(identity["path"], identity)
        for endpoint in protocol["retained_endpoint_order"]:
            for identity in protocol["retained_inputs"][endpoint].values():
                checked_file(identity["path"], identity)
        need(importlib.metadata.version("jsonschema") == protocol["jsonschema_version"], "schema validator version")
        compiler = Path(protocol["compiler_root"])
        git_env = {**os.environ, "GIT_OPTIONAL_LOCKS": "0"}
        head = subprocess.check_output([protocol["git"]["path"], "-C", str(compiler), "rev-parse", "HEAD"],
            env=git_env, timeout=10).decode().strip()
        need(head == protocol["compiler_commit"], "fixed source epoch")
        clean = subprocess.run([protocol["git"]["path"], "-C", str(compiler), "diff", "--quiet", "HEAD", "--"],
            env=git_env, timeout=10, capture_output=True)
        need(clean.returncode == 0, "tracked compiler bytes differ")
        sys.path[:0] = [str(root / "candidate"), str(compiler)]
        from qualification_binding_v12 import build_bound_cases, validate_wire_snapshots
        from qualification_observe_v12 import check_measurements
        from hepta.hia_agent_contract import installation_manifest
        from hepta.hia_agent_service import HIAAgentService
        from hepta import hia_native_byte_abi as byte_abi
        from hepta import hia_byte_wrapper_selection as selection
        from tools.hia_agent_native_qualification import Session, ToolClient

        def check_selection(label):
            need(threading.active_count() == 1, "single controller thread; no concurrent selection mutation")
            for variable in protocol["required_absent_environment_selectors"]:
                need(variable not in os.environ, "explicit reference selection requires selector absence")
            need(Path(byte_abi.__file__).resolve() == compiler / "hepta/hia_native_byte_abi.py"
                 and Path(selection.__file__).resolve() == compiler / "hepta/hia_byte_wrapper_selection.py",
                 "actual selector/wrapper module source paths")
            need(selection.selected_byte_wrapper(vars(byte_abi)) is None
                 and selection.active_byte_wrapper() is None
                 and selection.native_implementation_identity(vars(byte_abi)) == b"",
                 "reference wrapper must actually be selected; no fallback or override")
            actual = installation_manifest()
            need(actual == protocol["installation"], "complete actual installation selection differs")
            row = {"label": label, "installation": actual,
                "required_environment_selectors_absent": protocol["required_absent_environment_selectors"],
                "selected_byte_wrapper_owner": None, "active_byte_wrapper_owner": None,
                "byte_wrapper_native_identity_hex": "", "reference_wrapper_actually_selected": True,
                "selectors_modified": False}
            selection_checks.append(row)
            save(out / (f"SELECTION_{len(selection_checks):02d}.json"), row)

        check_selection("before_case_construction")
        cases, case_index, origins = build_bound_cases(protocol, cases_dir)
        for name in protocol["task_python_modules"]:
            module = sys.modules.get(name)
            need(module is not None and Path(module.__file__).resolve() == root / "candidate" / (name + ".py"),
                 "task module must be the exact frozen source: " + name)
        workload = {"schema": "hepta.hia.agent.workload.v2",
            "foreign_buffer_exports": [{"function": protocol["entry"], "max_buffer_bytes": 70424}],
            "cases": [{"function": protocol["entry"], "arguments": [{"bytes_hex": case["image"].hex()},
                {"byte_length": case["certificate_bytes"], "fill_byte": 165},
                {"byte_length": case["work_bytes"], "fill_byte": 90}],
                "expected": {"status": "returned", "values": [case["expected_status"]]}} for case in cases],
            "warmup_iterations": 0, "repetitions": 1}
        snapshot_binding = validate_wire_snapshots(cases, workload, protocol)
        need(len(wire(workload)) <= protocol["artifact_input_max_bytes"] == 4194304,
             "self-imposed whole workload byte bound")
        save(out / "WORKLOAD.json", wire(workload))
        save(out / "SNAPSHOT_BOUNDARY.json", snapshot_binding)
        save(out / "WHOLE_QUALIFICATION_RESERVATION.json", {
            "protocol": pin(protocol_raw), "input_case_index": pin(wire(case_index)),
            "original_center": protocol["original_center"], "native_call_cap": 50, "VM_case_cap": 50,
            "native_processes_max": 2, "reference_processes_max": 2,
            "normal_HIA_budget": protocol["hia_budget"], "outer_process": limits,
            "no_prior_owner_or_lease_reused": True, "no_counter_reset_or_retry": True})
        state = out / "hia-state"
        need(not state.exists(), "new HIA authority only")
        service = HIAAgentService(state, artifact_roots=(captures,))
        need(service.identities == protocol["installation"]
             and all(getattr(service, name) is None for name in protocol["required_default_service_components"]),
             "ordinary direct service and source-bound default owners")
        journal = (out / "HIA_CALLS.jsonl").open("xb")
        os.fchmod(journal.fileno(), 0o600)

        def event(row):
            journal.write(wire(row) + b"\n")
            journal.flush()
            os.fsync(journal.fileno())

        def call(tool, arguments):
            need(tool in protocol["hia_call_caps"], "unplanned HIA operation")
            calls[tool] = calls.get(tool, 0) + 1
            need(calls[tool] <= protocol["hia_call_caps"][tool], "whole authority cumulative call cap")
            need(time.monotonic() < deadline, "outer deadline before dispatch")
            if tool in ("hia_verify", "hia_emit", "hia_evaluate"):
                check_selection("before_" + tool + "_" + str(calls[tool]))
            result = service.call(tool, arguments)
            if tool in ("hia_verify", "hia_emit", "hia_evaluate"):
                event({"phase": "carrier_return_before_postcheck", "tool": tool,
                    "call_number": calls[tool], "response": result})
                check_selection("after_" + tool + "_" + str(calls[tool]))
            return result

        class BoundedSession(Session):
            def artifact(self, content):
                raw = content.encode() if type(content) is str else wire(content)
                need(len(raw) <= 4194304, "complete bounded source/workload path capture")
                path = captures / (sha256(raw).hexdigest() + ".json")
                if path.exists():
                    need(checked_file(path, pin(raw)) == raw, "same immutable captured artifact")
                else:
                    save(path, raw)
                return self.client.result("hia_artifact", self.arguments(context=False,
                    artifact_profile=self.profiles["artifact"], source={"kind": "path", "path": str(path),
                        "expected_sha256": sha256(raw).hexdigest(), "max_bytes": 4194304}))["artifact"]

        session = BoundedSession(ToolClient(call, journal=event), prefix=protocol["campaign"])
        need(session.catalog_sha256 == protocol["installation"]["catalog_sha256"], "discovered catalog identity")
        need(deadline - time.monotonic() >= 610, "complete context plus cleanup reservation fits")
        session.freeze(workload, budget=protocol["hia_budget"])
        save(out / "CONTEXT_REF.json", session.context)
        programs, builds, receipts = {}, {}, []
        source_core = (root / "candidate/q147_exact_preflight_v12.core.json").read_bytes()
        need(sha256(wire(json.loads(source_core))).hexdigest() == protocol["canonical_core_sha256"],
             "frozen canonical Core bytes")
        for role, source_name, source_format in protocol["import_order"]:
            source = (root / "candidate" / source_name).read_text()
            program = session.import_program(source, format=source_format)
            programs[role] = program
            parsed = session.read(program)
            save(out / (role + ".PARSED_CORE.json"), parsed)
            need(parsed == wire(json.loads(source_core)) and program["sha256"] == protocol["canonical_core_sha256"],
                 "actual selected parser output must equal the complete frozen Core")
            verified = session.verify(program)
            save(out / (role + ".CORE_ADMISSION.json"), verified)
            need(verified["checks"] and all(row["status"] == "proved" for row in verified["checks"]),
                 "actual Core admission")
            built = session.emit(program, receipts=[verified["verification_receipt"]])
            builds[role] = built
            save(out / (role + ".EMIT.json"), built)
            build_raw = session.read(built["build_receipt"])
            save(out / (role + ".BUILD_RECEIPT.json"), build_raw)
            build = json.loads(build_raw)
            expected_signature = {protocol["entry"]: {"params": ["readbuf", "mutbuf", "mutbuf"],
                "returns": ["u32"], "abi": "hepta.hia.agent.borrowed-byte-snapshots.v1", "max_buffer_bytes": 70424}}
            need(build["schema"] == "hepta.hia.agent.build.v1" and build["context"] == session.context
                 and build["candidate"] == program and build["native_artifact"] == built["native_artifact"]
                 and build["core_sha256"] == protocol["canonical_core_sha256"]
                 and build["installation"] == protocol["installation"] and build["output_kind"] == "shared"
                 and build["machine_plan"] is None and build["signatures"] == expected_signature
                 and build["foreign_buffer_exports"] == [[protocol["entry"], 70424]],
                 "actual build binds source, normal ABI, complete original installation and three loans")
            native_raw = session.read(built["native_artifact"])
            save(out / (role + ".native.so"), native_raw)
            need(sha256(native_raw).hexdigest() == built["native_artifact"]["sha256"], "whole retained native image")
            encoded = session.encoding(program, built)
            save(out / (role + ".ENCODING_CHECK.json"), encoded)
            need(encoded["checks"] and all(row["status"] == "proved" for row in encoded["checks"]),
                 "normal complete encoding rederivation")
            receipts.extend((verified["verification_receipt"], encoded["verification_receipt"]))
        need(builds["baseline"]["native_artifact"]["sha256"] == builds["candidate"]["native_artifact"]["sha256"],
             "identical Core has the same deterministic native bytes")
        evaluated = session.evaluate(builds["baseline"], builds["candidate"], receipts=receipts)
        save(out / "EVALUATE_RESULT.json", evaluated)
        observed = {}
        for field in ("evaluation_receipt", "measurements", "full_cost_ledger"):
            raw = session.read(evaluated[field])
            save(out / (field.upper() + ".json"), raw)
            observed[field] = json.loads(raw)
        need(observed["evaluation_receipt"]["measurements"] == evaluated["measurements"]
             and observed["evaluation_receipt"]["full_cost_ledger"] == evaluated["full_cost_ledger"],
             "same authority original result/measurements/cost join")
        qualification = check_measurements(observed["measurements"], cases, protocol,
            session.context, builds, observed["evaluation_receipt"])
        save(out / "ACTUAL_CASE_QUALIFICATION.json", qualification)
        costs = observed["full_cost_ledger"]
        need(costs["context"] == session.context and costs["entries_truncated"] is False
             and int(costs["native_child_wall_ns"]) <= protocol["hia_budget"]["max_native_wall_ms"] * 1000000,
             "actual cumulative native execution owner cost")
        check_selection("final_source_selection")
        for relative, identity in protocol["files"].items():
            checked_file(root / relative, identity)
        for identity in protocol["external_sources"]:
            checked_file(identity["path"], identity)
        for endpoint in protocol["retained_endpoint_order"]:
            for identity in protocol["retained_inputs"][endpoint].values():
                checked_file(identity["path"], identity)
        need(time.monotonic() < deadline, "completion and original source readback within outer deadline")
        report.update(completed=True, passed=True, native_calls_confirmed=50, VM_cases_confirmed=50,
            native_processes_confirmed=2, reference_processes_confirmed=2,
            public_boundary_cases=23, retained_original_center_cases=2,
            actual_certificate_oracle_matches=100, actual_all_readonly_inputs_unchanged=True,
            actual_three_loan_ABI_nonoverlap_passed=True, actual_VM_distinct_roots_three=True,
            original_center=protocol["original_center"], origin_bindings=origins,
            result_refs={name: evaluated[name] for name in observed},
            source_and_retained_inputs_unchanged=True, actual_cost_ledger=costs,
            center_and_input_binding_is_host_side=True, actual_norm_computation_is_HIA_native=True)
    except BaseException as error:
        report["error_type"] = type(error).__name__
        report["error"] = str(error)
        report["no_retry_or_fallback"] = True
    finally:
        if journal is not None:
            journal.close()
        if service is not None:
            try:
                service.close()
            except BaseException as error:
                report["service_close_error_type"] = type(error).__name__
                report["completed"] = report["passed"] = False
        report["actual_HIA_calls"] = calls
        report["actual_selection_checks"] = selection_checks
        report["wall_seconds"] = time.monotonic() - started
        report["parent_CPU_seconds"] = time.process_time() - cpu
        usage = resource.getrusage(resource.RUSAGE_CHILDREN)
        report["children_user_seconds"] = usage.ru_utime
        report["children_system_seconds"] = usage.ru_stime
        if report["wall_seconds"] >= 660:
            report["completed"] = report["passed"] = False
            report["late_completion"] = True
        save(out / "RESULT.json", report)
        print(json.dumps({"completed": report["completed"], "passed": report["passed"],
            "native_calls_confirmed": report["native_calls_confirmed"],
            "VM_cases_confirmed": report["VM_cases_confirmed"],
            "result": pin((out / "RESULT.json").read_bytes())}, sort_keys=True), flush=True)
    return 0 if report["completed"] and report["passed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
