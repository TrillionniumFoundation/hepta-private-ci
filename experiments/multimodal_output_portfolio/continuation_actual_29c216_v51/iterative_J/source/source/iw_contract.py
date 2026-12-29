"""A new bounded two-proposal profile; no execution facts on import."""
PROFILE = 'ndu.shared-W.iterative-J.two-proposals.v1'
KEY = 'ndu-shared-W-iterative-J-29c21622-v1'
ROOT = '/home/qian-qi/HeptaRuntimeTasks/' + KEY
PARENT_SOURCE = 'd7ab7363c420fdd1b3528bdd850ef9759552f770cb5dee63ff3c037b9956974e'
FORWARD_SOURCE = '08d556f631d689cfe848875113219d45bd98290c4d4d29dea8ea05c7f3c4607a'
REPLAY_SOURCE = '3e7cd4b459033deaa4e36bbb0fe4515db5c2812b175ae1559b289a74458a0553'
START_W = {'bytes': 1572864, 'sha256': '4418e8d455b108077c6b60a1da05ab8fe8573012f4e45176ab1df0b4e4fb3433'}
START_RESULT = {'bytes': 8664, 'sha256': 'a764eacf2685aa9c55ee7e88a21eb7b2e2a47524b7f14d5479c7ece40faa04c5'}
START_READER_RESULT = {'bytes': 5996, 'sha256': '55b570567911c10da1645f5b180ae5c4fa9d49029260642cebf792ccd8c1bc2a'}
SHAPE = (768, 512)
COLUMNS = ('J', 'H_T', 'H_I', 'H_A', 'H_V')
PACKETS = ('d5b3e58e7e560371c82bfde44b0154e457820b210aa151cd6ec75db01fecce90',
           '3236ca1723131ea42faabc1e558de9cce550f4a635e846a9afa50292c360b406')
PARAMETER = 'language_model.embedding_projection.weight'
MAX_PROPOSALS, STEP = 2, 1.0 / 16.0
META_CAP, SOURCE_CAP = 16 << 20, 32 << 20
WORK, CLOSE, TOTAL, NORMAL = 18000, 1800, 19800, 20100
ADDRESS_SPACE = 16 << 30
EVIDENCE, RAW, ARCHIVE, FREE_DISK = 24 << 30, 23 << 30, 25 << 30, 64 << 30
MAX_FILES, MAX_CAPTURES, MAX_SCOPES = 200000, 32768, 5
RUN_METADATA = 256 << 20


def resources():
    return {'work_wall_seconds': WORK, 'closing_wall_seconds': CLOSE,
        'absolute_wall_seconds': TOTAL, 'normal_wall_seconds': NORMAL,
        'cpu_soft_hard': [18000, 19800], 'address_space_bytes': ADDRESS_SPACE,
        'one_cpu_affinity': True, 'maximum_native_sessions': 4,
        'per_native_cpu_soft_hard': [20, 25], 'per_native_address_space': 128 << 20,
        'maximum_native_additional_cpu_hard': 100,
        'evidence_bytes_all_scopes': EVIDENCE, 'unique_raw_bytes_all_scopes': RAW,
        'maximum_files_all_scopes': MAX_FILES, 'maximum_captures_all_scopes': MAX_CAPTURES,
        'maximum_scopes': MAX_SCOPES, 'metadata_bytes': RUN_METADATA,
        'archive_bytes': ARCHIVE, 'free_disk_bytes': FREE_DISK,
        'new_foundation_calls': 0, 'max_new_N2_forwards': 4,
        'max_new_proposals': MAX_PROPOSALS, 'max_new_accepted_owners': MAX_PROPOSALS,
        'max_new_linear': 32, 'max_new_pool': 32, 'max_shared_8_output_VJP': 2,
        'automatic_retry': False, 'same_point_regeneration_must_match_previous_words': True,
        'caps_are_not_measured_usage_or_success_guarantees': True}


def endpoint_counts(live):
    # Public input decoding occurs once in the separate origin scope. Each
    # endpoint therefore has 144 codec decodes, not the old standalone 152.
    if type(live) is not bool: raise TypeError('Explicit current/trial lifetime')
    from eg_contract import counts
    from sw_contract import trial_counts
    result = dict(counts() if live else trial_counts())
    result['codec_decode'] -= 8
    return result


REVIEW_FLAGS = ('source_and_exact_dependency_review_passed',
    'accepted_NDU_only_project_trial_full_normals_archives_and_reader_admitted',
    'original_two_F_full_normals_caches_and_same_point_admitted',
    'actual_current_combined_environment_and_resources_admitted',
    'actual_native_compatibility_and_original_checkpoint_admitted',
    'four_endpoint_old_exposed_export_releases_authorized',
    'new_key_attempts_reconciled', 'conditional_gradient_and_optional_H_scope_admitted')
