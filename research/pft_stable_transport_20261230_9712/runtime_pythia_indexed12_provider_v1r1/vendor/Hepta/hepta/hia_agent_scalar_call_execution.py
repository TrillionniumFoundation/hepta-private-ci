"""Fresh scalar-call proof and complete-RX observations in the owned child.

The finite nontrapping call DAG profile preserves the original runner's process,
deadline, memory and nondumpable observation boundary. Reports are historical
observations; every later lease performs fresh checks in another child.
"""
from __future__ import annotations

from contextlib import ExitStack
import ctypes
from hashlib import sha256
import importlib
import os
from pathlib import Path
import time

from .hia_agent_store import digest, reject
from .hia_agent_selfhost_execution import ExecutionResultRejected
from .hia_scalar_call_execution_scope import PROFILE, require_reference_selection

MODE = "scalar-call-loaded-execution"
SUBJECT_SCHEMA = "hepta.hia.agent.scalar-call-execution-subject.v1"
INPUT_SCHEMA = "hepta.hia.agent.scalar-call-execution-inputs.v1"
REPORT_SCHEMA = "hepta.hia.agent." + MODE + "-observation.v1"
SUBJECT_KIND = "scalar-call-execution-subject"
FIELD = "scalar_call_execution_profile"
SUBJECT_KEYS = frozenset({"schema", "execution_profile", "context", "candidate",
    "core_sha256", "input_sha256", "output_kind", "codegen", "machine_plan",
    "installation", "signatures", "foreign_buffer_exports", "object_artifact",
    "object_sha256", "final_image_sha256", "native_build"})
PHASES = ("preload", "before", "after")


def require(condition, message):
    if not condition:
        reject("E_HIA_EXECUTION_BINDING", message, "execution")


def source_identity():
    from .hia_agent_contract import installation_manifest
    from .hia_safe_core import _checker_source_identity
    from .hia_safe_core_loaded import _loaded_checker_source_identity
    require_reference_selection()
    installed = installation_manifest()
    return {"worker_sha256": installed["worker_sha256"],
            "catalog_sha256": installed["catalog_sha256"],
            "checker_source_identity": _checker_source_identity(),
            "loaded_checker_source_identity": _loaded_checker_source_identity()}


def admit_program(program):
    from .hia_program import verify_program
    from .hia_safe_core import _scalar_call_profile
    checked = verify_program(program)
    _scalar_call_profile(checked)
    require(all(fn["effects"] == [] and fn["blocks"][0]["term"]["op"] == "ret"
                for fn in checked.as_dict()["functions"]),
            "scalar-call execution requires nontrapping functions with return terminals")
    return checked


def raw_subject(program, object_bytes, final_bytes):
    from .hia_safe_core import SCALAR_CALL_LAYOUT
    return {"core_sha256": program.sha256, "input_sha256": program.input_sha256,
        "object_sha256": sha256(object_bytes).hexdigest(),
        "final_image_sha256": sha256(final_bytes).hexdigest(),
        "entry_symbol": program.as_dict()["exports"][0],
        "foreign_buffer_exports": [], "artifact_layout": SCALAR_CALL_LAYOUT}


