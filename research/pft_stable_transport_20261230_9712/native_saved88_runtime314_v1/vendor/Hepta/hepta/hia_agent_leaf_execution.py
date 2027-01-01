"""Explicit pure-u8 selfhost execution inside the existing disposable child.

The operator selection, immutable execution subject and fresh same-child proof
are all required. A retained delivery or verification receipt is never a load
permit. The actual sealed image and complete RX mapping are observed before and
after calls; results use the complete SysV RAX value. The verifier, loader,
Python correspondence, kernel and hardware remain declared assumptions.
"""
from __future__ import annotations

from contextlib import ExitStack
import ctypes
from hashlib import sha256
import os
from pathlib import Path
import time

from .hia_agent_store import digest, reject
from .hia_compiler_leaf_producer import (DELIVERY as SELFHOST_SCALAR_LEAF_DELIVERY,
                                         EXECUTION as SELFHOST_SCALAR_LEAF_EXECUTION)
from .hia_agent_selfhost_execution import ExecutionResultRejected as BaseExecutionResultRejected
from .hia_safe_core_leaf_elf import LEAF_LAYOUT

MODE = "selfhost-scalar-leaf-execution"
SUBJECT_SCHEMA = "hepta.hia.agent.selfhost-scalar-leaf-execution-subject.v1"
INPUT_SCHEMA = "hepta.hia.agent.selfhost-scalar-leaf-execution-inputs.v1"
REPORT_SCHEMA = "hepta.hia.agent." + MODE + "-observation.v1"
SUBJECT_KEYS = frozenset({"schema", "execution_profile", "context", "candidate",
    "core_sha256", "input_sha256", "output_kind", "codegen", "machine_plan",
    "installation", "signatures", "foreign_buffer_exports", "object_artifact",
    "object_sha256", "producer", "delivery_profile", "final_image_sha256", "native_build"})
HIGH_WORDS = (0, 1 << 8, 1 << 63, (1 << 64) - 256)


class ExecutionResultRejected(BaseExecutionResultRejected):
    """A complete child observation violated the admitted scalar result ABI."""


def _observed_u64(value):
    require(type(value) is str and 1 <= len(value) <= 20 and value.isascii()
            and value.isdecimal() and (value == "0" or not value.startswith("0")),
            "execution word is not canonical unsigned decimal")
    result = int(value)
    require(result < 1 << 64, "execution word exceeds the full-RAX extent")
    return result


def require(condition, message):
    if not condition:
        reject("E_HIA_EXECUTION_BINDING", message, "execution")


def source_identity():
    from .hia_agent_contract import installation_manifest
    from .hia_safe_core import _checker_source_identity
    installed = installation_manifest()
    return {"worker_sha256": installed["worker_sha256"],
            "catalog_sha256": installed["catalog_sha256"],
            "checker_source_identity": _checker_source_identity()}


def raw_subject(program, object_bytes, final_bytes):
    return {"core_sha256": program.sha256, "input_sha256": program.input_sha256,
        "object_sha256": sha256(object_bytes).hexdigest(),
        "final_image_sha256": sha256(final_bytes).hexdigest(),
        "entry_symbol": next(iter(program.scalar_entrypoints)),
        "foreign_buffer_exports": [], "artifact_layout": LEAF_LAYOUT}


