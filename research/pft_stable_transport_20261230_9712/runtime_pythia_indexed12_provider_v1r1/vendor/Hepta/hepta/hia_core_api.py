"""Standalone Core API with explicit direct or pinned selfhost compilation."""
from .hia_program import verify_program
verify_core = verify_program

COMPLETE_PIPELINE_BACKEND = "complete-pipeline-source-object"
PINNED_BUILD_BACKENDS = ("selfhost", COMPLETE_PIPELINE_BACKEND)

BUILD_BACKENDS = (
    "native", "selfhost", "aarch64-direct",
    "macos-arm64-scalar-object-hosted", "android-arm64-scalar-object-hosted",
    COMPLETE_PIPELINE_BACKEND,
)
BUILD_TARGETS = (
    "x86_64-unknown-linux-gnu", "aarch64-unknown-linux-gnu",
    "arm64-apple-macos13", "aarch64-linux-android",
)
BUILD_TARGET_HELP = (
    "ARM object targets require an explicit ARM backend and the hosted CLI without native helpers"
)
_BUILD_TARGET_BY_BACKEND = {
    "native": BUILD_TARGETS[0],
    "selfhost": BUILD_TARGETS[0],
    "aarch64-direct": BUILD_TARGETS[1],
    "macos-arm64-scalar-object-hosted": BUILD_TARGETS[2],
    "android-arm64-scalar-object-hosted": BUILD_TARGETS[3],
    COMPLETE_PIPELINE_BACKEND: BUILD_TARGETS[0],
}


