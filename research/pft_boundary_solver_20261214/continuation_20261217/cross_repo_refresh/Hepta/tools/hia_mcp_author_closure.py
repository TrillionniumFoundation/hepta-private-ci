"""Current Core author closure for the complete HIA MCP service source family.

The canonical 64 roles and their 62 unique sources retain the reviewed f66983
role domain. All authors execute from the current admitted Hepta source bundle.
The HTTP session is an explicit supplemental source, outside those counts.
This module only authors complete HIA source: it grants no native, cold, public
route, or default selection qualification. Runtime sealed adapters are external.
"""
from __future__ import annotations

SERVICE_ROLES = ('bootstrap', 'setup', 'stream', 'dispatch', 'transport',
    'response', 'scheduler', 'files', 'state', 'audit_transport', 'session',
    'reply', 'canonical', 'config', 'admission', 'catalog', 'input_schema',
    'controller_json', 'output_schema', 'sdk_request', 'json', 'sha', 'bridge', 'audit')
BRIDGE_ROLES = ('bootstrap', 'provider', 'registry', 'process', 'transport',
    'result', 'fence', 'files', 'audit', 'status', 'pages', 'replay', 'compat',
    'transactions', 'json', 'sha', 'terminal', 'canonical')
AUDIT_ROLES = ('session', 'files', 'records', 'archive', 'layout', 'retention',
    'root', 'scan', 'write', 'recovery', 'leases', 'open', 'response', 'metadata',
    'intent', 'history', 'archive_query', 'batch', 'index', 'index_tree', 'json')

