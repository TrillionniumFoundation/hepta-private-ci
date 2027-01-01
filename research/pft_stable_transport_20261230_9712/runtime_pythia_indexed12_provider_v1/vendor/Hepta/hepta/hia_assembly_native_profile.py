"""Detached metadata for the explicitly built native assembly frontend.

This module performs no discovery, selection, source loading or qualification.
Its availability in a Python package does not install a native executable.
"""


def native_assembly_frontend_profile():
    return {
        'profile': 'hepta.hia.assembly-v2-native.v1',
        'source_formats': ['hia-asm.v1', 'hia-asm.v2'],
        'core_schemas': ['hepta.hia.program.v8', 'hepta.hia.program.v9'],
        'parser_owner': 'hia-native-separate-image',
        'host': 'linux-x86_64',
        'build_api': 'tools.build_hia_agent_stdio.build',
        'commands': ['assemble', 'check-assembly'],
        'source': 'examples/hia_bootstrap/assembly_v2_frontend.hepta',
        'frame_magic': 'HIAAGNT2',
        'image_count': 4,
        'source_bytes_max': 1048576,
        'expanded_bytes_max': 1048576,
        'v2_lines_max': 16384,
        'v2_line_bytes_max': 16384,
        'v2_whitespace': 'ASCII space/tab and LF/CRLF',
        'v2_text': 'valid UTF-8; no BOM or unsupported controls',
        'v1_path': 'unchanged bytes to existing native compiler',
        'lowering': 'explicit v2 conveniences to v1; no inferred semantics',
        'semantic_admission': 'mandatory bounded primitive v8/v9 native compiler',
        'selection': 'explicit source build with completed matching cold receipt',
        'source_tree_build_required': True,
        'runtime_python_required': False,
        'default_mcp_selected': False,
        'installed_worker_handler': False,
        'whole_native_delivery_qualified': False,
    }


def native_assembly_core_profile():
    return {'schema': 'hepta.hia.assembly-core-profile.v1',
            'source': 'examples/hia_bootstrap/assembly_core_frontend.hepta',
            'source_formats': ['hia-asm.v1', 'hia-asm.v2'],
            'core_schemas': ['hepta.hia.program.v'+str(v) for v in (6,7,8,9)],
            'selector': 'HEPTA_HIA_ASSEMBLY_CORE_MANIFEST', 'selection': 'operator-pinned native helper bundle',
            'syntax_owner': 'hia-native', 'source_positions_owner': 'hia-native',
            'position_record_bytes': 128, 'host_position_presentation': True,
            'position_record_schema': 'hepta.hia.assembly-position-record.v2',
            'normalization_provenance_schema': 'hepta.hia.assembly-normalization-provenance.v1',
            'host_target': 'x86_64-unknown-linux-gnu',
            'source_byte_limit': 1048576, 'core_output_byte_limit': 8388608,
            'workspace_bytes': 65536,
            'position_workspace_bytes': '65536 + 128 * (source_bytes + 1)',
            'semantic_authority': 'existing independent whole-program Core verifier',
            'whole_worker_self_hosted': False, 'all_input_refinement_proved': False,
            'default_selected': False}


def native_assembly_renderer_profile():
    return {'schema': 'hepta.hia.assembly-renderer-profile.v1',
            'source': 'examples/hia_bootstrap/assembly_renderer.hepta',
            'core_schemas': ['hepta.hia.program.v'+str(v) for v in (6,7,8,9)],
            'output_format': 'hia-asm.v1',
            'selector': 'HEPTA_HIA_ASSEMBLY_RENDERER_MANIFEST',
            'selection': 'operator-pinned native helper bundle',
            'renderer_owner': 'hia-native', 'host_target': 'x86_64-unknown-linux-gnu',
            'core_input_byte_limit': 8388608, 'assembly_output_byte_limit': 1048576,
            'semantic_authority': 'independent whole-program Core admission and exact round trip',
            'machine_output_abi_granted': False, 'default_selected': False,
            'whole_worker_self_hosted': False, 'all_input_refinement_proved': False}
