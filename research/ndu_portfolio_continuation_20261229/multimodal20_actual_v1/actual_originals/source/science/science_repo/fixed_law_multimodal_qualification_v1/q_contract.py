"""Twenty fixed calls, complete saved inputs, then eleven independent point calls."""
CASE_IDS = (
    "P01_single_modality", "P02_joint_interior", "P03_joint_boundary",
    "P04_four_modality_tie", "P05_opposite_paired_law", "P06_same_paired_law",
    "P07_zero_eta_complete_inputs", "P08_four_by256_floor",
    "P09_paid_support_choice", "P10_reservation_stop",
    "R01_negative_eta", "R02_excess_total_eta", "R03_float_eta",
    "R04_missing_predictions", "R05_unpaired_leaf", "R06_missing_model_bundle",
    "R07_below_probability_floor", "R08_unnormalized_row",
    "R09_negative_conditional_law", "R10_hidden_terminal_fee")
ERRORS = (
    ("ValueError", "modality utility must be nonnegative and at most one"),
    ("ValueError", "modality utility sum must not exceed one"),
    ("TypeError", "modality utility: exact Fraction required"),
    ("ValueError", "every declared context needs a complete prediction table"),
    ("TypeError", "each scenario needs every modality context and outcome"),
    ("ValueError", "same complete model bundle axis at every modality/context required"),
    ("ValueError", "prediction: probability outside the declared range"),
    ("ValueError", "prediction: row must already sum to one"),
    ("ValueError", "conditional law: probability outside the declared range"),
    ("ValueError", "terminal fees need an explicit internal charging node"))
POINT_COUNTS = dict(zip(CASE_IDS[:10], (1, 1, 1, 1, 1, 1, 1, 1, 3, 0)))
PROFILE_WORDS = {
    "delta": "3ff0000000000000", "rho": "3f947ae147ae147b",
    "lambda": "3f747ae147ae147b", "beta": "3fb999999999999a",
    "M": "4022000000000000", "rate": "3fa0000000000000"}
SCIENCE_SECONDS, SUPERVISOR_SECONDS, TREE_SECONDS = 240, 270, 300
AS_BYTES, FILE_CAP, TOTAL_CAP, FILE_COUNT = 536870912, 4194304, 8388608, 192
JSON_WRITER_CAP = 2097152
MAX_POINTS, MAX_BACKUPS, MAX_REFERENCE_ROOTS = 11, 5, 5
WORK_KINDS = frozenset(("admission", "normalization_add", "utility_sum",
    "leaf_term_admission", "evaluation_attempt", "joint_leaf_term", "exact_leaf_product",
    "point_bound_reserved", "frank_wolfe_update", "add", "sub", "neg", "mul", "div",
    "scale", "divide_integer", "point", "rational", "square", "sqrt_bounds", "intersect",
    "interval", "range_reduction", "cosh_reserved", "inverse_reserved"))
DECIMAL_TOLERANCE = "1e-65"
TOP_FILES = frozenset((
    "SOURCE_BEFORE.json", "SOURCE_AFTER.json", "RESOURCE_BEFORE.json",
    "RESOURCE_AFTER.json", "IMPORTS_CANDIDATE.json", "IMPORTS_FINAL.json",
    "FIXTURES.json", "CANDIDATE_SEAL.json", "REFERENCE_TOTALS.json",
    "ANALYTIC_RELATIONS.json", "QUALIFICATION.json", "FAILURE.json",
    "SECONDARY_ERRORS.json", "ARTIFACT_MANIFEST.json"))


def allowed(name):
    if name in TOP_FILES:
        return True
    parts = name.split("/")
    if len(parts) == 3 and parts[0] == "cases" and parts[1] in CASE_IDS:
        return parts[2] in ("INPUT.json", "ENTERED.json", "RETURNED.json", "CHECK.json")
    if len(parts) == 3 and parts[0] == "reference" and parts[1] in CASE_IDS[:10]:
        return parts[2] in tuple("point_%02d_%s.json" % (i, stage)
            for i in range(POINT_COUNTS[parts[1]])
            for stage in ("ENTERED", "RETURNED", "CHECK"))
    return False
