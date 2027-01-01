"""Content-bound compile-only Typed workspace artifacts for HIAAgentService.

Only the administrator-selected three-owner producer reaches this module.
The service namespace and retained metadata bind a workspace to its canonical
Core, entry and installation. This is the existing service trust model, not
a cryptographic claim that privileged database writes are impossible.
"""
from __future__ import annotations

from hashlib import sha256
from pathlib import Path
import re
import shutil
import tempfile

from .hia_agent_contract import installation_manifest
from .hia_agent_store import decode_data, keys, reject, stable_read, wire
from .hia_program import verify_program
from .hia_typed_workspace_producer import (
    PROFILE, INSTALLED_BINDING_SCHEMA, INSTALLED_BUILD_SCHEMA, SOURCE_SCOPE,
    MODULE_OBJECT_PROFILE, TARGET, INPUT_FORMATS, selected_typed_workspace_producer,
)

CANDIDATE_SCHEMA = "hepta.hia.agent.typed-workspace-candidate.v1"
BINDING_SCHEMA = "hepta.hia.agent.typed-workspace-binding.v1"
BUILD_SCHEMA = "hepta.hia.agent.build.typed-workspace-elf.v1"
NATIVE_SCHEMA = "hepta.hia.agent.typed-workspace-native.v1"
RAW_SCHEMA = "hepta.hia.agent.typed-workspace-build-files.v1"
MODULE_INPUT_FORMAT = "module-workspace-json.v1"
MODULE_CANDIDATE_SCHEMA = "hepta.hia.agent.typed-workspace-candidate.v2"
MODULE_BINDING_SCHEMA = "hepta.hia.agent.typed-workspace-binding.v2"
MODULE_BUILD_SCHEMA = "hepta.hia.agent.build.typed-workspace-elf.v2"
MODULE_NATIVE_SCHEMA = "hepta.hia.agent.typed-workspace-native.v2"
MAX_RETAINED_BYTES = 64 << 20
MAX_MODULES = 64
MAX_FILES = MAX_MODULES * 3 + 6


def _format_options(input_format):
    return {"input_format": input_format} if input_format == MODULE_INPUT_FORMAT else {}


def _json(value):
    return decode_data(wire(value))


def selection_fields(service):
    producer = service.typed_workspace
    if producer is None:
        return {}
    return {"typed_scalar_workspace_profile": producer.profile,
            "target_triple": TARGET, "object_format": "elf"}


def check_current(service, context=None):
    producer = service.typed_workspace
    if producer is None or selected_typed_workspace_producer() is not producer:
        reject("E_HIA_TYPED_WORKSPACE_PROFILE",
               "the current service has no matching Typed workspace producer")
    producer.check_selection()
    if installation_manifest() != service.identities:
        reject("E_HIA_IMPLEMENTATION_STALE", "Typed workspace installation changed")
    if context is not None:
        service._budget(context)
        if service._remaining_ms(context) <= 0:
            reject("E_HIA_BUDGET", "Typed workspace context deadline expired")
    return producer


def current_binding(service, context=None):
    producer = check_current(service, context)
    identities = producer.composition.identity()
    return _json({
        "schema": INSTALLED_BINDING_SCHEMA,
        "source_scope": SOURCE_SCOPE,
        "producer_profile": PROFILE,
        "module_object_profile": MODULE_OBJECT_PROFILE,
        "target_triple": TARGET, "object_format": "elf",
        "installation": service.identities,
        "native_images": identities["native_images"],
        "compiler_sha256": identities["compiler_sha256"],
    })


