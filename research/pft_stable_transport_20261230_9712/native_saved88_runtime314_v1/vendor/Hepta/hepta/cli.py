"""Core-only HIA Agent CLI. This hosted bridge still requires Python."""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from . import __version__
from .hia_diagnostics import driver_error_document, name_cli_diagnostic
from .hia_core_api import BUILD_BACKENDS, BUILD_TARGETS, BUILD_TARGET_HELP, PINNED_BUILD_BACKENDS, build_profiles
HIA_AGENT_ACTIONS = ("capabilities", "catalog", "import-assembly", "render-assembly", "check-assembly", "verify", "inspect", "normalize", "build", "patch", "impact", "edit-query", "edit-apply", "edit-batch-query", "edit-batch-apply")

HIA_BUILD_BACKENDS = BUILD_BACKENDS
HIA_BUILD_TARGETS = BUILD_TARGETS

def agent_capabilities():
    """Describe the Core-only hosted entry, not whole native closure."""
    from hashlib import sha256
    from .hia_json_preflight_native import _source_resource_path
    from .hia_schema import LATEST_CORE_SCHEMA
    from .hia_language_registry import language_registry
    documents = {}
    for name, resource in (("assembly_grammar", "docs/HIA_AGENT_ASSEMBLY.md"),
                           ("core_language", "docs/HIA_PROGRAM.md")):
        path = _source_resource_path(resource)
        raw = path.read_bytes()
        documents[name] = {"resource": resource, "path": str(path),
                           "sha256": sha256(raw).hexdigest(), "byte_length": len(raw)}
    return {
        "schema": "hepta.hia.agent-entry.v1",
        "entry": "hia", "audience": "ai-agent", "language_core": "HIA",
        "actions": list(HIA_AGENT_ACTIONS),
        "high_level_hepta": "removed",
        "high_level_source_required": False,
        "inputs": ["standalone-hia-json", "explicit-hia-assembly"],
        "language_registry": language_registry(),
        "authoring": {"core_schema": LATEST_CORE_SCHEMA,
                      "catalog_command": ["hia", "catalog", "--schema", LATEST_CORE_SCHEMA],
                      "documents": documents},
        "build": {"backend": "native", "kind": "object",
                  "target": BUILD_TARGETS[0], "fallback": False,
                  "target_choices": list(BUILD_TARGETS),
                  "native_cli_emission_targets": [BUILD_TARGETS[0]],
                  "hosted_arm_object_targets": list(BUILD_TARGETS[1:]),
                  "arm_objects_require_no_native_helpers": True,
                  "available_backends": list(HIA_BUILD_BACKENDS),
                  "profiles": build_profiles(),
                  "aarch64_direct": {"target": "aarch64-unknown-linux-gnu",
                                     "kind": "object", "self_hosted": False,
                                     "native_execution_qualified": False},
                  "hosted_arm64_scalar": {"targets": ["arm64-apple-macos13", "aarch64-linux-android"],
                                          "input": "primitive v8; one block/function; u8/u32/u64 wrapping scalars",
                                          "max_parameters": 6, "max_operations": 64,
                                          "kind": "object", "self_hosted": False,
                                          "native_execution_qualified": False,
                                          "mcp_producer_available": True,
                                          "mcp_selection": "administrator --hosted-scalar-object-profile",
                                          "mcp_default_selected": False,
                                          "mcp_evaluate_adopt_supported": False},
                  "selfhost": {"input": "bounded primitive Core v8/v9 with scalar exports",
                               "selection": "explicit compiler manifest and SHA256",
                               "runtime": "Linux x86-64 sealed native executable",
                               "hosted_cli_and_publication": True}},
        "edits": {"snapshot_bound": True, "entire_module_reverified": True,
                  "publication": "new_path_only"},
        "implementation": "python_host_bridge",
        "native_only_delivery_qualified": False,
        "production_activated": False,
    }

def output_json(value):
    print(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True))

def _admit_program_input(raw: bytes):
    """Select the declared input grammar once; each parser keeps its checks."""
    from .hia_agent_assembly import probe_assembly_header, assemble_program
    from .hia_program import verify_program
    if probe_assembly_header(raw)["assembly_marked"]:
        return assemble_program(raw)
    return verify_program(raw)