def build_profiles():
    """Describe actual public build selections without compiling or selecting one.

    The backend keys are accepted by both ``build_core`` and ``hia build``.
    Target, grammar and finite scalar limits come from the existing producers.
    Each call returns detached JSON data. These are implementation descriptors,
    not Core admission, compiler selection, proof or device-execution receipts.
    """
    from . import hia_program_native as native
    from . import hia_program_selfhost as selfhost
    from . import hia_program_aarch64_direct as aarch64
    from . import hia_machine_plan_aarch64 as aarch64_plan
    from .hia_arm64_scalar import macos_arm64_scalar_object_profile
    from .hia_android_arm64_scalar import android_arm64_scalar_object_profile
    from .hia_agent_assembly import CORE_SCHEMAS as ASSEMBLY_SCHEMAS, WIRE_HEADER
    from .hia_schema import COMPOSITE_SCHEMAS

    profiles = {
        "native": {
            "profile": native.PROFILE, "target": native.TARGET,
            "isa": "x86-64", "format": "ELF64", "producer": "hosted-python",
            "core_schemas": sorted(native.CORE_SCHEMAS),
            "composite_schemas": sorted(COMPOSITE_SCHEMAS),
            "opcodes": sorted(native.SUPPORTED_OPCODES),
            "permitted_imports": sorted(native.IMPORTS),
            "kinds": ["object", "shared"], "self_hosted_compiler": False,
            "native_helper_selection": "explicit existing operator selection",
            "external_linker_kinds": ["shared"],
            "shared_link_host": "Linux x86-64 LP64",
            "max_text_bytes": native.MAX_TEXT_BYTES,
            "max_artifact_bytes": native.MAX_ARTIFACT_BYTES,
        },
        "selfhost": {
            "profile": selfhost.PROFILE, "target": selfhost.TARGET,
            "isa": "x86-64", "format": "ELF64", "producer": "hia-native",
            "core_schemas": sorted(selfhost.CORE_SCHEMAS), "composite_schemas": [],
            "kinds": ["object"], "self_hosted_compiler": True,
            "compiler_host": "Linux x86-64 LP64",
            "input_scope": "bounded primitive Core v8/v9 with scalar exports",
            "support_contract": "docs/HIA_SELFHOST_CORE_SUPPORT.json",
            "compiler_families": {
                "classic-v1": {
                    "manifest_schema": selfhost.SCHEMA,
                    "source_files": list(selfhost.SOURCE_FILES),
                    "selection": "explicit operator-pinned manifest",
                },
                selfhost.KEYWORD_FAMILY: {
                    "manifest_schema": selfhost.KEYWORD_SCHEMA,
                    "source_files": list(selfhost.KEYWORD_SOURCE_FILES),
                    "selection": "explicit operator-pinned manifest",
                    "builder_admission": "same-source cold predecessor and completed keyword qualification",
                    "complete_initialized_bundle_required": True,
                    "consumer_replays_qualification": False,
                    "classic_fallback": False,
                },
            },
            "max_source_bytes": selfhost.MAX_SOURCE_BYTES,
            "max_core_wire_bytes": selfhost.MAX_INPUT_BYTES,
            "max_artifact_bytes": selfhost.MAX_OBJECT_BYTES,
            "external_linker_kinds": [],
            "permitted_imports": sorted(selfhost.IMPORTS),
            "required_api_options": ["manifest", "manifest_sha256"],
            "required_cli_options": ["--selfhost-manifest", "--selfhost-manifest-sha256"],
        },
        "aarch64-direct": {
            "profile": aarch64.PROFILE, "target": aarch64.TARGET,
            "isa": "AArch64", "format": "ELF64", "producer": "hosted-python",
            "core_schemas": sorted(aarch64.CORE_SCHEMAS), "composite_schemas": [],
            "opcodes": sorted(aarch64.SUPPORTED_OPCODES),
            "permitted_imports": sorted(aarch64.IMPORTS),
            "kinds": ["object"], "self_hosted_compiler": False,
            "native_helper_selection": "rejected", "external_linker_kinds": [],
            "max_text_bytes": aarch64.MAX_TEXT_BYTES,
            "max_artifact_bytes": aarch64.MAX_ARTIFACT_BYTES,
            "machine_plan": {
                "schemas": [aarch64_plan.SCHEMA], "api_option": "machine_plan",
                "cli_option": None, "default": None, "scope": "layout only",
                "function_alignment": sorted(aarch64_plan.ALIGNMENTS),
                "max_plan_bytes": aarch64_plan.MAX_PLAN_BYTES,
                "complete_function_and_block_permutations": True,
                "register_assignment": False,
                "position_scope": "primitive function/block text-section offsets",
            },
        },
    }
    for backend, producer in (
            ("macos-arm64-scalar-object-hosted", macos_arm64_scalar_object_profile),
            ("android-arm64-scalar-object-hosted", android_arm64_scalar_object_profile)):
        declared = producer()
        profiles[backend] = {
            key: declared[key] for key in (
                "profile", "target", "format", "producer", "core_schemas", "scalar_types",
                "opcodes", "functions", "blocks", "results", "effects",
                "max_parameters", "max_operations")
        }
        profiles[backend].update({
            "isa": "AArch64", "composite_schemas": [], "kinds": ["object"],
            "self_hosted_compiler": False, "native_helper_selection": "rejected",
            "external_linker_kinds": [],
            "permitted_imports": [],
        })
    from . import hia_complete_pipeline_source as complete
    profiles[COMPLETE_PIPELINE_BACKEND] = {
        "profile": complete.PROFILE, "target": complete.TARGET,
        "isa": "x86-64", "format": "ELF64", "producer": "hia-native-complete-pipeline",
        "core_schemas": [complete.SCHEMA_V8], "composite_schemas": [],
        "kinds": ["object"], "self_hosted_compiler": True,
        "compiler_host": "Linux x86-64 LP64",
        "input_scope": "primitive Core v8; closed workspace; preserved private functions",
        "support_contract": "docs/HIA_SELFHOST_CORE_SUPPORT.json",
        "source_contract": "docs/HIA_COMPLETE_PIPELINE_SOURCE_OBJECT_V1.md",
        "selection": "explicit operator-pinned complete pipeline manifest",
        "source_export_only": True,
        "source_root": "the exact source export containing the loaded hepta package",
        "output_contract": "new directory containing core.o and workspace.receipt.json",
        "receipt_schema": "hepta.hia.core-workspace-pipeline-compilation.v1",
        "max_timeout_seconds": complete.MAX_SECONDS,
        "max_workspace_bytes": complete.MAX_BYTES,
        "max_scalar_exports": 128, "max_export_parameters": 16,
        "permitted_imports": sorted(complete.IMPORTS),
        "native_helper_selection": "rejected",
        "external_linker_kinds": [],
        "required_api_options": ["manifest", "manifest_sha256"],
        "required_cli_options": ["--selfhost-manifest", "--selfhost-manifest-sha256"],
        "mcp_producer_available": False, "installed_worker_qualified": False,
        "generated_object_executed": False,
    }
    for backend in BUILD_BACKENDS:
        row = profiles[backend]
        # A stale metadata mapping must never silently advertise another target.
        if row["target"] != _BUILD_TARGET_BY_BACKEND[backend]:
            raise RuntimeError("build target descriptor differs from dispatch: " + backend)
        row.update({
            "backend": backend, "api_entry": "hepta.hia_core_api.build_core",
            "assembly_header": WIRE_HEADER,
            "assembly_core_schemas": sorted(set(row["core_schemas"]) & ASSEMBLY_SCHEMAS),
            "cli_arguments": ["--backend", backend, "--target", row["target"],
                              "--kind", "object"],
            "cli_kinds": ["object"], "default_kind": "object",
            "default_selected": backend == "native", "target_selects_backend": False,
            "hosted_admission_and_publication": True,
            "direct_machine_code": True, "llvm_codegen_used": False,
            "external_assembler_used": False, "fallback_used": False,
            "whole_language_self_hosted": False, "native_execution_qualified": False,
            "backend_refinement_proved": False, "whole_native_delivery_qualified": False,
        })
        row.setdefault("required_api_options", [])
        row.setdefault("required_cli_options", [])
    return profiles


