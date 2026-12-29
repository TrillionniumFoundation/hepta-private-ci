"""Two paid continuations at most, with genuine current full-state input."""
PROFILE = 'ndu.lazy-full400.max2-paid.v1'
KEY_PREFIX = 'ndu-lazy-full400-max2-29c21622-v1-'
SAME_POINT_SHA = '58b6b8de988f271dcb033c8bfeff6691a044492d196bde5658170118dcf19353'
FORWARD_SOURCES = {
    '08d556f631d689cfe848875113219d45bd98290c4d4d29dea8ea05c7f3c4607a': 'original-complete-V5-F',
    '544fbf26137484340e58b8fb0bebd924fb29e141feb4e231a7e039891037a45f': 'independent-fresh-F-bridge-v1',
}
SAMPLER_SHA = '2b7a2ca5079639d29be7957a6ba31e6e997449a9982332f612e7bef98c01f2ed'
UNITS = ('02', '03')
PACKETS = ('d5b3e58e7e560371c82bfde44b0154e457820b210aa151cd6ec75db01fecce90',
           '3236ca1723131ea42faabc1e558de9cce550f4a635e846a9afa50292c360b406')
MAX_PAID = MAX_DECISIONS = 2
MATH_WALL, CLOSE_WALL, TOTAL_WALL = 900, 180, 1080
NORMAL_WALL = 1140
CPU = (840, 900)
ADDRESS_SPACE = 3 << 30
EVIDENCE_CAP, RAW_CAP = 1 << 30, 1 << 30
ARCHIVE_CAP, FREE_DISK = 2 << 30, 4 << 30
SOURCE_CAP, FILE_CAP = 64 << 20, 96 << 20
MAX_CAPTURES, MAX_FILES, META_CAP = 1024, 12000, 32 << 20
SAMPLER_CAP, SAMPLER_RECORDS = 16 << 20, 600
EXACT_CODEC_CALLS = 13
EXACT_PACKET_CALLS, EXACT_RESTORE_CALLS = 5, 63
# (completed paid steps, actual action decisions), no third decision at depth2.
COMPLETED_PATHS = ((0, 1), (1, 2), (2, 2))
EXACT_CORE_CALLS = {(0, 1): 18, (1, 2): 42, (2, 2): 64}
EXACT_SAMPLER_RECORDS = {
    'fixed_caller_words': {(0, 1): 210, (1, 2): 230, (2, 2): 234},
    'os_urandom': {(0, 1): 214, (1, 2): 238, (2, 2): 244},
}
STATE_NAMES = ('boundary', 'active', 'age', 'escape')
SCOPE = {
    'horizon': 'one root/common4; at most two paid continuations; early Stop or terminal depth2',
    'second_step_reads_first_complete_state_raw_output_cache': True,
    'root_initializations': 1, 'common_four_blocks': 4,
    'actor_clock': 'original depth/2 and core.remaining(depth)/core.CAP at depth0 or1',
    'actual_budget_is_separate_from_legacy_actor_clock': True,
    'no_intermediate_codec_overwrites_the_state_used_by_step2': True,
    'critic_input': 'current composed16 plus original missing4 plus actual remaining resource2',
    'critic_entry_is_a_new_current_parent_adapter_not_a_fabricated_modal_Frame': True,
    'foundation_calls_in_this_unit': 0,
    'each_accepted_F_has_its_own_exact_provider_source_and_actual_normal': True,
    'unselected_conditional_branches_generated': 0,
    'ASCII94_laws_prepared_at_final_node_only': 1,
    'target_or_quality_provider_accepted': False,
    'C0_or_HIA_or_Rust_worker_calls': 0,
    'training_gradient_or_physical_randomness_proof': False,
    'external_owner_or_Agentd_commit': False,
    'local_predecessor_journal_is_not_a_durable_product_state_commit': True,
}