def _check_graph(graph, raw, canonical, binding, input_format="core-workspace-json.v1"):
    if input_format == MODULE_INPUT_FORMAT:
        from .hia_installed_module_workspace import check_module_workspace_receipt
        try:
            check_module_workspace_receipt(
                graph, raw, canonical, binding["native_images"][0]["image_sha256"])
        except ValueError as error:
            reject("E_HIA_RECEIPT_BINDING", str(error))
        return
    if (type(graph) is not dict
            or graph.get("schema") != "hepta.hia.core-workspace-link.v1"
            or graph.get("status") != "VERIFIED_UNPUBLISHED"
            or graph.get("workspace_sha256") != sha256(raw).hexdigest()
            or graph.get("linked_core_sha256") != sha256(canonical).hexdigest()
            or graph.get("native_image_sha256") != binding["native_images"][0]["image_sha256"]):
        reject("E_HIA_RECEIPT_BINDING", "Typed graph receipt differs from its original inputs or owner")


def _context(service, context_ref):
    context = service._context(context_ref)
    if (context.get("typed_scalar_workspace_profile") != PROFILE
            or context.get("typed_workspace_entry") is None
            or context.get("baseline_program") is not None
            or context.get("foreign_buffer_exports") != []):
        reject("E_HIA_TYPED_WORKSPACE_PROFILE", "Typed workspace requires its issued compile-only context")
    return context


def create_candidate(service, args):
    context = _context(service, args["context"])
    producer = check_current(service, context)
    change = args["change"]
    if (change["kind"] != "import"
            or change.get("format") not in INPUT_FORMATS):
        reject("E_HIA_TYPED_WORKSPACE_PROFILE",
               "the selected Typed producer admits only explicit workspace imports")
    raw, _ = service.store.get(change["source"], kind="input")
    input_format = change["format"]
    module_input = input_format == MODULE_INPUT_FORMAT
    program, graph, binding = producer.admit_workspace(
        raw, entry=context["typed_workspace_entry"], **_format_options(input_format))
    binding = _json(binding)
    if binding != current_binding(service, context):
        reject("E_HIA_RECEIPT_BINDING", "Typed workspace admission installation differs")
    _check_graph(graph, raw, program.canonical_bytes, binding, input_format)
    graph_ref = service.store.json(graph, "typed-workspace-graph", {
        "context": args["context"], "workspace": change["source"],
        "installation": service.identities})
    record = {
        "schema": MODULE_BINDING_SCHEMA if module_input else BINDING_SCHEMA,
        **_format_options(input_format), "context": args["context"],
        "workspace": change["source"], "workspace_sha256": sha256(raw).hexdigest(),
        "entry": context["typed_workspace_entry"],
        "canonical_core_sha256": program.sha256,
        "graph_receipt": graph_ref, "installed_binding": binding,
        "installation": service.identities, "producer_profile": PROFILE,
        "target_executed": False, "independent_refinement_proved": False,
    }
    record_ref = service.store.json(record, "typed-workspace-binding")
    candidate = service.store.put(program.canonical_bytes, "core", {
        "schema": MODULE_CANDIDATE_SCHEMA if module_input else CANDIDATE_SCHEMA,
        "context": args["context"],
        "typed_workspace_binding": record_ref,
        "installation": service.identities})
    check_current(service, context)
    diagnostic = service.store.json({
        "schema": "hepta.hia.agent.candidate-diagnostic.v1",
        "core_admitted": True, "core_sha256": program.sha256,
        "typed_workspace_binding": record_ref, "graph_receipt": graph_ref,
        "object_or_linker_called": False,
        "behavior_equivalence_proved": False, "target_executed": False,
    }, "candidate-diagnostic")
    return {"candidate": candidate, "base_program": None,
            "diagnostics": diagnostic, "core_admitted": True,
            "behavior_equivalence_proved": False, "adopted": False}


