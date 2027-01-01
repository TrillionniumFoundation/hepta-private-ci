"""Closed wire contract and discoverable execution profiles for HIA tools.

This small validator implements only the JSON-Schema vocabulary used by the
checked-in catalog. It rejects unsupported vocabulary when loading the catalog;
it is not a general JSON-Schema implementation or a new language checker.
"""
from __future__ import annotations

from hashlib import sha256
import json
import math
import os
from pathlib import Path
import re

from .hia_agent_store import AgentRejected, reject, wire, _agent_resource_path
from .hia_macos_scalar_profile import CATALOG_FILE as ORDINARY_CATALOG_FILE

VERSION = "hepta.hia.agent-native.v1"
ROOT = Path(__file__).resolve().parent.parent
CATALOG_PATH = _agent_resource_path("docs/HIA_AGENT_NATIVE_TOOL_CATALOG.json")
DISCOVERY_FILES = (
    "HIA_AGENT_MACOS_ARM64_SCALAR_TOOL_CATALOG.json",
    "HIA_AGENT_LINUX_OWNED_TOOL_CATALOG.json",
    "HIA_LANGUAGE_REGISTRY.json", "HIA_LANGUAGE_REGISTRY.md", "HIA_MCP_SCHEMA_PROJECTION.json", "HIA_MODULE_INTERFACES.md", "HIA_MODULE_PACKAGES.md", "HIA_SCALAR_CFG_OPTIMIZATION_V8_V9.md",
    "HIA_V89_COMPOSITIONAL_OPTIMIZATION.md",
    "HIA_AGENT_NATIVE_TOOL_CATALOG.json", "HIA_AGENT_ASSEMBLY.md", "HIA_PROGRAM.md",
    "HIA_AGENT_MACHINE_PLANS.md", "HIA_AGENT_MACRO_POLICY.md", "HIA_DIRECT_BYTE_BOOTSTRAP.md",
    "HIA_SELF_HOSTING_CORE.md", "HIA_SELFHOST_CORE_SUPPORT.json", "HIA_AGENT_PROOF_RESULTS.md",
    "HIA_SAFE_CORE_MACHINE_VALIDATION.md",
    "HIA_SAFE_CORE_SCALAR_CALLS_V1.md",
    "HIA_AGENT_SCALAR_CALL_EXECUTION_V1.md",
    "HIA_AGENT_BUFFER_LIFECYCLE.md",
    "HIA_AGENT_SELFHOST_SHARED_V1.md",
    "HIA_AGENT_SELFHOST_SCALAR_LEAF_V1.md",
    "HIA_AGENT_ARM64_OBJECT_V1.md",
    "HIA_AGENT_ARM64_OBJECT_PROOF_V1.md",
    "HIA_ARM64_NATIVE_ENCODING.md",
    "HIA_ARM64_NATIVE_OBJECT_CONTAINER.md",
    "HIA_ARM64_NATIVE_SCALAR_LOWERING.md",
    "HIA_TYPED_SCALAR_MODULES_V1.md",
    "HIA_REAL_COMPILER_HELPER_MODULES_V2.md",
    "HIA_SCALAR_HELPER_NATIVE_FRONTEND_V3.md",
    "HIA_SCALAR_HELPER_NATIVE_PACKET_V4.md",
    "HIA_BORROWED_MODULES_V1.md",
    "HIA_BORROWED_WRITE_MODULES_V2.md",
    "HIA_BORROWED_CFG_MODULES_V3.md",
    "HIA_AGENT_TYPED_WORKSPACE_ELF_V1.md",
    "HIA_COMPLETE_PIPELINE_AGENT_SOURCE_V1.md",
    "HIA_CORE_JSON_SOURCE_MAP.md",
)