def execute_core(program, function, arguments, **limits):
    from .hia_program_runtime import execute_program
    return execute_program(verify_core(program), function, arguments, **limits)


def _require_encoding_isolation():
    """The ordinary CLI parser may be native. Other producer selections may not mix."""
    import os
    from . import hia_native_helpers as helpers
    from .hia_byte_wrapper_selection import active_byte_wrapper
    from .hia_compiler_producer import selected_compiler_producer
    from .hia_complete_pipeline_producer import selected_complete_pipeline_producer
    from .hia_core_emitter_selection import active_core_emitter
    from .hia_core_lowering_selection import active_core_lowering
    from .hia_hosted_scalar_producer import selected_hosted_scalar_producer
    from .hia_machine_object_selection import active_machine_object
    from .hia_machine_plan import _selected_owner as selected_plan
    from .hia_scalar_call_execution_scope import selected_scalar_call_execution
    from .hia_typed_workspace_producer import selected_typed_workspace_producer

    if (helpers._SCOPE_OWNER is not None or any(
            key.startswith("HEPTA_HIA_") and key.endswith("_MANIFEST")
            and key != "HEPTA_HIA_CLI_MANIFEST" for key in os.environ)
            or any(selected() is not None for selected in (
                selected_compiler_producer, selected_hosted_scalar_producer,
                selected_typed_workspace_producer, selected_complete_pipeline_producer,
                selected_scalar_call_execution, selected_plan, active_core_lowering,
                active_core_emitter, active_byte_wrapper, active_machine_object))):
        raise ValueError("pinned encoding requires an otherwise unselected direct build")


