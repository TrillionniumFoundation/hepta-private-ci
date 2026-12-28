"""New finite family; not a successful normal or an update to old experiments."""
PROFILE = 'ndu.actual-N2.text-slot0-full94-output-law.v1'
PARENT_RETENTION_SOURCE = '0610c433831d16eb128b581d38ae58d8b969263bfae036583caecc84393f4c0f'
SAME_POINT_SOURCE = '58b6b8de988f271dcb033c8bfeff6691a044492d196bde5658170118dcf19353'
PROPOSAL_PARENT_SOURCE = '1fed054ec2138384bcffedb064cfeab340390cc0dd730e8bac0e47fc694b9362'
LAW_PROPOSAL_SOURCE = 'f7f2e8d431546a7901a10838cbc0926066610368a572d318cf5bdf090873d92d'
ENDPOINTS = ('before', 'after')
META_CAP = 4 << 20
FIXED_STEP = 1.0 / 16.0
BOX = (-4.0, 4.0)
ASCII = tuple(range(33, 127))
NODES_PER_ENDPOINT = 18
SERIALIZATIONS_PER_ENDPOINT = 1746
LOGICAL_BUNDLES_PER_ENDPOINT = 1692
LOGICAL_PAYLOAD_REFERENCES_PER_ENDPOINT = 6768


def static_counts():
    return {'status': 'source-derived static accounting; not runtime evidence by itself',
        'N2_forwards': 2, 'rows': 4, 'terminal_nodes': 36,
        'GC_original_linearize': 16, 'GC_original_VJP': 8,
        'GC_native_total_commands': 26, 'new_foundation_or_projection_calls': 0,
        'original_complete_compose_calls': 36, 'original_complete_reward_calls': 36,
        'additional_actual_text_serialize_decode_visible_paths': 3348,
        'actual_serializers': 3492, 'generation_decoders': 3492,
        'generation_visible_checks': 3492,
        'original_score_decoders': 144, 'original_score_visible_checks': 144,
        'original_mode_quality_calls_inside_complete_rewards': 144,
        'new_exact_text_tables': 36, 'new_exact_joint_tables': 36,
        'logical_bundles': 3384, 'logical_payload_references': 13536,
        'codec_Recorder_calls': 10836,
        'codec_Recorder_request_return_captures': 21672,
        'generation_lanes': 36, 'scoring_lanes': 36,
        'law_terminal_columns': 180,
        'constant_numeric_law_columns_exact_identity': 108,
        'nonconstant_law_CE_cells_max': 72, 'law_raw_and_zero_CE_calls_max': 144,
        'old_GC_CE_cells': 94, 'old_GC_raw_and_zero_CE_calls': 188,
        'old_public_input_decode_calls_separate': 8,
        'target_export_body_reads_after_first_full_seal': 3,
        'endpoint_target_releases': 2, 'one_bias_proposal': 1,
        'FD_calls': 0, 'deployment_sampler_calls': 0,
        'count_or_RESOURCE_success_prediction': False}

# New, unexecuted outer profile. Not a budget extension of an old normal.
KEY = 'ndu-full94-text-law-two-endpoints-29c21622-v1'
PROVIDER_SOURCE = '08d556f631d689cfe848875113219d45bd98290c4d4d29dea8ea05c7f3c4607a'
SEMANTICS = 'full94-fixed-slot0-output-law; exact-hard-table-cache; restricted94-bias-probability-VJP'
MATH_WALL, CLOSE_WALL, TOTAL_WALL, NORMAL_WALL = 14400, 3600, 18000, 18300
CPU = (7200, 7800)
ADDRESS_SPACE, FREE_DISK = 3 << 30, 64 << 30
EVIDENCE_CAP, RAW_CAP, ARCHIVE_CAP = 24 << 30, 23 << 30, 25 << 30
RUN_META_CAP, FILE_CAP, MAX_FILES = 128 << 20, 64 << 20, 200000


def resources():
    return {'math_wall': MATH_WALL, 'closing_wall': CLOSE_WALL,
        'absolute_total_wall': TOTAL_WALL, 'normal_wall': NORMAL_WALL,
        'cpu_soft_hard': list(CPU), 'address_space': ADDRESS_SPACE, 'free_disk': FREE_DISK,
        'evidence_cap': EVIDENCE_CAP, 'raw_unique_cap': RAW_CAP, 'archive_cap': ARCHIVE_CAP,
        'run_metadata_cap': RUN_META_CAP, 'one_file_cap': FILE_CAP,
        'max_evidence_files': MAX_FILES, 'max_archive_members': MAX_FILES + 768,
        'archive_path_utf8_cap': 1024, 'archive_compression': 'ZIP_STORED',
        'main_store_cap': 3 << 30, 'generation_lane_cap': 512 << 20,
        'score_lane_cap': 64 << 20, 'node_close_return_cap': 8 << 20,
        'generation_lanes': 36, 'scoring_lanes': 36,
        'main_entries_cap': 16384, 'generation_lane_entries_cap': 1024, 'score_lane_entries_cap': 128,
        'per_graph_nodes_bytes': 2 << 20, 'per_graph_pool_bytes': 32 << 20,
        'native_additional_cpu_soft_hard': [20,25], 'native_additional_AS': 128 << 20,
        'native_expected_commands': 26, 'native_expected_contexts': 16,
        'one_cpu_affinity': True, 'foundation_or_projection_calls': 0,
        'old_exposed_export_body_reads_after_first1692seal': 3,
        'automatic_retry': False, 'public600_or_privateCPU600_admitted': False,
        'measured_usage_or_success_prediction': False}

# Separate saved-byte evaluation, never part of the producer's science count.
READER_WORK, READER_CLOSE, READER_TOTAL, READER_NORMAL = 14400, 3600, 18000, 18300

READER_KEY = 'ndu-full94-text-law-saved-readback-29c21622-v1'