NATIVE_SOURCE_FILES = (
    'examples/hia_bootstrap/machine_plan.hepta',
    'examples/hia_bootstrap/machine_encoding.hepta',
    'examples/hia_bootstrap/arm64_encoding.hepta',
    'examples/hia_bootstrap/arm64_object_container.hepta',
    'examples/hia_bootstrap/arm64_scalar_lowering.hepta',
    'examples/hia_bootstrap/arm64_scalar_packet.hepta',
    'examples/hia_bootstrap/machine_state.hepta',
    'examples/hia_bootstrap/machine_instructions.hepta',
    'examples/hia_bootstrap/worker_report.hepta',
    'examples/hia_bootstrap/json_wire.hepta',
    'examples/hia_bootstrap/cli_control.hepta',
    'examples/hia_bootstrap/cli_format.hepta',
    'examples/hia_bootstrap/candidate_budget.hepta',
    'examples/hia_bootstrap/slot_ledger.hepta',
    'examples/hia_bootstrap/slot_status_result.hepta',
    'examples/hia_bootstrap/nominal_json.hepta',
    'examples/hia_bootstrap/agent_journal.hepta',
    'examples/hia_bootstrap/execution_budget.hepta',
    'examples/hia_bootstrap/worker_request.hepta',
    'examples/hia_bootstrap/agent_identity.hepta',
    'examples/hia_bootstrap/agent_slice.hepta',
    'examples/hia_bootstrap/agent_data_json.hepta',
    'examples/hia_bootstrap/agent_binary64.hepta',
    'examples/hia_bootstrap/agent_snapshot_json.hepta',
    'examples/hia_bootstrap/agent_snapshot.hepta',
    'examples/hia_bootstrap/capability_renaming.hepta',
    'examples/hia_bootstrap/core_json_frontend.hepta',
    'examples/hia_bootstrap/assembly_core_frontend.hepta',
    'examples/hia_bootstrap/assembly_renderer.hepta',
    'examples/hia_bootstrap/core_module_graph.hepta',
    'examples/hia_bootstrap/scalar_module_object.hepta',
    'examples/hia_bootstrap/elf_static_linker.hepta',
    'examples/hia_bootstrap/scalar_helper_module_object.hepta',
    'examples/hia_bootstrap/scalar_helper_module_frontend.hepta',
    'examples/hia_bootstrap/borrowed_module_object.hepta',
    'examples/hia_bootstrap/borrowed_module_frontend.hepta',
    'examples/hia_bootstrap/borrowed_module_linker.hepta',
    'examples/hia_bootstrap/borrowed_write_module_object.hepta',
    'examples/hia_bootstrap/borrowed_write_module_frontend.hepta',
    'examples/hia_bootstrap/borrowed_write_module_linker.hepta',
    'examples/hia_bootstrap/borrowed_cfg_module_object.hepta',
    'examples/hia_bootstrap/borrowed_cfg_module_frontend.hepta',
    'examples/hia_bootstrap/borrowed_cfg_module_linker.hepta',
    'examples/hia_bootstrap/core_workspace_facts.hepta',
    'examples/hia_bootstrap/core_workspace_json.hepta',
    'examples/hia_bootstrap/core_workspace_materialize.hepta',
    'examples/hia_bootstrap/function_shape.hepta',
    'examples/hia_bootstrap/core_admission_result.hepta',
    'examples/hia_bootstrap/program_admission_result.hepta',
    'examples/hia_bootstrap/core_backend_support_result.hepta',
    'examples/hia_bootstrap/core_value_result.hepta',
    'examples/hia_bootstrap/core_call_result.hepta',
    'examples/hia_bootstrap/owned_scalar_wrappers.hepta',
    'examples/hia_bootstrap/instruction_policy.hepta',
    'examples/hia_bootstrap/json_canonical.hepta',
    'examples/hia_bootstrap/json_decode.hepta',
    'examples/hia_bootstrap/json_source_positions.hepta',
    'examples/hia_bootstrap/json_preflight.hepta',
    'examples/hia_bootstrap/program_shape.hepta',
    'examples/hia_bootstrap/sha256.hepta',
    'examples/hia_bootstrap/sha256_stream.hepta',
    'examples/hia_bootstrap/agent_binary64_format.hepta',
    'examples/hia_bootstrap/core_admission.hepta',
    'examples/hia_bootstrap/core_patch.hepta',
    'examples/hia_bootstrap/composite_types.hepta',
    'examples/hia_bootstrap/task_helpers.hepta',
    'examples/hia_bootstrap/composite_function_admit.hepta',
    'examples/hia_bootstrap/composite_function_records.hepta',
    'examples/hia_bootstrap/composite_function_advanced.hepta',
    'examples/hia_bootstrap/composite_function_terms.hepta',
    'examples/hia_bootstrap/composite_function_render.hepta',
    'examples/hia_bootstrap/composite_constructor_owner.hepta',
    'examples/hia_bootstrap/composite_constructor_render.hepta',
    'examples/hia_bootstrap/composite_outer_owner.hepta',
    'examples/hia_bootstrap/composite_outer_render.hepta',
    'examples/hia_bootstrap/retirement_state.hepta',
    'examples/hia_bootstrap/owned_lease_transition.hepta',
)


# Standalone source-builder inputs are package data, not runtime image adapters.
# The executable is explicitly bootstrapped and selected outside wheel setup.
SOURCE_BUILD_FILES = (
    'examples/hia_bootstrap/source_build_policy.hepta',
    'examples/hia_bootstrap/selfhost.hepta',
    'examples/hia_bootstrap/source_build_packer.hepta',
)


# Additional Core JSON compiler build data, not source-builder repack roles or
# loadable native-image adapters. Shared compiler/frontend inputs stay above.
COMPILER_BUILD_FILES = (
    'examples/hia_bootstrap/core_json_cli_packer.hepta',
    'examples/hia_bootstrap/selfhost_keyword_table.hepta',
    'examples/hia_bootstrap/selfhost_keyword_core.hepta',
    'examples/hia_bootstrap/selfhost_keyword_bundle_packer.hepta',
)

