"""Pinned one-request worker used by hepta-runtime's existing process owner.

The stdio envelope is not MCP. The Rust adapter owns MCP negotiation, caller
authorization, durable job identity, cancellation and terminal-report checks.
All executable/path/profile options below are administrator configuration.
"""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
import os
import sys
import uuid

from .hia_agent_contract import VERSION, installation_manifest
from .hia_macos_scalar_profile import MODE as MACOS_SCALAR_MODE
from .hia_agent_store import AgentRejected, canonical_digest, decode_data, keys, wire
from .hia_current_module_sources import (
    LEGACY_MODULE_WORKER_PROFILE, current_module_profile, module_worker_profiles,
)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--installation-manifest", action="store_true")
    parser.add_argument("--state-root")
    parser.add_argument("--artifact-root", action="append", default=[])
    parser.add_argument("--request-json-stdin", action="store_true")
    parser.add_argument("--hia-evaluate-window-v1", action="store_true")
    parser.add_argument("--expected-worker-sha256")
    parser.add_argument("--expected-backend-sha256")
    parser.add_argument("--expected-catalog-sha256")
    parser.add_argument("--native-helpers-manifest")
    parser.add_argument("--expected-native-helpers-sha256")
    parser.add_argument("--selfhost-compiler-manifest")
    parser.add_argument("--selfhost-compiler-sha256")
    parser.add_argument("--selfhost-module-profile",
                        choices=module_worker_profiles())
    parser.add_argument("--selfhost-delivery-profile")
    parser.add_argument("--selfhost-execution-profile")
    from .hia_scalar_call_execution_scope import PROFILE as SCALAR_CALL_EXECUTION, scalar_call_execution_scope
    parser.add_argument("--scalar-call-execution-profile", choices=(SCALAR_CALL_EXECUTION,))
    from .hia_language_registry import ordinary_execution_modes
    parser.add_argument("--execution-mode", choices=tuple(row["execution_mode"] for row in ordinary_execution_modes()))
    parser.add_argument("--linux-owned-owner")
    parser.add_argument("--linux-owned-namespace")
    parser.add_argument("--linux-owned-binding-sha256")
    parser.add_argument("--linux-owned-access", choices=("observe_only", "mutate"))
    parser.add_argument("--macos-clang")
    parser.add_argument("--macos-sdk")
    parser.add_argument("--scalar-call-encoding-manifest")
    parser.add_argument("--scalar-call-encoding-manifest-sha256")
    from .hia_hosted_scalar_producer import (
        PROFILES, PROOF_PROFILE, NATIVE_OWNER_PROFILE, CORE_NATIVE_OWNER_PROFILE,
        JSON_CORE_NATIVE_OWNER_PROFILE, JSON_CORE_NATIVE_OWNER_PROFILES, CORE_NATIVE_OWNER_PROFILES,
        hosted_scalar_producer_scope,
    )
    parser.add_argument("--hosted-scalar-object-profile", choices=PROFILES)
    parser.add_argument("--hosted-scalar-object-proof-profile", choices=(PROOF_PROFILE,))
    parser.add_argument("--hosted-scalar-object-owner-profile",
                        choices=(NATIVE_OWNER_PROFILE, *CORE_NATIVE_OWNER_PROFILES))
    parser.add_argument("--hosted-scalar-object-lowering-manifest")
    parser.add_argument("--hosted-scalar-object-lowering-manifest-sha256")
    parser.add_argument("--hosted-scalar-object-container-manifest")
    parser.add_argument("--hosted-scalar-object-container-manifest-sha256")
    parser.add_argument("--hosted-scalar-object-core-admission-manifest")
    parser.add_argument("--hosted-scalar-object-core-admission-manifest-sha256")
    parser.add_argument("--hosted-scalar-object-json-decode-manifest")
    parser.add_argument("--hosted-scalar-object-json-decode-manifest-sha256")
    parser.add_argument("--hosted-scalar-object-json-canonical-manifest")
    parser.add_argument("--hosted-scalar-object-json-canonical-manifest-sha256")
    parser.add_argument("--hosted-scalar-object-packet-manifest")
    parser.add_argument("--hosted-scalar-object-packet-manifest-sha256")
    from .hia_typed_workspace_producer import (
        PROFILE as TYPED_WORKSPACE_PROFILE, typed_workspace_producer_scope,
    )
    parser.add_argument("--typed-scalar-workspace-profile", choices=(TYPED_WORKSPACE_PROFILE,))
    parser.add_argument("--typed-scalar-workspace-graph-manifest")
    parser.add_argument("--typed-scalar-workspace-graph-manifest-sha256")
    parser.add_argument("--typed-scalar-workspace-object-manifest")
    parser.add_argument("--typed-scalar-workspace-object-manifest-sha256")
    parser.add_argument("--typed-scalar-workspace-linker-manifest")
    parser.add_argument("--typed-scalar-workspace-linker-manifest-sha256")
    from .hia_complete_pipeline_producer import (
        PROFILE as COMPLETE_PIPELINE_SOURCE_PROFILE, ROOT as COMPLETE_PIPELINE_SOURCE_ROOT,
        complete_pipeline_producer_scope,
    )
    parser.add_argument("--complete-pipeline-source-profile", choices=(COMPLETE_PIPELINE_SOURCE_PROFILE,))
    parser.add_argument("--complete-pipeline-source-root")
    parser.add_argument("--complete-pipeline-source-manifest")
    parser.add_argument("--complete-pipeline-source-manifest-sha256")
    parser.add_argument("--complete-pipeline-source-cold-report")
    parser.add_argument("--complete-pipeline-source-cold-report-sha256")
    args = parser.parse_args(argv)
    from .hia_native_helpers import native_helpers_scope
    from .hia_compiler_producer import compiler_producer_scope
    try:
        module_selected = args.selfhost_module_profile is not None
        owner_fields = (args.hosted_scalar_object_owner_profile,
            args.hosted_scalar_object_lowering_manifest, args.hosted_scalar_object_lowering_manifest_sha256,
            args.hosted_scalar_object_container_manifest, args.hosted_scalar_object_container_manifest_sha256)
        core_fields = (args.hosted_scalar_object_core_admission_manifest,
                       args.hosted_scalar_object_core_admission_manifest_sha256)
        json_fields = (args.hosted_scalar_object_json_decode_manifest,
                       args.hosted_scalar_object_json_decode_manifest_sha256,
                       args.hosted_scalar_object_json_canonical_manifest,
                       args.hosted_scalar_object_json_canonical_manifest_sha256)
        packet_fields = (args.hosted_scalar_object_packet_manifest,
                         args.hosted_scalar_object_packet_manifest_sha256)
        typed_fields = (args.typed_scalar_workspace_profile,
            args.typed_scalar_workspace_graph_manifest,
            args.typed_scalar_workspace_graph_manifest_sha256,
            args.typed_scalar_workspace_object_manifest,
            args.typed_scalar_workspace_object_manifest_sha256,
            args.typed_scalar_workspace_linker_manifest,
            args.typed_scalar_workspace_linker_manifest_sha256)
        pipeline_fields = (args.complete_pipeline_source_profile, args.complete_pipeline_source_root,
            args.complete_pipeline_source_manifest, args.complete_pipeline_source_manifest_sha256,
            args.complete_pipeline_source_cold_report, args.complete_pipeline_source_cold_report_sha256)
        encoding = (args.scalar_call_encoding_manifest, args.scalar_call_encoding_manifest_sha256)
        if any(value is not None for value in encoding):
            if args.scalar_call_execution_profile is None or not all(encoding):
                raise ValueError("checked encoding requires scalar-call execution and both encoding manifest fields")
        from .hia_linux_owned_profile import MODE as LINUX_OWNED_MODE
        owned_fields = (args.linux_owned_owner, args.linux_owned_namespace,
                        args.linux_owned_binding_sha256, args.linux_owned_access)
        if args.execution_mode == LINUX_OWNED_MODE or any(value is not None for value in owned_fields):
            if args.execution_mode != LINUX_OWNED_MODE or not args.state_root or not all(
                    type(value) is str and value for value in owned_fields):
                raise ValueError("Linux owned mode requires its complete fixed operator configuration")
            other = (args.macos_clang, args.macos_sdk,
                args.scalar_call_execution_profile, args.native_helpers_manifest,
                args.expected_native_helpers_sha256, args.selfhost_compiler_manifest,
                args.selfhost_compiler_sha256, args.selfhost_module_profile,
                args.selfhost_delivery_profile, args.selfhost_execution_profile,
                args.hosted_scalar_object_profile, args.hosted_scalar_object_proof_profile
            ) + owner_fields + core_fields + json_fields + packet_fields + typed_fields + pipeline_fields
            if any(value is not None for value in other):
                raise ValueError("Linux owned mode is exclusive with all other producers and helpers")
            from .hia_linux_owned_scope import linux_owned_execution_scope
            with linux_owned_execution_scope(args.execution_mode, owner=args.linux_owned_owner,
                    namespace=args.linux_owned_namespace, binding_sha256=args.linux_owned_binding_sha256,
                    access=args.linux_owned_access, state_root=args.state_root):
                return _reference_run(parser, args)
        if args.execution_mode is not None or args.macos_clang is not None or args.macos_sdk is not None:
            if not all(type(value) is str and value for value in (args.execution_mode, args.macos_clang, args.macos_sdk)):
                raise ValueError("ordinary Mac execution requires explicit mode, clang and SDK")
            other = (args.scalar_call_execution_profile, args.native_helpers_manifest,
                args.expected_native_helpers_sha256, args.selfhost_compiler_manifest,
                args.selfhost_compiler_sha256, args.selfhost_module_profile,
                args.selfhost_delivery_profile, args.selfhost_execution_profile,
                args.hosted_scalar_object_profile, args.hosted_scalar_object_proof_profile
            ) + owner_fields + core_fields + json_fields + packet_fields + typed_fields + pipeline_fields
            if any(value is not None for value in other):
                raise ValueError("ordinary Mac execution is exclusive with all other producers and helpers")
            from .hia_macos_scalar_scope import macos_scalar_execution_scope
            with macos_scalar_execution_scope(args.execution_mode, clang=args.macos_clang, sdk=args.macos_sdk):
                return _reference_run(parser, args)
        if args.scalar_call_execution_profile is not None:
            other = (args.native_helpers_manifest, args.expected_native_helpers_sha256,
                args.selfhost_compiler_manifest, args.selfhost_compiler_sha256, args.selfhost_module_profile,
                args.selfhost_delivery_profile, args.selfhost_execution_profile,
                args.hosted_scalar_object_profile, args.hosted_scalar_object_proof_profile) + owner_fields + core_fields + json_fields + packet_fields + typed_fields + pipeline_fields
            if any(value is not None for value in other):
                raise ValueError("scalar-call execution selection is exclusive with other producers and helpers")
            with scalar_call_execution_scope(args.scalar_call_execution_profile,
                    encoding_manifest=encoding[0], encoding_manifest_sha256=encoding[1]):
                return _reference_run(parser, args)
        if any(value is not None for value in pipeline_fields):
            from pathlib import Path
            if not all(type(value) is str and value for value in pipeline_fields):
                raise ValueError("complete source pipeline requires all six explicit operator fields")
            root = Path(args.complete_pipeline_source_root)
            if (not root.is_absolute() or root != root.resolve(strict=True)
                    or root != COMPLETE_PIPELINE_SOURCE_ROOT or not root.is_dir()):
                raise ValueError("complete pipeline root differs from the actual source export")
            other_selections = (
                args.native_helpers_manifest, args.expected_native_helpers_sha256,
                args.selfhost_compiler_manifest, args.selfhost_compiler_sha256,
                args.selfhost_delivery_profile, args.selfhost_execution_profile,
                args.hosted_scalar_object_profile, args.hosted_scalar_object_proof_profile,
                args.selfhost_module_profile,
            ) + owner_fields + core_fields + json_fields + packet_fields + typed_fields
            if any(value is not None for value in other_selections):
                raise ValueError("complete source pipeline is exclusive with every other producer")
            # CLI fields are operator configuration. Do not erase ambient
            # manifests or enter any legacy helper/producer scope here.
            with complete_pipeline_producer_scope(args.complete_pipeline_source_profile,
                    source_root=args.complete_pipeline_source_root,
                    manifest=args.complete_pipeline_source_manifest,
                    manifest_sha256=args.complete_pipeline_source_manifest_sha256,
                    cold_report=args.complete_pipeline_source_cold_report,
                    cold_report_sha256=args.complete_pipeline_source_cold_report_sha256):
                return _reference_run(parser, args)
        typed_selected = any(value is not None for value in typed_fields)
        if typed_selected:
            if not all(type(value) is str and value for value in typed_fields):
                raise ValueError("typed workspace selection requires all seven operator fields")
            other_selections = (
                args.native_helpers_manifest, args.expected_native_helpers_sha256,
                args.selfhost_compiler_manifest, args.selfhost_compiler_sha256,
                args.selfhost_module_profile,
                args.selfhost_delivery_profile, args.selfhost_execution_profile,
                args.hosted_scalar_object_profile, args.hosted_scalar_object_proof_profile,
            ) + owner_fields + core_fields + json_fields + packet_fields
            if any(value is not None for value in other_selections):
                raise ValueError("typed workspace selection is exclusive with all other producer and helper selections")
        if args.hosted_scalar_object_owner_profile in JSON_CORE_NATIVE_OWNER_PROFILES:
            if not all(type(value) is str and value for value in json_fields + packet_fields):
                raise ValueError("native Core JSON ARM64 v3/v4 requires all six JSON and packet manifest fields")
        elif any(value is not None for value in json_fields + packet_fields):
            raise ValueError("JSON and packet owner fields require the explicit native Core JSON ARM64 v3/v4 profile")
        if args.hosted_scalar_object_owner_profile in CORE_NATIVE_OWNER_PROFILES:
            if not all(type(value) is str and value for value in core_fields):
                raise ValueError("native Core ARM64 v2 requires both Core admission manifest fields")
        elif any(value is not None for value in core_fields):
            raise ValueError("Core admission manifest fields require the explicit native Core ARM64 v2 profile")
        if any(value is not None for value in owner_fields):
            if not all(type(value) is str and value for value in owner_fields):
                raise ValueError("native ARM64 owner selection requires all five operator fields")
            if args.hosted_scalar_object_profile is None:
                raise ValueError("native ARM64 owner selection requires an explicit ARM object producer")
        if args.hosted_scalar_object_proof_profile is not None and args.hosted_scalar_object_profile is None:
            raise ValueError("hosted scalar object proof requires an explicit hosted scalar object producer")
        if args.hosted_scalar_object_profile is not None and any(value is not None for value in (
                args.native_helpers_manifest, args.expected_native_helpers_sha256,
                args.selfhost_compiler_manifest, args.selfhost_compiler_sha256,
                args.selfhost_delivery_profile, args.selfhost_execution_profile)):
            raise ValueError("hosted scalar object selection is exclusive with native helpers and selfhost selections")
        if module_selected:
            if not all(type(value) is str and value for value in (
                    args.selfhost_compiler_manifest, args.selfhost_compiler_sha256)):
                raise ValueError("module compiler selection requires both administrator manifest pins")
            other_selections = (
                args.native_helpers_manifest, args.expected_native_helpers_sha256,
                args.selfhost_delivery_profile, args.selfhost_execution_profile,
                args.hosted_scalar_object_profile, args.hosted_scalar_object_proof_profile,
            ) + owner_fields + core_fields + json_fields + packet_fields + typed_fields
            if any(value is not None for value in other_selections):
                raise ValueError("module compiler selection is exclusive with other producer, helper, delivery and execution selections")
            if args.selfhost_module_profile == LEGACY_MODULE_WORKER_PROFILE:
                from .hia_module_compiler_producer import module_compiler_scope
            else:
                # Import only the implementation named by the closed declaration.
                # The operator selector is never used as a module path.
                from importlib import import_module
                declaration = current_module_profile(args.selfhost_module_profile)
                implementation = import_module("." + declaration["producer_module"], __package__)
                module_compiler_scope = getattr(implementation, declaration["scope_function"])
                if declaration["worker_dispatch"] == "paired-native-core":
                    # The paired manifest owns the internal Core helper scope;
                    # all separately supplied helper selections remain rejected.
                    with module_compiler_scope(
                            args.selfhost_compiler_manifest, args.selfhost_compiler_sha256):
                        return _reference_run(parser, args)
            compiler_scope = module_compiler_scope(
                args.selfhost_compiler_manifest, args.selfhost_compiler_sha256)
        else:
            compiler_scope = compiler_producer_scope(
                args.selfhost_compiler_manifest, args.selfhost_compiler_sha256,
                delivery_profile=args.selfhost_delivery_profile,
                execution_profile=args.selfhost_execution_profile)
        with (native_helpers_scope(args.native_helpers_manifest, args.expected_native_helpers_sha256,
                arm64_object_owner=(owner_fields
                    if args.hosted_scalar_object_owner_profile == NATIVE_OWNER_PROFILE else None),
                core_arm64_object_owner=(owner_fields + core_fields + (
                        json_fields + packet_fields
                        if args.hosted_scalar_object_owner_profile in JSON_CORE_NATIVE_OWNER_PROFILES else ())
                    if args.hosted_scalar_object_owner_profile in CORE_NATIVE_OWNER_PROFILES else None),
                typed_workspace_owner=(typed_fields if typed_selected else None)),
              compiler_scope,
              hosted_scalar_producer_scope(args.hosted_scalar_object_profile,
                  proof_profile=args.hosted_scalar_object_proof_profile,
                  owner_profile=args.hosted_scalar_object_owner_profile,
                  lowering_manifest=args.hosted_scalar_object_lowering_manifest,
                  lowering_manifest_sha256=args.hosted_scalar_object_lowering_manifest_sha256,
                  container_manifest=args.hosted_scalar_object_container_manifest,
                  container_manifest_sha256=args.hosted_scalar_object_container_manifest_sha256,
                  core_admission_manifest=args.hosted_scalar_object_core_admission_manifest,
                  core_admission_manifest_sha256=args.hosted_scalar_object_core_admission_manifest_sha256,
                  json_decode_manifest=args.hosted_scalar_object_json_decode_manifest,
                  json_decode_manifest_sha256=args.hosted_scalar_object_json_decode_manifest_sha256,
                  json_canonical_manifest=args.hosted_scalar_object_json_canonical_manifest,
                  json_canonical_manifest_sha256=args.hosted_scalar_object_json_canonical_manifest_sha256,
                  packet_manifest=args.hosted_scalar_object_packet_manifest,
                  packet_manifest_sha256=args.hosted_scalar_object_packet_manifest_sha256),
              typed_workspace_producer_scope(args.typed_scalar_workspace_profile,
                  graph_manifest=args.typed_scalar_workspace_graph_manifest,
                  graph_manifest_sha256=args.typed_scalar_workspace_graph_manifest_sha256,
                  object_manifest=args.typed_scalar_workspace_object_manifest,
                  object_manifest_sha256=args.typed_scalar_workspace_object_manifest_sha256,
                  linker_manifest=args.typed_scalar_workspace_linker_manifest,
                  linker_manifest_sha256=args.typed_scalar_workspace_linker_manifest_sha256)):
            return _run(parser, args)
    except (ValueError, OSError, TypeError, OverflowError, RecursionError) as exc:
        # No authenticated envelope, or terminal rendering could not complete.
        # A partial report cannot become a correlated success.
        sys.stderr.write(str(exc)[:4096] + "\n")
        return 2