def _build_pinned_object(program, output, target, manifest, pin):
    """Recheck the encoder inputs on both sides of the public hard link."""
    from hashlib import sha256
    import os
    from pathlib import Path
    import tempfile
    from .artifact_publication import publish_verified, verify_published, withdraw_own_link
    from .hia_machine_encoding_native import CheckedMachineEncoding
    from .hia_machine_x64 import _checked_encoding_scope, _selected_owner
    from .hia_program_native import _implementation_hash, _read_artifact, build_program_machine

    selection = CheckedMachineEncoding(manifest, pin)
    destination = Path(os.path.abspath(output))
    if destination.exists() or destination.is_symlink() or not destination.parent.is_dir():
        raise ValueError("a new output path in an existing directory is required")
    with _checked_encoding_scope(selection.owner), tempfile.TemporaryDirectory(
            prefix=".hia-encoding-", dir=destination.parent) as directory:
        # Keep the ordinary backend's independent re-emission, inspection and
        # publication checks intact. Its private output is our staging file.
        stage = Path(directory) / "program.o"
        result = build_program_machine(verify_core(program), stage, kind="object", target=target)
        data = _read_artifact(stage)
        if (sha256(data).hexdigest() != result["object_sha256"]
                or result["artifact_sha256"] != result["object_sha256"]
                or not selection.owner.calls):
            raise ValueError("pinned encoder object identity or invocation missing")

        def recheck():
            _require_encoding_isolation()
            if (_selected_owner() is not selection.owner
                    or _implementation_hash() != result["implementation_sha256"]):
                raise ValueError("pinned encoder implementation changed")
            selection.check()

        recheck()
        publish_verified(stage, destination, data)
        try:
            recheck()
            verify_published(stage, destination, data)
        except BaseException:
            withdraw_own_link(stage, destination)
            raise
    return {**result, "output": str(destination), "machine_encoding": dict(selection.identity),
            "encoding_calls": dict(selection.owner.calls)}


def _validate_build_selection(*, backend="native", kind="object", linker=None,
                              manifest=None, manifest_sha256=None,
                              encoding_manifest=None, encoding_manifest_sha256=None, **options):
    """Reject unsupported selection before Core admission or input/output effects.

    An omitted API target keeps that explicit backend's default. A supplied
    target never selects another backend. CLI callers supply their parsed
    target, including the CLI's unchanged x86-64 default.
    """
    if type(backend) is not str or backend not in _BUILD_TARGET_BY_BACKEND:
        raise ValueError("explicit native, selfhost, aarch64-direct, "
                         "macos-arm64-scalar-object-hosted, android-arm64-scalar-object-hosted "
                         "or complete-pipeline-source-object backend required")
    target = options.get("target", _BUILD_TARGET_BY_BACKEND[backend])
    if encoding_manifest is not None or encoding_manifest_sha256 is not None:
        from .hia_native_helpers import _digest, _path
        if (backend != "native" or kind != "object" or linker not in (None, "cc")
                or set(options) - {"target"}):
            raise ValueError("pinned encoding supports only ordinary native x86-64 objects")
        if not _digest(encoding_manifest_sha256):
            raise ValueError("an exact machine encoding manifest SHA256 is required")
        _path(encoding_manifest)
        _require_encoding_isolation()
    if backend == COMPLETE_PIPELINE_BACKEND:
        if manifest is None or manifest_sha256 is None:
            raise ValueError("complete-pipeline-source-object requires manifest and manifest_sha256")
        if (type(target) is not str or target != _BUILD_TARGET_BY_BACKEND[backend]
                or kind != "object" or linker is not None
                or options.get("machine_plan") is not None
                or type(options.get("foreign_buffer_exports", ())) not in (tuple, list)
                or options.get("foreign_buffer_exports", ())):
            raise ValueError("complete-pipeline-source-object supports canonical x86-64 ELF objects only")
        unsupported = set(options) - {"target", "timeout_seconds", "machine_plan", "foreign_buffer_exports"}
        if unsupported:
            raise ValueError("complete-pipeline-source-object does not accept build options: "
                             + ", ".join(sorted(unsupported)))
        import math
        timeout = options.get("timeout_seconds", 20)
        if (type(timeout) not in (int, float) or not 0 < timeout <= 20
                or not math.isfinite(timeout)):
            raise ValueError("complete pipeline timeout must be finite and in (0,20] seconds")
        from .hia_complete_pipeline_source import _digest, _unselected
        if not _digest(manifest_sha256):
            raise ValueError("complete pipeline requires a lowercase operator manifest SHA256")
        _unselected()
        return target
    if backend == "selfhost":
        if manifest is None or manifest_sha256 is None:
            raise ValueError("selfhost requires manifest and manifest_sha256")
        if linker is not None:
            raise ValueError("selfhost does not accept an external linker")
        if (type(target) is not str or target != _BUILD_TARGET_BY_BACKEND[backend]
                or kind != "object" or options.get("machine_plan") is not None
                or options.get("foreign_buffer_exports", ())):
            from .hia_program_selfhost import SelfhostBuildRejected
            raise SelfhostBuildRejected("E_HIA_SELFHOST_PROFILE",
                                        "selfhost supports canonical scalar ELF objects only")
        return target
    if manifest is not None or manifest_sha256 is not None:
        raise ValueError("compiler manifest options require a pinned native compiler backend")
    if type(target) is not str or target != _BUILD_TARGET_BY_BACKEND[backend]:
        raise ValueError("the selected backend requires target "
                         + _BUILD_TARGET_BY_BACKEND[backend])
    if backend == "aarch64-direct":
        if kind != "object" or linker is not None:
            raise ValueError("aarch64-direct accepts object emission without a linker")
        unsupported = set(options) - {"target", "foreign_buffer_exports", "machine_plan"}
        if unsupported:
            raise ValueError("aarch64-direct does not accept build options: "
                             + ", ".join(sorted(unsupported)))
        from .hia_program_aarch64_direct import _reject_native_helper_selections
        _reject_native_helper_selections()
    elif backend in {"macos-arm64-scalar-object-hosted", "android-arm64-scalar-object-hosted"}:
        if kind != "object" or linker is not None:
            raise ValueError("hosted arm64 scalar routes accept object emission without a linker")
        unsupported = set(options) - {"target"}
        if unsupported:
            raise ValueError("hosted ARM scalar targets do not accept build options: "
                             + ", ".join(sorted(unsupported)))
        if backend == "macos-arm64-scalar-object-hosted":
            from .hia_arm64_scalar import _require_hosted_selection
            _require_hosted_selection()
        else:
            from .hia_android_arm64_scalar import _require_hosted_selection, _shared
            _shared(_require_hosted_selection)
    return target


