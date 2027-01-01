"""Literal case identities, output names and finite qualification limits."""

POSITIVE_IDS = (
    "P01_h_zero", "P02_q_zero_d_nonzero", "P03_j_zero",
    "P04_l_zero_x_four", "P05_noncommuting_three", "P06_full_four_j32_m31",
    "P07_legal_negative_direction", "P08_rare_rate_2m63", "P09_one_state_d_zero",
)
REJECTION_CODES = (
    ("R01_path_type", "PATH_TYPE"),
    ("R02_five_states", "STATE_DIMENSION"),
    ("R03_mutable_generator", "GENERATOR_TUPLE"),
    ("R04_direction_row_shape", "MATRIX_COLUMNS"),
    ("R05_scalar_bool", "FRACTION_TYPE"),
    ("R06_input_65_bits", "INPUT_BITS_OR_DENOMINATOR"),
    ("R07_zero_rate", "POSITIVE_FIXED_RATE"),
    ("R08_negative_horizon", "NONNEGATIVE_FIXED_HORIZON"),
    ("R09_zero_step", "FEASIBLE_STEP_RANGE"),
    ("R10_step_above_one", "FEASIBLE_STEP_RANGE"),
    ("R11_bool_j", "POISSON_CUTOFF"),
    ("R12_j_above_cap", "POISSON_CUTOFF"),
    ("R13_even_degree", "ODD_TAYLOR_DEGREE"),
    ("R14_degree_above_cap", "ODD_TAYLOR_DEGREE"),
    ("R15_mean_above_four", "POISSON_MEAN_CAP"),
    ("R16_generator_row_sum", "GENERATOR_ROW_SUM"),
    ("R17_direction_row_sum", "DIRECTION_ROW_SUM"),
    ("R18_negative_offdiagonal", "GENERATOR_OFFDIAGONAL"),
    ("R19_negative_endpoint", "ENDPOINT_OFFDIAGONAL"),
    ("R20_base_exit_above_rate", "GENERATOR_EXIT_ABOVE_FIXED_RATE"),
    ("R21_endpoint_exit_above_rate", "ENDPOINT_EXIT_ABOVE_FIXED_RATE"),
    ("R22_operation_budget", "WORK_LIMIT"),
    ("R23_preexpired_deadline", "DEADLINE"),
)
REJECTION_IDS = tuple(row[0] for row in REJECTION_CODES)
CASE_IDS = POSITIVE_IDS + REJECTION_IDS
REFERENCE_WORK = (10464, 10464, 10464, 10464, 32566, 74156, 10464, 10464, 1706)
REFERENCE_KINDS = {
    1: (3, 8, 6, 2, 774, 4, 647, 262),
    2: (9, 14, 12, 8, 5144, 10, 4237, 1030),
    3: (19, 22, 20, 18, 16182, 20, 13975, 2310),
    4: (33, 32, 30, 32, 36960, 34, 32933, 4102),
}
REFERENCE_KIND_NAMES = ("input", "check", "compare", "abs", "add", "sub", "mul", "div")
CONTROL_NAMES = (
    "INPUT_CASES.json", "SOURCE_BEFORE.json", "RESOURCE_BEFORE.json",
    "MODULE_BINDINGS_CANDIDATE.json", "CALL_EVENTS.jsonl", "CANDIDATE_SEAL.json",
    "REFERENCE_IMPORT_BOUNDARY.json", "MODULE_BINDINGS_REFERENCE.json",
    "REFERENCE_SEAL.json", "HAND_ANCHORS.json", "QUALIFICATION.json",
    "SOURCE_AFTER.json", "RESOURCE_AFTER.json", "TERMINAL_GATE.json",
    "ENTRY_RECEIPT.json", "SCIENCE_MANIFEST.json",
)
NORMAL_NAMES = tuple(sorted(
    CONTROL_NAMES + tuple("candidate/" + x + ".json" for x in CASE_IDS)
    + tuple("reference/" + x + ".json" for x in POSITIVE_IDS)
    + tuple("comparison/" + x + ".json" for x in POSITIVE_IDS)))
ALLOWED_NAMES = frozenset(NORMAL_NAMES + ("FAILURE.json",))
PHASE_NS = 240_000_000_000
CALL_NS = 5_000_000_000
ADDRESS_SPACE = 512 * 1024 * 1024
FILE_LIMIT = 2 * 1024 * 1024
TOTAL_LIMIT = 32 * 1024 * 1024
MAX_FILES = 128
CONTROL_LIMIT = 65536
POSITIVE_RECORD_LIMIT = 1442752
REJECTION_RECORD_LIMIT = 16384
REFERENCE_RECORD_LIMIT = 1064312
COMPARISON_RECORD_LIMIT = 524432
CANDIDATE_WIRE_BITS = 65536
REFERENCE_WIRE_BITS = 18432
COMPARISON_WIRE_BITS = 131072
FREEZE_SCHEMA = "hepta.uniformization-qualification.source-freeze.v1"


def record_limit(name: str) -> int:
    if name not in ALLOWED_NAMES:
        raise ValueError("UNDECLARED_ARTIFACT:" + name)
    if name.startswith("candidate/P"):
        return POSITIVE_RECORD_LIMIT
    if name.startswith("candidate/R"):
        return REJECTION_RECORD_LIMIT
    if name.startswith("reference/"):
        return REFERENCE_RECORD_LIMIT
    if name.startswith("comparison/"):
        return COMPARISON_RECORD_LIMIT
    return CONTROL_LIMIT
