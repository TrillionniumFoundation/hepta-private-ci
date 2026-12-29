"""Frozen finite full-NDU matrix; counts are plans, never substitutes for actuals."""
from learned_tree_plan import PRIMITIVES, READOUT_WORK, NATIVE_COMMANDS

PROFILE = "ndu.learned8-native-real-tree.qualification.v1"
SCHEMA = "ndu.learned8-native-real-tree.result.v1"
COUNTS = {
    "restore_compact_input": 1, "restore_saved_baseline": 1,
    "fixed_readout_words": 1, "extend_original_owner": 2,
    "readout_owner": 6, "learned_core_owner": 6,
    "input_owner": 4, "head_owner": 4, "walsh_initial_owner": 4,
    "tree_forward": 7, "input_forward": 7, "walsh_initial_forward": 7,
    "walsh_project": 7, "walsh_work": 7,
    "composed_forward": 127, "learned_readout_forward": 127,
    "readout_forward": 127, "learned_readout_work": 127,
    "actor": 127, "kernel_forward": 60, "q_rollout": 120, "q_step": 1920,
    "zero_mix_old_words_check": 1, "fixed_joint_direction": 1,
    "fixed_continuous_extension": 1, "native_objective_independent": 6,
    "c0_forward": 50, "native_objective_cotangents": 1, "c0_reverse": 10,
    "attach_continuous_leaf_bars": 1, "tree_pullback": 1,
    "head_pullback": 21, "learned_readout_pullback": 21, "readout_pullback": 21,
    "kernel_pullback": 10, "q_pullback": 20, "walsh_initial_pullback": 1,
    "walsh_project_pullback": 1, "input_pullback": 1,
    "flatten_twenty_two_block_gradient": 1, "full_direction_pairing": 1,
    "new_saved_word_native_reference": 1, "single_root_chain": 1,
    "declared_root_cost_check": 2, "shifted_twenty_two_block_owner": 4,
    "continuous_leaf_extension": 4, "new_full_NDU_central_difference": 2,
    "same_owner_static_root_check": 1, "static_moment_translation": 1,
}
MEASURED = {
    "c0_scalar_forwards_returned": 100, "c0_scalar_reverses_returned": 20,
    "qvi_step_examples_returned": 3840, "complete_head_examples_returned": 254,
    "complete_tree_examples_returned": 14,
}
# 487 native rows: 2 worker-start + 3 kinds of request/return pairs
# (122 protocol commands, 100 scalar forwards, 20 scalar reverses) + terminal.
NATIVE_CALLBACKS = 2 + 2 * (122 + 100 + 20) + 1
C0_CALLBACKS = 2 * (50 + 10)
INPUT_CALLBACKS = 6
# baseline loader is one complete metered return; no duplicate unmetered model.
# 10 check snapshots, four FD scalar snapshots and one final result snapshot.
CHECK_SNAPSHOTS = 10
STUDY_SNAPSHOTS = INPUT_CALLBACKS + NATIVE_CALLBACKS + 2 + C0_CALLBACKS + CHECK_SNAPSHOTS + 4 + 1
CALLS = sum(COUNTS.values())
CAPTURES = 2 * CALLS - COUNTS["q_step"] + STUDY_SNAPSHOTS
EVENTS = COUNTS["q_step"] + 2  # plus exactly the two final ledger events
FRAMES = CAPTURES + EVENTS
RESOURCES = {
    "work_seconds": 600, "child_timeout_seconds": 780, "normal_timeout_seconds": 900,
    "child_cpu_seconds": 450, "child_address_space_bytes": 3 << 30,
    "normal_memory_bytes": 4 << 30, "cpu_quota_percent": 100, "threads": 1,
    "recorder_raw_cap_bytes": 1536 << 20, "science_archive_cap_bytes": 2 << 30,
    "outer_archive_cap_bytes": 4 << 30, "minimum_free_disk_bytes": 7 << 30,
    "maximum_capture_frames": 32768, "before_science_admission_seconds": 180,
    "old428_records_bytes": 458861014, "pure8_archive_bytes": 4540890,
}
PURE_PROFILE = "pure_research_group_commit_v4"

def recording_counts():
    return {"actual_named_calls": CALLS, "captures": CAPTURES,
            "events": EVENTS, "frames": FRAMES, "study_snapshots": STUDY_SNAPSHOTS}