def admit_inputs(inputs, final_bytes, signatures):
    """Re-admit captured bytes, never look up a mutable source or producer path."""
    from .hia_scalar_leaf_native_shared import _admit, MAX_OBJECT_BYTES
    require(type(inputs) is dict and set(inputs) == {"schema", "execution_profile", "subject_ref",
        "subject", "core", "object_bytes_hex", "source_identity"} and inputs["schema"] == INPUT_SCHEMA
        and inputs["execution_profile"] == SELFHOST_SCALAR_LEAF_EXECUTION,
        "unknown selfhost execution input profile")
    subject, ref = inputs["subject"], inputs["subject_ref"]
    require(type(subject) is dict and set(subject) == SUBJECT_KEYS
        and subject["schema"] == SUBJECT_SCHEMA
        and subject["execution_profile"] == SELFHOST_SCALAR_LEAF_EXECUTION
        and type(ref) is dict and set(ref) == {"id", "sha256", "uri"}
        and ref["sha256"] == digest(subject),
        "execution subject differs from its immutable retained bytes")
    require(type(inputs["object_bytes_hex"]) is str
        and len(inputs["object_bytes_hex"]) <= 2 * MAX_OBJECT_BYTES,
        "execution object exceeds the bounded selfhost profile")
    object_bytes = bytes.fromhex(inputs["object_bytes_hex"])
    require(object_bytes.hex() == inputs["object_bytes_hex"],
            "execution object encoding is not canonical")
    program, function = _admit(inputs["core"], subject["machine_plan"])
    expected_signatures = {function["name"]: {"params": ["u8"], "returns": ["u8"]}}
    identity = source_identity()
    require(type(subject["installation"]) is dict
        and {key: subject["installation"].get(key) for key in ("worker_sha256", "catalog_sha256")} ==
            {key: identity[key] for key in ("worker_sha256", "catalog_sha256")}
        and inputs["source_identity"] == identity,
        "execution worker/checker source differs from the selected installation")
    require(subject["core_sha256"] == program.sha256
        and subject["input_sha256"] == program.input_sha256
        and subject["object_sha256"] == sha256(object_bytes).hexdigest()
        and type(subject["object_artifact"]) is dict
        and subject["object_artifact"].get("sha256") == subject["object_sha256"]
        and subject["final_image_sha256"] == sha256(final_bytes).hexdigest()
        and subject["signatures"] == signatures == expected_signatures
        and subject["output_kind"] == "shared" and type(subject["machine_plan"]) is dict
        and type(subject["codegen"]) is dict and subject["codegen"].get("kind") == "explicit_scalar_leaf"
        and subject["foreign_buffer_exports"] == []
        and subject["delivery_profile"] == SELFHOST_SCALAR_LEAF_DELIVERY
        and type(subject["producer"]) is dict
        and subject["producer"].get("delivery_profile") == SELFHOST_SCALAR_LEAF_DELIVERY
        and subject["producer"].get("execution_profile") == SELFHOST_SCALAR_LEAF_EXECUTION,
        "execution inputs exceed or differ from the retained pure-u8 subject")
    from .hia_scalar_leaf_native import _frame
    _frame_bytes, plan_bytes, _export = _frame(program, subject["machine_plan"])
    native_build = subject["native_build"]
    require(type(native_build) is dict and native_build.get("machine_plan_sha256") == sha256(plan_bytes).hexdigest()
        and type(native_build.get("producer_receipt")) is dict
        and native_build["producer_receipt"].get("machine_plan_sha256") == sha256(plan_bytes).hexdigest(),
        "execution subject differs from its exact explicit leaf plan")
    return program, object_bytes


