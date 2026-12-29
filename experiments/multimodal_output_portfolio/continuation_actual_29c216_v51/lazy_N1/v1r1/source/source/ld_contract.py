"""One new input-conditioned path, source-only until an actual root invocation."""
PROFILE = 'ndu.lazy-selected-branch.typed-full400.n1.v1r1'
KEY_PREFIX = 'ndu-lazy-selected-branch-29c21622-v1r1-'
SAME_POINT_SHA = '58b6b8de988f271dcb033c8bfeff6691a044492d196bde5658170118dcf19353'
FORWARD_SOURCES = {
    '08d556f631d689cfe848875113219d45bd98290c4d4d29dea8ea05c7f3c4607a': 'original-complete-V5-F',
    '544fbf26137484340e58b8fb0bebd924fb29e141feb4e231a7e039891037a45f': 'independent-fresh-F-bridge-v1',
}
SAMPLER_SHA = '2b7a2ca5079639d29be7957a6ba31e6e997449a9982332f612e7bef98c01f2ed'
UNITS = ('02', '03')
PACKETS = ('d5b3e58e7e560371c82bfde44b0154e457820b210aa151cd6ec75db01fecce90',
           '3236ca1723131ea42faabc1e558de9cce550f4a635e846a9afa50292c360b406')
MATH_WALL, CLOSE_WALL, TOTAL_WALL = 900, 180, 1080
NORMAL_WALL = 1140
CPU = (840, 900)
ADDRESS_SPACE = 3 << 30
EVIDENCE_CAP, RAW_CAP = 1 << 30, 1 << 30
ARCHIVE_CAP, FREE_DISK = 2 << 30, 4 << 30
SOURCE_CAP, FILE_CAP = 64 << 20, 96 << 20
MAX_CAPTURES, MAX_FILES, META_CAP = 1024, 12000, 32 << 20
SAMPLER_CAP, SAMPLER_RECORDS = 16 << 20, 600
EXACT_CORE_CALLS = {'stop': 18, 'paid': 40}
EXACT_CODEC_CALLS = 13
EXACT_PACKET_CALLS, EXACT_RESTORE_CALLS = 5, 63
EXACT_SAMPLER_RECORDS = {
    'fixed_caller_words': {'stop': 210, 'paid': 214},
    'os_urandom': {'stop': 214, 'paid': 220},
}
SCOPE = {
    'horizon': 'one common prefix, one action, at most one internal event and one continuation',
    'authored_without_model_execution': True,
    'fresh_foundation_encoder_calls_in_this_unit': 0,
    'actual_saved_F_is_revalidated_then_reused': True,
    'each_F_retains_its_own_original_normal_and_exact_provider_source': True,
    'selected_state_is_exact_StateWords_not_qvi_State_arrays_ABI': True,
    'new_initial_state_and_selected_conditional_generation': True,
    'unselected_conditional_branches_generated': 0,
    'common_four_blocks_really_run': True,
    'ASCII94_laws_prepared_only_for_first_visible_text_slot_of_selected_node': 1,
    'target_or_quality_provider_accepted': False,
    'C0_or_HIA_or_Rust_worker_calls': 0,
    'hard_codec_or_random_word_derivative_claimed': False,
    'online_weight_update_or_Agentd_owner_commit': False,
    'arbitrary_new_media_shape_or_multi_step_policy_claimed': False,
}