def _run(parser, args):
    selected = os.environ.get('HEPTA_HIA_WORKER_REPORT_MANIFEST')
    if selected:
        if getattr(args, "hia_evaluate_window_v1", False):
            raise AgentRejected("E_HIA_EXECUTION_PROFILE", "evaluation window v1 does not replace a selected report owner", retry_action="stop")
        identities = installation_manifest()
        from .hia_worker_report_native import installed_worker_report
        return installed_worker_report(selected).run(args, parser, identities, sys.modules[__name__])
    return _reference_run(parser, args)


def _reference_run(parser, args):
    identities = installation_manifest(execution_mode=args.execution_mode)
    if args.installation_manifest:
        if args.request_json_stdin:
            parser.error("manifest read and request execution are distinct modes")
        sys.stdout.buffer.write(wire(identities) + b"\n")
        return 0
    if not args.state_root or not args.request_json_stdin:
        parser.error("request execution requires --state-root and --request-json-stdin")
    request = None
    service_entered = False
    evaluation_window = evaluation_progress = None
    try:
        for field in ("worker", "backend", "catalog"):
            expected = getattr(args, "expected_" + field + "_sha256")
            if expected is not None and expected != identities[field + "_sha256"]:
                raise AgentRejected("E_HIA_WORKER_PIN", "administrator source pin differs before execution", retry_action="stop")
        raw = sys.stdin.buffer.read(8 * 1024 * 1024 + 1)
        selected = os.environ.get('HEPTA_HIA_WORKER_REQUEST_MANIFEST')
        if selected:
            from .hia_worker_request_native import installed_worker_request, NativeRequestRejected
            try:
                request = installed_worker_request(selected).admit(raw, identities['catalog_sha256'])
            except NativeRequestRejected as exc:
                request = exc.request
                raise
        else:
            request = decode_data(raw)
            keys(request, ("schema", "tool", "arguments", "request_sha256", "profile_sha256", "catalog_sha256"), label="worker request")
            if request["schema"] != "hia-agent-worker-request-v1":
                raise AgentRejected("E_HIA_WORKER_SCHEMA", "unknown worker envelope")
            for name in ("request_sha256", "profile_sha256", "catalog_sha256"):
                if not canonical_digest(request[name]):
                    raise AgentRejected("E_HIA_WORKER_IDENTITY", "invalid worker digest field")
            digest_input = {key: value for key, value in request.items() if key != "request_sha256"}
            if sha256(wire(digest_input)).hexdigest() != request["request_sha256"]:
                raise AgentRejected("E_HIA_WORKER_IDENTITY", "worker request digest mismatch")
            if request["catalog_sha256"] != identities["catalog_sha256"]:
                raise AgentRejected("E_HIA_CATALOG_STALE", "worker request catalog differs from installed bytes")
            if type(request["tool"]) is not str or len(request["tool"]) > 128:
                raise AgentRejected("E_HIA_WORKER_TOOL", "invalid worker tool name")
        from .hia_linux_owned_profile import MODE as LINUX_OWNED_MODE, OBSERVE_TOOL
        if args.execution_mode == LINUX_OWNED_MODE and request["tool"] == OBSERVE_TOOL:
            from .hia_linux_owned_scope import require_existing_namespace
            require_existing_namespace(args.state_root)
        from .hia_agent_service import HIAAgentService
        if getattr(args, "hia_evaluate_window_v1", False):
            if (request["tool"] != "hia_evaluate" or args.execution_mode is not None
                    or args.selfhost_execution_profile is not None
                    or args.scalar_call_execution_profile is not None):
                raise AgentRejected("E_HIA_EXECUTION_PROFILE",
                    "evaluation window v1 is the ordinary Linux evaluation path", retry_action="stop")
            from .hia_evaluation_window import EvaluationWindow
            from .hia_evaluation_progress import Progress
            evaluation_window = EvaluationWindow.from_environment()
            evaluation_progress = Progress(sys.stderr.fileno(), request["request_sha256"], evaluation_window)
        service = HIAAgentService(args.state_root, artifact_roots=args.artifact_root,
            evaluation_window=evaluation_window, evaluation_progress=evaluation_progress)
        primary = None
        try:
            service_entered = True
            response = service.call(request["tool"], request["arguments"])
        except BaseException as error:
            primary = error
            raise
        finally:
            try:
                service.close()
            except BaseException as close_error:
                if primary is None:
                    raise
                from .hia_evaluation_window import secondary
                secondary(primary, close_error)
        if evaluation_window is not None:
            evaluation_window.check_final()
        after = installation_manifest(execution_mode=args.execution_mode)
        if after != identities:
            identities = after
            raise AgentRejected("E_HIA_IMPLEMENTATION_STALE", "installed source changed during operation; observe original job", retry_action="observe_original")
    except (ValueError, OSError, TypeError, OverflowError, RecursionError) as exc:
        if type(request) is not dict or not all(key in request for key in ("tool", "request_sha256", "profile_sha256", "catalog_sha256")):
            # A malformed or pin-mismatched envelope cannot invent a valid
            # correlation report. No service/store/effect was entered.
            sys.stderr.write(str(exc)[:4096] + "\n")
            return 2
        if service_entered:
            exc = AgentRejected("E_HIA_REQUEST_UNKNOWN", "worker could not attest the terminal result after entering the service; observe the original job",
                                retry_action="observe_original")
        response = {"contract_version": VERSION, "request_id": "worker-" + uuid.uuid4().hex,
            "status": "rejected", "error": {"code": getattr(exc, "code", "E_HIA_WORKER"),
                "phase": "admission", "message": str(exc)[:4096] or type(exc).__name__,
                "retry_action": getattr(exc, "retry_action", "correct_input"), "details_artifact": None}}
    report = {"schema": "hia-agent-worker-report-v1", "tool": request["tool"],
        "request_sha256": request["request_sha256"], "profile_sha256": request["profile_sha256"],
        "catalog_sha256": request["catalog_sha256"], "backend_sha256": identities["backend_sha256"],
        "worker_sha256": identities["worker_sha256"], "complete": True, "response": response}
    if "native_helpers_sha256" in identities:
        report["native_helpers_sha256"] = identities["native_helpers_sha256"]
    from .hia_evaluation_window import finish_report
    finish_report(evaluation_window, evaluation_progress, wire(report) + b"\n", sys.stdout.buffer)
    return 0