def _remaining(deadline):
    return max(0, (deadline - time.monotonic_ns()) // 1_000_000)


def execute(request, final_bytes, *, memory_fd):
    """The fixed child entry; no candidate is loaded before all obligations pass."""
    from .hia_agent_buffers import validate_cases
    from .hia_program_selfhost import _sealed_executable
    from .hia_safe_core import SafeCoreRejected, validate_safe_core_artifact
    from .hia_safe_core_loaded import bind_loaded_safe_core_artifact
    from .hia_selfhost_leaf_proof import consume_execution_validation
    import _ctypes

    require(type(memory_fd) is int and memory_fd >= 0
        and ctypes.CDLL(None).prctl(3, 0, 0, 0, 0) == 0,
        "the fixed execution child must retain its nondumpable own-memory observation")
    inputs = request["execution_inputs"]
    program, object_bytes = admit_inputs(inputs, final_bytes, request["signatures"])
    require(request["foreign_buffer_exports"] == [] and all(not row for row in request["snapshot_files"]),
            "selfhost scalar execution has no foreign buffers")
    validate_cases(request["signatures"], request["cases"])
    require(type(request["cases"]) is list and bool(request["cases"]), "execution requires a nonempty frozen workload")
    require(type(request["warmup"]) is int and 0 <= request["warmup"] <= 1000000
        and type(request["repetitions"]) is int and 1 <= request["repetitions"] <= 1000000,
        "execution iteration inventory is invalid")
    deadline = int(request["execution_deadline_ns"])
    identity = inputs["source_identity"]
    subject = raw_subject(program, object_bytes, final_bytes)
    base = {"schema": REPORT_SCHEMA, "artifact_sha256": request["artifact_sha256"],
        "worker_pid": os.getpid(), "fresh_execution_process": True, "successor_process_reuse": False,
        "core_dump_disabled": True, "memory_observation": "read-only-current-process-descriptor",
        "selfhost_execution_profile": SELFHOST_SCALAR_LEAF_EXECUTION,
        "execution_subject": inputs["subject_ref"], "source_identity": identity,
        "planned_cases": len(request["cases"]), "completed_cases": 0,
        "warmup": request["warmup"], "repetitions": request["repetitions"],
        "complete": False, "admitted": False, "observations": [], "measured_calls": 0,
        "total_native_ns": "0", "abi_probe_calls": 0,
        "argument_high_bit_patterns": [str(value) for value in HIGH_WORDS],
        "native_code_executed": False, "original_child_deadline_met": False,
        "fresh_supplied_byte_validation": True,
        "retained_receipt_authorizes_execution": False,
        "full_rax_observed": False, "loaded_before": None, "loaded_after": None}
    timeout = min(60000, _remaining(deadline))
    if timeout < 100:
        return {**base, "validation": None, "reason": "original child deadline leaves no proof budget"}
    try:
        validation = validate_safe_core_artifact(program.as_dict(), object_bytes, final_bytes,
            timeout_ms=timeout, query_directory=request["execution_query_directory"],
            artifact_layout=LEAF_LAYOUT)
    except SafeCoreRejected as error:
        return {**base, "validation": error.validation, "reason": str(error)}
    consume_execution_validation(validation, subject, deadline_met=_remaining(deadline) > 0)
    require(source_identity() == identity, "execution source changed during proof")
    require(_remaining(deadline) > 0, "original child deadline expired before loading")
    entry = subject["entry_symbol"]
    with ExitStack() as custody:
        fd, _seals = _sealed_executable(final_bytes)
        custody.callback(os.close, fd)
        require(os.pread(fd, len(final_bytes) + 1, 0) == final_bytes, "sealed execution bytes differ")
        library = ctypes.CDLL("/proc/self/fd/" + str(fd), mode=os.RTLD_LOCAL | os.RTLD_NOW)
        custody.callback(_ctypes.dlclose, library._handle)
        function = getattr(library, entry)
        # Observe all 64 return bits. c_uint8 would hide an ABI violation.
        function.argtypes, function.restype = [ctypes.c_uint64], ctypes.c_uint64
        before = bind_loaded_safe_core_artifact(object_bytes, final_bytes, entry, fd, function,
                                               artifact_layout=LEAF_LAYOUT, memory_fd=memory_fd)
        require(before["image_binding"] == validation["image_binding"],
                "loaded image differs from the freshly proved object/final subject")
        observations, total, calls, probes = [], 0, 0, 0
        try:
            for case in request["cases"]:
                require(_remaining(deadline) > 0, "original child deadline expired before invocation")
                argument = case["arguments"][0]
                values = [int(function(argument | high)) for high in HIGH_WORDS]
                probes += len(values)
                mismatch = any(value != values[0] or not 0 <= value < 256 for value in values)
                elapsed, observation = 0, None
                for iteration in range(request["warmup"] + request["repetitions"]):
                    start = time.perf_counter_ns()
                    value = int(function(argument))
                    duration = time.perf_counter_ns() - start
                    observation = {"status": "returned", "values": [value]}
                    if value != values[0] or not 0 <= value < 256 or (
                            "expected" in case and observation != case["expected"]):
                        mismatch = True
                    if iteration >= request["warmup"]:
                        elapsed += duration
                        calls += 1
                observations.append({**observation, "mismatch": mismatch,
                    "elapsed_ns": str(elapsed), "abi_probe_rax": [str(value) for value in values]})
                total += elapsed
            after = bind_loaded_safe_core_artifact(object_bytes, final_bytes, entry, fd, function,
                                                  artifact_layout=LEAF_LAYOUT, memory_fd=memory_fd)
            require(after == before, "loaded image binding changed during invocation")
            require(ctypes.CDLL(None).prctl(3, 0, 0, 0, 0) == 0,
                    "execution child dump protection changed during invocation")
            require(source_identity() == identity, "execution source changed during invocation")
            require(_remaining(deadline) > 0, "original child deadline expired before terminal report")
        finally:
            del function
            if isinstance(vars(library).get(entry), ctypes._CFuncPtr):
                delattr(library, entry)
    return {**base, "complete": True, "admitted": True, "native_code_executed": True,
        "original_child_deadline_met": True,
        "completed_cases": len(observations), "observations": observations,
        "measured_calls": calls, "total_native_ns": str(total), "abi_probe_calls": probes,
        "full_rax_observed": True, "validation": validation,
        "loaded_before": before, "loaded_after": after,
        "timing_scope": "ctypes full-RAX calls only; fresh proof, load binding, ABI probes and cleanup are included in child wall cost"}


def check_report(report, inputs, object_bytes, final_bytes, program, cases, queries, *, deadline_met):
    """Bind a confirmed child's observation; never reuse it to skip a future proof."""
    from .hia_safe_core import ARTIFACT_OBLIGATIONS
    from .hia_safe_core_leaf_elf import bind_scalar_leaf_artifact
    from .hia_selfhost_leaf_proof import consume_execution_validation
    require(type(report) is dict and report.get("schema") == REPORT_SCHEMA
        and report.get("artifact_sha256") == sha256(final_bytes).hexdigest()
        and report.get("planned_cases") == len(cases)
        and type(report.get("worker_pid")) is int and report["worker_pid"] > 0
        and report.get("fresh_execution_process") is True and report.get("successor_process_reuse") is False
        and report.get("core_dump_disabled") is True
        and report.get("memory_observation") == "read-only-current-process-descriptor"
        and report.get("selfhost_execution_profile") == SELFHOST_SCALAR_LEAF_EXECUTION
        and report.get("execution_subject") == inputs["subject_ref"]
        and report.get("source_identity") == inputs["source_identity"] == source_identity()
        and report.get("fresh_supplied_byte_validation") is True
        and report.get("retained_receipt_authorizes_execution") is False
        and report.get("argument_high_bit_patterns") == [str(value) for value in HIGH_WORDS],
        "execution report subject, source or policy differs")
    if report.get("admitted") is False:
        require(report.get("complete") is False and report.get("native_code_executed") is False
            and report.get("full_rax_observed") is False and report.get("loaded_before") is None
            and report.get("loaded_after") is None and report.get("observations") == []
            and report.get("completed_cases") == 0 and report.get("measured_calls") == 0
            and type(report.get("reason")) is str,
            "unproved execution report claims a load or call")
        return False
    validation = report.get("validation")
    consume_execution_validation(validation, raw_subject(program, object_bytes, final_bytes),
                                 deadline_met=deadline_met)
    require(report.get("admitted") is True and report.get("complete") is True
        and report.get("original_child_deadline_met") is True and deadline_met is True
        and report.get("native_code_executed") is True and report.get("full_rax_observed") is True
        and report.get("completed_cases") == len(cases)
        and report.get("measured_calls") == len(cases) * report["repetitions"]
        and report.get("abi_probe_calls") == len(cases) * len(HIGH_WORDS),
        "execution report call inventory is incomplete")
    binding = bind_scalar_leaf_artifact(object_bytes, final_bytes, next(iter(program.scalar_entrypoints)))["binding"]
    before, after = report.get("loaded_before"), report.get("loaded_after")
    require(type(before) is dict and before == after and before.get("image_binding") == binding
        and before.get("exact_sealed_file_bytes_observed") is True
        and before.get("exact_live_executable_bytes_observed") is True
        and before.get("serialized_evidence_is_authority") is False,
        "execution report lacks matching sealed and complete live RX observations")
    require(len(queries) == len(ARTIFACT_OBLIGATIONS), "fresh execution proof query inventory differs")
    for index, query in enumerate(queries):
        obligation = validation["obligations"][index]
        require(query["name"] == obligation["query_file"]
            and sha256(query["data"]).hexdigest() == query["sha256"] == obligation["query_sha256"],
            "fresh execution proof query bytes differ")
    rows = report.get("observations")
    require(type(rows) is list and len(rows) == len(cases), "execution observations are incomplete")
    elapsed = 0
    for case, row in zip(cases, rows):
        require(type(row) is dict and row.get("status") == "returned"
            and type(row.get("mismatch")) is bool and type(row.get("values")) is list
            and len(row["values"]) == 1 and type(row["values"][0]) is int
            and 0 <= row["values"][0] < 1 << 64
            and type(row.get("abi_probe_rax")) is list and len(row["abi_probe_rax"]) == len(HIGH_WORDS),
            "execution report lost the full-RAX observation")
        value = row["values"][0]
        probes = [_observed_u64(word) for word in row["abi_probe_rax"]]
        elapsed += _observed_u64(row.get("elapsed_ns"))
        observed = {"status": "returned", "values": [value]}
        if (row["mismatch"] or value >= 256 or any(word >= 256 or word != value for word in probes)
                or "expected" in case and observed != case["expected"]):
            raise ExecutionResultRejected("full-RAX result or dirty-high-word probe violates the frozen pure-u8 observation")
    require(_observed_u64(report.get("total_native_ns")) == elapsed,
            "execution call-time total differs from the complete per-case observations")
    return True