# Independent library producer source; no runtime adapter or MCP activation.
SCALAR_LEAF_BUILD_FILES = (
    'examples/hia_bootstrap/scalar_leaf_native.hepta',
    'examples/hia_bootstrap/scalar_leaf_immediates_native.hepta',
)

# Complete multi-image backend source and typed ABI resources.
BACKEND_BUILD_FILES = (
    'docs/HIA_CORE_LOWERING_ABI.json',
    'examples/hia_bootstrap/core_lowering_pool.hepta',
    'examples/hia_bootstrap/core_lowering_000.hepta',
    'examples/hia_bootstrap/core_lowering_001.hepta',
    'examples/hia_bootstrap/core_lowering_002.hepta',
    'examples/hia_bootstrap/core_lowering_003.hepta',
    'examples/hia_bootstrap/core_lowering_004.hepta',
    'examples/hia_bootstrap/core_lowering_005.hepta',
    'examples/hia_bootstrap/core_lowering_006.hepta',
    'examples/hia_bootstrap/core_lowering_007.hepta',
    'examples/hia_bootstrap/core_lowering_008.hepta',
    'examples/hia_bootstrap/core_lowering_009.hepta',
    'examples/hia_bootstrap/core_lowering_010.hepta',
    'examples/hia_bootstrap/core_lowering_011.hepta',
    'examples/hia_bootstrap/core_lowering_012.hepta',
    'examples/hia_bootstrap/core_lowering_013.hepta',
    'examples/hia_bootstrap/core_lowering_014.hepta',
    'examples/hia_bootstrap/core_lowering_015.hepta',
    'examples/hia_bootstrap/core_lowering_016.hepta',
    'examples/hia_bootstrap/core_lowering_017.hepta',
    'examples/hia_bootstrap/core_lowering_018.hepta',
    'examples/hia_bootstrap/core_lowering_019.hepta',
    'examples/hia_bootstrap/core_lowering_020.hepta',
    'examples/hia_bootstrap/core_lowering_021.hepta',
    'examples/hia_bootstrap/core_lowering_022.hepta',
    'examples/hia_bootstrap/core_lowering_023.hepta',
    'examples/hia_bootstrap/core_lowering_024.hepta',
    'examples/hia_bootstrap/core_lowering_025.hepta',
    'examples/hia_bootstrap/core_lowering_026.hepta',
    'examples/hia_bootstrap/core_lowering_027.hepta',
    'examples/hia_bootstrap/core_lowering_028.hepta',
    'examples/hia_bootstrap/core_lowering_029.hepta',
    'examples/hia_bootstrap/core_lowering_030.hepta',
    'examples/hia_bootstrap/core_lowering_031.hepta',
)


# Separately source-bound whole-program Emitter bundle.
EMITTER_BUILD_FILES = (
    'docs/HIA_CORE_EMITTER_ABI.json',
    'examples/hia_bootstrap/core_emitter_pool.hepta',
    'examples/hia_bootstrap/core_emitter_000.hepta',
    'examples/hia_bootstrap/core_emitter_001.hepta',
    'examples/hia_bootstrap/core_emitter_002.hepta',
    'examples/hia_bootstrap/core_emitter_003.hepta',
    'examples/hia_bootstrap/core_emitter_004.hepta',
    'examples/hia_bootstrap/core_emitter_005.hepta',
    'examples/hia_bootstrap/core_emitter_006.hepta',
    'examples/hia_bootstrap/core_emitter_007.hepta',
    'examples/hia_bootstrap/core_emitter_008.hepta',
)

# Borrowed-byte admission and wrapper-emission multi-image resources.
BYTE_WRAPPER_BUILD_FILES = (
    'docs/HIA_BYTE_WRAPPER_ABI.json',
    'examples/hia_bootstrap/byte_wrapper_pool.hepta',
    'examples/hia_bootstrap/byte_wrapper_000.hepta',
    'examples/hia_bootstrap/byte_wrapper_001.hepta',
    'examples/hia_bootstrap/byte_wrapper_002.hepta',
    'examples/hia_bootstrap/byte_wrapper_003.hepta',
    'examples/hia_bootstrap/byte_wrapper_004.hepta',
    'examples/hia_bootstrap/byte_wrapper_005.hepta',
    'examples/hia_bootstrap/byte_wrapper_006.hepta',
    'examples/hia_bootstrap/byte_wrapper_007.hepta',
)

# Exact execution-result ledger policy resources; not a runtime replacement.
CONTINUATION_BUILD_FILES = ('docs/HIA_NATIVE_CONTINUATION_ABI.json', 'examples/hia_bootstrap/continuation_policy.hepta', 'examples/hia_bootstrap/continuation_packer.hepta', 'examples/hia_bootstrap/continuation_inprocess_packer.hepta')

