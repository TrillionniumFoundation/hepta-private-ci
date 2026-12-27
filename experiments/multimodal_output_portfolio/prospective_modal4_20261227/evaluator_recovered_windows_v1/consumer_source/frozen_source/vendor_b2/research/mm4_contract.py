"""Preregistered minimal development training/actual-output profile, source-only."""
from fractions import Fraction as F

PROFILE = 'ndu.four-modal.development-N2.one-step.v2'
ORDINALS = (2, 3)
EPISODES = ('P18_08', 'P31_06')
GROUPS = ('participant:P18', 'participant:P31')
RESERVED_TEST_PARTICIPANTS = ('P17', 'P37')
PRIOR_NEGATIVE_EPISODES_RETAINED = ('P25_05', 'P30_113')
BASE_OWNER = 'f7b9ffd39ea958fa0addad90127884c603a9997ada709ba9e435130cb544ff66'
OWNER_NPZ = {'bytes': 6640040, 'sha256': '820e2228152e19ac8a56165f60d712255cc2f1a2472b0babcfe3553201aed5bd'}
OWNER_ORIGIN_JOB = '1a2b5c3c86d-d253-39824'
OWNER_ORIGIN_RESULT_SHA = '001e5a0c7106a1a6c1b0863c3274b4ebf940a826ee1c3cc8a095462d1de76fd1'
KERNEL_NPZ = {'bytes': 6668430, 'sha256': 'baa9d39123bdfe3616d48a790cefd90408bba1343005a648997f5ec976c68fff'}
KERNEL_ID = '6758321b9a15ac2ecfaf9e1c0bb8227bced3e3d62ca103a204b45e7434810666'
ENCODER_JOB = '1a2b4e3cb43-d253-36c8a'
ENCODER_COMMIT = '201f25288362cef2a6ec49e26c77b6c68ea84289'
OBSERVED_SHA = '3032ea5e97263948215fd9639447903c9538ca925a52c92e1e348e926698a3e8'
EMBEDDING_SHA = 'd3347e2e5885884b2f3297074e7a6ebce87c06aea7c211997d6f4ebc8f8a8a5c'
SELECTED_SHA = '7ac4267dbccc592657a3f93e8b77fca90a30f05eae28b03c2713921a160ad76b'
TARGET_METADATA_SHA = '62fcc374a40d8be76146c2f297901d982f7f66e6b09ca3ab9607a4b71014f00c'
STEP = 1.0 / 16.0
GAIN_MARGIN = F(1, 1 << 24)
PHASES = ('inputs', 'baseline_generation', 'targets', 'baseline_score', 'training', 'shared', 'direct', 'summary')
SCIENCE_MATRIX = {
    'selected_development_rows': 2, 'old_parameter_words_frozen': 829287,
    'new_generator_words': 16140, 'new_critic_words': 115,
    'independent_generator_residual_capacity_shared_direct': 16120,
    'modal_drive_shared_only': 20, 'critic_shared_only': 115,
    'new_zero_actuator_owner_initializations': 1, 'new_zero_critic_initializations': 1,
    'candidate_updates_shared': 1, 'candidate_updates_direct': 1, 'step': STEP,
    'full_endpoints': 2, 'direct_endpoints': 1,
    'initial_full_endpoint_split_across_two_normal_jobs': True,
    'stage_A_calls': 1102, 'stage_B_calls': 2785, 'all_named_calls': 3887,
    'stage_A_target_or_native_calls': 0,
    'independent_A_readback_normal_jobs': 1,
    'independent_A_readback_scientific_calls': 0,
    'baseline_generation_calls': 1028, 'baseline_score_calls': 463,
    'full_calls_each': 1491, 'direct_calls': 749, 'proposal_calls': 59,
    'pre_first_target_payloads': 192, 'post_supervision_shared_payloads': 192,
    'post_supervision_direct_payloads': 128,
    'total_generated_bundles': 128, 'total_generated_hard_payloads': 512,
    'new_native_workers': 2, 'native_callbacks_each_success': 39,
    'native_LINEARIZE': 16, 'native_VJP': 0, 'FD': 0, 'LP': 0,
    'new_encoder': 0, 'new_compile': 0, 'new_global_physical_VJP': 0,
    'local_critic_partial_pullbacks': 2, 'actual_q_steps': 512,
    'new_root_preparations': 6, 'actual_readout_and_four_head_calls': 38,
    'modal_actuator_calls': 56, 'actual_hard_reward_calls': 128,
    'target_descriptor_file_reads': 2, 'target_payload_file_reads': 8,
    'target_decodes': 8, 'target_cache_reuses': 2,
    'unused_static_subset_returns_are_real_outputs_not_new_head_calls': True,
    'finite_menu_not_global_network_optimization': True,
    'hardware_time_tariff_calibrated': False, 'automatic_adoption': False}

# Two separately authorized normal jobs, with a complete A return and normal
# success before ROOT may transport private targets. The sum of recorded A+B
# scientific work is bounded by1200s; operator waiting is not scientific work.
RESOURCES = {'science_seconds': 1200, 'cpu_quota_percent': 100, 'nice': 15,
    'address_space_bytes': 2 << 30, 'stream_bytes_each': 2 << 20,
    'maximum_output_files': 131072, 'outer_archive_bytes': 256 << 20,
    'native_cpu_soft_hard_each': (20, 25), 'native_address_space_each': 128 << 20,
    'phase_raw_bytes': {'inputs': 256 << 20, 'baseline_generation': 3 << 30,
        'targets': 128 << 20, 'baseline_score': 1 << 30, 'training': 256 << 20,
        'shared': 3 << 30, 'direct': 1 << 30, 'summary': 16 << 20},
    'phase_seconds': {'inputs': 120, 'baseline_generation': 600, 'targets': 1200,
        'baseline_score': 600, 'training': 120, 'shared': 600, 'direct': 300, 'summary': 60},
    'stage_A': {'normal_seconds': 900, 'child_wait_seconds': 780,
        'work_seconds': 600, 'cpu_seconds_soft': 650, 'cpu_seconds_hard': 700,
        'raw_total_bytes': 7 << 29, 'science_archive_bytes': 4 << 30,
        'minimum_free_disk_bytes': 24 << 30},
    'stage_B': {'normal_seconds': 1470, 'child_wait_seconds': 1320,
        'work_seconds_before_subtracting_actual_A': 1200,
        'cpu_seconds_soft': 1250, 'cpu_seconds_hard': 1300,
        'raw_total_bytes': 11 << 29, 'science_archive_bytes': 6 << 30,
        'minimum_free_disk_bytes': 14 << 30},
    'independent_A_readback': {'normal_seconds': 600, 'work_seconds': 480,
        'cpu_seconds_soft': 500, 'cpu_seconds_hard': 540,
        'raw_output_bytes': 64 << 20, 'archive_bytes': 128 << 20,
        'new_scientific_calls': 0, 'targets_read': 0,
        'separate_metadata_IO_not_in_A_plus_B_scientific_time': True},
    'phase_caps_are_not_separate_extra_global_time_allowances': True,
    'native_CPU_is_per_process_not_total_job_CPU': True,
    'durable_every_logical_record': True,
    'retention_cost_is_not_inferred_from_old_T3_timings': True,
    'operator_target_transfer_only_after_stage_A_complete': True}
