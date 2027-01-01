"""Compile-only Agent route for the explicit complete source pipeline.

The operator owns every filesystem selection. Candidate and verification retain
pure Core admission. Emission calls the public object API; generated objects
are never executed, adopted or installed by this route.
"""
from __future__ import annotations

from hashlib import sha256
from itertools import islice
from pathlib import Path
import shutil
import tempfile
import time

from .hia_agent_contract import installation_manifest
from .hia_agent_store import decode_data, keys, reject, stable_read
from .hia_complete_pipeline_producer import (
    PROFILE, SOURCE_SCOPE, FILE_LIMITS, MAX_INPUT_BYTES, PipelineAdmission,
    selected_complete_pipeline_producer, _wire,
)

TARGET = "x86_64-unknown-linux-gnu"
CANDIDATE_SCHEMA = "hepta.hia.agent.complete-pipeline-candidate.v1"
BINDING_SCHEMA = "hepta.hia.agent.complete-pipeline-candidate-binding.v1"
BUILD_SCHEMA = "hepta.hia.agent.complete-pipeline-build.v1"
NATIVE_SCHEMA = "hepta.hia.agent.complete-pipeline-object.v1"
RAW_SCHEMA = "hepta.hia.agent.complete-pipeline-build-files.v1"
DIAGNOSTIC_SCHEMA = "hepta.hia.agent.complete-pipeline-build-diagnostic.v1"
OBSERVATION_LIMITS = {
    "workspace.json": MAX_INPUT_BYTES, "source-context.json": 65536,
    "source-binding.json": MAX_INPUT_BYTES, "source-manifest.json": MAX_INPUT_BYTES,
    "operator-build.json": 1 << 20, "cold-report.json": 1 << 20,
    "hia-workspace-compile": 4198400,
}


def selection_fields(service):
    producer = service.complete_pipeline_source
    return {} if producer is None else {
        "complete_pipeline_source_profile": producer.profile,
        "target_triple": TARGET, "object_format": "elf"}


def check_current(service, context=None):
    producer = service.complete_pipeline_source
    if producer is None or selected_complete_pipeline_producer() is not producer:
        reject("E_HIA_COMPLETE_PIPELINE_PROFILE", "the explicit complete pipeline producer is required")
    # Every installation_manifest call obtains backend_identity through a
    # fresh producer source/original/lifetime check; no prior identity is reused.
    if installation_manifest() != service.identities:
        reject("E_HIA_IMPLEMENTATION_STALE", "complete pipeline source-export identity changed")
    if context is not None:
        service._budget(context)
        if service._remaining_ms(context) <= 0:
            reject("E_HIA_BUDGET", "complete pipeline context deadline expired")
    return producer


def _context(service, ref):
    context = service._context(ref)
    if (context.get("complete_pipeline_source_profile") != PROFILE
            or type(context.get("complete_pipeline_source_entry")) is not str
            or context.get("baseline_program") is not None
            or context.get("foreign_buffer_exports") != []
            or context.get("compile_only") is not True
            or context.get("execution_workload") is not False):
        reject("E_HIA_COMPLETE_PIPELINE_PROFILE", "an issued compile-only object context is required")
    return context


def _seconds(service, context):
    check_current(service, context)
    return min(20.0, service._remaining_ms(context) / 1000)


def _observation_metadata(service, context_ref, source_ref):
    return {"context": context_ref, "source": source_ref, "installation": service.identities}


def _admit(service, raw, context):
    producer = check_current(service, context)
    admission = producer.admit_core(raw, entry=context["complete_pipeline_source_entry"],
                                   timeout_seconds=_seconds(service, context))
    if type(admission) is not PipelineAdmission:
        reject("E_HIA_RECEIPT_BINDING", "complete immutable Core admission is required")
    check_current(service, context)
    return admission