def build_core(program, output, *, backend="native", kind="object", linker=None,
               manifest=None, manifest_sha256=None,
               encoding_manifest=None, encoding_manifest_sha256=None, **options):
    """Build using the explicitly selected backend, without target-based fallback.

    Native x86-64 retains its direct backend and defaults shared linkage to ld.
    An absolute encoding_manifest string and matching encoding_manifest_sha256
    opt ordinary native objects into one pinned HIA instruction byte encoder.
    Selfhost requires a pinned compiler and keeps its bounded x86-64 ELF object
    profile. The wider Linux AArch64 producer and both finite scalar platform
    producers remain separate, explicitly selected hosted object backends. The
    complete pipeline source backend requires a new output directory and keeps
    its original full workspace receipt, source identity and twenty-second cap.
    """
    if backend == COMPLETE_PIPELINE_BACKEND:
        # The ordinary build entry owns one deadline, including lazy imports and
        # selection. The source producer retains its own custody and receipt.
        import time
        started = time.monotonic()
        target = _validate_build_selection(
            backend=backend, kind=kind, linker=linker, manifest=manifest,
            manifest_sha256=manifest_sha256, encoding_manifest=encoding_manifest,
            encoding_manifest_sha256=encoding_manifest_sha256, **options)
        from pathlib import Path
        from .hia_complete_pipeline_source import PROFILE, _build_core_pipeline_object
        object_path = _build_core_pipeline_object(
            program, output, source_root=Path(__file__).absolute().parents[1],
            manifest=manifest, manifest_sha256=manifest_sha256,
            deadline=started + options.get("timeout_seconds", 20),
            target=target, kind=kind, linker=linker,
            machine_plan=options.get("machine_plan"),
            foreign_buffer_exports=options.get("foreign_buffer_exports", ()))
        return {
            "schema": "hepta.hia.core.pipeline-source-build.v1",
            "ok": True, "status": "NATIVE_LINKED_CORE_COMPILED",
            "backend": backend, "profile": PROFILE, "target": target, "kind": kind,
            "output": str(object_path),
            "receipt": str(object_path.parent / "workspace.receipt.json"),
            "receipt_schema": "hepta.hia.core-workspace-pipeline-compilation.v1",
            "source_export_only": True, "generated_object_executed": False,
            "Agent_MCP_integrated": False, "installed_worker_qualified": False,
            "backend_refinement_proved": False, "whole_native_delivery_qualified": False,
        }
    target = _validate_build_selection(
        backend=backend, kind=kind, linker=linker, manifest=manifest,
        manifest_sha256=manifest_sha256, encoding_manifest=encoding_manifest,
        encoding_manifest_sha256=encoding_manifest_sha256, **options)
    if encoding_manifest is not None:
        return _build_pinned_object(program, output, target, encoding_manifest, encoding_manifest_sha256)
    if backend == "selfhost":
        from .hia_program_selfhost import build_program_selfhost
        return build_program_selfhost(program, output, manifest=manifest,
                                      manifest_sha256=manifest_sha256,
                                      kind=kind, **options)
    if backend == "aarch64-direct":
        from .hia_program_aarch64_direct import build_program_aarch64_direct
        return build_program_aarch64_direct(program, output, kind=kind, **options)
    if backend == "macos-arm64-scalar-object-hosted":
        from .hia_arm64_scalar import build_macos_arm64_scalar_object
        return build_macos_arm64_scalar_object(program, output, **options)
    if backend == "android-arm64-scalar-object-hosted":
        from .hia_android_arm64_scalar import build_android_arm64_scalar_object
        return build_android_arm64_scalar_object(program, output, **options)
    from .hia_program_native import build_program_machine
    return build_program_machine(verify_core(program), output, kind=kind,
                                 linker="ld" if linker is None else linker,
                                 **options)



