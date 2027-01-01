"""Frozen32 public calls: prior28 unchanged, four explicit batch boundaries."""
ROW_IDS = (
    "P01_256_ones", "P02_gate_equality", "P03_gate_strict",
    "P04_subnormal_scale", "P05_subnormal_nonuniform", "P06_two_labels",
    "P07_three_labels", "P08_255_ties", "R01_list_axis", "R02_short_axis",
    "R03_long_axis", "R04_uppercase", "R05_nan", "R06_infinity",
    "R07_negative_zero", "R08_above_one", "R09_zero_sum", "R10_zero_coordinate",
    "R11_below_gate", "R12_missing_checkpoint", "R13_nonempty_work",
    "R14_first_checkpoint", "R15_final_checkpoint", "R16_nonword")
POINT_IDS = ("P25_joint_floor_gradient", "P26_zero_edge_paid_backup",
             "R27_below_new_floor", "R28_unnormalized_complete_row")
BATCH_IDS = ("P29_full_batch64", "R30_second_row_domain",
             "R31_batch_budget", "R32_batch_final_callback")
CASE_IDS = ROW_IDS + POINT_IDS + BATCH_IDS
POSITIVE_IDS = ROW_IDS[:8] + POINT_IDS[:2] + BATCH_IDS[:1]
REFERENCE_IDS = ROW_IDS[:8] + POINT_IDS[:2]
SCIENCE_SECONDS, SUPERVISOR_SECONDS, TREE_SECONDS = 240, 270, 300
AS_BYTES, FILE_CAP, TOTAL_CAP, FILE_COUNT = 536870912, 8388608, 67108864, 256
JSON_WRITER_CAP = 8388608
DECIMAL_TOLERANCE = "1e-40"
ROW_LIMITS = dict(word_decode=256, gate=256, division=256, sort_compare=1793,
    sort_assign=2048, sort_pass=8, increment=255, checkpoint=289,
    source_fraction=1, output_fraction=256)
ROW_RESERVATION, BATCH_RESERVATION, POINT_RESERVATION = 5418, 346754, 80000000
PROFILE_WORDS = {
    "delta": "3ff0000000000000", "rho": "3f947ae147ae147b",
    "lambda": "3f747ae147ae147b", "beta": "3fb999999999999a",
    "M": "4022000000000000", "rate": "3fa0000000000000"}
WORK_KINDS = frozenset(("admission", "normalization_add", "utility_sum",
    "leaf_term_admission", "evaluation_attempt", "joint_leaf_term", "exact_leaf_product",
    "point_bound_reserved", "frank_wolfe_update", "add", "sub", "neg", "mul", "div",
    "scale", "divide_integer", "point", "rational", "square", "sqrt_bounds", "intersect",
    "interval", "range_reduction", "cosh_reserved", "inverse_reserved"))
NORMAL_TOP = (
    "SOURCE_BEFORE.json", "RESOURCE_BEFORE.json", "FIXTURE_PLAN.json",
    "IMPORTS_CANDIDATE.json", "LIBRARY_BEFORE.json", "LIBRARY_AFTER.json",
    "IMPORTS_SEALED.json", "CANDIDATE_SEAL.json", "IMPORTS_REFERENCE.json",
    "REFERENCE_TOTALS.json", "ROW_RELATIONS.json", "SOURCE_AFTER.json",
    "RESOURCE_AFTER.json", "IMPORTS_FINAL.json", "QUALIFICATION.json",
    "SECONDARY_ERRORS.json", "ARTIFACT_MANIFEST.json")
TOP_FILES = frozenset(NORMAL_TOP + ("FAILURE.json",))
CASE_FILES = ("INPUT.json", "ENTERED.json", "RETURNED.json", "WORK.json", "CHECK.json")
REFERENCE_FILES = ("ENTERED.json", "RETURNED.json", "CHECK.json")


def allowed(name):
    if name in TOP_FILES:
        return True
    parts = name.split("/")
    if len(parts) != 3:
        return False
    if parts[0] == "cases" and parts[1] in CASE_IDS:
        return parts[2] in CASE_FILES + ("OBSERVATION_FAILURE.json",)
    if parts[0] == "reference" and parts[1] in REFERENCE_IDS:
        return parts[2] in REFERENCE_FILES + ("OBSERVATION_FAILURE.json",)
    return False


def normal_names():
    return set(NORMAL_TOP) | {
        "cases/" + name + "/" + tail for name in CASE_IDS for tail in CASE_FILES} | {
        "reference/" + name + "/" + tail for name in REFERENCE_IDS for tail in REFERENCE_FILES}
