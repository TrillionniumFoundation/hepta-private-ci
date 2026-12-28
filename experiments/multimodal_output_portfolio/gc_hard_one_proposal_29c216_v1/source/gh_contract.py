"""One exposed-N2 hard-output comparison; constants are not runtime successes."""
PROFILE = 'ndu.gc-hard.N2-one-sse-proposal.v1'
KEY = 'ndu-gc-hard-one-proposal-29c21622-v1'
ROOT = '/home/qian-qi/work/ndu-gc-hard-one-proposal-29c21622-v1'
SOURCE_ROOT = ROOT + '/source_package'
OUTPUT_ROOT = ROOT + '/first_comparison_v1'
GC_SOURCE = 'a8425cd4fc100ac062fcedf4fcfc8c5e8e45e494e607d3e6f06ca34d2f1ca50f'
PAIRED_REL = 'dependencies/gc/dependencies/active/dependencies/joint/dependencies/paired'
STEP = 1.0 / 16.0
ENDPOINTS = ('before', 'after')
OBJECTIVES = ('hard_before', 'surrogate_before', 'hard_after')
MATH_WALL, CLOSE_WALL, TOTAL_WALL, NORMAL_WALL = 3600, 900, 4500, 4800
CPU = (4200, 4500)
ADDRESS_SPACE = 3 << 30
SOURCE_CAP = FILE_CAP = META_CAP = 64 << 20
RUN_META_CAP = ARCHIVE_REPORT_CAP = 128 << 20
RECEIPT_CAP = 2 << 20
EVIDENCE_CAP, RAW_CAP, ARCHIVE_CAP, FREE_DISK = 24 << 30, 23 << 30, 25 << 30, 64 << 30
MAX_ENTRIES, MAX_FILES = 16384, 200000
STENCIL_NODE_CAP, SKELETON_NODE_CAP = 128 << 20, 16 << 30
GRAPH_NODE_CAP, GRAPH_POOL_WORD_CAP = 2 << 20, 32 << 20
GRAPH_PART_CAP, GRAPH_DENSE_INSTANCE_CAP, GRAPH_DENSE_WORD_CAP = 8, 128, 1 << 20
GRAPH_STENCIL_INSTANCE_CAP = 16
SELECTED_NPY_CAP, BASELINE_VM_CAP, LOG_CAP = 14 << 20, 1 << 30, 8 << 20
READBACK_WALL, READBACK_AS = 3600, 3 << 30
HARD_KEYS = (('stop',),) + tuple(('paid', m, s) for m in range(4) for s in (-1, 1))
INPUT_RECORDER_CALLS, CHECKPOINT_RECORDER_CALLS = 65, 61
CODEC_RECORDER_CALLS_PER_ENDPOINT = 396

def matrix():
    return {'complete_N2_forwards': 2, 'actual_rows': 4, 'actual_root_initializations': 4,
        'initial_forwards': 4, 'common_original_actuator_calls': 16,
        'actual_active_children': 32, 'active_candidate_calls': 32,
        'actual_physical_ticks': 512, 'actual_readout_head_pairs': 36,
        'actual_actor_feature_calls': 32, 'actual_event_law_calls': 32,
        'critic_forwards': 4, 'policy_forwards': 4, 'terminal_provider_calls': 54,
        'CE_cells': 141, 'raw_CE_calls': 282, 'event_log_rows': 24,
        'center_active_contexts': 16, 'active_candidate_raw_pullbacks': 80,
        'active_readout_pullbacks': 80, 'common_candidate_raw_pullbacks': 40,
        'root_readout_pullbacks': 10, 'physical_trace_pullbacks': 80,
        'initial_pullbacks': 10, 'input_pullbacks': 10, 'critic_pullbacks': 10,
        'event_law_pullbacks': 40, 'fixed_FD_comparisons': 0,
        'native_command_HELLO': 1, 'native_command_LINEARIZE': 24,
        'native_command_VJP': 8, 'native_command_QUIT': 1, 'native_callbacks': 135,
        'hard_bundles': 36, 'hard_rewards': 36, 'codec_serialize': 144,
        'codec_decode': 296, 'codec_visible': 288, 'surrogate_terminal_calls': 18,
        'candidate_proposals': 1, 'endpoint_target_releases': 2}

def resources():
    return {'math_wall': MATH_WALL, 'closing_wall': CLOSE_WALL,
        'absolute_total_wall': TOTAL_WALL, 'normal_wall': NORMAL_WALL,
        'cpu_soft_hard': list(CPU), 'address_space': ADDRESS_SPACE, 'one_cpu_percent': 100,
        'native_expected_commands': 34, 'native_expected_contexts': 24,
        'native_additional_cpu_soft_hard': [20, 25], 'native_additional_AS': 128 << 20,
        'evidence_cap': EVIDENCE_CAP, 'raw_unique_cap': RAW_CAP, 'archive_cap': ARCHIVE_CAP,
        'free_disk': FREE_DISK, 'run_metadata_cap': RUN_META_CAP,
        'one_file_cap': FILE_CAP, 'max_entries': MAX_ENTRIES, 'max_files': MAX_FILES,
        'baseline_VM_cap': BASELINE_VM_CAP, 'per_graph_pool_bytes': GRAPH_POOL_WORD_CAP,
        'per_graph_nodes_bytes': GRAPH_NODE_CAP, 'per_graph_dense_words': GRAPH_DENSE_WORD_CAP,
        'readback_wall': READBACK_WALL, 'readback_AS': READBACK_AS,
        'caps_not_measured_usage': True, 'automatic_retry': False,
        'new_encoder_or_private_target_source_reads': 0,
        'old_exposed_export_body_reads_after_first72seal': 3}