# Explicit current Hepta domain. The manifest and Runtime adapters are external.
SOURCE_FILES = ('docs/HIA_AGENT_NATIVE_TOOL_CATALOG.json',
 'examples/hia_bootstrap/agent_response_schema.hepta',
 'examples/hia_bootstrap/job_terminal_receipt.hepta',
 'examples/hia_bootstrap/mcp_canonical.hepta',
 'examples/hia_bootstrap/mcp_catalog_wire.hepta',
 'examples/hia_bootstrap/mcp_input_diagnostic.hepta',
 'examples/hia_bootstrap/mcp_job_bridge_audit.hepta',
 'examples/hia_bootstrap/mcp_job_bridge_bootstrap.hepta',
 'examples/hia_bootstrap/mcp_job_bridge_compat.hepta',
 'examples/hia_bootstrap/mcp_job_bridge_fence.hepta',
 'examples/hia_bootstrap/mcp_job_bridge_files.hepta',
 'examples/hia_bootstrap/mcp_job_bridge_json.hepta',
 'examples/hia_bootstrap/mcp_job_bridge_packer.hepta',
 'examples/hia_bootstrap/mcp_job_bridge_pages.hepta',
 'examples/hia_bootstrap/mcp_job_bridge_process.hepta',
 'examples/hia_bootstrap/mcp_job_bridge_provider.hepta',
 'examples/hia_bootstrap/mcp_job_bridge_registry.hepta',
 'examples/hia_bootstrap/mcp_job_bridge_replay.hepta',
 'examples/hia_bootstrap/mcp_job_bridge_result.hepta',
 'examples/hia_bootstrap/mcp_job_bridge_status.hepta',
 'examples/hia_bootstrap/mcp_job_bridge_transactions.hepta',
 'examples/hia_bootstrap/mcp_job_bridge_transport.hepta',
 'examples/hia_bootstrap/mcp_request_audit_archive.hepta',
 'examples/hia_bootstrap/mcp_request_audit_archive_query.hepta',
 'examples/hia_bootstrap/mcp_request_audit_batch.hepta',
 'examples/hia_bootstrap/mcp_request_audit_files.hepta',
 'examples/hia_bootstrap/mcp_request_audit_history.hepta',
 'examples/hia_bootstrap/mcp_request_audit_index.hepta',
 'examples/hia_bootstrap/mcp_request_audit_index_tree.hepta',
 'examples/hia_bootstrap/mcp_request_audit_intent.hepta',
 'examples/hia_bootstrap/mcp_request_audit_json.hepta',
 'examples/hia_bootstrap/mcp_request_audit_layout.hepta',
 'examples/hia_bootstrap/mcp_request_audit_leases.hepta',
 'examples/hia_bootstrap/mcp_request_audit_metadata.hepta',
 'examples/hia_bootstrap/mcp_request_audit_open.hepta',
 'examples/hia_bootstrap/mcp_request_audit_packer.hepta',
 'examples/hia_bootstrap/mcp_request_audit_records.hepta',
 'examples/hia_bootstrap/mcp_request_audit_recovery.hepta',
 'examples/hia_bootstrap/mcp_request_audit_response.hepta',
 'examples/hia_bootstrap/mcp_request_audit_retention.hepta',
 'examples/hia_bootstrap/mcp_request_audit_root.hepta',
 'examples/hia_bootstrap/mcp_request_audit_scan.hepta',
 'examples/hia_bootstrap/mcp_request_audit_session.hepta',
 'examples/hia_bootstrap/mcp_request_audit_write.hepta',
 'examples/hia_bootstrap/mcp_sdk_request.hepta',
 'examples/hia_bootstrap/mcp_service_admission.hepta',
 'examples/hia_bootstrap/mcp_service_audit_transport.hepta',
 'examples/hia_bootstrap/mcp_service_bootstrap.hepta',
 'examples/hia_bootstrap/mcp_service_config.hepta',
 'examples/hia_bootstrap/mcp_service_dispatch.hepta',
 'examples/hia_bootstrap/mcp_service_files.hepta',
 'examples/hia_bootstrap/mcp_service_http_session.hepta',
 'examples/hia_bootstrap/mcp_service_json.hepta',
 'examples/hia_bootstrap/mcp_service_packer.hepta',
 'examples/hia_bootstrap/mcp_service_reply.hepta',
 'examples/hia_bootstrap/mcp_service_response.hepta',
 'examples/hia_bootstrap/mcp_service_scheduler.hepta',
 'examples/hia_bootstrap/mcp_service_session.hepta',
 'examples/hia_bootstrap/mcp_service_setup.hepta',
 'examples/hia_bootstrap/mcp_service_state.hepta',
 'examples/hia_bootstrap/mcp_service_stream.hepta',
 'examples/hia_bootstrap/mcp_service_transport.hepta',
 'examples/hia_bootstrap/sha256_stream.hepta',
 'examples/hia_bootstrap/worker_config_json.hepta',
 'hepta/__init__.py',
 'hepta/artifact_publication.py',
 'hepta/elf_shared_abi.py',
 'hepta/hia_agent_assembly.py',
 'hepta/hia_agent_contract.py',
 'hepta/hia_agent_data_json_native.py',
 'hepta/hia_agent_payload_schema_native.py',
 'hepta/hia_agent_plan_schema_native.py',
 'hepta/hia_agent_schema_native.py',
 'hepta/hia_agent_store.py',
 'hepta/hia_agent_verify_response_schema_native.py',
 'hepta/hia_capability_flow.py',
 'hepta/hia_capability_renaming_native.py',
 'hepta/hia_core_admission_native.py',
 'hepta/hia_core_diagnostic_protocol.py',
 'hepta/hia_default_native.py',
 'hepta/hia_default_native_pin.py',
 'hepta/hia_elf_shared_linker_native.py',
 'hepta/hia_evaluate_reference_wire_native.py',
 'hepta/hia_function_shape_native.py',
 'hepta/hia_instruction_policy_native.py',
 'hepta/hia_json_canonical_native.py',
 'hepta/hia_json_decode.py',
 'hepta/hia_json_decode_native.py',
 'hepta/hia_json_preflight.py',
 'hepta/hia_json_preflight_native.py',
 'hepta/hia_loaded_source.py',
 'hepta/hia_machine_x64.py',
 'hepta/hia_native_admission_io.py',
 'hepta/hia_native_delivery.py',
 'hepta/hia_native_helpers.py',
 'hepta/hia_opcodes.py',
 'hepta/hia_program.py',
 'hepta/hia_program_shape_native.py',
 'hepta/hia_program_tools.py',
 'hepta/hia_safe_core_elf.py',
 'hepta/hia_safe_core_elf_inventory_native.py',
 'hepta/hia_scalar_reference_wire.py',
 'hepta/hia_schema.py',
 'hepta/hia_sha256_native.py',
 'hepta/hia_sha256_stream_native.py',
 'tools/generate_hia_agent_binary64.py',
 'tools/generate_hia_agent_binary64_format.py',
 'tools/generate_hia_agent_data_json.py',
 'tools/generate_hia_agent_schema.py',
 'tools/generate_hia_artifact_publication.py',
 'tools/generate_hia_direct_load_plan.py',
 'tools/generate_hia_elf_linker.py',
 'tools/generate_hia_job_terminal_receipt.py',
 'tools/generate_hia_json_canonical.py',
 'tools/generate_hia_json_decode.py',
 'tools/generate_hia_json_preflight.py',
 'tools/generate_hia_mcp_canonical.py',
 'tools/generate_hia_mcp_catalog.py',
 'tools/generate_hia_mcp_history_diagnostic.py',
 'tools/generate_hia_mcp_history_diagnostic_stream.py',
 'tools/generate_hia_mcp_input_diagnostic.py',
 'tools/generate_hia_mcp_job_bridge.py',
 'tools/generate_hia_mcp_job_bridge_audit.py',
 'tools/generate_hia_mcp_job_bridge_bootstrap.py',
 'tools/generate_hia_mcp_job_bridge_common.py',
 'tools/generate_hia_mcp_job_bridge_compat.py',
 'tools/generate_hia_mcp_job_bridge_fence.py',
 'tools/generate_hia_mcp_job_bridge_files.py',
 'tools/generate_hia_mcp_job_bridge_pages.py',
 'tools/generate_hia_mcp_job_bridge_process.py',
 'tools/generate_hia_mcp_job_bridge_provider.py',
 'tools/generate_hia_mcp_job_bridge_registry.py',
 'tools/generate_hia_mcp_job_bridge_replay.py',
 'tools/generate_hia_mcp_job_bridge_result.py',
 'tools/generate_hia_mcp_job_bridge_status.py',
 'tools/generate_hia_mcp_job_bridge_transactions.py',
 'tools/generate_hia_mcp_job_bridge_transport.py',
 'tools/generate_hia_mcp_json_decode.py',
 'tools/generate_hia_mcp_metadata_channel.py',
 'tools/generate_hia_mcp_negotiation.py',
 'tools/generate_hia_mcp_reply.py',
 'tools/generate_hia_mcp_request.py',
 'tools/generate_hia_mcp_request_audit.py',
 'tools/generate_hia_mcp_request_audit_archive.py',
 'tools/generate_hia_mcp_request_audit_archive_query.py',
 'tools/generate_hia_mcp_request_audit_batch.py',
 'tools/generate_hia_mcp_request_audit_batch_common.py',
 'tools/generate_hia_mcp_request_audit_codec.py',
 'tools/generate_hia_mcp_request_audit_common.py',
 'tools/generate_hia_mcp_request_audit_files.py',
 'tools/generate_hia_mcp_request_audit_history.py',
 'tools/generate_hia_mcp_request_audit_index.py',
 'tools/generate_hia_mcp_request_audit_index_state.py',
 'tools/generate_hia_mcp_request_audit_index_tree.py',
 'tools/generate_hia_mcp_request_audit_intent.py',
 'tools/generate_hia_mcp_request_audit_layout.py',
 'tools/generate_hia_mcp_request_audit_layout_codec.py',
 'tools/generate_hia_mcp_request_audit_leases.py',
 'tools/generate_hia_mcp_request_audit_metadata.py',
 'tools/generate_hia_mcp_request_audit_observation.py',
 'tools/generate_hia_mcp_request_audit_open.py',
 'tools/generate_hia_mcp_request_audit_records.py',
 'tools/generate_hia_mcp_request_audit_recovery.py',
 'tools/generate_hia_mcp_request_audit_response.py',
 'tools/generate_hia_mcp_request_audit_retention.py',
 'tools/generate_hia_mcp_request_audit_root.py',
 'tools/generate_hia_mcp_request_audit_scan.py',
 'tools/generate_hia_mcp_request_audit_session.py',
 'tools/generate_hia_mcp_request_audit_usage.py',
 'tools/generate_hia_mcp_request_audit_write.py',
 'tools/generate_hia_mcp_sdk_request.py',
 'tools/generate_hia_mcp_sdk_value.py',
 'tools/generate_hia_mcp_service.py',
 'tools/generate_hia_mcp_service_admission.py',
 'tools/generate_hia_mcp_service_audit_transport.py',
 'tools/generate_hia_mcp_service_bootstrap.py',
 'tools/generate_hia_mcp_service_config.py',
 'tools/generate_hia_mcp_service_dispatch.py',
 'tools/generate_hia_mcp_service_files.py',
 'tools/generate_hia_mcp_service_owner_common.py',
 'tools/generate_hia_mcp_service_projection.py',
 'tools/generate_hia_mcp_service_reply.py',
 'tools/generate_hia_mcp_service_response.py',
 'tools/generate_hia_mcp_service_scheduler.py',
 'tools/generate_hia_mcp_service_session.py',
 'tools/generate_hia_mcp_service_setup.py',
 'tools/generate_hia_mcp_service_state.py',
 'tools/generate_hia_mcp_service_stream.py',
 'tools/generate_hia_mcp_service_transport.py',
 'tools/generate_hia_mcp_typed_json.py',
 'tools/generate_hia_native_filter.py',
 'tools/generate_hia_selfhost.py',
 'tools/generate_hia_sha256.py',
 'tools/generate_hia_sha256_stream.py',
 'tools/generate_hia_worker_config_json.py',
 'tools/generate_hia_worker_request.py',
 'tools/hia_mcp_author_closure.py',
 'tools/hia_mcp_job_bridge_syscalls.S',
 'tools/hia_mcp_native_authoring_profile.py',
 'tools/hia_mcp_request_audit_syscalls.S',
 'tools/hia_mcp_service_syscalls.S',
 'tools/hia_mcp_service_tool_ordinals.py',
 'tools/hia_request_history_debug_ranges.json',
 'tools/hia_selfhost_chain_elf.py',
 'tools/hia_selfhost_cli.py',
 'tools/hia_selfhost_effects.py',
 'tools/hia_selfhost_exports.py',
 'tools/hia_selfhost_keywords.py',
 'tools/hia_selfhost_limits.py',
 'tools/hia_selfhost_multi_results.py',
 'tools/hia_selfhost_names.py',
 'tools/hia_selfhost_owned_elf.py',
 'tools/hia_selfhost_returned_loans.py',
 'tools/hia_selfhost_signed.py',
 'tools/hia_selfhost_traps.py',
 'tools/hia_selfhost_word_memory.py',
 'tools/qualify_hia_mcp_author_closure.py')