def create_candidate(service, args):
    context = _context(service, args["context"])
    change = args["change"]
    if change["kind"] != "import" or change.get("format") != "core-json":
        reject("E_HIA_COMPLETE_PIPELINE_PROFILE", "this pipeline imports explicit primitive-v8 Core JSON only")
    raw, _ = service.store.get(change["source"], kind="input")
    admission = _admit(service, raw, context)
    producer = check_current(service, context)
    bodies = {**producer.originals(), "workspace.json": admission.workspace_raw,
              "source-context.json": admission.context_raw, "source-binding.json": admission.source_binding_raw}
    metadata = _observation_metadata(service, args["context"], change["source"])
    observations = {}
    for name, body in sorted(bodies.items()):
        if name not in OBSERVATION_LIMITS or type(body) is not bytes or len(body) > OBSERVATION_LIMITS[name]:
            reject("E_HIA_ARTIFACT_LIMIT", "complete pipeline observation exceeds its fixed bound")
        observations[name] = service.store.put(body, "complete-pipeline-observation",
                                               {**metadata, "filename": name})
    record = {
        "schema": BINDING_SCHEMA, "context": args["context"], "source": change["source"],
        "source_sha256": sha256(raw).hexdigest(), "entry": context["complete_pipeline_source_entry"],
        "canonical_core_sha256": sha256(admission.canonical_core).hexdigest(),
        "observations": observations, "installation": service.identities,
        "profile": PROFILE, "source_scope": SOURCE_SCOPE,
        "target_executed": False, "machine_refinement_proved": False,
    }
    record_ref = service.store.json(record, "complete-pipeline-binding")
    candidate = service.store.put(admission.canonical_core, "core", {
        "schema": CANDIDATE_SCHEMA, "context": args["context"],
        "complete_pipeline_binding": record_ref, "installation": service.identities})
    check_current(service, context)
    diagnostic = service.store.json({
        "schema": "hepta.hia.agent.candidate-diagnostic.v1", "core_admitted": True,
        "core_sha256": record["canonical_core_sha256"], "complete_pipeline_binding": record_ref,
        "native_pipeline_called": False, "behavior_equivalence_proved": False, "target_executed": False,
    }, "candidate-diagnostic")
    return {"candidate": candidate, "base_program": None, "diagnostics": diagnostic,
            "core_admitted": True, "behavior_equivalence_proved": False, "adopted": False}


def candidate_inputs(service, candidate_ref, context_ref=None, *, fresh_admission):
    check_current(service)
    canonical, metadata = service.store.get(candidate_ref, kind="core")
    keys(metadata, ("schema", "context", "complete_pipeline_binding", "installation"),
         label="complete pipeline candidate metadata")
    if (metadata["schema"] != CANDIDATE_SCHEMA or metadata["installation"] != service.identities
            or context_ref is not None and metadata["context"] != context_ref):
        reject("E_HIA_RECEIPT_BINDING", "candidate is not the issued complete pipeline candidate")
    context_ref = metadata["context"]
    context = _context(service, context_ref)
    record, _ = service.store.get_json(metadata["complete_pipeline_binding"], kind="complete-pipeline-binding")
    keys(record, ("schema", "context", "source", "source_sha256", "entry", "canonical_core_sha256",
                  "observations", "installation", "profile", "source_scope",
                  "target_executed", "machine_refinement_proved"), label="complete pipeline binding")
    if (record["schema"] != BINDING_SCHEMA or record["context"] != context_ref
            or record["entry"] != context["complete_pipeline_source_entry"]
            or record["installation"] != service.identities or record["profile"] != PROFILE
            or record["source_scope"] != SOURCE_SCOPE or record["target_executed"] is not False
            or record["machine_refinement_proved"] is not False
            or record["canonical_core_sha256"] != sha256(canonical).hexdigest()
            or type(record["observations"]) is not dict
            or set(record["observations"]) != set(OBSERVATION_LIMITS)):
        reject("E_HIA_RECEIPT_BINDING", "complete pipeline candidate binding differs")
    raw, _ = service.store.get(record["source"], kind="input")
    if record["source_sha256"] != sha256(raw).hexdigest():
        reject("E_HIA_RECEIPT_BINDING", "original candidate input differs")
    expected_metadata = _observation_metadata(service, context_ref, record["source"])
    bodies = {}
    for name, ref in record["observations"].items():
        body, observed = service.store.get(ref, kind="complete-pipeline-observation")
        if (observed != {**expected_metadata, "filename": name}
                or len(body) > OBSERVATION_LIMITS[name]):
            reject("E_HIA_RECEIPT_BINDING", "pipeline observation belongs to another candidate")
        bodies[name] = body
    # Rebuild from original Core on every request/replay. Receipts are
    # comparisons, never admission authority. No native owner runs here.
    admission = _admit(service, raw, context)
    producer = check_current(service, context)
    expected = {**producer.originals(), "workspace.json": admission.workspace_raw,
                "source-context.json": admission.context_raw, "source-binding.json": admission.source_binding_raw}
    if canonical != admission.canonical_core or bodies != expected:
        reject("E_HIA_RECEIPT_BINDING", "complete pipeline original bytes or fresh admission differ")
    from .hia_program import verify_program
    program = verify_program(canonical)
    return {"program": program, "canonical": canonical, "original_raw": raw,
            "context": context, "record": record, "admission": admission,
            "binding_artifact": metadata["complete_pipeline_binding"],
            "fresh_admission": admission if fresh_admission else None}


