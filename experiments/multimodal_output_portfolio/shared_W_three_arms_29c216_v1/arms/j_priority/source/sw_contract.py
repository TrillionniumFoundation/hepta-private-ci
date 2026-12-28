"""One shared-W proposal and a complete new endpoint, not original F/R reuse."""
PROFILE = 'ndu.shared-projection.J-priority-word-step.v1'
KEY = 'ndu-shared-projection-jpriority-29c21622-v1r1'
SAME_POINT_SOURCE = '58b6b8de988f271dcb033c8bfeff6691a044492d196bde5658170118dcf19353'
PROVIDER_SOURCE = '08d556f631d689cfe848875113219d45bd98290c4d4d29dea8ea05c7f3c4607a'
DIRECTION_SOURCE = 'cc14615822f85aa389898ed913adc3fc275322b191aa6d9f190af486608dd49f'
PARAMETER = 'language_model.embedding_projection.weight'
COLUMNS = ('J', 'H_T', 'H_I', 'H_A', 'H_V')
PACKETS = ('d5b3e58e7e560371c82bfde44b0154e457820b210aa151cd6ec75db01fecce90',
           '3236ca1723131ea42faabc1e558de9cce550f4a635e846a9afa50292c360b406')
STEP = 1.0 / 16.0
PROPOSAL = 'dyadic20-proxy-J-priority-QP-original-word-step-filter-one-F32-step'
SEMANTICS = 'implemented-F64-whole-J-and-four-normalized-hard-H-endpoint-comparison'
MAX_D, MAX_TOKENS = 2048, 1024
MAX_WEIGHT_BYTES, MAX_COLUMN_BYTES = 768 * MAX_D * 4, 768 * MAX_D * 8
META_CAP = 16 << 20
SOURCE_CAP = 32 << 20
FREE_DISK = 64 << 30
STAGES = ('project', 'trial')
DIRECTION_CAPTURE_CAP = 896
DIRECTION_METADATA_RECORD_CAP = 1 << 20
DIRECTION_METADATA_TOTAL_CAP = 32 << 20
PROXY_RAW_TOTAL_CAP = 5 * MAX_WEIGHT_BYTES


def resources(stage):
    if stage not in STAGES: raise ValueError('Two explicitly separate fresh processes')
    project = stage == 'project'
    return {'work_wall': 2400 if project else 3600,
        'closing_wall': 600 if project else 900,
        'absolute_wall': 3000 if project else 4500,
        'normal_wall': 3300 if project else 4800,
        'cpu_soft_hard': [2700, 3000] if project else [4200, 4500],
        'address_space': (16 if project else 3) << 30,
        'one_cpu_affinity': True, 'free_disk': FREE_DISK,
        'inherited_evidence_cap': 24 << 30, 'inherited_raw_cap': 23 << 30,
        'archive_cap': 25 << 30, 'metadata_cap': 128 << 20,
        'new_foundation_forward_calls': 0, 'new_autograd_calls': 0,
        'automatic_retry': False, 'public600_admitted': False,
        'measured_time_or_capacity_claimed': False}


def trial_counts():
    return {'complete_N2_forwards': 1, 'actual_rows': 2,
        'actual_root_initializations': 2, 'initial_forwards': 2,
        'common_original_actuator_calls': 8, 'actual_active_children': 16,
        'active_candidate_calls': 16, 'actual_physical_ticks': 256,
        'actual_readout_head_pairs': 18, 'actual_actor_feature_calls': 16,
        'actual_event_law_calls': 16, 'critic_forwards': 2, 'policy_forwards': 2,
        'terminal_provider_calls': 18, 'CE_cells': 47, 'raw_CE_calls': 94,
        'event_log_rows': 8, 'active_candidate_raw_pullbacks': 0,
        'root_readout_pullbacks': 0, 'physical_trace_pullbacks': 0,
        'native_command_HELLO': 1, 'native_command_LINEARIZE': 8,
        'native_command_VJP': 0, 'native_command_QUIT': 1,
        'native_callbacks': 39, 'hard_bundles': 18, 'hard_rewards': 18,
        'codec_serialize': 72, 'codec_decode': 152, 'codec_visible': 144,
        'surrogate_terminal_calls': 0, 'endpoint_target_releases': 1}