EXECUTION_OBSERVATION_BUILD_FILES = ('docs/HIA_EXECUTION_OBSERVATION_ABI.json', 'examples/hia_bootstrap/execution_observation_pool.hepta', 'examples/hia_bootstrap/execution_observation_000.hepta', 'examples/hia_bootstrap/execution_observation_001.hepta', 'examples/hia_bootstrap/execution_observation_002.hepta', 'examples/hia_bootstrap/execution_observation_003.hepta', 'examples/hia_bootstrap/execution_observation_004.hepta', 'examples/hia_bootstrap/execution_observation_005.hepta', 'examples/hia_bootstrap/execution_observation_006.hepta')

# Exact source-bound ELF object writer resources, separate from prior roles.
MACHINE_OBJECT_BUILD_FILES = (
    'docs/HIA_MACHINE_OBJECT_ABI.json',
    'examples/hia_bootstrap/machine_object_pool.hepta',
    'examples/hia_bootstrap/machine_object_000.hepta',
    'examples/hia_bootstrap/machine_object_001.hepta',
    'examples/hia_bootstrap/machine_object_002.hepta',
    'examples/hia_bootstrap/machine_object_003.hepta',
    'examples/hia_bootstrap/machine_object_004.hepta',
    'examples/hia_bootstrap/machine_object_005.hepta',
    'examples/hia_bootstrap/machine_object_006.hepta',
    'examples/hia_bootstrap/machine_object_007.hepta',
    'examples/hia_bootstrap/machine_object_008.hepta',
    'examples/hia_bootstrap/machine_object_009.hepta',
    'examples/hia_bootstrap/machine_object_010.hepta',
    'examples/hia_bootstrap/machine_object_011.hepta',
)

# Build-input custody assets, not loadable native image adapters. The streaming
# SHA source is already in NATIVE_SOURCE_FILES and is deliberately not repeated.
PUBLICATION_BUILD_FILES = (
    'examples/hia_bootstrap/artifact_publication_policy.hepta',
    'examples/hia_bootstrap/artifact_publication_packer.hepta',
    'tools/hia_artifact_publication_syscalls.S',
    'tools/generate_hia_artifact_publication.py',
)

# Explicit executable Python validation resource, source-bound like the worker.
# An installed worker must not rely on a development checkout/tools directory.
OBJECT_VALIDATION_FILES = (
    'tools/check_hia_arm64_scalar_object.py',
    'tools/check_hia_arm64_linked_function.py',
)


def _catalog_filename(execution_mode):
    if execution_mode is None:
        return "HIA_AGENT_NATIVE_TOOL_CATALOG.json"
    from .hia_linux_owned_profile import MODE as LINUX_MODE, CATALOG_FILE as LINUX_CATALOG
    if type(execution_mode) is str and execution_mode == LINUX_MODE:
        return LINUX_CATALOG
    from .hia_macos_scalar_profile import MODE
    if type(execution_mode) is not str or execution_mode != MODE:
        raise ValueError("unsupported explicit execution catalog mode")
    return ORDINARY_CATALOG_FILE


def catalog(*, execution_mode=None):
    filename = _catalog_filename(execution_mode)
    path = CATALOG_PATH if execution_mode is None else _agent_resource_path("docs/" + filename)
    data = path.read_bytes()
    value = json.loads(data)
    if execution_mode is not None:
        from .hia_linux_owned_profile import MODE as LINUX_MODE
        if execution_mode == LINUX_MODE:
            from .hia_linux_owned_profile import declaration
        else:
            from .hia_macos_scalar_profile import declaration
        capability = declaration()
        if (value.get("execution_mode") != execution_mode
                or value.get("execution_declaration") != capability
                or [tool["name"] for tool in value["tools"]] != capability["agent"]["catalog_tools"]):
            raise ValueError("explicit execution catalog differs from its implementation declaration")
    for tool in value["tools"]:
        check_vocabulary(tool["inputSchema"])
        check_vocabulary(tool["outputSchema"])
    return value, sha256(data).hexdigest()


def _installed_python_sources(root):
    """Enumerate Python identity bytes without swallowing directory failures.

    Root _data resources are hashed separately. Match the original rglob
    selection of Python paths, including leaf symlinks and matching directory
    names, without traversing directory symlinks.
    """
    paths = []
    pending = [root]
    while pending:
        parent = pending.pop()
        with os.scandir(parent) as entries:
            for entry in entries:
                if parent == root and entry.name == "_data":
                    continue
                path = parent / entry.name
                directory = entry.is_dir(follow_symlinks=False)
                if Path(entry.name).match("*.py"):
                    paths.append(path)
                if directory:
                    pending.append(path)
    return sorted(paths)