def candidate_inputs(service, candidate_ref, context_ref=None, *, fresh_admission):
    """Read issued raw bytes; optionally repeat graph/Core, never object/linker."""
    check_current(service)
    canonical, metadata = service.store.get(candidate_ref, kind="core")
    keys(metadata, ("schema", "context", "typed_workspace_binding", "installation"),
         label="Typed candidate metadata")
    module_input = metadata["schema"] == MODULE_CANDIDATE_SCHEMA
    input_format = MODULE_INPUT_FORMAT if module_input else "core-workspace-json.v1"
    if (metadata["schema"] not in (CANDIDATE_SCHEMA, MODULE_CANDIDATE_SCHEMA)
            or metadata["installation"] != service.identities
            or context_ref is not None and metadata["context"] != context_ref):
        reject("E_HIA_RECEIPT_BINDING", "candidate is not an issued Typed workspace for this context")
    context_ref = metadata["context"]
    context = _context(service, context_ref)
    record, _ = service.store.get_json(
        metadata["typed_workspace_binding"], kind="typed-workspace-binding")
    record_fields = ("schema", "context", "workspace", "workspace_sha256", "entry",
                  "canonical_core_sha256", "graph_receipt", "installed_binding",
                  "installation", "producer_profile", "target_executed",
                  "independent_refinement_proved")
    keys(record, record_fields + (("input_format",) if module_input else ()),
         label="Typed workspace binding")
    if (record["schema"] != (MODULE_BINDING_SCHEMA if module_input else BINDING_SCHEMA)
            or module_input and record["input_format"] != MODULE_INPUT_FORMAT
            or record["context"] != context_ref
            or record["entry"] != context["typed_workspace_entry"]
            or record["installation"] != service.identities
            or record["producer_profile"] != PROFILE
            or record["target_executed"] is not False
            or record["independent_refinement_proved"] is not False
            or record["canonical_core_sha256"] != sha256(canonical).hexdigest()
            or record["installed_binding"] != current_binding(service)):
        reject("E_HIA_RECEIPT_BINDING", "retained Typed workspace binding differs")
    raw, _ = service.store.get(record["workspace"], kind="input")
    if record["workspace_sha256"] != sha256(raw).hexdigest():
        reject("E_HIA_RECEIPT_BINDING", "retained original workspace differs")
    graph, graph_metadata = service.store.get_json(
        record["graph_receipt"], kind="typed-workspace-graph")
    if graph_metadata != {"context": context_ref, "workspace": record["workspace"],
                          "installation": service.identities}:
        reject("E_HIA_RECEIPT_BINDING", "retained graph observation has a different origin")
    _check_graph(graph, raw, canonical, record["installed_binding"], input_format)
    if fresh_admission:
        producer = check_current(service, context)
        program, fresh_graph, binding = producer.admit_workspace(
            raw, entry=record["entry"], **_format_options(input_format))
        if (program.canonical_bytes != canonical or _json(fresh_graph) != graph
                or _json(binding) != record["installed_binding"]):
            reject("E_HIA_RECEIPT_BINDING", "fresh workspace admission differs from the issued candidate")
        check_current(service, context)
    else:
        # Completed emit replay checks original bytes and current identities.
        # It neither regenerates objects nor invokes the selected graph owner.
        program = verify_program(canonical)
        if program.canonical_bytes != canonical:
            reject("E_HIA_RECEIPT_BINDING", "retained Typed Core is not its exact canonical form")
        fresh_graph = None
    return {"program": program, "canonical": canonical, "workspace_raw": raw,
            "input_format": input_format,
            "context": context, "record": record, "graph_receipt": graph,
            "fresh_graph_receipt": fresh_graph,
            "binding_artifact": metadata["typed_workspace_binding"]}


def core_admission_evidence(info):
    if info["fresh_graph_receipt"] is None:
        reject("E_HIA_RECEIPT_BINDING", "a fresh Typed admission observation is required")
    return {
        "typed_workspace_binding": info["binding_artifact"],
        "workspace": info["record"]["workspace"], "entry": info["record"]["entry"],
        "original_graph_receipt": info["record"]["graph_receipt"],
        "completed_graph_receipt": info["fresh_graph_receipt"],
        "installed_binding": info["record"]["installed_binding"],
        "observation_semantics": "completed graph and canonical Core admission for this input; not object, linker, execution or machine-refinement evidence",
    }


