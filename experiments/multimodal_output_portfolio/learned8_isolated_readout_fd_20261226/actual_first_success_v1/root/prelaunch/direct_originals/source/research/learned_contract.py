"""Distinct two-block full-NDU qualification, not the old joint matrix."""
from learned_tree_plan import PRIMITIVES, READOUT_WORK, NATIVE_COMMANDS
PROFILE = 'ndu.isolated-readout-native.qualification.v1'
SCHEMA = 'ndu.isolated-readout-native.result.v1'
COUNTS = {'restore_compact_input': 1, 'fixed_readout_words': 1, 'extend_original_owner': 1, 'readout_owner': 9, 'learned_core_owner': 9, 'tree_forward': 9, 'input_forward': 9, 'walsh_initial_forward': 9, 'walsh_project': 9, 'walsh_work': 9, 'composed_forward': 189, 'learned_readout_forward': 189, 'readout_forward': 189, 'learned_readout_work': 189, 'actor': 189, 'kernel_forward': 90, 'q_rollout': 180, 'q_step': 2880, 'fixed_continuous_extension': 1, 'native_objective_independent': 9, 'c0_forward': 90, 'native_objective_cotangents': 1, 'c0_reverse': 10, 'attach_continuous_leaf_bars': 1, 'tree_pullback': 1, 'head_pullback': 21, 'learned_readout_pullback': 21, 'readout_pullback': 21, 'kernel_pullback': 10, 'q_pullback': 20, 'walsh_initial_pullback': 1, 'walsh_project_pullback': 1, 'input_pullback': 1, 'flatten_twenty_two_block_gradient': 1, 'isolated_readout_directions': 1, 'new_saved_word_native_reference': 1, 'single_root_chain': 1, 'declared_root_cost_check': 1, 'shifted_readout_owner': 8, 'frozen_graph_words': 8, 'continuous_leaf_extension': 8, 'isolated_full_NDU_central_difference': 4}
MEASURED = {'c0_scalar_forwards_returned': 180, 'c0_scalar_reverses_returned': 20, 'qvi_step_examples_returned': 5760, 'complete_head_examples_returned': 378, 'complete_tree_examples_returned': 18}
NATIVE_CALLBACKS = 807
C0_CALLBACKS = 200
INPUT_CALLBACKS = 6
CHECK_SNAPSHOTS = 17
STUDY_SNAPSHOTS = 1041
CALLS = 4403
CAPTURES = 6967
EVENTS = 2882
FRAMES = 9849
RESOURCES = {'before_science_admission_seconds': 180, 'child_address_space_bytes': 3221225472, 'child_cpu_seconds': 450, 'child_timeout_seconds': 780, 'cpu_quota_percent': 100, 'maximum_capture_frames': 32768, 'minimum_free_disk_bytes': 7516192768, 'normal_memory_bytes': 4294967296, 'normal_timeout_seconds': 900, 'old428_records_bytes': 458861014, 'outer_archive_cap_bytes': 4294967296, 'pure8_archive_bytes': 4540890, 'recorder_raw_cap_bytes': 1610612736, 'science_archive_cap_bytes': 2147483648, 'threads': 1, 'work_seconds': 600}
PURE_PROFILE = 'pure_research_group_commit_v4'

def recording_counts():
    return {'actual_named_calls': 4403, 'captures': 6967, 'events': 2882, 'frames': 9849, 'study_snapshots': 1041}