def installation_manifest(*, execution_mode=None):
    """Hash actual installed bytes and the explicitly named catalog, never infer a mode."""
    catalog_filename = _catalog_filename(execution_mode)
    entries = {}
    for path in _installed_python_sources(ROOT / "hepta"):
        if path.relative_to(ROOT / "hepta").parts[0] == "_data":
            continue  # Explicit build assets below are data, never Python modules.
        entries[str(path.relative_to(ROOT))] = sha256(path.read_bytes()).hexdigest()
    for filename in DISCOVERY_FILES:
        path = _agent_resource_path("docs/" + filename)
        entries["docs/" + filename] = sha256(path.read_bytes()).hexdigest()
    for native_source in (*NATIVE_SOURCE_FILES, *SOURCE_BUILD_FILES, *COMPILER_BUILD_FILES, *SCALAR_LEAF_BUILD_FILES, *PUBLICATION_BUILD_FILES, *BACKEND_BUILD_FILES, *EMITTER_BUILD_FILES, *BYTE_WRAPPER_BUILD_FILES, *MACHINE_OBJECT_BUILD_FILES, *EXECUTION_OBSERVATION_BUILD_FILES, *CONTINUATION_BUILD_FILES, *OBJECT_VALIDATION_FILES):
        entries[native_source] = sha256(_agent_resource_path(native_source).read_bytes()).hexdigest()
    from .hia_program_native import _implementation_hash
    from .hia_native_helpers import native_helpers_identity
    from .hia_compiler_producer import selected_compiler_producer
    from .hia_hosted_scalar_producer import selected_hosted_scalar_producer
    from .hia_typed_workspace_producer import selected_typed_workspace_producer
    producer = selected_compiler_producer()
    hosted = selected_hosted_scalar_producer()
    if hosted is not None:
        hosted.check_selection()
        producer = hosted
    typed = selected_typed_workspace_producer()
    if typed is not None:
        if producer is not None:
            raise ValueError("typed workspace installation cannot mix other producer identities")
        typed.check_selection()
        producer = typed
    from .hia_complete_pipeline_producer import selected_complete_pipeline_producer
    pipeline = selected_complete_pipeline_producer()
    if pipeline is not None:
        if producer is not None:
            raise ValueError("complete pipeline source identity cannot mix other producers")
        # Encoding can consult ambient native helper selectors. Refuse mixed
        # routing and stale owners first; backend_identity below performs the
        # full fresh source/original check after encoding. No result is cached.
        pipeline.check_identity_preparation()
        producer = pipeline
    worker_sha256 = sha256(wire(entries)).hexdigest()
    from .hia_scalar_call_execution_scope import selected_scalar_call_execution, backend_identity
    scalar_execution = selected_scalar_call_execution()
    if scalar_execution is not None and producer is not None:
        raise ValueError("scalar-call execution cannot mix producer identities")
    direct_backend = _implementation_hash() if producer is None else None
    from .hia_macos_scalar_scope import selected_macos_scalar_execution
    macos_execution = selected_macos_scalar_execution()
    from .hia_macos_scalar_profile import MODE as MACOS_EXECUTION_MODE
    if macos_execution is not None and execution_mode != MACOS_EXECUTION_MODE:
        raise ValueError("ordinary Mac installation requires its explicit catalog mode")
    if execution_mode == MACOS_EXECUTION_MODE and (producer is not None or scalar_execution is not None):
        raise ValueError("ordinary Mac execution cannot mix other producer identities")
    from .hia_linux_owned_scope import selected_linux_owned_execution
    from .hia_linux_owned_profile import MODE as LINUX_MODE
    linux_execution = selected_linux_owned_execution()
    if (linux_execution is not None) != (execution_mode == LINUX_MODE):
        raise ValueError("Linux owned installation requires its exact operator selection and catalog")
    if linux_execution is not None and any(
            value is not None for value in (producer, scalar_execution, macos_execution)):
        raise ValueError("Linux owned execution cannot mix producer identities")
    return {"worker_sha256": worker_sha256,
            "backend_sha256": (linux_execution.backend_identity(worker_sha256, direct_backend) if linux_execution is not None else
                               macos_execution.backend_identity(worker_sha256, direct_backend) if macos_execution is not None else
                               backend_identity(worker_sha256, direct_backend) if scalar_execution is not None else
                               direct_backend if producer is None else
                               producer.backend_identity(worker_sha256)),
            "catalog_sha256": entries["docs/" + catalog_filename],
            **native_helpers_identity()}


_KEYWORDS = frozenset({"$schema", "type", "properties", "required", "additionalProperties",
    "enum", "const", "pattern", "minLength", "maxLength", "minimum", "maximum", "items",
    "minItems", "maxItems", "uniqueItems", "oneOf", "anyOf", "allOf", "if", "then", "else",
    "not", "contains", "description", "title", "minProperties", "maxProperties"})


def check_vocabulary(schema):
    if type(schema) is bool:
        return
    if type(schema) is not dict or set(schema) - _KEYWORDS:
        raise ValueError("unsupported catalog JSON-Schema vocabulary")
    for key in ("oneOf", "anyOf", "allOf"):
        for sub in schema.get(key, []):
            check_vocabulary(sub)
    for key in ("items", "contains", "if", "then", "else", "not"):
        if key in schema:
            check_vocabulary(schema[key])
    for sub in schema.get("properties", {}).values():
        check_vocabulary(sub)
    if type(schema.get("additionalProperties")) is dict:
        check_vocabulary(schema["additionalProperties"])