def check_core_admission_evidence(evidence, info):
    observation = evidence.get("typed_workspace_admission")
    if type(observation) is not dict:
        reject("E_HIA_RECEIPT_BINDING", "Typed Core receipt lacks its original workspace observation")
    expected = core_admission_evidence(info)
    if observation != expected:
        reject("E_HIA_RECEIPT_BINDING", "Typed Core receipt belongs to another workspace, entry or installation")


def _read_payload(directory):
    entries = list(directory.iterdir())
    if len(entries) > MAX_FILES:
        reject("E_HIA_ARTIFACT_LIMIT", "Typed build exceeds the fixed retained file bound")
    result, total = {}, 0
    for path in sorted(entries, key=lambda item: item.name):
        if (path.name not in {"workspace.json", "linked-core.json", "linked.elf", "build.json",
                              "module-workspace.json", "module-interface.json"}
                and re.fullmatch(r"module-(0|[1-9][0-9]?)\.(hepta|packet\.bin|o)", path.name) is None):
            reject("E_HIA_RECEIPT_BINDING", "Typed build published an unexpected path")
        data = stable_read(path, MAX_RETAINED_BYTES)
        total += len(data)
        if total > MAX_RETAINED_BYTES:
            reject("E_HIA_ARTIFACT_LIMIT", "Typed build exceeds the fixed aggregate retained byte bound")
        result[path.name] = data
    return result