def build_core_pipeline_object(program, output_directory, *, source_root, manifest,
                               manifest_sha256, timeout_seconds=20,
                               target="x86_64-unknown-linux-gnu", kind="object",
                               linker=None, machine_plan=None, foreign_buffer_exports=()):
    """Explicit source-export primitive-v8 object build with full workspace receipt.

    output_directory must be new; success retains core.o and the complete
    workspace.receipt.json. The ordinary build entry selects this same producer
    with complete-pipeline-source-object. No Agent/installed Worker selection or
    generated-object execution is added. The operator pins an existing complete
    pipeline build.json; this call never builds or repairs a compiler.
    """
    import time
    started = time.monotonic()
    import math
    if (type(timeout_seconds) not in (int, float) or not 0 < timeout_seconds <= 20
            or not math.isfinite(timeout_seconds)):
        raise ValueError("complete pipeline timeout must be finite and in (0,20] seconds")
    deadline = started + timeout_seconds
    # Import time is charged to the same public-call deadline.
    from .hia_complete_pipeline_source import _build_core_pipeline_object
    return _build_core_pipeline_object(
        program, output_directory, source_root=source_root, manifest=manifest,
        manifest_sha256=manifest_sha256, deadline=deadline, target=target, kind=kind,
        linker=linker, machine_plan=machine_plan, foreign_buffer_exports=foreign_buffer_exports)


def build_scalar_record_pipeline_object(program, output_directory, *, source_root,
                                        manifest, manifest_sha256, timeout_seconds=20,
                                        target="x86_64-unknown-linux-gnu", kind="object"):
    """Explicit native record lowering followed by the unchanged primitive pipeline.

    Accepts original composite-v4 JSON in the documented scalar-record subset.
    The independently pinned operator bundle must include all native owners
    and the same-cold primitive pipeline. No default profile, CLI, installed or
    Agent selection changes. Success creates an object and its complete receipt;
    it does not execute that object or prove compiler/machine refinement.
    """
    import time
    started = time.monotonic()
    import math
    if (type(timeout_seconds) not in (int, float) or not 0 < timeout_seconds <= 20
            or not math.isfinite(timeout_seconds)):
        raise ValueError("scalar record pipeline timeout must be finite and in (0,20] seconds")
    deadline = started + timeout_seconds
    from .hia_scalar_record_pipeline_source import _build_scalar_record_pipeline_object
    return _build_scalar_record_pipeline_object(program, output_directory,
        source_root=source_root, manifest=manifest, manifest_sha256=manifest_sha256,
        deadline=deadline, target=target, kind=kind)