ROLE_PATHS = {'audit:archive': 'examples/hia_bootstrap/mcp_request_audit_archive.hepta',
 'audit:archive_query': 'examples/hia_bootstrap/mcp_request_audit_archive_query.hepta',
 'audit:batch': 'examples/hia_bootstrap/mcp_request_audit_batch.hepta',
 'audit:files': 'examples/hia_bootstrap/mcp_request_audit_files.hepta',
 'audit:history': 'examples/hia_bootstrap/mcp_request_audit_history.hepta',
 'audit:index': 'examples/hia_bootstrap/mcp_request_audit_index.hepta',
 'audit:index_tree': 'examples/hia_bootstrap/mcp_request_audit_index_tree.hepta',
 'audit:intent': 'examples/hia_bootstrap/mcp_request_audit_intent.hepta',
 'audit:json': 'examples/hia_bootstrap/mcp_request_audit_json.hepta',
 'audit:layout': 'examples/hia_bootstrap/mcp_request_audit_layout.hepta',
 'audit:leases': 'examples/hia_bootstrap/mcp_request_audit_leases.hepta',
 'audit:metadata': 'examples/hia_bootstrap/mcp_request_audit_metadata.hepta',
 'audit:open': 'examples/hia_bootstrap/mcp_request_audit_open.hepta',
 'audit:packer': 'examples/hia_bootstrap/mcp_request_audit_packer.hepta',
 'audit:records': 'examples/hia_bootstrap/mcp_request_audit_records.hepta',
 'audit:recovery': 'examples/hia_bootstrap/mcp_request_audit_recovery.hepta',
 'audit:response': 'examples/hia_bootstrap/mcp_request_audit_response.hepta',
 'audit:retention': 'examples/hia_bootstrap/mcp_request_audit_retention.hepta',
 'audit:root': 'examples/hia_bootstrap/mcp_request_audit_root.hepta',
 'audit:scan': 'examples/hia_bootstrap/mcp_request_audit_scan.hepta',
 'audit:session': 'examples/hia_bootstrap/mcp_request_audit_session.hepta',
 'audit:write': 'examples/hia_bootstrap/mcp_request_audit_write.hepta',
 'bridge:audit': 'examples/hia_bootstrap/mcp_job_bridge_audit.hepta',
 'bridge:bootstrap': 'examples/hia_bootstrap/mcp_job_bridge_bootstrap.hepta',
 'bridge:canonical': 'examples/hia_bootstrap/mcp_canonical.hepta',
 'bridge:compat': 'examples/hia_bootstrap/mcp_job_bridge_compat.hepta',
 'bridge:fence': 'examples/hia_bootstrap/mcp_job_bridge_fence.hepta',
 'bridge:files': 'examples/hia_bootstrap/mcp_job_bridge_files.hepta',
 'bridge:json': 'examples/hia_bootstrap/mcp_job_bridge_json.hepta',
 'bridge:packer': 'examples/hia_bootstrap/mcp_job_bridge_packer.hepta',
 'bridge:pages': 'examples/hia_bootstrap/mcp_job_bridge_pages.hepta',
 'bridge:process': 'examples/hia_bootstrap/mcp_job_bridge_process.hepta',
 'bridge:provider': 'examples/hia_bootstrap/mcp_job_bridge_provider.hepta',
 'bridge:registry': 'examples/hia_bootstrap/mcp_job_bridge_registry.hepta',
 'bridge:replay': 'examples/hia_bootstrap/mcp_job_bridge_replay.hepta',
 'bridge:result': 'examples/hia_bootstrap/mcp_job_bridge_result.hepta',
 'bridge:sha': 'examples/hia_bootstrap/sha256_stream.hepta',
 'bridge:status': 'examples/hia_bootstrap/mcp_job_bridge_status.hepta',
 'bridge:terminal': 'examples/hia_bootstrap/job_terminal_receipt.hepta',
 'bridge:transactions': 'examples/hia_bootstrap/mcp_job_bridge_transactions.hepta',
 'bridge:transport': 'examples/hia_bootstrap/mcp_job_bridge_transport.hepta',
 'service:admission': 'examples/hia_bootstrap/mcp_service_admission.hepta',
 'service:audit_transport': 'examples/hia_bootstrap/mcp_service_audit_transport.hepta',
 'service:bootstrap': 'examples/hia_bootstrap/mcp_service_bootstrap.hepta',
 'service:canonical': 'examples/hia_bootstrap/mcp_canonical.hepta',
 'service:catalog': 'examples/hia_bootstrap/mcp_catalog_wire.hepta',
 'service:config': 'examples/hia_bootstrap/mcp_service_config.hepta',
 'service:controller_json': 'examples/hia_bootstrap/worker_config_json.hepta',
 'service:dispatch': 'examples/hia_bootstrap/mcp_service_dispatch.hepta',
 'service:files': 'examples/hia_bootstrap/mcp_service_files.hepta',
 'service:input_schema': 'examples/hia_bootstrap/mcp_input_diagnostic.hepta',
 'service:json': 'examples/hia_bootstrap/mcp_service_json.hepta',
 'service:output_schema': 'examples/hia_bootstrap/agent_response_schema.hepta',
 'service:packer': 'examples/hia_bootstrap/mcp_service_packer.hepta',
 'service:reply': 'examples/hia_bootstrap/mcp_service_reply.hepta',
 'service:response': 'examples/hia_bootstrap/mcp_service_response.hepta',
 'service:scheduler': 'examples/hia_bootstrap/mcp_service_scheduler.hepta',
 'service:sdk_request': 'examples/hia_bootstrap/mcp_sdk_request.hepta',
 'service:session': 'examples/hia_bootstrap/mcp_service_session.hepta',
 'service:setup': 'examples/hia_bootstrap/mcp_service_setup.hepta',
 'service:sha': 'examples/hia_bootstrap/sha256_stream.hepta',
 'service:state': 'examples/hia_bootstrap/mcp_service_state.hepta',
 'service:stream': 'examples/hia_bootstrap/mcp_service_stream.hepta',
 'service:transport': 'examples/hia_bootstrap/mcp_service_transport.hepta'}

