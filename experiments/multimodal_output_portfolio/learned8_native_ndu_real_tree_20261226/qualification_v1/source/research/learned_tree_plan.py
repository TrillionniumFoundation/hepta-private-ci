"""Source-only minimum matrix; no model import or execution authority."""

SCHEMA = "ndu.learned8-native-real-tree.minimum-plan.v1"
H, ATOL, RTOL, REFERENCE_ATOL = 2.0 ** -13, 1e-8, 2e-5, 2e-12
N, PARAMETER_WORDS, PARAMETER_BLOCKS = 2, 829263, 22
EXTRA_INITIAL_FEE = (1 / 2000, 2 / 2000)
TREE_CASES = (
    ("zero_mix_compatibility", False, False),
    ("nonzero_base", False, True),
    ("joint_h_plus", False, True), ("joint_h_minus", False, True),
    ("joint_half_plus", False, True), ("joint_half_minus", False, True),
    ("same_owner_static", True, True),
)
FD_CASES = (
    ("joint_h", "joint_h_plus", "joint_h_minus", H),
    ("joint_half", "joint_half_plus", "joint_half_minus", H / 2),
)
# Exact numerical cardinalities. The outer's full constructor/read/capture
# contract is separate and must be frozen before execution.
PRIMITIVES = {
    "tree_forward": 7, "dynamic_trees": 6, "static_trees": 1,
    "input_forward": 7, "walsh_initial_forward": 7,
    "walsh_project": 7, "walsh_work": 7,
    "q_rollout": 120, "q_step_batched": 1920, "q_step_row_examples": 3840,
    "complete_nodes": 127, "complete_node_row_examples": 254,
    "actor_calls_including_forced_emit": 127, "innovation_kernel_forward": 60,
    "composed_forward": 127, "learned_readout_forward": 127,
    "legacy_readout_forward_nested": 127, "learned_readout_work": 127,
    "head_affine_matmuls": 508, "native_objective_independent": 6,
    "native_dynamic_objectives": 5, "native_static_objectives": 1,
    "zero_mix_new_C0_calls": 0,
    "c0_forward_batches": 50, "c0_forward_scalar_LINEARIZE": 100,
    "native_objective_cotangents": 1,
    "c0_reverse_batches": 10, "c0_reverse_scalar_VJP": 20,
    "tree_pullback": 1, "head_pullback": 21, "learned_readout_pullback": 21,
    "legacy_readout_pullback_nested": 21, "innovation_kernel_pullback": 10,
    "q_pullback_complete_edges": 20, "q_reverse_batched_ticks": 320,
    "walsh_initial_pullback": 1, "walsh_project_pullback": 1, "input_pullback": 1,
    "joint_direction_parameter_blocks": 22, "joint_direction_embedding_arrays": 1,
    "whole_tree_missing_mask_FD": 0, "central_differences": 2,
    "new_saved_word_native_reference_comparisons": 280,
    "static_moment_fee_translation_exp_calls": 1,
    "static_moment_fee_translation_scalar_multiplies": 2,
    "old_baseline_tree_recomputations": 0, "old_qualification_matrix_replays": 0,
    "new_native_compiles": 0, "foundation_encoder_calls": 0,
    "bank_or_private_target_reads": 0, "hard_codec_or_score_calls": 0,
    "optimizer_or_training_updates": 0,
}
NATIVE_COMMANDS = {"HELLO": 1, "LINEARIZE": 100, "VJP": 20, "QUIT": 1}
# Zero mixture still computes the endpoint and exact mass admission.
# Five nonzero dynamic trees and the static tree use interior mixtures.
READOUT_WORK = {
    "learned_dot_multiplications": 796544, "learned_dot_additions": 794512,
    "learned_scale_divisions": 2032, "mixture_multiplications": 3392,
    "mixture_additions": 1696, "mixture_scalar_complements": 848,
    "mixture_unit_endpoint_copies": 0, "exact_F64_mass_decodes": 99568,
    "exact_absolute_mass_accumulations": 99568,
}
FORBIDDEN = (
    "bank_observations", "bank_targets", "decode", "serialize", "compose",
    "emit", "emit_all", "score_leaf", "score_tree", "proposal_pair",
    "proposal_compose", "evaluate_actual", "evaluate_proposal",
    "external_ce_cotangents", "old_baseline_forward", "new_compile",
)
EXECUTION_AUTHORIZED = False
FULL_WRAPPER_COUNT_CONTRACT_FROZEN = False