def _schema_literal_equal(left, right):
    """Compare short ASCII string literals without serializing them twice.

    Exact strings in this bounded subset have the same equality as their JSON
    encodings, including escaped ASCII characters. All other values retain the
    selected wire owner's admission and equality behavior. This only compares
    schema literals; actual request, artifact and response encoding is unchanged.
    """
    if (type(left) is str and type(right) is str
            and len(left) <= 256 and len(right) <= 256
            and left.isascii() and right.isascii()):
        return left == right
    return wire(left) == wire(right)


def validate(value, schema, label="arguments"):
    def fail(reason):
        reject("E_HIA_SCHEMA", label + ": " + reason)

    def matches(sub):
        try:
            validate(value, sub, label)
            return True
        except AgentRejected:
            return False

    if schema is True:
        return
    if schema is False:
        fail("not allowed")
    typ = schema.get("type")
    valid_type = {"object": type(value) is dict, "array": type(value) is list,
        "string": type(value) is str, "integer": type(value) is int or
            type(value) is float and math.isfinite(value) and value.is_integer(),
        "number": type(value) is int or type(value) is float and math.isfinite(value),
        "boolean": type(value) is bool, "null": value is None}
    if typ is not None and not valid_type.get(typ, False):
        fail("expected " + str(typ))
    if "const" in schema and not _schema_literal_equal(value, schema["const"]):
        fail("constant differs")
    if "enum" in schema and not any(_schema_literal_equal(value, v) for v in schema["enum"]):
        fail("not in the declared choices")
    for key, wanted in (("oneOf", 1), ("anyOf", None)):
        if key in schema:
            count = sum(matches(sub) for sub in schema[key])
            if (wanted is not None and count != wanted) or (wanted is None and count == 0):
                # A tagged union can name the actual failing field without
                # relaxing admission or echoing the caller's data.  Reporting
                # only "does not match oneOf" hid the import source/format
                # contract from a real first-use learner.  A uniquely matching
                # discriminator is diagnostic evidence, never a valid branch.
                if count == 0 and type(value) is dict:
                    tagged = []
                    for sub in schema[key]:
                        if type(sub) is not dict:
                            continue
                        tags = {name: child["const"] for name, child in
                            sub.get("properties", {}).items() if type(child) is dict and "const" in child}
                        if tags and all(name in value and _schema_literal_equal(value[name], tag)
                                        for name, tag in tags.items()):
                            tagged.append(sub)
                    if len(tagged) == 1:
                        validate(value, tagged[0], label)
                fail("does not match " + key)
    for sub in schema.get("allOf", []):
        validate(value, sub, label)
    if "not" in schema and matches(schema["not"]):
        fail("forbidden shape")
    if "if" in schema:
        branch = "then" if matches(schema["if"]) else "else"
        if branch in schema:
            validate(value, schema[branch], label)
    if type(value) is dict:
        missing = set(schema.get("required", [])) - set(value)
        if missing:
            fail("missing fields " + ", ".join(sorted(missing)))
        properties = schema.get("properties", {})
        for name, child in value.items():
            if name in properties:
                validate(child, properties[name], label + "." + name)
            elif schema.get("additionalProperties", True) is False:
                fail("unknown field " + name)
            elif type(schema.get("additionalProperties")) is dict:
                validate(child, schema["additionalProperties"], label + "." + name)
        if len(value) < schema.get("minProperties", 0) or len(value) > schema.get("maxProperties", 1 << 63):
            fail("object field count is outside limits")
    if type(value) is list:
        if len(value) < schema.get("minItems", 0) or len(value) > schema.get("maxItems", 1 << 63):
            fail("array length is outside limits")
        if schema.get("uniqueItems") and len({wire(item) for item in value}) != len(value):
            fail("duplicate array item")
        for i, item in enumerate(value):
            if "items" in schema:
                validate(item, schema["items"], label + "[" + str(i) + "]")
        if "contains" in schema and not any(_valid(item, schema["contains"]) for item in value):
            fail("array does not contain the required item")
    if type(value) is str:
        if len(value) < schema.get("minLength", 0) or len(value) > schema.get("maxLength", 1 << 63):
            fail("string length is outside limits")
        if "pattern" in schema and re.search(schema["pattern"], value) is None:
            fail("string does not match the declared pattern")
    if type(value) in (int, float):
        if (type(value) is float and not math.isfinite(value)) or value < schema.get("minimum", -math.inf) or value > schema.get("maximum", math.inf):
            fail("number is outside limits")


def _valid(value, schema):
    try:
        validate(value, schema)
        return True
    except AgentRejected:
        return False


