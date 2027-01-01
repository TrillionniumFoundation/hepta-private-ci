"""Live projections of HIA's canonical language, targets, proofs and Agent tools."""
from __future__ import annotations
from hashlib import sha256
import json
REGISTRY_SCHEMA = "hepta.hia.language-registry.v1"
CAPABILITIES_SCHEMA = "hepta.hia.capability-layers.v1"


def _json_value(value):
    return json.loads(json.dumps(value, sort_keys=True, allow_nan=False))


def assembly_input_formats():
    """Shared ordinary-import formats come from the parser's declared grammar."""
    from .hia_agent_assembly import assembly_language_profile
    return list(assembly_language_profile()["accepted_headers"])


def mcp_schema_projection():
    """Preserve every installed application schema and transport declaration."""
    from .hia_agent_contract import catalog
    value, digest = catalog()
    return _json_value({"schema": "hepta.hia.mcp-schema-projection.v1",
        "catalog_schema": value["schema"], "catalog_sha256": digest,
        "tools": value["tools"], "transport": value["transport"]})


def _import_formats(tools):
    candidate = next(tool for tool in tools if tool["name"] == "hia_candidate")
    alternatives = candidate["inputSchema"]["properties"]["change"]["oneOf"]
    imported = next(row for row in alternatives
                    if row["properties"]["kind"].get("const") == "import")
    return list(imported["properties"]["format"]["enum"])


def _module_interface_declaration(import_formats):
    """Bind discovery to the existing Typed producer's actual import route.

    This is availability, not selection. No native owner is loaded or invoked.
    """
    from .hia_module_interface import module_interface_profile
    from .hia_typed_workspace_producer import INPUT_FORMATS, PROFILE, TARGET
    from .hia_typed_workspace_agent import MODULE_INPUT_FORMAT, MAX_MODULES
    modules = module_interface_profile()
    imported = modules.get("MCP_import")
    expected = {
        "format": MODULE_INPUT_FORMAT, "producer_profile": PROFILE,
        "target": TARGET, "max_modules": MAX_MODULES,
        "operator_selection_required": True, "compile_only": True,
        "whole_native_delivery_qualified": False,
    }
    if (modules.get("MCP_available") is not True or type(imported) is not dict
            or any(type(imported.get(key)) is not type(value) or imported[key] != value
                   for key, value in expected.items())
            or TARGET not in modules.get("targets", [])
            or MODULE_INPUT_FORMAT not in INPUT_FORMATS
            or not set(INPUT_FORMATS) <= set(import_formats)):
        raise RuntimeError("module interface declaration differs from the Typed MCP producer")
    return modules


def _capability_layers(data):
    """Project existing declarations; no schema grants the next layer's scope."""
    from .hia_assembly_native_profile import (native_assembly_frontend_profile,
        native_assembly_core_profile, native_assembly_renderer_profile)
    grammar, builds = data["grammar"], data["build_profiles"]
    return {
        "schema": CAPABILITIES_SCHEMA,
        "selection": "registry availability; read the issued manifest for the selected service",
        "frontend": {
            "assembly": {"source_formats": grammar["accepted_headers"],
                "core_schemas": grammar["core_schemas"],
                "canonical_output_format": grammar["canonical_header"],
                "parser_owner": "hosted-python",
                "api": "hepta.hia_agent_assembly.assemble_program_with_map",
                "native_compiler_text_contract": grammar["selfhost_compiler_text_input"]},
            "native_stdio": native_assembly_frontend_profile(),
            "native_assembly_core": native_assembly_core_profile(),
            "native_assembly_renderer": native_assembly_renderer_profile(),
            "core_json": {"source_formats": ["core-json"],
                "primitive_core_schemas": [row["schema"] for row in data["versions"]["primitive"]],
                "composite_schemas": [row["schema"] for row in data["versions"]["composite_versions"]],
                "admission_api": data["authority"]["core_admission"]},
            "module_interfaces": {key: data["module_interfaces"][key] for key in (
                "workspace_schema", "interface_schema", "core_schemas", "targets",
                "link_api", "build_api", "MCP_available")},
            "module_packages": data["module_packages"],
        },
        "compiler": {name: {key: row[key] for key in (
            "profile", "producer", "core_schemas", "assembly_core_schemas",
            "self_hosted_compiler", "hosted_admission_and_publication",
            "required_api_options", "whole_language_self_hosted")}
            | {"compiler_host": row.get("compiler_host"),
               "scope_reference": "#/build_profiles/" + name}
            for name, row in builds.items()},
        "backend": {name: {key: row[key] for key in (
            "target", "isa", "format", "kinds", "direct_machine_code",
            "external_linker_kinds", "native_execution_qualified",
            "backend_refinement_proved", "whole_native_delivery_qualified")}
            for name, row in builds.items()},
        "proof": {
            "scope": "only the separately listed checker profiles and their exact subjects",
            "machine_profiles": [{"artifact_profile": row["artifact_profile"],
                "core_schemas": row["scope"]["core_schemas"],
                "subject": row["scope"]["proved_subject"],
                "details_reference": "#/machine_proof_profiles/" + str(index)}
                for index, row in enumerate(data["machine_proof_profiles"])],
            "optimization_profiles_reference": "#/optimization_profiles",
            "selected_agent_profiles": "issued manifest profile_manifests.validation and validation_*",
            "schema_implies_proof": data["authority"]["schema_implies_backend_or_proof_support"],
            "execution_authority_granted": False,
        },
        "machine_plans": dict(data["machine_plans"]),
        "registry_grants_execution": data["authority"]["registry_grants_execution"],
    }