def _validate_payload(service, info, files):
    try:
        record = decode_data(files["build.json"])
    except (KeyError, ValueError, TypeError) as error:
        reject("E_HIA_RECEIPT_BINDING", "Typed build lacks its complete original build.json: " + str(error))
    if type(record) is not dict:
        reject("E_HIA_RECEIPT_BINDING", "Typed build.json is not an object")
    binding = current_binding(service)
    module_input = info["input_format"] == MODULE_INPUT_FORMAT
    workspace_raw, graph = info["workspace_raw"], info["graph_receipt"]
    installed_schema = INSTALLED_BUILD_SCHEMA
    if module_input:
        from .hia_installed_module_workspace import (
            BUILD_SCHEMA as MODULE_INSTALLED_BUILD_SCHEMA, check_module_workspace_receipt,
        )
        try:
            workspace_raw, graph = check_module_workspace_receipt(
                info["graph_receipt"], info["workspace_raw"], info["canonical"],
                binding["native_images"][0]["image_sha256"])
        except ValueError as error:
            reject("E_HIA_RECEIPT_BINDING", str(error))
        installed_schema = MODULE_INSTALLED_BUILD_SCHEMA
        if (record.get("input_format") != MODULE_INPUT_FORMAT
                or record.get("module_workspace_sha256") != sha256(info["workspace_raw"]).hexdigest()
                or record.get("module_interface_receipt") != info["graph_receipt"]
                or files.get("module-workspace.json") != info["workspace_raw"]
                or "module-interface.json" not in files
                or sha256(files["module-interface.json"]).hexdigest()
                    != record.get("module_interface_receipt_sha256")
                or decode_data(files["module-interface.json"]) != info["graph_receipt"]):
            reject("E_HIA_RECEIPT_BINDING", "Typed module wrapper or original interface observation differs")
    if (record.get("schema") != installed_schema
            or record.get("profile") != MODULE_OBJECT_PROFILE
            or record.get("producer_profile") != PROFILE
            or record.get("status") != "NATIVE_MODULE_OBJECTS_LINKED_UNEXECUTED"
            or record.get("installed_binding") != binding
            or record.get("native_images") != binding["native_images"]
            or record.get("compiler_sha256") != binding["compiler_sha256"]
            or record.get("workspace_sha256") != sha256(workspace_raw).hexdigest()
            or record.get("core_sha256") != info["program"].sha256
            or record.get("entry") != info["record"]["entry"]
            or record.get("native_graph_receipt") != graph
            or record.get("target_executed") is not False
            or record.get("all_input_refinement_proved") is not False
            or record.get("fake_import_bodies") is not False
            or record.get("host_instruction_or_relocation_emission") is not False
            or record.get("ordinary_mcp_producer_selected") is not True
            or "source_manifest" in record):
        reject("E_HIA_RECEIPT_BINDING", "actual Typed build receipt does not match its selected inputs")
    modules = record.get("modules")
    if type(modules) is not list or not 1 <= len(modules) <= MAX_MODULES:
        reject("E_HIA_RECEIPT_BINDING", "Typed build module inventory is invalid")
    original = decode_data(info["workspace_raw"])
    if (type(original) is not dict or type(original.get("modules")) is not list
            or len(original["modules"]) != len(modules)):
        reject("E_HIA_RECEIPT_BINDING", "Typed module inventory differs from the original workspace")
    names = {"workspace.json", "linked-core.json", "linked.elf", "build.json"}
    if module_input:
        names.update(("module-workspace.json", "module-interface.json"))
    objects = []
    for index, row in enumerate(modules):
        prefix = "module-" + str(index)
        if (type(row) is not dict or type(row.get("module_index")) is not int
                or row["module_index"] != index
                or row.get("module") != original["modules"][index]["core"]["module"]
                or row.get("object_path") != prefix + ".o"
                or type(row.get("object_bytes")) is not int or row["object_bytes"] <= 0):
            reject("E_HIA_RECEIPT_BINDING", "Typed module row does not match its actual workspace position")
        for suffix, hash_field in ((".hepta", "source_sha256"),
                                   (".packet.bin", "packet_sha256"),
                                   (".o", "object_sha256")):
            name = prefix + suffix
            names.add(name)
            if name not in files or sha256(files[name]).hexdigest() != row.get(hash_field):
                reject("E_HIA_RECEIPT_BINDING", "Typed raw module bytes differ from the producer receipt")
        obj = files[prefix + ".o"]
        if len(obj) != row["object_bytes"]:
            reject("E_HIA_RECEIPT_BINDING", "Typed object byte length differs")
        objects.append(obj)
    entries = record.get("native_entries")
    if (type(entries) is not dict or set(entries) != {"graph", "module_object", "linker"}
            or any(type(value) is not int for value in entries.values())):
        reject("E_HIA_RECEIPT_BINDING", "Typed native entry counts are not exact integers")
    if (set(files) != names or files["workspace.json"] != workspace_raw
            or files["linked-core.json"] != info["canonical"]
            or sha256(files["linked.elf"]).hexdigest() != record.get("executable_sha256")
            or record.get("native_entries") != {"graph": 1, "module_object": len(modules), "linker": 1}):
        reject("E_HIA_RECEIPT_BINDING", "Typed raw workspace/Core/object/ELF inventory differs")
    check_current(service)
    return record, tuple(objects)


def _retain_payload(service, files):
    retained = {}
    for name, data in sorted(files.items()):
        retained[name] = {
            "artifact": service.store.put(data, "typed-workspace-build-raw",
                                          {"filename": name, "installation": service.identities}),
            "byte_length": str(len(data)), "sha256": sha256(data).hexdigest()}
    return service.store.json({
        "schema": RAW_SCHEMA, "installation": service.identities,
        "files": retained}, "typed-workspace-build-files")