def require(value, message):
    if not value:
        raise ValueError(message)


def current_component_sources():
    """Replay all 64 canonical roles from the current captured Hepta author package."""
    import importlib
    from hepta.hia_agent_assembly import render_assembly
    from tools import generate_hia_mcp_service as service
    from tools import generate_hia_mcp_job_bridge as bridge
    from tools import generate_hia_mcp_request_audit as audit

    from tools.hia_mcp_service_tool_ordinals import public_tool_names
    public_tool_names()
    require(tuple(service.ROLES) == SERVICE_ROLES
            and tuple(bridge.ROLES) == BRIDGE_ROLES
            and tuple(audit.ROLES) == AUDIT_ROLES,
            'complete current role order differs')
    result = {}
    def add(path, rendered):
        raw = rendered.encode() if isinstance(rendered, str) else rendered
        require(path not in result or result[path] == raw,
                'shared current component authors disagree: ' + path)
        result[path] = raw

    for label, module, roles in (
            ('service', service, (*service.COMPONENTS, 'json', 'packer')),
            ('job_bridge', bridge, (*bridge.COMPONENTS, 'json', 'packer')),
            ('request_audit', audit, (*audit.ROLES, 'packer'))):
        for role in roles:
            name = 'mcp_' + label + '_' + role
            if role == 'packer':
                source = module.packer_source()
            elif role == 'json':
                source = (bridge.json_source() if label == 'job_bridge'
                          else module.generic_json(wire_spans=True))
            else:
                source = importlib.import_module('tools.generate_hia_' + name).source()
            add('examples/hia_bootstrap/' + name + '.hepta',
                render_assembly(module.document(source, name)))

    for name, author in (
            ('mcp_service_session', 'mcp_service_session'),
            ('mcp_service_reply', 'mcp_service_reply'),
            ('mcp_canonical', 'mcp_canonical'),
            ('mcp_service_config', 'mcp_service_config'),
            ('mcp_service_admission', 'mcp_service_admission'),
            ('mcp_catalog_wire', 'mcp_catalog'),
            ('mcp_sdk_request', 'mcp_sdk_request'),
            ('job_terminal_receipt', 'job_terminal_receipt')):
        module = importlib.import_module('tools.generate_hia_' + author)
        add('examples/hia_bootstrap/' + name + '.hepta', module.render())

    from tools import generate_hia_mcp_input_diagnostic as diagnostic
    from tools import generate_hia_worker_config_json as controller
    from tools import generate_hia_agent_schema as schema
    from tools import generate_hia_sha256_stream as sha
    add('examples/hia_bootstrap/mcp_input_diagnostic.hepta',
        render_assembly(diagnostic.document(diagnostic.source_program(), 'mcp_input_diagnostic')))
    add('examples/hia_bootstrap/worker_config_json.hepta',
        render_assembly(controller.document(controller.source_program(), 'worker_config_json')))
    add('examples/hia_bootstrap/agent_response_schema.hepta',
        render_assembly(schema.document(profile='response')))
    add('examples/hia_bootstrap/sha256_stream.hepta', render_assembly(sha.document()))

    roles = {}
    for label, module, names in (
            ('service', service, (*SERVICE_ROLES[:-2], 'packer')),
            ('bridge', bridge, (*BRIDGE_ROLES, 'packer')),
            ('audit', audit, (*AUDIT_ROLES, 'packer'))):
        prefix = {'service': 'mcp_service_', 'bridge': 'mcp_job_bridge_',
                  'audit': 'mcp_request_audit_'}[label]
        companions = getattr(module, 'COMPANIONS', {})
        for role in names:
            path = companions.get(role, 'examples/hia_bootstrap/' + prefix + role + '.hepta')
            require(path in result, 'current component author is missing: ' + label + ':' + role)
            roles[label + ':' + role] = path
    require(len(roles) == 64 and set(result) == set(roles.values()),
            'complete current component author domain differs')
    require(roles == ROLE_PATHS, 'canonical role paths differ')
    return result, roles

def current_supplemental_sources():
    from tools import generate_hia_mcp_service_session as session
    # Preserve the complete module and original function order. Only the
    # explicit HTTP line/BOM policy differs from the canonical stdio role.
    return {'examples/hia_bootstrap/mcp_service_http_session.hepta':
            session.render(allow_line_bom=False).encode()}