def selected_capabilities(*, registry, bodies, profiles, profile_artifacts,
                          target_execution_permitted):
    """Bind the layered discovery to the actual selected service profiles.

    This is additive to manifest.v1. Existing profile references remain the
    authority; no registry-wide language version enlarges a selected producer.
    """
    backend, grammar = bodies["backend"], registry["grammar"]
    source_formats = ([backend["candidate_import_format"]]
                      if "candidate_import_format" in backend
                      else ["core-json", *grammar["accepted_headers"]])
    if not set(source_formats) <= set(registry["mcp"]["candidate_import_formats"]):
        raise RuntimeError("selected frontend formats differ from the MCP import contract")
    declarations = {name: {key: value for key, value in body.items()
                          if key not in {"implementation", "catalog_sha256"}}
                    for name, body in bodies.items() if name.startswith("validation")}
    from .hia_agent_assembly import _native_assembly_selection, _native_assembly_renderer_selection
    selected_assembly = _native_assembly_selection()
    selected_renderer = _native_assembly_renderer_selection()
    native_assembly_used = (selected_assembly is not None
                           and bool(set(source_formats) & set(grammar['accepted_headers'])))
    return _json_value({
        "schema": CAPABILITIES_SCHEMA, "selection": "this issued service manifest",
        "registry_sha256": registry["registry_sha256"],
        "frontend": {"source_formats": source_formats,
            "core_schemas": backend["core_schemas"],
            "assembly_core_schemas": sorted(set(backend["core_schemas"]) & set(grammar["core_schemas"]))
                if set(source_formats) & set(grammar["accepted_headers"]) else [],
            "assembly_parser_owner": "hia-native" if native_assembly_used else "hosted-python",
            "native_assembly_core_selected": native_assembly_used,
            "assembly_renderer_owner": "hia-native" if selected_renderer is not None else "hosted-python",
            "native_assembly_renderer_selected": selected_renderer is not None,
            "native_assembly_renderer_binding": ({"source_sha256": selected_renderer.admitted_source_sha256,
                "image_sha256": selected_renderer.image_sha256,
                "manifest_sha256": selected_renderer.admitted_manifest_sha256}
                if selected_renderer is not None else None),
            "assembly_source_positions_owner": "hia-native" if native_assembly_used else "hosted-python",
            "assembly_position_presentation_owner": "hosted-python",
            "native_assembly_binding": ({"source_sha256": selected_assembly.admitted_source_sha256,
                "image_sha256": selected_assembly.image_sha256,
                "manifest_sha256": selected_assembly.admitted_manifest_sha256}
                if native_assembly_used else None),
            "native_stdio_frontend_selected": False,
            "canonical_assembly_format": grammar["canonical_header"],
            "native_compiler_text_contract": grammar["selfhost_compiler_text_input"],
            "core_admission": bodies["validation"]["core_admission"],
            "module_interface_wrapper_available": registry["module_interfaces"]["MCP_available"]},
        "compiler": {"profile": profiles["compiler"], "manifest": profile_artifacts["compiler"],
            "backend": bodies["compiler"]["backend"],
            "producer": bodies["compiler"].get("producer"),
            "core_schemas": backend["core_schemas"], "worker_owner": "hosted-python",
            "whole_worker_self_hosted": backend.get("whole_worker_self_hosted", False)},
        "backend": {"profile": profiles["backend"], "manifest": profile_artifacts["backend"],
            "target": bodies["target"]["triple"],
            "output_kinds": backend.get("output_kinds", registry["build_profiles"]["native"]["kinds"]),
            "core_schemas": backend["core_schemas"],
            "machine_plan_schemas": bodies["plan"]["supported_schemas"],
            "machine_plan_target": bodies["target"]["triple"]
                if bodies["plan"]["supported_schemas"] else None,
            "universal_refinement_proved": backend["universal_backend_refinement_proved"]},
        "proof": {name: {"profile": profiles[name], "manifest": profile_artifacts[name],
                         "declaration": body} for name, body in declarations.items()},
        "execution": {"selected_profile_permits_target_execution": target_execution_permitted,
            "discovery_executed_target": False, "execution_authority_granted": False,
            "authority": "administrator selection and each operation's original admission gates",
            "whole_native_delivery_qualified": backend.get("whole_native_delivery_qualified", False)},
    })


