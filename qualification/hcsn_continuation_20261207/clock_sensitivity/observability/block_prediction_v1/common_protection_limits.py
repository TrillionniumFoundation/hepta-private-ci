"""Frozen maximum counters for all 8 points, including all 63 supports.

Operation counts are named scalar categories/positions, not hardware FLOPs.
An ineligible support or abstention can use less; no unused budget is reused.
"""

POINTS = 8
SUPPORTS = 63
CHECKPOINTS_PER_POINT = 66  # gradient, whitening, 63 supports, final direction
PER_POINT_RAW_BYTES = 12 * 1024 * 1024
PER_CHECKPOINT_RAW_BYTES = 4 * 1024 * 1024
CAPS = {
    "metadata_read_attempts": 101,
    "metadata_bytes_read": 1320678,
    "npz_read_attempts": 32,
    "npz_bytes_read": 48806968,
    "selected_array_attempts": 88,
    "decoded_arrays": 88,
    "decoded_raw_bytes": 22764992,
    "input_finite_check_positions": 2845624,
    "matrix_attempts": 1104,
    "matrix_scalar_multiplies": 20658288,
    "dot_attempts": 4712,
    "dot_scalar_multiplies": 193248,
    "norm_attempts": 2232,
    "norm_positions": 127584,
    "triangular_vector_attempts": 56,
    "triangular_rows": 4200,
    "triangular_scalar_divisions": 4200,
    "triangular_scalar_subtractions": 4200,
    "kkt_lstsq_attempts": 504,
    "kkt_design_elements": 8952,
    "multiply_positions": 21504,
    "divide_positions": 5456,
    "subtract_positions": 14424,
    "add_positions": 288,
    "identity_bound_positions": 48,
    "triangle_extract_positions": 45000,
    "index_copy_positions": 5376,
    "assignment_positions": 70472,
    "reduction_positions": 6144,
    "finite_positions": 171464,
    "input_validation_positions": 47344,
    "scalar_metadata_operations": 9648,
    "support_selection_candidates_inspected": 504,
    "new_direction_proposals": 8,
    "journal_completed_checkpoints": 528,
    "journal_raw_array_bytes": 128 * 1024 * 1024,
}
NO_EXECUTIONS = ("predictive_fit", "finite_trial", "new_target", "future", "teacher", "encoder", "kernel", "new_curvature")