def input_diagnostic(tool, arguments, *, catalog_document=None):
    """Explain a confirmed local input-schema rejection without changing it.

    A recording MCP bridge may append this to its own rejection response after
    charging the attempt. It must not substitute this validator's success for
    its existing validator, dispatch corrected arguments, refund a call, or
    classify an accepted/unknown server operation as a local rejection.
    """
    document = catalog()[0] if catalog_document is None else catalog_document
    records = [record for record in document["tools"] if record["name"] == tool]
    if len(records) != 1:
        return None
    try:
        validate(arguments, records[0]["inputSchema"])
    except AgentRejected as exc:
        return {"schema": "hepta.hia.agent.input-diagnostic.v1", "tool": tool,
            "message": str(exc)[:4096], "basis": "published inputSchema only",
            "automatic_repair": False, "attempt_refunded": False,
            "recovery": "Use the exact schema and issued references. After a confirmed rejection, changed writer arguments require a new request key; accepted or unknown operations retain their original identity."}
    return None


def obj(properties, required=None):
    return {"type": "object", "properties": properties,
            "required": list(properties) if required is None else required, "additionalProperties": False}


U64 = {"type": "string", "pattern": "^(0|[1-9][0-9]{0,19})$"}
SCALAR = {"anyOf": [{"type": "integer"}, {"type": "boolean"}, {"type": "null"}]}
EXPECTED = {"oneOf": [obj({"status": {"const": "returned"},
    "values": {"type": "array", "items": SCALAR, "maxItems": 1}}),
    obj({"status": {"const": "trapped"}})]}
SCALAR_WORKLOAD_SCHEMA = obj({
    "schema": {"const": "hepta.hia.agent.workload.v1"},
    "cases": {"type": "array", "minItems": 1, "maxItems": 512, "items": obj({
        "function": {"type": "string", "minLength": 1, "maxLength": 128},
        "arguments": {"type": "array", "items": SCALAR, "maxItems": 128},
        "expected": EXPECTED}, ["function", "arguments"])},
    "warmup_iterations": {"type": "integer", "minimum": 0, "maximum": 100},
    "repetitions": {"type": "integer", "minimum": 1, "maximum": 10000},
})
BUFFER_SNAPSHOT = {"oneOf": [
    obj({"bytes_hex": {"type": "string", "pattern": "^(?:[0-9a-f]{2})*$", "maxLength": 2 * 1024**2}}),
    obj({"byte_length": {"type": "integer", "minimum": 0, "maximum": 1024**2},
         "fill_byte": {"type": "integer", "minimum": 0, "maximum": 255}}),
]}
BUFFER_OBSERVATION = obj({
    "argument": {"type": "integer", "minimum": 0, "maximum": 127},
    "kind": {"enum": ["readbuf", "mutbuf"]},
    "byte_length": {"type": "integer", "minimum": 0, "maximum": 1024**2},
    "sha256": {"type": "string", "pattern": "^[0-9a-f]{64}$"},
})
BUFFER_EXPECTED = {"oneOf": [
    obj({"status": {"const": "returned"},
         "values": {"type": "array", "items": SCALAR, "maxItems": 1},
         "buffers": {"type": "array", "items": BUFFER_OBSERVATION, "maxItems": 8}}, ["status", "values"]),
    obj({"status": {"const": "trapped"},
         "buffers": {"type": "array", "items": BUFFER_OBSERVATION, "maxItems": 8}}, ["status"]),
]}
BUFFER_WORKLOAD_SCHEMA = obj({
    "schema": {"const": "hepta.hia.agent.workload.v2"},
    "foreign_buffer_exports": {"type": "array", "minItems": 1, "maxItems": 128, "items": obj({
        "function": {"type": "string", "minLength": 1, "maxLength": 128},
        "max_buffer_bytes": {"type": "integer", "minimum": 1, "maximum": 1024**2}})},
    "cases": {"type": "array", "minItems": 1, "maxItems": 512, "items": obj({
        "function": {"type": "string", "minLength": 1, "maxLength": 128},
        "arguments": {"type": "array", "items": {"anyOf": [SCALAR, BUFFER_SNAPSHOT]}, "maxItems": 128},
        "expected": BUFFER_EXPECTED}, ["function", "arguments"])},
    "warmup_iterations": {"type": "integer", "minimum": 0, "maximum": 100},
    "repetitions": {"type": "integer", "minimum": 1, "maximum": 10000},
})
WORKLOAD_SCHEMA = {"oneOf": [SCALAR_WORKLOAD_SCHEMA, BUFFER_WORKLOAD_SCHEMA]}
# Selected only by the explicit Typed workspace service. The old workload
# union remains unchanged for all other producers.
TYPED_COMPILE_WORKLOAD_SCHEMA = obj({
    "schema": {"const": "hepta.hia.agent.compile-only-workload.v1"},
    "entry": {"type": "string", "minLength": 1, "maxLength": 128},
})
OBJECTIVE_SCHEMA = obj({
    "schema": {"const": "hepta.hia.agent.objective.v1"},
    "metric": {"enum": ["latency_ns", "artifact_bytes"]},
    "required_claims": {"type": "array", "minItems": 1, "maxItems": 4, "uniqueItems": True,
        "items": {"enum": ["core_admission", "behavior_equivalence", "lowering_refinement", "encoding_check"]},
        "contains": {"const": "core_admission"}},
    "allow_unchanged": {"type": "boolean"},
    "min_improvement_ratio": {"type": "number", "minimum": 0, "maximum": 1},
    "require_net_benefit": {"type": "boolean"},
}, ["schema", "metric", "required_claims", "allow_unchanged", "min_improvement_ratio"])
COST_POLICY_SCHEMA = obj({
    "schema": {"const": "hepta.hia.agent.cost-policy.v1"},
    "external_costs": obj({
        "model_tokens": {"anyOf": [{"type": "integer", "minimum": 0, "maximum": 100000000}, {"type": "null"}]},
        "model_wall_ns": {"anyOf": [U64, {"type": "null"}]},
        "discovery_wall_ns": {"anyOf": [U64, {"type": "null"}]},
    }),
    "external_costs_complete": {"type": "boolean"},
    "expected_invocations": U64,
})
BLOCK_PLAN_SCHEMA = obj({
    "schema": {"const": "hepta.hia.agent.block-layout.v1"},
    "core_sha256": {"type": "string", "pattern": "^[0-9a-f]{64}$"},
    "block_order": {"type": "object", "minProperties": 1, "maxProperties": 1024,
        "additionalProperties": {"type": "array", "minItems": 1, "maxItems": 4096,
            "items": {"type": "string", "minLength": 1, "maxLength": 128}, "uniqueItems": True}},
})