def _admission_evidence(info):
    return {
        "complete_pipeline_binding": info["binding_artifact"],
        "source": info["record"]["source"], "entry": info["record"]["entry"],
        "observations": info["record"]["observations"],
        "observation_semantics": "pure complete Core admission and one closed workspace; retained evidence does not execute the pipeline or prove native refinement",
    }


def core_admission_evidence(info):
    if info["fresh_admission"] is None:
        reject("E_HIA_RECEIPT_BINDING", "actual fresh complete Core admission is required")
    return _admission_evidence(info)


def check_core_admission_evidence(evidence, info):
    if evidence.get("complete_pipeline_admission") != _admission_evidence(info):
        reject("E_HIA_RECEIPT_BINDING", "complete pipeline proof belongs to another candidate")


def _read_files(directory, *, complete):
    paths = list(islice(directory.iterdir(), len(FILE_LIMITS) + 1))
    if (len(paths) > len(FILE_LIMITS) or any(path.name not in FILE_LIMITS for path in paths)
            or complete and {path.name for path in paths} != set(FILE_LIMITS)):
        reject("E_HIA_RECEIPT_BINDING", "complete pipeline output inventory differs")
    return {path.name: stable_read(path, FILE_LIMITS[path.name]) for path in paths}


def _retain_files(service, files, *, complete):
    if (type(files) is not dict or not set(files) <= set(FILE_LIMITS)
            or complete and set(files) != set(FILE_LIMITS)):
        reject("E_HIA_RECEIPT_BINDING", "complete pipeline original inventory differs")
    entries = {}
    for name, body in sorted(files.items()):
        if type(body) is not bytes or len(body) > FILE_LIMITS[name]:
            reject("E_HIA_ARTIFACT_LIMIT", "complete pipeline output exceeds its fixed bound")
        entries[name] = {
            "artifact": service.store.put(body, "complete-pipeline-build-raw",
                                         {"filename": name, "installation": service.identities}),
            "sha256": sha256(body).hexdigest(), "byte_length": str(len(body))}
    return service.store.json({"schema": RAW_SCHEMA, "installation": service.identities,
                              "complete": complete, "files": entries}, "complete-pipeline-build-files")


def _load_files(service, ref):
    inventory, _ = service.store.get_json(ref, kind="complete-pipeline-build-files")
    keys(inventory, ("schema", "installation", "complete", "files"), label="pipeline original inventory")
    if (inventory["schema"] != RAW_SCHEMA or inventory["installation"] != service.identities
            or inventory["complete"] is not True or type(inventory["files"]) is not dict
            or set(inventory["files"]) != set(FILE_LIMITS)):
        reject("E_HIA_RECEIPT_BINDING", "complete current pipeline output originals are required")
    files = {}
    for name, item in inventory["files"].items():
        keys(item, ("artifact", "sha256", "byte_length"), label="pipeline original output")
        raw, metadata = service.store.get(item["artifact"], kind="complete-pipeline-build-raw")
        if (len(raw) > FILE_LIMITS[name] or item["sha256"] != sha256(raw).hexdigest()
                or item["byte_length"] != str(len(raw))
                or metadata != {"filename": name, "installation": service.identities}):
            reject("E_HIA_RECEIPT_BINDING", "pipeline original output identity differs")
        files[name] = raw
    return files, inventory