def _reference_admission(raw, identities, assigned):
    """Explicit retained request-admission boundary for the unselected profile.

    The native report owner does not relabel this validation as HIA. Assignment
    is observed at the original point so later refusal retains correlation.
    The independent worker-request image remains selected after stdin, as in
    the ordinary worker.
    """
    request = decode_data(raw)
    assigned(request)
    keys(request, ("schema", "tool", "arguments", "request_sha256", "profile_sha256", "catalog_sha256"), label="worker request")
    if request["schema"] != "hia-agent-worker-request-v1":
        raise AgentRejected("E_HIA_WORKER_SCHEMA", "unknown worker envelope")
    for name in ("request_sha256", "profile_sha256", "catalog_sha256"):
        if not canonical_digest(request[name]):
            raise AgentRejected("E_HIA_WORKER_IDENTITY", "invalid worker digest field")
    digest_input = {key: value for key, value in request.items() if key != "request_sha256"}
    if sha256(wire(digest_input)).hexdigest() != request["request_sha256"]:
        raise AgentRejected("E_HIA_WORKER_IDENTITY", "worker request digest mismatch")
    if request["catalog_sha256"] != identities["catalog_sha256"]:
        raise AgentRejected("E_HIA_CATALOG_STALE", "worker request catalog differs from installed bytes")
    if type(request["tool"]) is not str or len(request["tool"]) > 128:
        raise AgentRejected("E_HIA_WORKER_TOOL", "invalid worker tool name")
    return request


if __name__ == "__main__":
    raise SystemExit(main())