def admit_inputs(inputs, final_bytes, signatures):
    require_reference_selection()
    require(type(inputs) is dict and set(inputs) == {"schema", "execution_profile", "subject_ref",
        "subject", "core", "object_bytes_hex", "source_identity"}
        and inputs["schema"] == INPUT_SCHEMA and inputs["execution_profile"] == PROFILE,
        "unknown scalar-call execution inputs")
    subject, ref = inputs["subject"], inputs["subject_ref"]
    require(type(subject) is dict and set(subject) == SUBJECT_KEYS
        and subject["schema"] == SUBJECT_SCHEMA and subject["execution_profile"] == PROFILE
        and type(ref) is dict and set(ref) == {"id", "sha256", "uri"} and ref["sha256"] == digest(subject),
        "scalar-call execution subject differs from its retained bytes")
    require(type(inputs["object_bytes_hex"]) is str and len(inputs["object_bytes_hex"]) <= 2 * 1024 * 1024,
            "scalar-call execution object exceeds its bounded extent")
    object_bytes = bytes.fromhex(inputs["object_bytes_hex"])
    require(object_bytes.hex() == inputs["object_bytes_hex"], "noncanonical object byte encoding")
    program = admit_program(inputs["core"])
    core = program.as_dict()
    entry = next(fn for fn in core["functions"] if fn["name"] == core["exports"][0])
    expected_signatures = {entry["name"]: {"params": [p["type"] for p in entry["params"]],
                                          "returns": entry["returns"]}}
    identity = source_identity()
    require(type(subject["installation"]) is dict
        and {k: subject["installation"].get(k) for k in ("worker_sha256", "catalog_sha256")} ==
            {k: identity[k] for k in ("worker_sha256", "catalog_sha256")}
        and inputs["source_identity"] == identity,
        "scalar-call execution worker/checker/observer identity changed")
    require(subject["core_sha256"] == program.sha256 and subject["input_sha256"] == program.input_sha256
        and subject["object_sha256"] == sha256(object_bytes).hexdigest()
        and type(subject["object_artifact"]) is dict
        and subject["object_artifact"].get("sha256") == subject["object_sha256"]
        and subject["final_image_sha256"] == sha256(final_bytes).hexdigest()
        and subject["signatures"] == signatures == expected_signatures
        and subject["output_kind"] == "shared" and subject["machine_plan"] is None
        and type(subject["codegen"]) is dict and subject["codegen"].get("kind") == "canonical"
        and subject["foreign_buffer_exports"] == [] and type(subject["native_build"]) is dict,
        "scalar-call execution inputs differ from their immutable source/object/final subject")
    return program, object_bytes


def query_names():
    from .hia_safe_core import ARTIFACT_OBLIGATIONS
    return tuple(f"{phase}/{i:02d}-{name}.smt2" for phase in PHASES
                 for i, (name, _expected) in enumerate(ARTIFACT_OBLIGATIONS))


def check_validation(validation, program, object_bytes, final_bytes):
    """Consume original model facts, without synthesizing an Agent proof receipt."""
    from .hia_safe_core import (ARTIFACT_OBLIGATIONS, ARTIFACT_PROPERTY, ASSUMPTIONS,
        CLAIMS, SCHEMA, SCALAR_CALL_ARTIFACT_PROFILE, SCALAR_CALL_LIMITS,
        UNPROVED_OBLIGATIONS, _checker_source_identity, _solver_identity, _scalar_call_profile)
    from .hia_safe_core_elf import bind_scalar_calls_artifact
    subject = raw_subject(program, object_bytes, final_bytes)
    core = program.as_dict()
    _fn, _blocks, calls = _scalar_call_profile(program)
    identity, solver = _checker_source_identity(), _solver_identity(importlib.import_module("z3"))
    claims = {**CLAIMS, "straight_line_unsigned_call_dag_refinement_checked": True,
        "repeated_shared_callee_calls_checked": True, "exact_nested_call_return_sites_checked": True,
        "recursive_calls_proved": False, "branching_function_calls_proved": False,
        "looping_function_calls_proved": False}
    expected = {"schema": SCHEMA, "profile": SCALAR_CALL_ARTIFACT_PROFILE,
        "artifact_input_profile": SCALAR_CALL_ARTIFACT_PROFILE, "validation_mode": "independent_supplied_bytes",
        "subject": subject, "property": ARTIFACT_PROPERTY, "core_sha256": program.sha256,
        "input_sha256": program.input_sha256, "core_schema": core["schema"], "function": core["exports"][0],
        "foreign_buffer_exports": [], "backend_implementation_sha256": None,
        "source_identity": identity, "solver": solver,
        "checker": {"name": "hepta.hia_safe_core.validate_safe_core_artifact", "source_identity": identity,
                    "solver": solver, "producer_reemission_used": False},
        "assumptions": ASSUMPTIONS, "limits": SCALAR_CALL_LIMITS, "unproved_obligations": UNPROVED_OBLIGATIONS,
        "scalar_call_profile": calls, "ok": True, "complete": True, "status": "smt_validated", "claims": claims,
        "image_binding": bind_scalar_calls_artifact(object_bytes, final_bytes, core["exports"][0],
                                                    len(core["functions"]))["binding"]}
    require(type(validation) is dict and all(validation.get(k) == v for k, v in expected.items()),
            "scalar-call original model subject, scope, source, solver or conclusion differs")
    rows = validation.get("obligations")
    require(type(rows) is list and len(rows) == len(ARTIFACT_OBLIGATIONS)
        and all(type(row) is dict and row.get("name") == name and row.get("expected") == expected
                and row.get("result") == expected and row.get("query_file") == f"{i:02d}-{name}.smt2"
                and type(row.get("query_sha256")) is str and len(row["query_sha256"]) == 64
                for i, (row, (name, expected)) in enumerate(zip(rows, ARTIFACT_OBLIGATIONS))),
        "scalar-call proof lacks all five original obligations in order")