def _validate_files(service, info, files):
    if set(files) != set(FILE_LIMITS):
        reject("E_HIA_RECEIPT_BINDING", "both original pipeline output files are required")
    producer = check_current(service, info["context"])
    inner = decode_data(files["workspace.receipt.json"])
    context = decode_data(info["admission"].context_raw)
    originals = producer.originals()
    metadata = decode_data(originals["operator-build.json"])
    source = inner.get("source_export") if type(inner) is dict else None
    if (type(inner) is not dict
            or inner.get("schema") != "hepta.hia.core-workspace-pipeline-compilation.v1"
            or inner.get("status") != "NATIVE_LINKED_CORE_COMPILED"
            or inner.get("workspace_sha256") != sha256(info["admission"].workspace_raw).hexdigest()
            or inner.get("output_sha256") != sha256(files["core.o"]).hexdigest()
            or inner.get("manifest_sha256") != producer.manifest_sha256
            or inner.get("executable_sha256") != metadata["executable_sha256"]
            or inner.get("operator_manifest") != metadata
            or any(inner.get(name) is not True for name in (
                "mandatory_native_semantic_compiler", "sealed_code_descriptor",
                "mandatory_complete_primitive_Core_admission", "host_filesystem_build_install_custody"))
            or any(inner.get(name) is not False for name in (
                "host_payload_decoder_materializer_renderer_and_semantic_checker",
                "whole_native_delivery_qualified", "production_activated"))
            or type(source) is not dict or source.get("context") != context
            or any(source.get(name) is not True for name in (
                "hosted_Core_admission_and_workspace_framing", "inner_native_payload_scope_only",
                "source_export_only", "object_only"))
            or any(source.get(name) is not False for name in (
                "generated_object_executed", "operator_pin_is_correctness_proof",
                "machine_refinement_proved", "installed_worker_qualified", "Agent_MCP_integrated"))):
        reject("E_HIA_RECEIPT_BINDING", "original pipeline receipt or its limitations differ")
    loaded = source.get("loaded_source_sha256")
    from . import hia_complete_pipeline_source as helper
    actual_sources = decode_data(originals["source-manifest.json"])
    if (type(loaded) is not dict or not set(helper.LOADED_SOURCE_PATHS) <= loaded.keys()
            or any(name not in actual_sources or actual_sources[name] != digest
                   for name, digest in loaded.items())):
        reject("E_HIA_RECEIPT_BINDING", "original loaded pipeline sources differ")
    symbols = helper._inspect_capture_and_object(
        info["admission"].workspace_raw, files["core.o"], inner.get("capture"),
        context, time.monotonic() + _seconds(service, info["context"]))
    if inner.get("binary_inventory") != symbols:
        reject("E_HIA_RECEIPT_BINDING", "original object symbol inventory differs")
    check_current(service, info["context"])
    return inner


def _native_metadata(service, info, args, raw_files):
    return {
        "schema": NATIVE_SCHEMA, "context": args["context"], "candidate": args["candidate"],
        "complete_pipeline_binding": info["binding_artifact"], "installation": service.identities,
        "core_sha256": info["program"].sha256, "backend_profile": service.profiles["backend"],
        "target_profile": service.profiles["target"], "output_kind": "object",
        "codegen": args["codegen"], "raw_build_files": raw_files,
        "source_scope": SOURCE_SCOPE, "target_executed": False, **selection_fields(service),
    }


def _core_receipts(service, refs, context_ref, candidate_ref):
    if type(refs) is not list or not refs:
        reject("E_HIA_CLAIM_REQUIRED", "object emission requires the retained Core-admission receipt")
    records = [service._verification(ref, context_ref, candidate_ref) for ref in refs]
    if not any(record["subject"] == {"kind": "core"} and record["base_program"] is None
               and any(check["claim"] == "core_admission" and check["status"] == "proved"
                       for check in record["checks"]) for record in records):
        reject("E_HIA_CLAIM_REQUIRED", "object emission requires the retained Core-admission receipt")
    return records


