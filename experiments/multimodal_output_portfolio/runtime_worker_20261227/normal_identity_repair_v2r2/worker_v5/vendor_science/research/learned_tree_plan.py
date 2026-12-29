"""Frozen numerical qualification; counts are plans until actual returns."""
SCHEMA = 'ndu.isolated-readout-native.minimum-plan.v1'
H = 0.0625
ATOL = 2e-13
RTOL = 0.0001
EXTRA_INITIAL_FEE = (0.0005, 0.001)
PRIMITIVES = {'tree_forward': 9, 'dynamic_trees': 9, 'static_trees': 0, 'complete_nodes': 189, 'complete_node_row_examples': 378, 'q_rollout': 180, 'q_step_batched': 2880, 'q_step_row_examples': 5760, 'native_objective_independent': 9, 'c0_forward_batches': 90, 'c0_forward_scalar_LINEARIZE': 180, 'native_objective_cotangents': 1, 'c0_reverse_batches': 10, 'c0_reverse_scalar_VJP': 20, 'tree_pullback': 1, 'q_pullback_complete_edges': 20, 'q_reverse_batched_ticks': 320, 'isolated_blocks': 2, 'central_differences': 4, 'new_saved_word_native_reference_comparisons': 280, 'old_baseline_tree_recomputations': 0, 'new_native_compiles': 0, 'hard_codec_or_score_calls': 0, 'bank_or_private_target_reads': 0, 'foundation_encoder_calls': 0, 'optimizer_or_training_updates': 0}
READOUT_WORK = {'learned_dot_multiplications': 1185408, 'learned_dot_additions': 1182384, 'learned_scale_divisions': 3024, 'mixture_multiplications': 6048, 'mixture_additions': 3024, 'mixture_scalar_complements': 1512, 'mixture_unit_endpoint_copies': 0, 'exact_F64_mass_decodes': 148176, 'exact_absolute_mass_accumulations': 148176}
NATIVE_COMMANDS = {'HELLO': 1, 'LINEARIZE': 180, 'VJP': 20, 'QUIT': 1}
