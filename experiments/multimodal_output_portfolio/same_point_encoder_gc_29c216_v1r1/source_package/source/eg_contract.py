"""Two fresh packet forwards, one genuine N2 graph, ten same-point seeds.

These are declarations for a new experiment, not evidence that it ran.
"""
PROFILE = 'ndu.encoder-GC.same-N2-hard-conditional.v1'
KEY = 'ndu-encoder-gc-same-point-29c21622-v1r1'
HARD_GC_SOURCE = 'ac602bdf6a30e6d6dbd903bb1c7da7cec2c581003b57b7638d9cc11cbd619ad7'
PROJECTION_REFERENCE_SOURCE = '4e4fbdee7cadd7f6c6453350e38a5eab2d62c8af9efb797a8c8db0f87331d7a3'
DESKTOP_PROJECTION_REFERENCE_SOURCE = '1fbd42eaedb4e8a6ecb3a612c021a7eecc403b63976d84b421369cec566c48b1'
PROJECTION_EXECUTION_CONTRACT = 'ndu.encoder-projection.desktop-cpu1380-as16g-art96m.v1'
COLUMNS = ('J', 'H_T', 'H_I', 'H_A', 'H_V')
PACKETS = ('d5b3e58e7e560371c82bfde44b0154e457820b210aa151cd6ec75db01fecce90',
           '3236ca1723131ea42faabc1e558de9cce550f4a635e846a9afa50292c360b406')
SEMANTICS = 'actual-hard-words-held-fixed-for-conditional-adjoint'
PAIRED_REL = 'dependencies/gc/dependencies/active/dependencies/joint/dependencies/paired'
PROJECTION_MODULES = ('ep_bootstrap', 'ep_boundary', 'ep_projection',
    'ep_readback', 'ep_recording', 'ep_replay', 'ep_replay_readback')
PROJECTION_HELPERS = ('n4_fraction', 'n4_return_pack', 'n4_retention', 'n4_return_reader',
    'erp_words', 'fresh_tensor_words', 'fresh_model_admission', 'neural_media_codecs',
    'prior_encode_epic64')
MATH_WALL, CLOSE_WALL, TOTAL_WALL, NORMAL_WALL = 3600, 900, 4500, 4800
CPU = (4200, 4500)
ADDRESS_SPACE = 3 << 30
FREE_DISK = 64 << 30
META_CAP = 4 << 20


def counts():
    """Observable old labels; excludes independent F/R processes and metadata reads."""
    return {'complete_N2_forwards': 1, 'actual_rows': 2, 'actual_root_initializations': 2,
        'initial_forwards': 2, 'common_original_actuator_calls': 8,
        'actual_active_children': 16, 'active_candidate_calls': 16,
        'actual_physical_ticks': 256, 'actual_readout_head_pairs': 18,
        'actual_actor_feature_calls': 16, 'actual_event_law_calls': 16,
        'critic_forwards': 2, 'policy_forwards': 2, 'terminal_provider_calls': 18,
        'CE_cells': 47, 'raw_CE_calls': 94, 'event_log_rows': 8,
        'center_active_contexts': 16, 'active_candidate_raw_pullbacks': 80,
        'active_readout_pullbacks': 80, 'common_candidate_raw_pullbacks': 40,
        'root_readout_pullbacks': 10, 'physical_trace_pullbacks': 80,
        'initial_pullbacks': 10, 'input_pullbacks': 10, 'critic_pullbacks': 10,
        'event_law_pullbacks': 40, 'fixed_FD_comparisons': 0,
        'native_command_HELLO': 1, 'native_command_LINEARIZE': 8,
        'native_command_VJP': 8, 'native_command_QUIT': 1, 'native_callbacks': 71,
        'hard_bundles': 18, 'hard_rewards': 18, 'codec_serialize': 72,
        'codec_decode': 152, 'codec_visible': 144, 'surrogate_terminal_calls': 0,
        'candidate_proposals': 0, 'endpoint_target_releases': 1}


def resources():
    return {'math_wall': MATH_WALL, 'closing_wall': CLOSE_WALL,
        'absolute_total_wall': TOTAL_WALL, 'normal_wall': NORMAL_WALL,
        'cpu_soft_hard': list(CPU), 'address_space': ADDRESS_SPACE, 'free_disk': FREE_DISK,
        'retention_and_archive_limits': 'unchanged exact GH/GC constants in inherited source',
        'native_expected_commands': 18, 'native_expected_contexts': 8,
        'one_cpu_affinity': True, 'new_foundation_forward_calls_in_this_process': 0,
        'old_exposed_export_body_reads_after_new72seal': 3,
        'automatic_retry': False, 'measured_usage_or_success_prediction': False,
        'public600_or_privateCPU600_profile_admitted': False}
