"""Fixed successful-producer saved-only readback; no automatic actual admission."""
KEY = 'ndu-iterative-J-saved-reader-29c21622-v1r1'
ROOT = '/home/qian-qi/HeptaRuntimeTasks/' + KEY
PROFILE = 'ndu.iterative-J.saved-originals-reader.v1r1'
PRODUCER_KEY = 'ndu-shared-W-iterative-J-29c21622-data-v1'
PRODUCER_ROOT = '/data/HeptaRuntimeTasks/' + PRODUCER_KEY
PRODUCER_SOURCE = '20e1432b7cacb63d38556d765a499e060029b5055ff590e0df0f79a86cf69775'
PRODUCER_ZIP = {'bytes':5062445,'sha256':'bba10e4a163ab7248b3634fe4a4748cf2d302a3559224436a481415061e3d7d5'}
PARENT_SOURCE = 'd7ab7363c420fdd1b3528bdd850ef9759552f770cb5dee63ff3c037b9956974e'
FORWARD_SOURCE = '08d556f631d689cfe848875113219d45bd98290c4d4d29dea8ea05c7f3c4607a'
REPLAY_SOURCE = '3e7cd4b459033deaa4e36bbb0fe4515db5c2812b175ae1559b289a74458a0553'
START_W = {'bytes': 1572864, 'sha256': '4418e8d455b108077c6b60a1da05ab8fe8573012f4e45176ab1df0b4e4fb3433'}
COLUMNS = ('J','H_T','H_I','H_A','H_V')
WORK, CLOSE, TOTAL, NORMAL = 10800, 900, 11700, 12000
CPU_SOFT, CPU_HARD, ADDRESS_SPACE = 10800, 11700, 6*(1<<30)
MAX_CAPTURES, MAX_INPUT_FILES, MAX_SCOPES = 32768, 200512, 5
REVIEW_FLAGS = ('producer_source_and_peer_reviewed','actual_complete_normal_admitted',
    'actual_archive_and_receipt_pins_reviewed','same_key_attempts_reconciled',
    'resources_currently_observed','saved_only_scope_and_limits_approved')
def resources():
    return {'work_seconds':WORK,'closing_seconds':CLOSE,'absolute_seconds':TOTAL,
        'normal_seconds':NORMAL,'cpu_soft_seconds':CPU_SOFT,'cpu_hard_seconds':CPU_HARD,
        'address_space_bytes':ADDRESS_SPACE,'input_archive_bytes':25*(1<<30),
        'input_member_bytes':128*(1<<20),'input_members':MAX_INPUT_FILES,
        'output_bytes':2*(1<<30),'free_bytes_required':5*(1<<30),
        'max_retained_captures':MAX_CAPTURES,'max_scopes':MAX_SCOPES,
        'cas_LRU_bytes':96*(1<<20),'selected_value_cache_entries':6,
        'new_model_native_codec_target_calls':0,'whole_gradient_or_codec_recomputed':False}

PRODUCER_REVIEW_FLAGS = ('source_and_exact_dependency_review_passed', 'accepted_NDU_only_project_trial_full_normals_archives_and_reader_admitted', 'original_two_F_full_normals_caches_and_same_point_admitted', 'actual_current_combined_environment_and_resources_admitted', 'actual_native_compatibility_and_original_checkpoint_admitted', 'four_endpoint_old_exposed_export_releases_authorized', 'new_key_attempts_reconciled', 'conditional_gradient_and_optional_H_scope_admitted')
