"""Frozen twenty-case scope; no candidate or reference imports."""
CASE_IDS = (
    "P01_interior", "P02_boundary", "P03_degenerate_tie", "P04_paid_support",
    "P05_unvisited_upper", "P06_no_evaluation", "P07_shared_zero_history",
    "P08_reservation_stop", "P09_context_and_risk", "P10_boundary_point",
    "R01_unnormalized_prediction", "R02_below_floor", "R03_unnormalized_law",
    "R04_unknown_fee", "R05_self_child", "R06_float_prediction",
    "R07_unobserved_online", "R08_bad_weight_sum", "R09_absent_support",
    "R10_preexpired")
ERRORS = (
    ("ValueError", "prediction row must already sum to one"),
    ("ValueError", "prediction must lie in [1/16,1]"),
    ("ValueError", "conditional law must already sum to one"),
    ("TypeError", "every support needs a complete node-fee tuple"),
    ("ValueError", "children must be strictly earlier node indices"),
    ("TypeError", "prediction: exact Fraction required"),
    ("ValueError", "unobserved online predictions are outside this interface"),
    ("ValueError", "weights must already sum to one"),
    ("ValueError", "point support is absent from the declared legal catalog"),
    ("OptimizationDeadline", "persistent optimization deadline"))
ANCHORS = CASE_IDS[:5]
POINT_CAPS = dict(zip(CASE_IDS[:10], (1, 8, 1, 3, 1, 0, 2, 0, 3, 1)))
PROFILE_WORDS = {
    "delta": "3ff0000000000000", "rho": "3f947ae147ae147b",
    "lambda": "3f747ae147ae147b", "beta": "3fb999999999999a",
    "M": "4010000000000000", "rate": "3fa0000000000000"}
SCIENCE_SECONDS, SUPERVISOR_SECONDS, TREE_SECONDS = 240, 270, 300
AS_BYTES, FILE_CAP, TOTAL_CAP, FILE_COUNT = 536870912, 4194304, 8388608, 192
JSON_WRITER_CAP = 2097152
MAX_POINTS, MAX_BACKUPS, MAX_REFERENCE_ROOTS = 20, 22, 27
DECIMAL_TOLERANCE = "1e-65"
TOP_FILES = frozenset((
    "SOURCE_BEFORE.json", "SOURCE_AFTER.json", "RESOURCE_BEFORE.json",
    "RESOURCE_AFTER.json", "IMPORTS_CANDIDATE.json", "IMPORTS_FINAL.json",
    "FIXTURES.json", "CANDIDATE_SEAL.json", "REFERENCE_TOTALS.json",
    "QUALIFICATION.json", "FAILURE.json", "SECONDARY_ERRORS.json",
    "ARTIFACT_MANIFEST.json"))


def allowed(name):
    if name in TOP_FILES:
        return True
    parts = name.split("/")
    if len(parts) == 3 and parts[0] == "cases" and parts[1] in CASE_IDS:
        return parts[2] in ("INPUT.json", "ENTERED.json", "RETURNED.json", "CHECK.json")
    if len(parts) == 3 and parts[0] == "reference" and parts[1] in CASE_IDS[:10]:
        return parts[2] in tuple("point_%02d_%s.json" % (i, stage)
            for i in range(POINT_CAPS[parts[1]])
            for stage in ("ENTERED", "RETURNED", "CHECK"))
    if len(parts) == 2 and parts[0] == "anchors":
        return parts[1] in tuple(k + "_" + stage + ".json"
            for k in ANCHORS for stage in ("ENTERED", "RETURNED", "CHECK"))
    return False