def emit_candidate(service, args):
    context = _context(service, args["context"])
    producer = check_current(service, context)
    service._profile(args["backend_profile"], "backend")
    if args["output_kind"] != "object" or args["codegen"]["kind"] != "canonical":
        reject("E_HIA_COMPLETE_PIPELINE_PROFILE", "the complete source pipeline emits canonical objects only")
    service._profile(args["codegen"]["lowering_profile"], "lowering")
    info = candidate_inputs(service, args["candidate"], args["context"], fresh_admission=False)
    _core_receipts(service, args["verification_receipts"], args["context"], args["candidate"])
    parent = Path(tempfile.mkdtemp(prefix="complete-pipeline-build-", dir=service.store.root))
    directory = parent / "payload"
    try:
        output = producer.build_core(info["canonical"], directory,
                                     timeout_seconds=_seconds(service, context))
        if Path(output) != directory / "core.o":
            reject("E_HIA_RECEIPT_BINDING", "complete pipeline returned another output path")
        check_current(service, context)
        files = _read_files(directory, complete=True)
        inner = _validate_files(service, info, files)
        raw_files = _retain_files(service, files, complete=True)
        inventory, _ = service.store.get_json(raw_files, kind="complete-pipeline-build-files")
        metadata = _native_metadata(service, info, args, raw_files)
        native_ref = service.store.put(files["core.o"], "native", metadata)
        build = {
            **metadata, "schema": BUILD_SCHEMA, "native_artifact": native_ref,
            "producer_receipt": inner,
            "producer_receipt_artifact": inventory["files"]["workspace.receipt.json"]["artifact"],
            "verification_receipts": args["verification_receipts"],
            "codegen_backend": producer.codegen_backend, "llvm_codegen_used": False,
            "external_assembler_used": False, "linker_used": False,
            "native_execution_observed": False, "machine_refinement_proved": False, "adopted": False,
            "inner_stream_bodies_retained": False,
            "inner_stream_evidence": "original pipeline capture metadata only; no invented stderr body",
        }
        build_ref = service.store.json(build, "build-receipt")
        read_build(service, build_ref, args["context"], native_ref, args["candidate"])
        check_current(service, context)
        shutil.rmtree(parent)
        check_current(service, context)
        return {
            "candidate": args["candidate"], "native_artifact": native_ref, "build_receipt": build_ref,
            "backend_profile": service.profiles["backend"], "target_profile": service.profiles["target"],
            "codegen_backend": producer.codegen_backend, "llvm_codegen_used": False,
            "external_assembler_used": False, "linker_used": False,
            "native_execution_observed": False, "adopted": False, **selection_fields(service),
        }
    except BaseException as error:
        retained, capture_error = None, None
        try:
            if directory.exists():
                retained = _retain_files(service, _read_files(directory, complete=False), complete=False)
        except BaseException as failure:
            capture_error = type(failure).__name__ + ": " + str(failure)
        # Absence stays null. Metadata hashes/lengths are not stream bodies.
        observed = getattr(error, "pipeline_capture", None)
        try:
            error.details_artifact = service.store.json({
                "schema": DIAGNOSTIC_SCHEMA, "approved": False,
                "context": args["context"], "candidate": args["candidate"],
                "retained_private_directory": str(parent), "raw_build_files": retained,
                "capture_error": capture_error, "pipeline_capture": observed,
                "inner_stream_bodies_retained": False, "target_executed": False,
                "error": {"type": type(error).__name__, "message": str(error),
                          "notes": list(getattr(error, "__notes__", ()))},
            }, "complete-pipeline-build-diagnostic")
        except BaseException as failure:
            error.add_note("pipeline diagnostic retention failed: " + type(failure).__name__)
        raise