def language_registry():
    """Read declarations without compiling, solving or granting execution."""
    from .hia_agent_assembly import assembly_language_profile
    from .hia_core_api import build_profiles
    from .hia_machine_plan import LAYOUT_V1, MACHINE_V2, MACHINE_V3, MACHINE_V4, MACHINE_V5
    from .hia_composite_origin import composite_origin_profile
    from .hia_optimization import optimization_profiles
    from .hia_schema import schema_registry
    from .hia_safe_core_discovery import scalar_call_validation_description
    from .hia_module_package import module_package_profile
    tools = mcp_schema_projection()
    grammar = assembly_language_profile()
    import_formats = _import_formats(tools["tools"])
    if set(grammar["accepted_headers"]) != {name for name in import_formats if name.startswith("hia-asm.")}:
        raise RuntimeError("public assembly formats differ from the MCP import contract")
    modules = _module_interface_declaration(import_formats)
    result = _json_value({
        "schema": REGISTRY_SCHEMA, "language": "HIA",
        "grammar": grammar, "versions": schema_registry(),
        "build_profiles": build_profiles(), "module_interfaces": modules,
        "module_packages": module_package_profile(),
        "composite_origins": composite_origin_profile(),
        "optimization_profiles": optimization_profiles(),
        "machine_proof_profiles": [scalar_call_validation_description()],
        "machine_plans": {"separate_from_portable_core": True, "core_changes_implied": False,
            "target": "x86_64-unknown-linux-gnu",
            "schemas": [LAYOUT_V1, MACHINE_V2, MACHINE_V3, MACHINE_V4, MACHINE_V5],
            "selector": "explicit machine_plan build option", "arm_register_plans_supported": False},
        "mcp": {"catalog_schema": tools["catalog_schema"], "catalog_sha256": tools["catalog_sha256"],
            "tool_names": [tool["name"] for tool in tools["tools"]],
            "candidate_import_formats": import_formats,
            "schema_projection": "hepta.hia_language_registry.mcp_schema_projection",
            "transport": tools["transport"]["protocol"],
            "active_profile_selection": "read the issued hia_describe manifest"},
        "authority": {"core_admission": "hepta.hia_program.verify_program",
            "opcode_rules": "hepta.hia_opcodes.OPCODES",
            "target_admission": "the selected build profile's own checks",
            "proof_acceptance": "the explicitly selected checker and its exact subject",
            "registry_grants_admission": False, "registry_grants_execution": False,
            "schema_implies_backend_or_proof_support": False}})
    result["capability_layers"] = _capability_layers(result)
    result["registry_sha256"] = sha256(json.dumps(
        result, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()
    return result


def render_language_reference():
    """Render the same live declaration matrix exposed by CLI and MCP."""
    data = language_registry()
    lines = ["# HIA language and target registry", "",
        "Generated by python tools/generate_hia_language_registry.py. Change the "
        "implementation declarations and regenerate this projection.", "",
        "Each selected checker admits its exact subject. A Core schema version "
        "does not imply backend, proof, installation or execution qualification.", "",
        "The additive capability_layers declaration separates public source syntax, "
        "compiler ownership, target emission and proof domains. The Agent manifest's "
        "selected_capabilities binds those layers to its actual issued profiles. "
        "Read their immutable profile manifests before proposing a build or execution.", "",
        "## Assembly", "", "| Property | Implemented contract |", "| --- | --- |"]
    for key, value in data["grammar"].items():
        encoded = json.dumps(value, ensure_ascii=False, sort_keys=True).replace("|", "\\|")
        lines.append("| " + key + " | " + encoded + " |")
    native = data["capability_layers"]["frontend"]["native_stdio"]
    lines += ["", "## Separate native assembly frontend", "",
        "The public assembly API above remains hosted. The explicit native stdio build "
        "publishes a separate frontend; its presence does not select it in an installed "
        "MCP worker. Its exact source and completed cold receipt must satisfy the builder.", "",
        "| Property | Native stdio declaration |", "| --- | --- |"]
    for key in ("profile", "source_formats", "core_schemas", "parser_owner", "host", "build_api",
                "commands", "frame_magic", "image_count", "selection", "default_mcp_selected",
                "installed_worker_handler", "whole_native_delivery_qualified"):
        encoded = json.dumps(native[key], ensure_ascii=False, sort_keys=True).replace("|", "\\|")
        lines.append("| " + key + " | " + encoded + " |")
    lines += ["", "## Build targets", "",
        "| Backend | Target | Core schemas | Output | Compiler owner |",
        "| --- | --- | --- | --- | --- |"]
    for name, row in data["build_profiles"].items():
        schemas = ", ".join(value.rsplit(".", 1)[-1] for value in row["core_schemas"])
        lines.append("| " + name + " | " + row["target"] + " | " + schemas
                     + " | " + ", ".join(row["kinds"]) + " | " + row["producer"] + " |")
    lines += ["", "Object generation and local-device execution have separate "
        "qualification. ARM objects alone do not establish installation, JNI/Bionic, "
        "GPU/NPU use or recovery.", "", "## Optimization validation", "",
        "| Profile | Core schemas | Scope |", "| --- | --- | --- |"]
    for row in data["optimization_profiles"]:
        schemas = ", ".join(value.rsplit(".", 1)[-1] for value in row["core_schemas"])
        lines.append("| " + row["profile"] + " | " + schemas + " | " + row["scope"] + " |")
    modules = data["module_interfaces"]
    module_import = modules["MCP_import"]
    packages = data["module_packages"]
    lines += ["", "## Module interfaces", "",
        "Explicit interface schema: " + modules["interface_schema"] + ". Workspace: "
        + modules["workspace_schema"] + ".", "",
        "The same native graph resolves imports. Declared parameter/result types, "
        "effects and returned-loan parameter positions are compared with the admitted "
        "linked Core. The wrapper deterministically expands to the existing workspace wire.", "",
        "Targets: " + ", ".join(modules["targets"]) + ". The explicit Core API is "
        "available. The explicitly selected `" + module_import["producer_profile"]
        + "` MCP producer accepts `" + module_import["format"] + "` for compile-only "
        "builds on `" + module_import["target"] + "`, with at most "
        + str(module_import["max_modules"]) + " modules. This availability does not "
        "select the producer or grant target execution. See HIA_MODULE_INTERFACES.md.",
        "", "Module operation object locations: " + modules["object_source_map"]["api"] + ".",
        "Original module locations are structural paths. Assembly spans name generated "
        "canonical text; observed offsets name actual ELF64 ET_REL instruction bytes. "
        "See HIA_MODULE_OBJECT_MAP.md.",
        "", "### Locked local source packages", "",
        "The explicit `" + packages["cli"] + "` entry reads `" + packages["package_schema"]
        + "` and creates or checks `" + packages["lock_schema"] + "`. It accepts "
        + ", ".join(packages["source_formats"]) + " source files, at most "
        + str(packages["max_modules"]) + " modules and "
        + str(packages["max_total_input_bytes"]) + " total input bytes. Every dependency, "
        "relative path and interface is explicit. Exact source bytes and the linked Core "
        "are pinned; the existing native graph and whole-Core admission run again for "
        "each checked build. Filesystem reads remain hosted. There is no network resolution, "
        "automatic dependency selection or package-controlled executable selection. "
        "This package manifest is not a new MCP import format. See HIA_MODULE_PACKAGES.md.",
        "", "Package refusal origins use `" + packages["source_diagnostics"]["origin_schema"]
        + "` through `" + packages["source_diagnostics"]["api"] + "`. Assembly positions "
        "refer to original UTF-8/CRLF source bytes captured by the same parse. Semantic "
        "locations require the actual graph/Core workspace origin; messages are not "
        "interpreted as locations. Core JSON has structural paths without invented text spans.",
        "", "## Composite structural origins", "",
        "The opt-in actual hosted elaborator records complete function, block, operation "
        "and terminator origins, including one-to-many expansions and synthetic helpers. "
        "Original locations are JSON paths. Generated canonical assembly can join these "
        "origins to observed ELF64 ET_REL instruction bytes. Selected native composite "
        "function/outer owners without an origin protocol refuse mapping requests. "
        "See HIA_COMPOSITE_ORIGINS.md.",
        "", "## Agent tools", "",
        "Exact application schemas are generated in HIA_MCP_SCHEMA_PROJECTION.json. "
        "hia_describe exposes the registry as an immutable language resource.", "",
        ", ".join(data["mcp"]["tool_names"]), "", "## Machine plans", "",
        "Portable Core contains no physical-register or layout selection. Explicit "
        "target-bound machine plans are checked separately. Current x86-64 register "
        "plans are not reinterpreted as ARM plans. Explicit machine-plan.v5 removes "
        "redundant stack slots for already validated scalar register assignments; "
        "it does not infer assignments or add an automatic optimizer. Earlier plan "
        "schemas retain their existing stack layout.", ""]
    return "\n".join(lines)