def _load_payload(service, ref):
    manifest, _ = service.store.get_json(ref, kind="typed-workspace-build-files")
    keys(manifest, ("schema", "installation", "files"), label="Typed raw build inventory")
    if manifest["schema"] != RAW_SCHEMA or manifest["installation"] != service.identities:
        reject("E_HIA_RECEIPT_BINDING", "Typed raw build inventory belongs to another installation")
    rows = manifest["files"]
    if type(rows) is not dict or not 4 <= len(rows) <= MAX_FILES:
        reject("E_HIA_RECEIPT_BINDING", "Typed raw build file count differs")
    files, total = {}, 0
    for name, row in rows.items():
        keys(row, ("artifact", "byte_length", "sha256"), label="Typed raw build file")
        data, metadata = service.store.get(row["artifact"], kind="typed-workspace-build-raw")
        if (metadata != {"filename": name, "installation": service.identities}
                or row["byte_length"] != str(len(data))
                or row["sha256"] != sha256(data).hexdigest()):
            reject("E_HIA_RECEIPT_BINDING", "retained Typed raw build file differs")
        total += len(data)
        if total > MAX_RETAINED_BYTES:
            reject("E_HIA_ARTIFACT_LIMIT", "retained Typed build aggregate byte bound differs")
        files[name] = data
    return files


def _native_metadata(service, info, args, raw_files):
    return {
        "schema": MODULE_NATIVE_SCHEMA if info["input_format"] == MODULE_INPUT_FORMAT else NATIVE_SCHEMA,
        **_format_options(info["input_format"]),
        "context": args["context"], "candidate": args["candidate"],
        "workspace_binding": info["binding_artifact"], "workspace": info["record"]["workspace"],
        "entry": info["record"]["entry"], "installation": service.identities,
        "core_sha256": info["program"].sha256,
        "backend_profile": service.profiles["backend"], "target_profile": service.profiles["target"],
        "output_kind": "executable", "codegen": args["codegen"],
        "raw_build_files": raw_files,
        **selection_fields(service),
    }


def emit_candidate(service, args):
    context = _context(service, args["context"])
    producer = check_current(service, context)
    service._profile(args["backend_profile"], "backend")
    if args["output_kind"] != "executable" or args["codegen"]["kind"] != "canonical":
        reject("E_HIA_TYPED_WORKSPACE_PROFILE", "Typed workspaces permit only canonical unexecuted ELF output")
    service._profile(args["codegen"]["lowering_profile"], "lowering")
    info = candidate_inputs(service, args["candidate"], args["context"], fresh_admission=False)
    receipts = [service._verification(ref, args["context"], args["candidate"])
                for ref in args["verification_receipts"]]
    if not any(receipt["subject"] == {"kind": "core"}
               and receipt["base_program"] is None
               and any(check["claim"] == "core_admission" and check["status"] == "proved"
                       for check in receipt["checks"]) for receipt in receipts):
        reject("E_HIA_CLAIM_REQUIRED", "Typed emission requires an exact retained Core-admission receipt")
    check_current(service, context)
    parent = Path(tempfile.mkdtemp(prefix="typed-workspace-build-", dir=service.store.root))
    directory = parent / "payload"
    completed = False
    try:
        output = producer.build_workspace(info["workspace_raw"], directory,
            entry=info["record"]["entry"], expected_canonical_core=info["canonical"],
            **_format_options(info["input_format"]))
        if Path(output) != directory / "linked.elf":
            reject("E_HIA_RECEIPT_BINDING", "Typed producer returned a different publication path")
        check_current(service, context)
        files = _read_payload(directory)
        producer_record, _objects = _validate_payload(service, info, files)
        raw_files = _retain_payload(service, files)
        metadata = _native_metadata(service, info, args, raw_files)
        native_ref = service.store.put(files["linked.elf"], "native", metadata)
        build = {
            **metadata,
            "schema": MODULE_BUILD_SCHEMA if info["input_format"] == MODULE_INPUT_FORMAT else BUILD_SCHEMA,
            "native_artifact": native_ref,
            "producer_receipt": producer_record,
            "producer_receipt_artifact": service.store.get_json(
                raw_files, kind="typed-workspace-build-files")[0]["files"]["build.json"]["artifact"],
            "verification_receipts": args["verification_receipts"],
            "codegen_backend": producer.codegen_backend,
            "llvm_codegen_used": False, "external_assembler_used": False,
            "linker_used": True, "native_execution_observed": False,
            "machine_refinement_proved": False, "adopted": False,
        }
        build_ref = service.store.json(build, "build-receipt")
        check_current(service, context)
        read_build(service, build_ref, args["context"], native_ref, args["candidate"])
        check_current(service, context)
        completed = True
        return {
            "candidate": args["candidate"], "native_artifact": native_ref,
            "build_receipt": build_ref, "backend_profile": service.profiles["backend"],
            "target_profile": service.profiles["target"], "codegen_backend": producer.codegen_backend,
            "llvm_codegen_used": False, "external_assembler_used": False,
            "linker_used": True, "native_execution_observed": False, "adopted": False,
            **selection_fields(service),
        }
    except (ValueError, TypeError, OSError, OverflowError, KeyError) as error:
        # Keep the private directory if publication fails. A diagnostic states
        # the actual retention depth; failure never returns a successful build.
        retained, capture_error = None, None
        try:
            if directory.exists():
                retained = _retain_payload(service, _read_payload(directory))
        except (ValueError, TypeError, OSError, OverflowError, KeyError) as capture:
            capture_error = type(capture).__name__ + ": " + str(capture)
        try:
            error.details_artifact = service.store.json({
                "schema": "hepta.hia.agent.typed-workspace-build-diagnostic.v1",
                "approved": False, "context": args["context"], "candidate": args["candidate"],
                "retained_private_directory": str(parent), "raw_build_files": retained,
                "capture_error": capture_error, "target_executed": False,
                "error": {"type": type(error).__name__, "message": str(error)},
            }, "typed-workspace-build-diagnostic")
        except (ValueError, TypeError, OSError, OverflowError):
            pass
        raise
    finally:
        if completed:
            shutil.rmtree(parent)