def read_build(service, receipt_ref, context_ref, native_ref, candidate_ref=None):
    check_current(service)
    record, _ = service.store.get_json(receipt_ref, kind="build-receipt")
    if (record.get("schema") != BUILD_SCHEMA or record.get("context") != context_ref
            or record.get("native_artifact") != native_ref
            or record.get("installation") != service.identities
            or candidate_ref is not None and record.get("candidate") != candidate_ref):
        reject("E_HIA_RECEIPT_BINDING", "object build belongs to another issued subject")
    info = candidate_inputs(service, record["candidate"], context_ref, fresh_admission=False)
    data, metadata = service.store.get(native_ref, kind="native")
    expected = _native_metadata(service, info, {
        "context": context_ref, "candidate": record["candidate"],
        "codegen": {"kind": "canonical", "lowering_profile": service.profiles["lowering"]}},
        record["raw_build_files"])
    if metadata != expected or any(record.get(name) != value for name, value in expected.items() if name != "schema"):
        reject("E_HIA_RECEIPT_BINDING", "object metadata differs from its complete pipeline selection")
    files, inventory = _load_files(service, record["raw_build_files"])
    inner = _validate_files(service, info, files)
    if (record.get("producer_receipt") != inner
            or record.get("producer_receipt_artifact") != inventory["files"]["workspace.receipt.json"]["artifact"]
            or data != files["core.o"]
            or record.get("codegen_backend") != service.complete_pipeline_source.codegen_backend
            or any(record.get(name) is not False for name in (
                "llvm_codegen_used", "external_assembler_used", "linker_used", "native_execution_observed",
                "machine_refinement_proved", "adopted", "inner_stream_bodies_retained"))
            or record.get("inner_stream_evidence") !=
                "original pipeline capture metadata only; no invented stderr body"):
        reject("E_HIA_RECEIPT_BINDING", "original complete pipeline receipt or object differs")
    _core_receipts(service, record.get("verification_receipts"), context_ref, record["candidate"])
    check_current(service)
    return record, data, (data,), info["program"]


def replay(service, tool, result, args):
    if tool == "hia_candidate":
        info = candidate_inputs(service, result["candidate"], args["context"], fresh_admission=False)
        if (args["change"]["kind"] != "import" or args["change"].get("format") != "core-json"
                or info["record"]["source"] != args["change"]["source"]):
            reject("E_HIA_RECEIPT_BINDING", "cached pipeline candidate differs from its original input")
    elif tool == "hia_emit":
        if (result.get("candidate") != args["candidate"]
                or result.get("backend_profile") != service.profiles["backend"]
                or result.get("target_profile") != service.profiles["target"]
                or result.get("codegen_backend") != service.complete_pipeline_source.codegen_backend
                or any(result.get(name) != value for name, value in selection_fields(service).items())):
            reject("E_HIA_RECEIPT_BINDING", "cached pipeline object differs from the selected producer")
        record = read_build(service, result["build_receipt"], args["context"],
                            result["native_artifact"], args["candidate"])[0]
        if any(record[name] != args[name] for name in ("codegen", "output_kind", "verification_receipts")):
            reject("E_HIA_RECEIPT_BINDING", "cached pipeline build differs from the original request")


def profile_bodies(service, common):
    producer = check_current(service).description()
    return {
        "compiler": {**common, "schema": "hepta.hia.agent.compiler-profile.v1",
            "backend": producer["codegen_backend"], "producer": producer,
            "implicit_profitability_optimizer": False, "llvm_codegen": False, "external_assembler": False},
        "backend": {**common, "schema": "hepta.hia.agent.backend-profile.v1",
            "profile": PROFILE, "target": TARGET, "producer": producer,
            "source_scope": SOURCE_SCOPE, "source_export_required": True, "installed_worker_alias": False,
            "core_schemas": ["hepta.hia.program.v8"], "candidate_import_format": "core-json",
            "workload_schema": "hepta.hia.agent.compile-only-workload.v1",
            "workspace_modules": 1, "imports": [], "output_kinds": ["object"], "object_format": "elf",
            "codegen_kinds": ["canonical"], "machine_plans": False, "foreign_buffer_exports": False,
            "linker": None, "evaluate_supported": False, "adopt_supported": False, "rollback_supported": False,
            "slot_invocation_supported": False, "target_execution_enabled": False,
            "whole_worker_self_hosted": False, "whole_native_delivery_qualified": False,
            "universal_backend_refinement_proved": False},
        "validation": {**common, "schema": "hepta.hia.agent.validation-profile.v1",
            "supported_claims": ["core_admission"], "supported_subjects": ["core"],
            "core_admission": "actual hosted whole-Core admission and a closed single-module workspace",
            "retained_inputs": "original Core, workspace, source context, source manifest, cold report, operator manifest and complete executable bytes",
            "behavior_equivalence": "unsupported", "machine_plan_refinement": "unsupported",
            "encoding_check": "unsupported", "independent_native_refinement": {"available": False,
                "reason": "object production does not execute the generated object or prove machine refinement"},
            "sample_tests_are_proofs": False, "unscoped_legacy_receipts_accepted": False},
    }