def _remaining(deadline):
    return max(0, (deadline - time.monotonic_ns()) // 1_000_000)


def _probe_arguments(arguments, types):
    from .hia_safe_core import WIDTHS_V2
    result = [list(map(int, arguments))]
    for index, typ in enumerate(types):
        width = max(8, WIDTHS_V2[typ])
        if width < 64:
            row = list(map(int, arguments))
            row[index] |= ((1 << 64) - 1) ^ ((1 << width) - 1)
            result.append(row)
    return result


def execute(request, final_bytes, *, memory_fd):
    from .hia_agent_buffers import validate_cases
    from .hia_program_selfhost import _sealed_executable
    from .hia_safe_core import SCALAR_CALL_LAYOUT, WIDTHS_V2, validate_safe_core_artifact
    from .hia_safe_core_loaded import validate_loaded_scalar_call_artifact
    import _ctypes
    require(type(memory_fd) is int and memory_fd >= 0 and ctypes.CDLL(None).prctl(3, 0, 0, 0, 0) == 0,
            "scalar-call child lacks its nondumpable own-memory observer")
    inputs = request["execution_inputs"]
    program, object_bytes = admit_inputs(inputs, final_bytes, request["signatures"])
    require(request["foreign_buffer_exports"] == [] and all(not row for row in request["snapshot_files"]),
            "scalar-call execution excludes foreign buffers")
    validate_cases(request["signatures"], request["cases"])
    require(type(request["cases"]) is list and bool(request["cases"]), "empty scalar-call execution workload")
    require(type(request["warmup"]) is int and 0 <= request["warmup"] <= 1000000
        and type(request["repetitions"]) is int and 1 <= request["repetitions"] <= 1000000,
        "invalid scalar-call iteration inventory")
    deadline = int(request["execution_deadline_ns"])
    identity = inputs["source_identity"]
    query_root = Path(request["execution_query_directory"])
    query_root.mkdir(parents=False, exist_ok=False)
    def budget():
        timeout = min(15000, _remaining(deadline))
        require(timeout >= 100, "original child deadline leaves no model-proof budget")
        return timeout
    preload = validate_safe_core_artifact(program.as_dict(), object_bytes, final_bytes,
        profile_version=2, artifact_layout=SCALAR_CALL_LAYOUT,
        timeout_ms=budget(), query_directory=query_root / "preload")
    check_validation(preload, program, object_bytes, final_bytes)
    require(source_identity() == identity and _remaining(deadline) > 0, "source or deadline changed before loading")
    entry = program.as_dict()["exports"][0]
    signature = request["signatures"][entry]
    result_type = signature["returns"][0]
    with ExitStack() as custody:
        fd, _seals = _sealed_executable(final_bytes)
        custody.callback(os.close, fd)
        require(os.pread(fd, len(final_bytes) + 1, 0) == final_bytes, "sealed scalar-call image differs")
        library = ctypes.CDLL("/proc/self/fd/" + str(fd), mode=os.RTLD_LOCAL | os.RTLD_NOW)
        custody.callback(_ctypes.dlclose, library._handle)
        function = getattr(library, entry)
        function.argtypes = [ctypes.c_uint64] * len(signature["params"])
        function.restype = ctypes.c_uint64
        observations, total, calls, probes = [], 0, 0, 0
        try:
            before = validate_loaded_scalar_call_artifact(program.as_dict(), object_bytes, final_bytes, fd, function,
                timeout_ms=budget(), query_directory=query_root / "before", memory_fd=memory_fd)
            check_validation(before["semantic_validation"], program, object_bytes, final_bytes)
            for case in request["cases"]:
                require(_remaining(deadline) > 0, "original deadline expired before scalar invocation")
                arguments = _probe_arguments(case["arguments"], signature["params"])
                values = [int(function(*row)) for row in arguments]
                probes += len(values)
                mismatch = any(v != values[0] or v >= 1 << WIDTHS_V2[result_type] for v in values)
                elapsed, observation, last = 0, None, 0
                for iteration in range(request["warmup"] + request["repetitions"]):
                    start = time.perf_counter_ns()
                    last = int(function(*case["arguments"]))
                    duration = time.perf_counter_ns() - start
                    value = bool(last) if result_type == "bool" else last
                    observation = {"status": "returned", "values": [value]}
                    if last != values[0] or last >= 1 << WIDTHS_V2[result_type] or (
                            "expected" in case and observation != case["expected"]):
                        mismatch = True
                    if iteration >= request["warmup"]:
                        elapsed += duration
                        calls += 1
                observations.append({**observation, "mismatch": mismatch, "elapsed_ns": str(elapsed),
                    "full_rax": str(last), "abi_probe_rax": [str(v) for v in values]})
                total += elapsed
            after = validate_loaded_scalar_call_artifact(program.as_dict(), object_bytes, final_bytes, fd, function,
                timeout_ms=budget(), query_directory=query_root / "after", memory_fd=memory_fd)
            check_validation(after["semantic_validation"], program, object_bytes, final_bytes)
            require(before["loaded_binding"] == after["loaded_binding"], "scalar-call RX bytes or mapping changed")
            require(source_identity() == identity and ctypes.CDLL(None).prctl(3, 0, 0, 0, 0) == 0
                    and _remaining(deadline) > 0, "scalar-call observer, source or deadline changed")
        finally:
            del function
            if isinstance(vars(library).get(entry), ctypes._CFuncPtr):
                delattr(library, entry)
    require(_remaining(deadline) > 0, "original child deadline expired during scalar-call cleanup")
    return {"schema": REPORT_SCHEMA, "artifact_sha256": sha256(final_bytes).hexdigest(),
        "worker_pid": os.getpid(), "fresh_execution_process": True, "successor_process_reuse": False,
        "core_dump_disabled": True, "memory_observation": "read-only-current-process-descriptor",
        FIELD: PROFILE, "execution_subject": inputs["subject_ref"], "source_identity": identity,
        "planned_cases": len(request["cases"]), "completed_cases": len(observations),
        "warmup": request["warmup"], "repetitions": request["repetitions"],
        "complete": True, "admitted": True, "observations": observations, "measured_calls": calls,
        "total_native_ns": str(total), "abi_probe_calls": probes,
        "abi_probe_policy": "canonical words plus all high bits per narrow argument",
        "native_code_executed": True, "original_child_deadline_met": True,
        "fresh_supplied_byte_validation": True, "retained_receipt_authorizes_execution": False,
        "full_rax_observed": True, "validation": preload, "loaded_before": before, "loaded_after": after,
        "timing_scope": "ctypes full-RAX calls only; three fresh model checks, mapping observations, probes and cleanup remain in child wall cost"}


def check_report(report, inputs, object_bytes, final_bytes, program, cases, queries, *, deadline_met):
    from .hia_safe_core import WIDTHS_V2
    from .hia_agent_leaf_execution import _observed_u64
    from .hia_safe_core_loaded import _loaded_checker_source_identity
    require(type(report) is dict and report.get("schema") == REPORT_SCHEMA
        and report.get("artifact_sha256") == sha256(final_bytes).hexdigest()
        and report.get("planned_cases") == len(cases) and report.get("completed_cases") == len(cases)
        and type(report.get("worker_pid")) is int and report["worker_pid"] > 0
        and all(report.get(k) is True for k in ("fresh_execution_process", "core_dump_disabled", "complete",
            "admitted", "native_code_executed", "original_child_deadline_met", "fresh_supplied_byte_validation", "full_rax_observed"))
        and report.get("successor_process_reuse") is False and report.get("retained_receipt_authorizes_execution") is False
        and report.get("memory_observation") == "read-only-current-process-descriptor"
        and report.get(FIELD) == PROFILE and report.get("execution_subject") == inputs["subject_ref"]
        and report.get("source_identity") == inputs["source_identity"] == source_identity()
        and deadline_met is True, "scalar-call execution report subject, source, completion or deadline differs")
    validations = [report["validation"], report["loaded_before"]["semantic_validation"],
                   report["loaded_after"]["semantic_validation"]]
    for validation in validations:
        check_validation(validation, program, object_bytes, final_bytes)
    before, after = report["loaded_before"], report["loaded_after"]
    for observed in (before, after):
        require(observed.get("schema") == "hepta.hia.scalar-calls-loaded-validation.v1"
            and observed.get("ok") is True and observed.get("status") == "model_checked_and_live_bytes_observed"
            and observed.get("subject") == validations[0]["subject"]
            and observed.get("source_call_profile") == validations[0]["scalar_call_profile"]
            and observed.get("loaded_checker_source_identity") == _loaded_checker_source_identity()
            and observed.get("profile") == validations[0]["profile"]
            and observed.get("claims") == {
                "fresh_original_model_obligations_completed": True,
                "exact_source_call_inventory_and_supplied_images_bound": True,
                "exact_loaded_entry_and_complete_executable_segment_observed": True,
                "live_image_matches_fresh_semantic_subject": True,
                "python_checker_soundness_proved": False,
                "complete_hardware_isa_refinement_proved": False,
                "resource_recursive_or_loop_calls_proved": False,
                "whole_language_soundness_proved": False,
                "native_function_invoked": False,
                "serialized_receipt_authorizes_execution": False},
            "scalar-call loaded model inventory or observer identity differs")
    binding = before.get("loaded_binding")
    require(type(binding) is dict and binding == after.get("loaded_binding")
        and binding.get("image_binding") == validations[0]["image_binding"]
        and binding.get("exact_sealed_file_bytes_observed") is True
        and binding.get("exact_live_executable_bytes_observed") is True
        and binding.get("serialized_evidence_is_authority") is False,
        "scalar-call complete RX observation or mapping changed")
    require(type(queries) is list and [q["name"] for q in queries] == list(query_names()),
            "scalar-call execution lacks all three original query inventories")
    for query, (phase, obligation) in zip(queries,
            ((phase, row) for phase, validation in zip(PHASES, validations) for row in validation["obligations"])):
        require(query["name"] == phase + "/" + obligation["query_file"]
            and sha256(query["data"]).hexdigest() == query["sha256"] == obligation["query_sha256"],
            "scalar-call execution query bytes differ")
    signature = inputs["subject"]["signatures"][program.as_dict()["exports"][0]]
    typ = signature["returns"][0]
    rows = report.get("observations")
    require(type(rows) is list and len(rows) == len(cases)
        and type(report.get("repetitions")) is int and 1 <= report["repetitions"] <= 1000000
        and type(report.get("warmup")) is int and 0 <= report["warmup"] <= 1000000
        and report.get("measured_calls") == len(cases) * report["repetitions"]
        and report.get("abi_probe_policy") == "canonical words plus all high bits per narrow argument",
        "scalar-call execution observation or call inventory differs")
    elapsed, probe_calls = 0, 0
    for case, row in zip(cases, rows):
        require(type(row) is dict and row.get("status") == "returned" and type(row.get("mismatch")) is bool
            and type(row.get("values")) is list and len(row["values"]) == 1
            and type(row["values"][0]) is (bool if typ == "bool" else int)
            and type(row.get("abi_probe_rax")) is list
            and len(row["abi_probe_rax"]) == len(_probe_arguments(case["arguments"], signature["params"])),
            "scalar-call execution lost its full-RAX or ABI probe inventory")
        value = _observed_u64(row.get("full_rax"))
        probes = [_observed_u64(v) for v in row["abi_probe_rax"]]
        observation = {"status": "returned", "values": [bool(value) if typ == "bool" else value]}
        if (row["mismatch"] or value >= 1 << WIDTHS_V2[typ] or any(v != value for v in probes)
                or observation["values"] != row["values"] or "expected" in case and observation != case["expected"]):
            raise ExecutionResultRejected("scalar-call full-RAX result or high-word probe differs from the frozen observation")
        elapsed += _observed_u64(row.get("elapsed_ns"))
        probe_calls += len(probes)
    require(_observed_u64(report.get("total_native_ns")) == elapsed and report.get("abi_probe_calls") == probe_calls,
            "scalar-call execution elapsed or ABI call total differs")
    return True