def build_optimized_core_direct(base, candidate, output, **options):
    """Prove Core equivalence and bind an explicit direct x86-64 object/shared build."""
    from .hia_optimization import build_optimized_direct
    return build_optimized_direct(base, candidate, output, **options)


def describe_module_interface(program, *, exports, targets):
    """Describe module-visible signatures of a closed admitted primitive Core."""
    from .hia_module_interface import describe_module_interface as describe
    return describe(program, exports=exports, targets=targets)


def verify_composite_with_origin(program):
    """Admit an observed composite elaboration and return its structural sidecar."""
    from .hia_composite_origin import verify_composite_with_origin as verify
    return verify(program)


def validate_composite_origin(program, origin):
    """Re-elaborate and re-admit before accepting supplied origin metadata."""
    from .hia_composite_origin import validate_composite_origin as validate
    return validate(program, origin)


def emit_composite_machine_with_map(program, *, target="x86_64-unknown-linux-gnu", machine_plan=None):
    """Observe exact object ranges for the actual mapped composite expansion."""
    from .hia_composite_source_map import emit_composite_machine_with_map as emit
    return emit(program, target=target, machine_plan=machine_plan)


def locate_composite_object_instruction(program, object_bytes, source_path, *,
                                       target="x86_64-unknown-linux-gnu", machine_plan=None):
    """Re-emit before returning all ranges for one original operation occurrence."""
    from .hia_composite_source_map import locate_composite_object_instruction as locate
    return locate(program, object_bytes, source_path, target=target, machine_plan=machine_plan)


def emit_composite_module_workspace_machine_with_map(
        workspace, *, composite_sources, native, target, machine_plan=None):
    """Join explicit closed composite origins to one actual linked object."""
    from .hia_composite_module_source_map import emit_composite_module_workspace_machine_with_map as emit
    return emit(workspace, composite_sources=composite_sources, native=native,
                target=target, machine_plan=machine_plan)


def locate_composite_module_object_instruction(
        workspace, object_bytes, module_index, source_path, *,
        composite_sources, native, target, machine_plan=None):
    """Rebuild before locating an original composite operation in its module."""
    from .hia_composite_module_source_map import locate_composite_module_object_instruction as locate
    return locate(workspace, object_bytes, module_index, source_path,
                  composite_sources=composite_sources, native=native,
                  target=target, machine_plan=machine_plan)


def validate_module_interface(program, interface):
    """Check a closed module contract against its actual admitted Core bodies."""
    from .hia_module_interface import validate_module_interface as validate
    return validate(program, interface)


def adapt_workspace_interfaces(workspace, *, native, target):
    """Explicitly infer versioned interfaces through the existing native graph."""
    from .hia_module_interface import adapt_workspace_interfaces as adapt
    return adapt(workspace, native=native, target=target)


def link_module_workspace(workspace, *, native, target, include_provenance=False):
    """Link admitted Core, optionally retaining the same materialization's structural origins."""
    from .hia_module_interface import link_module_workspace as link
    return link(workspace, native=native, target=target, include_provenance=include_provenance)


def build_module_workspace(workspace, output, *, native, target, **options):
    """Build the exact interface-checked linked Core with the direct backend."""
    from .hia_module_interface import build_module_workspace as build
    return build(workspace, output, native=native, target=target, **options)


def create_module_package_lock(directory, package_path, *, native, target):
    """Capture exact declared module files and interfaces in an explicit lock."""
    from .hia_module_package import create_module_package_lock as create
    return create(directory, package_path, native=native, target=target)


def link_locked_module_package(directory, lock, *, native, target, include_provenance=False):
    """Recheck locked inputs and admit the complete linked Core before use."""
    from .hia_module_package import link_locked_module_package as link
    return link(directory, lock, native=native, target=target,
                include_provenance=include_provenance)


def build_locked_module_package(directory, lock, output, *, native, target, **options):
    """Build the locked package through its independently selected graph owner."""
    from .hia_module_package import build_locked_module_package as build
    return build(directory, lock, output, native=native, target=target, **options)