def read_build(service, receipt_ref, context_ref, native_ref, candidate_ref=None):
    """Consume original raw bytes and identities; invoke no graph/object/linker."""
    check_current(service)
    record, _ = service.store.get_json(receipt_ref, kind="build-receipt")
    if (record.get("schema") not in (BUILD_SCHEMA, MODULE_BUILD_SCHEMA)
            or record.get("context") != context_ref
            or record.get("native_artifact") != native_ref
            or record.get("installation") != service.identities
            or candidate_ref is not None and record.get("candidate") != candidate_ref):
        reject("E_HIA_RECEIPT_BINDING", "Typed build belongs to another issued subject")
    info = candidate_inputs(service, record["candidate"], context_ref, fresh_admission=False)
    expected_schema = MODULE_BUILD_SCHEMA if info["input_format"] == MODULE_INPUT_FORMAT else BUILD_SCHEMA
    if record["schema"] != expected_schema:
        reject("E_HIA_RECEIPT_BINDING", "Typed build schema differs from its issued input format")
    data, metadata = service.store.get(native_ref, kind="native")
    expected = _native_metadata(service, info, {
        "context": context_ref, "candidate": record["candidate"],
        "codegen": {"kind": "canonical", "lowering_profile": service.profiles["lowering"]},
    }, record["raw_build_files"])
    if metadata != expected or any(record.get(name) != value for name, value in expected.items()
                                  if name != "schema"):
        reject("E_HIA_RECEIPT_BINDING", "Typed native metadata differs from its selected source")
    files = _load_payload(service, record["raw_build_files"])
    producer_record, objects = _validate_payload(service, info, files)
    raw_manifest, _ = service.store.get_json(record["raw_build_files"], kind="typed-workspace-build-files")
    if (record.get("producer_receipt") != producer_record
            or record.get("producer_receipt_artifact") != raw_manifest["files"]["build.json"]["artifact"]
            or data != files["linked.elf"]
            or record.get("codegen_backend") != service.typed_workspace.codegen_backend
            or record.get("llvm_codegen_used") is not False
            or record.get("external_assembler_used") is not False
            or record.get("linker_used") is not True
            or record.get("native_execution_observed") is not False
            or record.get("machine_refinement_proved") is not False
            or record.get("adopted") is not False):
        reject("E_HIA_RECEIPT_BINDING", "Typed original build record or final ELF differs")
    check_current(service)
    return record, data, objects, info["program"]


