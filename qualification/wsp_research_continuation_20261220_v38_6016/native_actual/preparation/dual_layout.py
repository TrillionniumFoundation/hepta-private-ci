"""Closed finite-block dual-coordinate ABI. No native or numerical work on import."""
HEADER_BYTES = 384
OUT_HEADER_BYTES = 384
TRACE_BYTES = 128
VERSION = 1
MAGIC = int.from_bytes(b"HDCBLK01", "little")
OUT_MAGIC = int.from_bytes(b"HDCOUT01", "little")
ARITHMETIC_PROFILE = 1
MAX_ROWS = 36364
MAX_BLOCK_ROWS = 512
MAX_SWEEPS = 16
DIMENSIONS = (49, 147)
BUFFER_CAP = 1048576
U64_MAX = (1 << 64) - 1
MAG = (1 << 63) - 1
SIGN = 1 << 63
EXP = 0x7ff0000000000000
FRAC = (1 << 52) - 1
ONE = 0x3ff0000000000000
HALF = 0x3fe0000000000000
TWO = 0x4000000000000000
INPUT_FIELDS = (
    "magic", "version", "dimension", "total_rows", "block_rows", "first_row",
    "sweep_index", "sweep_count", "completed_before", "arithmetic_profile",
    "state_words", "row_bytes", "input_bytes", "output_bytes", "reserved0", "reserved1",
)
BINDING_ROLES = (
    "exact_problem_sha256", "run_contract_sha256", "projected_ordered_rows_sha256",
    "objective_v_sha256", "initial_state_sha256", "preceding_output_sha256",
    "current_block_rows_sha256", "owner_generation_profile_sha256",
)
OUTPUT_FIELDS = (
    "magic", "version", "status", "failure_stage", "dimension", "total_rows",
    "block_rows", "first_row", "sweep_index", "sweep_count", "completed_before",
    "completed_in_call", "attempted_in_call", "next_first_row", "next_sweep",
    "failure_global_row",
)
TRACE_FIELDS = (
    "global_row", "ordinal_in_call", "status", "stage", "dot_word", "q_word",
    "inverse_q_word", "residual_word", "ratio_word", "step_word",
    "lambda_before_word", "lambda_after_word", "component_index",
    "failing_intermediate_word", "reserved0", "reserved1",
)
# Nonzero refusal returns 1..6 precede every output store. Status 10 and 11
# are admitted semantic outcomes with an initialized output and prefix state.
ERRORS = {
    0: "completed fixed block",
    1: "metadata mismatch",
    2: "exact extent/count mismatch",
    3: "expected-header binding mismatch",
    4: "nonfinite state or numerically negative lambda",
    5: "invalid finite normalized matrix row or nonfinite right side",
    6: "invalid initial state or schedule/previous-state convention",
    10: "zero-row structural contradiction",
    11: "nonfinite numerical intermediate or violated computed-norm invariant",
}
STAGES = {
    0: "none", 1: "dot product term", 2: "dot accumulation",
    3: "residual", 4: "reciprocal product ratio", 5: "lambda update",
    6: "step times coefficient", 7: "x update",
    8: "computed squared norm outside [1,dimension]",
}
TRACE_STATUS = {0: "unattempted", 1: "committed", 2: "redundant zero row",
                3: "zero-row contradiction", 4: "numerical refusal"}
TARGET = "hia_dual_coordinate_block_v1"
RECIPROCAL_EXPORT = "b49_reciprocal_one_two_rne"
EXPECTED_EXPORTS = (RECIPROCAL_EXPORT, TARGET)

def extents(d, m, n):
    if type(d) is not int or d not in DIMENSIONS:
        raise ValueError("dimension must be 49 or 147")
    if type(m) is not int or not 1 <= m <= MAX_ROWS:
        raise ValueError("total rows outside finite profile")
    if type(n) is not int or not 1 <= n <= min(MAX_BLOCK_ROWS, m):
        raise ValueError("block rows outside finite profile")
    return (HEADER_BYTES + 8 * (2*d + m + n*(d+1)),
            OUT_HEADER_BYTES + 8 * (2*d + m) + TRACE_BYTES*n)

def input_offsets(d, m):
    return {"v": HEADER_BYTES, "x": HEADER_BYTES + 8*d,
            "lambda": HEADER_BYTES + 16*d, "rows": HEADER_BYTES + 8*(2*d+m)}

def output_offsets(d, m):
    return {"x": OUT_HEADER_BYTES, "lambda": OUT_HEADER_BYTES+8*d,
            "scratch": OUT_HEADER_BYTES+8*(d+m),
            "trace": OUT_HEADER_BYTES+8*(2*d+m)}

