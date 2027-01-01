"""Explicit standalone HIA input routes, with no source or migration adapter."""
from .hia_program import verify_program
from .hia_schema import PRIMITIVE_SCHEMAS, schema_registry

class RouteRejected(ValueError):
    pass

def route_inventory():
    from .hia_optimization import optimization_profiles
    from .hia_agent_assembly import assembly_language_profile
    from .hia_language_registry import assembly_input_formats
    # Discovery is a detached description, never admission or a proof receipt.
    # Core schema support and proof support have different domains. Removing a
    # source frontend must not erase the v8/v9 admission / v1-v7 proof boundary.
    versions = schema_registry()
    versions.pop("legacy_nominal", None)
    versions["admitted_primitive_schemas"] = sorted(
        PRIMITIVE_SCHEMAS, key=lambda value: int(value.rsplit("v", 1)[1]))
    latest = versions["latest_core_schema"].rsplit(".", 1)[-1]
    assembly_schemas = assembly_language_profile()["core_schemas"]
    assembly_input = (" / ".join(assembly_input_formats()) + " explicit primitive "
                      + "/".join(schema.rsplit(".", 1)[-1] for schema in assembly_schemas))
    inventory = {"schema":"hepta.hia.routes.v2", "inputs":[
                {"route":"standalone-hia", "input":"primitive v1-" + latest + " / composite v1-v4",
                 "adapter":"hepta.hia_program.verify_program", "admission":"supported",
                 "origin_required":False},
                {"route":"agent-assembly", "input":assembly_input,
                 "adapter":"hepta.hia_agent_assembly.assemble_program", "admission":"supported",
                 "origin_required":False, "implicit_schema_guessing":False}],
            "versions":versions,
            "optimization_profiles":[
                {"checker":"hepta.hia_translation_validation.validate_translation",
                 "scope":"primitive v1-v7; selected public scalar function; acyclic values and first traps",
                 "selection":"explicit hosted API, not an installed CLI action",
                 "success":"proved", "other_outcomes":["disproved","unknown"],
                 "resource_or_call_rewrites":False, "receipt_grants_admission":False, "v8_qualified":False},
                *optimization_profiles()],
            "authority":"hepta.hia_program.verify_program", "implicit_fallback_allowed":False,
            "backends":[
                {"backend":"direct-machine","entry":"hepta.hia_program_native.build_program_machine",
                 "same_standalone_core":True,"selection":"hia build; fixed native machine backend or direct API",
                 "llvm_ir_used":False,"assembler_used":False,"fallback_used":False},
                {"backend":"selfhost","entry":"hepta.hia_program_selfhost.build_program_selfhost",
                 "same_standalone_core":True,
                 "selection":"hia build --backend selfhost or explicit Core API; compiler manifest and SHA256 required",
                 "profile":"hepta.hia.program.selfhost-elf-linux-x86_64.v1",
                 "target":"x86_64-unknown-linux-gnu","kinds":["object"],
                 "input":"bounded primitive Core v8/v9 with scalar exports",
                 "required_options":["manifest","manifest_sha256"],
                 "hosted_admission_and_publication":True,
                 "whole_language_self_hosted":False,"whole_native_delivery_qualified":False,
                 "llvm_ir_used":False,"assembler_used":False,
                 "external_linker_used":False,"fallback_used":False},
                {"backend":"aarch64-direct",
                 "entry":"hepta.hia_program_aarch64_direct.build_program_aarch64_direct",
                 "same_standalone_core":True,
                 "selection":"hia build --backend aarch64-direct or explicit hosted Core API",
                 "profile":"hepta.hia.program.direct-linux-aarch64-main-reference.v1",
                 "target":"aarch64-unknown-linux-gnu","kinds":["object"],"format":"ELF64",
                 "input":"explicit primitive v1-v9; scalar, control-flow, byte resources and bounded u64 LE/BE memory",
                 "producer":"hosted-python","hosted_admission_and_publication":True,
                 "self_hosted":False,"mcp_producer_available":False,
                 "native_execution_established":False,"whole_native_delivery_qualified":False,
                 "backend_refinement_proved":False,"llvm_ir_used":False,"assembler_used":False,
                 "external_linker_used":False,"fallback_used":False},
                {"backend":"macos-arm64-scalar-object-hosted",
                 "entry":"hepta.hia_arm64_scalar.build_macos_arm64_scalar_object",
                 "same_standalone_core":True,
                 "selection":"explicit hosted Core API or matching hia build backend; separate administrator-selected Agent adapter for MCP",
                 "profile":"hepta.hia.program.macos-arm64-scalar-object-hosted.v1",
                 "target":"arm64-apple-macos13","kinds":["object"],
                 "input":"primitive v8; one block/function; u8/u32/u64 const and wrapping add/sub/mul",
                 "max_parameters":6,"max_operations":64,"producer":"hosted-python",
                 "hosted_admission_and_publication":True,"self_hosted":False,
                 "mcp_producer_available":True,
                 "mcp_selection":"administrator --hosted-scalar-object-profile",
                 "mcp_default_selected":False,"mcp_evaluate_adopt_supported":False,
                 "backend_refinement_proved":False,
                 "native_execution_established":False,"whole_native_delivery_qualified":False,
                 "llvm_ir_used":False,"assembler_used":False,
                 "external_linker_used":False,"fallback_used":False},
                {"backend":"android-arm64-scalar-object-hosted",
                 "entry":"hepta.hia_android_arm64_scalar.build_android_arm64_scalar_object",
                 "same_standalone_core":True,
                 "selection":"explicit hosted Core API or matching hia build backend; separate administrator-selected Agent adapter for MCP",
                 "profile":"hepta.hia.program.android-arm64-scalar-object-hosted.v1",
                 "target":"aarch64-linux-android","kinds":["object"],"format":"ELF64",
                 "input":"primitive v8; one block/function; u8/u32/u64 const and wrapping add/sub/mul",
                 "max_parameters":6,"max_operations":64,"producer":"hosted-python",
                 "hosted_admission_and_publication":True,"self_hosted":False,
                 "mcp_producer_available":True,
                 "mcp_selection":"administrator --hosted-scalar-object-profile",
                 "mcp_default_selected":False,"mcp_evaluate_adopt_supported":False,
                 "backend_refinement_proved":False,
                 "native_execution_established":False,"whole_native_delivery_qualified":False,
                 "bionic_jni_or_app_delivery_qualified":False,
                 "llvm_ir_used":False,"assembler_used":False,
                 "external_linker_used":False,"fallback_used":False},
                {"backend":"complete-pipeline-source-object",
                 "entry":"hepta.hia_core_api.build_core",
                 "same_standalone_core":True,
                 "selection":"explicit hosted source-export API or hia build; complete pipeline manifest and SHA256 required",
                 "input":"primitive Core v8; closed workspace; scalar exports",
                 "required_options":["manifest","manifest_sha256"],
                 "output_contract":"new directory containing core.o and workspace.receipt.json",
                 "source_export_only":True,"hosted_admission_and_publication":True,
                 "mcp_producer_available":False,"installed_worker_qualified":False,
                 "generated_object_executed":False,"backend_refinement_proved":False,
                 "whole_native_delivery_qualified":False,"llvm_ir_used":False,
                 "assembler_used":False,"external_linker_used":False,"fallback_used":False},
                {"backend":"direct-llvm","entry":"hepta.hia_program_llvm.build_program_native",
                 "same_standalone_core":True,"selection":"explicit reference/research tool only",
                 "agent_entry_allowed":False,"fallback_used":False},
                {"backend":"interpreter","entry":"hepta.hia_program_runtime.execute_program",
                 "same_standalone_core":True,"selection":"explicit reference/research tool only",
                 "agent_entry_allowed":False,"fallback_used":False}] }
    from .hia_core_api import build_profiles
    profiles = build_profiles()
    for route in inventory["backends"]:
        # Preserve the historical route name while publishing the exact public
        # API/CLI selector. Research routes are not public build selections.
        backend = "native" if route["backend"] == "direct-machine" else route["backend"]
        if backend in profiles:
            route["build_backend"] = backend
            route["build_profile"] = profiles[backend]
            route["target"] = profiles[backend]["target"]
            route["kinds"] = list(profiles[backend]["kinds"])
    return inventory

def admit_route(route, payload, **context):
    if context:raise RouteRejected("E_HIA_ROUTE_CONTEXT: standalone inputs accept no source override")
    if route=="agent-assembly":
        from .hia_agent_assembly import assemble_program
        return verify_program(assemble_program(payload))
    if route=="standalone-hia":
        return verify_program(payload)
    raise RouteRejected("E_HIA_ROUTE_UNSUPPORTED: "+str(route))

def execute_route(route, payload, function, arguments, *, backend="interpreter", **limits):
    if backend!="interpreter":
        raise RouteRejected("E_HIA_ROUTE_BACKEND: no implicit fallback")
    from .hia_program_runtime import execute_program
    return execute_program(admit_route(route,payload),function,arguments,**limits)