def discovery_examples():
    """Data-only templates; discovery invokes none of the three Typed owners."""
    def scalar(name, typ):
        return {"name": name, "type": typ}

    def function(name, params, operations, result):
        return {"name": name, "params": params, "returns": ["u32"], "effects": [],
                "entry": "b0", "blocks": [{"id": "b0", "params": params,
                    "ops": operations, "term": {"op": "ret", "values": [result]}}]}

    app = {"schema": "hepta.hia.program.v8", "module": "app", "functions": [
        function("entry", [], [
            {"op": "const", "args": [], "out": [scalar("value", "u32")], "attrs": {"value": 30}},
            {"op": "call", "args": ["value"], "out": [scalar("answer", "u32")],
             "attrs": {"function": "use"}}], "answer")]}
    library = {"schema": "hepta.hia.program.v8", "module": "lib", "functions": [
        function("plus", [scalar("a", "u32")], [
            {"op": "const", "args": [], "out": [scalar("delta", "u32")], "attrs": {"value": 7}},
            {"op": "int.add.wrap", "args": ["a", "delta"], "out": [scalar("answer", "u32")],
             "attrs": {}}], "answer")]}
    scalar_contract = {"params": ["u32"], "results": ["u32"],
                       "effects": [], "return_loans": [None]}
    entry_contract = {"params": [], "results": ["u32"],
                      "effects": [], "return_loans": [None]}
    module_workspace = {
        "schema": "hepta.hia.module-workspace.v1", "target": TARGET,
        "entry": "app", "modules": [
            {"core": app, "interface": {
                "schema": "hepta.hia.module-interface.v1", "namespace": "app",
                "core_schema": "hepta.hia.program.v8", "targets": [TARGET],
                "imports": [{"alias": "use", "namespace": "lib", "symbol": "plus",
                             **scalar_contract}],
                "exports": [{"symbol": "entry", **entry_contract}]}},
            {"core": library, "interface": {
                "schema": "hepta.hia.module-interface.v1", "namespace": "lib",
                "core_schema": "hepta.hia.program.v8", "targets": [TARGET],
                "imports": [], "exports": [{"symbol": "plus", **scalar_contract}]}}]}
    return {
        "schema": "hepta.hia.agent.typed-workspace-examples.v1",
        "workspace": {"schema": "hepta.hia.core-workspace.v1", "entry": "app", "modules": [
            {"core": app, "imports": [{"alias": "use", "module": "lib", "symbol": "plus"}],
             "exports": ["entry"]},
            {"core": library, "imports": [], "exports": ["plus"]}]},
        "workload": {"schema": "hepta.hia.agent.compile-only-workload.v1", "entry": "entry"},
        "objective": {"schema": "hepta.hia.agent.objective.v1", "metric": "artifact_bytes",
            "required_claims": ["core_admission"], "allow_unchanged": True,
            "min_improvement_ratio": 0.0, "require_net_benefit": False},
        "cost_policy": {"schema": "hepta.hia.agent.cost-policy.v1",
            "external_costs": {"model_tokens": None, "model_wall_ns": None, "discovery_wall_ns": None},
            "external_costs_complete": False, "expected_invocations": "0"},
        "change_format": "core-workspace-json.v1",
        "module_workspace": module_workspace,
        "module_change_format": MODULE_INPUT_FORMAT,
        "output_kind": "executable", "codegen_kind": "canonical",
        "examples_admitted_or_executed": False,
        "workspace_entry_names_module": True,
        "workload_entry_names_public_zero_argument_scalar_function": True,
    }