# Artifact-referenced plans preserve the original eleven tool schemas. Discovery
# publishes the original layout profile and the explicit v2/v3/v4/v5 choices.
MACHINE_PLAN_SCHEMA = obj({
    "schema": {"const": "hepta.hia.agent.machine-plan.v2"},
    "core_sha256": {"type": "string", "pattern": "^[0-9a-f]{64}$"},
    "block_order": {"type": "object", "maxProperties": 1024,
        "additionalProperties": {"type": "array", "minItems": 1, "maxItems": 4096,
            "items": {"type": "string", "minLength": 1, "maxLength": 128}, "uniqueItems": True}},
    "function_order": {"type": "array", "minItems": 1, "maxItems": 1024, "uniqueItems": True,
        "items": {"type": "string", "minLength": 1, "maxLength": 128}},
    "scratch_registers": obj({"r10": {"enum": ["r10", "r11"]}, "r11": {"enum": ["r10", "r11"]}}),
    "instruction_selection": obj({
        "move_immediate": {"enum": ["movabs", "mov32_if_exact"]},
        "alu_immediate": {"enum": ["imm32", "imm8_if_exact"]}}),
    "function_alignment": {"type": "integer", "enum": [1, 16, 32, 64]},
})
VALUE_REGISTER_PLAN_SCHEMA = obj({
    **MACHINE_PLAN_SCHEMA["properties"],
    "schema": {"const": "hepta.hia.agent.machine-plan.v3"},
    "instruction_selection": obj({
        **MACHINE_PLAN_SCHEMA["properties"]["instruction_selection"]["properties"],
        "scalar_select": {"enum": ["branch", "cmov_scalar"]}}),
    "value_registers": {"type": "object", "maxProperties": 1024,
        "additionalProperties": {"type": "object", "maxProperties": 65536,
            "additionalProperties": {"enum": ["rbx", "r12", "r13", "r14", "r15"]}}},
})
LEAF_REGISTER_PLAN_SCHEMA = obj({
    **VALUE_REGISTER_PLAN_SCHEMA["properties"],
    "schema": {"const": "hepta.hia.agent.machine-plan.v4"},
    "value_registers": {"type": "object", "maxProperties": 1024,
        "additionalProperties": {"type": "object", "maxProperties": 65536,
            "additionalProperties": {"enum": ["rbx", "r12", "r13", "r14", "r15", "r8", "r9"]}}},
})
COMPACT_REGISTER_PLAN_SCHEMA = obj({
    **LEAF_REGISTER_PLAN_SCHEMA["properties"],
    "schema": {"const": "hepta.hia.agent.machine-plan.v5"},
})
PLAN_SCHEMA = {"oneOf": [BLOCK_PLAN_SCHEMA, MACHINE_PLAN_SCHEMA, VALUE_REGISTER_PLAN_SCHEMA,
                         LEAF_REGISTER_PLAN_SCHEMA, COMPACT_REGISTER_PLAN_SCHEMA]}


# Separate from the ordinary v1-v4 layout plans. Only the explicit native leaf
# delivery profile admits this whole-function, wrapperless, pure-u8 plan.
SCALAR_LEAF_PLAN_SCHEMA = obj({
    "schema": {"const": "hepta.hia.scalar-leaf-plan.v1"},
    "profile": {"const": "hepta.hia.pure-u8-sysv-leaf.x86_64.v1"},
    "core_sha256": {"type": "string", "pattern": "^[0-9a-f]{64}$"},
    "value_registers": {"type": "object", "minProperties": 1, "maxProperties": 65,
        "additionalProperties": {"enum": ["r8", "r9", "rdx"]}},
})