def publish_json_view(value, destination):
    """No-replace publication of a checked, non-executable agent JSON view."""
    from .artifact_publication import publish_verified
    target = Path(destination).absolute()
    if target.exists() or target.is_symlink():
        raise ValueError("JSON output must be a new file")
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.parent.resolve() != target.parent:
        raise ValueError("JSON output parent must not traverse a symlink")
    payload = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with tempfile.TemporaryDirectory(prefix=".hepta-json-view-", dir=target.parent) as temporary:
        stage = Path(temporary) / "view.json"
        with stage.open("xb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        receipt = publish_verified(stage, target, payload)
    return {"schema": "hepta.hia.json-view-output.v1", "ok": True,
            "output": str(target), "view_schema": value["schema"], "publication": receipt}

def _reference_hia_main(argv=None):
    parser = argparse.ArgumentParser(prog="hia", description="HIA Core Agent interface")
    parser.add_argument("--version", action="version", version="hia " + __version__)
    actions = parser.add_subparsers(dest="hia_action", required=True)
    actions.add_parser("capabilities")
    from .hia_schema import LATEST_CORE_SCHEMA, PRIMITIVE_PROFILES
    catalog = actions.add_parser("catalog")
    catalog.add_argument("--schema", choices=tuple(PRIMITIVE_PROFILES), default=LATEST_CORE_SCHEMA)
    for action in HIA_AGENT_ACTIONS:
        if action in {"capabilities", "catalog"}: continue
        command = actions.add_parser(action)
        command.add_argument("input", help="Explicit HIA assembly or standalone Core JSON")
        if action in {"import-assembly", "render-assembly", "normalize", "build", "patch", "edit-query", "edit-apply", "edit-batch-query", "edit-batch-apply"}:
            command.add_argument("--output", "-o", required=action=="build")
        if action=="build":
            command.add_argument("--backend", choices=HIA_BUILD_BACKENDS, default="native")
            command.add_argument("--kind", choices=["object"], default="object")
            command.add_argument("--target", choices=HIA_BUILD_TARGETS, default=BUILD_TARGETS[0],
                                 help=BUILD_TARGET_HELP)
            command.add_argument("--selfhost-manifest", help="Operator-selected native compiler manifest")
            command.add_argument("--selfhost-manifest-sha256", help="Exact operator pin for that manifest")
            command.add_argument("--encoding-manifest", help="HIA x86-64 instruction encoder manifest")
            command.add_argument("--encoding-manifest-sha256", help="Exact SHA256 of the encoder manifest")
        if action in {"patch", "impact"}: command.add_argument("--request", required=True)
        if action=="edit-query":
            command.add_argument("--function", required=True)
            command.add_argument("--block", required=True)
            command.add_argument("--value", required=True)
            command.add_argument("--fields", required=True)
        if action=="edit-batch-query": command.add_argument("--selections", required=True)
        if action in {"edit-apply", "edit-batch-apply"}:
            command.add_argument("--query", required=True)
            command.add_argument("--response", required=True)
    args = parser.parse_args(argv)
    if args.hia_action == "build":
        selected = (args.selfhost_manifest, args.selfhost_manifest_sha256)
        if args.backend in PINNED_BUILD_BACKENDS and not all(selected):
            parser.error("--backend " + args.backend + " requires --selfhost-manifest and --selfhost-manifest-sha256")
        if args.backend not in PINNED_BUILD_BACKENDS and any(value is not None for value in selected):
            parser.error("native compiler options require --backend selfhost or complete-pipeline-source-object")
        encoding = (args.encoding_manifest, args.encoding_manifest_sha256)
        if any(value is not None for value in encoding):
            if args.backend != "native":
                parser.error("encoding options require --backend native")
            if not all(encoding):
                parser.error("supply both --encoding-manifest and --encoding-manifest-sha256")
    try:
        if args.hia_action == "build":
            from .hia_core_api import _validate_build_selection
            _validate_build_selection(backend=args.backend, kind=args.kind,
                target=args.target, linker="cc" if args.backend == "native" else None,
                manifest=args.selfhost_manifest, manifest_sha256=args.selfhost_manifest_sha256,
                encoding_manifest=args.encoding_manifest, encoding_manifest_sha256=args.encoding_manifest_sha256)
        if args.hia_action=="capabilities":
            output_json(agent_capabilities())
            return 0
        from .hia_program_tools import read_bounded, decode_json, inspect_program, apply_program_patch, publish_program
        if args.hia_action == 'catalog':
            from .hia_opcodes import opcode_catalog
            output_json(opcode_catalog(args.schema))
            return 0
        if args.hia_action in {'import-assembly', 'render-assembly', 'check-assembly'}:
            from .hia_agent_assembly import assemble_program, render_assembly, diagnose_assembly
            raw = read_bounded(args.input)
            if args.hia_action == 'check-assembly':
                result = name_cli_diagnostic(diagnose_assembly(raw), args)
                output_json(result)
                return 0 if result['accepted'] else 1
            if args.hia_action == 'import-assembly':
                program = assemble_program(raw)
                output_json(publish_program(program, args.output) if args.output else program.as_dict())
                return 0
            program = _admit_program_input(raw)
            text = render_assembly(program)
            if args.output:
                from .artifact_publication import publish_verified
                target = Path(args.output).absolute()
                if target.exists() or target.is_symlink():
                    raise ValueError('Assembly output must be a new file')
                target.parent.mkdir(parents=True, exist_ok=True)
                if target.parent.resolve() != target.parent:
                    raise ValueError('Assembly output parent must not traverse a symlink')
                with tempfile.TemporaryDirectory(prefix='.hepta-assembly-', dir=target.parent) as temporary:
                    stage = Path(temporary) / 'program.hepta'
                    payload = text.encode('utf-8')
                    with stage.open('xb') as stream:
                        stream.write(payload)
                        stream.flush()
                        os.fsync(stream.fileno())
                    receipt = publish_verified(stage, target, payload)
                output_json({'schema': 'hepta.hia.assembly-output.v1', 'ok': True, 'output': str(target), 'core_sha256': program.sha256, 'publication': receipt, 'deployment_authority': False})
            else:
                print(text, end='')
            return 0
        program = _admit_program_input(read_bounded(args.input))
        if args.hia_action == 'edit-batch-query':
            from .hia_edit_batch import prepare_batch
            query = prepare_batch(program, decode_json(read_bounded(args.selections)))
            output_json(publish_json_view(query, args.output) if args.output else query)
            return 0
        if args.hia_action == 'edit-batch-apply':
            from .hia_edit_batch import apply_batch, MAX_QUERY_BYTES, MAX_RESPONSE_BYTES
            revised, receipt = apply_batch(program, read_bounded(args.query, limit=MAX_QUERY_BYTES), read_bounded(args.response, limit=MAX_RESPONSE_BYTES))
            if args.output:
                receipt['publication'] = publish_program(revised, args.output)
                receipt['status'] = 'verified_new_snapshot_published'
            else:
                receipt['program'] = revised.as_dict()
            output_json(receipt)
            return 0
        if args.hia_action == 'edit-query':
            from .hia_edit_query import prepare_edit
            query = prepare_edit(program, function=args.function, block=args.block, output=args.value, fields=args.fields.split(','))
            output_json(publish_json_view(query, args.output) if args.output else query)
            return 0
        if args.hia_action == 'edit-apply':
            from .hia_edit_query import apply_edit, MAX_RESPONSE_BYTES
            revised, receipt = apply_edit(program, decode_json(read_bounded(args.query)), read_bounded(args.response, limit=MAX_RESPONSE_BYTES))
            if args.output:
                receipt['publication'] = publish_program(revised, args.output)
                receipt['status'] = 'verified_new_snapshot_published'
            else:
                receipt['program'] = revised.as_dict()
            output_json(receipt)
            return 0
        if args.hia_action == 'normalize':
            output_json(publish_program(program, args.output) if args.output else program.as_dict())
            return 0
        if args.hia_action == 'verify':
            output_json({**program.report(), 'status': 'standalone_core_checked', 'native_executed': False})
            return 0
        if args.hia_action == 'inspect':
            output_json(inspect_program(program))
            return 0
        if args.hia_action == 'build':
            from .hia_core_api import build_core
            result = build_core(program, args.output, backend=args.backend,
                kind=args.kind, target=args.target,
                linker="cc" if args.backend == "native" else None,
                manifest=args.selfhost_manifest, manifest_sha256=args.selfhost_manifest_sha256,
                encoding_manifest=args.encoding_manifest, encoding_manifest_sha256=args.encoding_manifest_sha256)
            output_json(result)
            return 0 if result.get('ok') is True else 1
        if args.hia_action == 'impact':
            from .hia_patch_impact import analyze_patch_impact
            _revised, receipt, impact = analyze_patch_impact(program, read_bounded(args.request))
            output_json({'schema': 'hepta.hia.impact-query.v1', 'ok': True, 'status': 'verified_unpublished', 'patch': receipt, 'impact': impact})
            return 0
        if args.hia_action == 'patch':
            revised, receipt = apply_program_patch(program, read_bounded(args.request))
            if args.output:
                receipt['publication'] = publish_program(revised, args.output)
                receipt['status'] = 'verified_new_snapshot_published'
            else:
                receipt['program'] = revised.as_dict()
            output_json(receipt)
            return 0

        raise ValueError("unsupported HIA action")
    except (OSError, ValueError, UnicodeError, subprocess.SubprocessError) as error:
        output_json(driver_error_document(error, args))
        return 2

def hia_main(argv=None):
    selected = os.environ.get("HEPTA_HIA_CLI_MANIFEST")
    if selected is not None:
        from .hia_cli_native import installed_cli
        return installed_cli(selected).run(argv, sys.modules[__name__])
    return _reference_hia_main(argv)

main = hia_main
