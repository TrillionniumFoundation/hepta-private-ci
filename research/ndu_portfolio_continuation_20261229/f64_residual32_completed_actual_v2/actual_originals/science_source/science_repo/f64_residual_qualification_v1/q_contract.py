"""Fixed qualification scope and inclusive retention limits; no candidate execution."""
PACKAGE = "f64_residual_qualification_v1"
CORE_PACKAGE = "f64_moment_residual_v1"
FIXTURE_MODULE = "f64_residual_fixed_cases_v1"
FREEZE_SCHEMA = "hepta.f64-residual-qualification.source-freeze.v1"
CORE_FREEZE_SHA = "b0085c8dcac07426e4e0e036d5f65e8deab3502a06d5dbe68ee3f37483a7a77f"
PHASE_NS = 180_000_000_000
TREE_SECONDS = 240
OUTER_SECONDS = 300
ADDRESS_SPACE = 512 * 1024 * 1024
FILE_LIMIT = 4 * 1024 * 1024
TOTAL_LIMIT = 64 * 1024 * 1024
WIRE_LIMIT = 3 * 1024 * 1024
MATHEMATICAL_WIRE_LIMIT = 2621773
SOURCE_LIMIT = 16 * 1024 * 1024
ATTEMPT_LIMIT = 32 * 4097
READER_WORK_LIMIT = 40000
READER_INTEGER_BITS = 4194304
CASE_IDS = tuple("P%02d" % i for i in range(1, 11)) + tuple("R%02d" % i for i in range(1, 23))
CASE_NAMES = (
    "P01_min_scales_zero_root",
    "P02_exact_linear_reward_root",
    "P03_four_atoms_exact_error",
    "P04_subnormal_positive_error",
    "P05_rare_count_linear_root",
    "P06_sqrt5_synthetic_nonzero_error",
    "P07_small_log_threshold",
    "P08_large_log_first_word",
    "P09_large_log_bound_endpoint",
    "P10_joint_sqrt_log",
    "R01_wrong_problem_type",
    "R02_mutable_atoms",
    "R03_empty_atoms",
    "R04_five_atoms",
    "R05_boolean_count",
    "R06_u32_count_overflow",
    "R07_zero_total",
    "R08_total_above_cap",
    "R09_boolean_word",
    "R10_u64_word_overflow",
    "R11_infinite_rho",
    "R12_nan_point",
    "R13_negative_beta",
    "R14_zero_delta",
    "R15_bound_above_four",
    "R16_equal_rho_lambda",
    "R17_beta_M_above_one",
    "R18_capacity_equality",
    "R19_zero_count_outside_box",
    "R20_positive_point",
    "R21_first_over_operation_limit",
    "R22_preexpired_deadline",
)
ERROR_CODES = ("PROBLEM_TYPE", "ATOMS_SHAPE", "ATOMS_SHAPE", "ATOMS_SHAPE",
               "COUNT_WORD", "COUNT_WORD", "COUNT_TOTAL", "COUNT_TOTAL",
               "F64_WORD", "F64_WORD", "F64_NONFINITE", "F64_NONFINITE",
               "PROFILE_NONNEGATIVE", "DELTA_DOMAIN", "BOUND_DOMAIN", "RHO_LAMBDA",
               "BETA_BOUND", "REAL_RANGE_CAPACITY", "CONTINUATION_DOMAIN",
               "CANDIDATE_DOMAIN", "OPERATION_LIMIT", "DEADLINE")
KINDS = ("absolute", "add", "admission", "binade", "compare", "count_sum", "divide",
         "f64_bisect_index", "finish", "integer_sqrt96", "multiply", "negate",
         "rational", "series_add", "series_gap", "series_multiply", "series_quotient",
         "wire_finish", "wire_input", "wire_rational")
META_NAMES = {"SOURCE_FREEZE_V1.json", "SOURCE_CANDIDATE_V1.json", "SOURCE_LOCATIONS_V1.json"}
GLOBAL_NAMES = ("RESOURCE_BEFORE.json", "SOURCE_BEFORE.json", "INPUT_SEAL.json",
                "MODULES_BEFORE.json", "CANDIDATE_SOURCE_AFTER.json", "MODULES_AFTER_CANDIDATES.json",
                "CANDIDATE_SEAL.json", "READER_REPORT.json", "MODULES_AFTER_READER.json",
                "QUALIFICATION.json", "SOURCE_AFTER.json", "RESOURCE_AFTER.json",
                "TERMINAL_GATE.json", "ENTRY_RECEIPT.json", "SCIENCE_MANIFEST.json")
FAILURE_NAMES = ("FAILURE.json", "PARTIAL.json", "FAILURE_MANIFEST.json")
CASE_FILES = ("INPUT.json", "ENTER.json", "CASE.json", "ERROR.json", "SOURCE.mni",
              "RESULT.mne", "OBJECT_FIELDS.mne", "RETENTION_FAILURE.json")
CAPS = {name: 256 * 1024 for name in GLOBAL_NAMES + FAILURE_NAMES}
for case in CASE_IDS:
    for name in CASE_FILES:
        CAPS["cases/" + case + "/" + name] = (WIRE_LIMIT if name.endswith(".mne")
            else 128 if name.endswith(".mni") else 16 * 1024)
for case in CASE_IDS:
    CAPS["cases/" + case + "/RETENTION_FAILURE.json"] = 256 * 1024
ALLOWED_NAMES = frozenset(CAPS)
MAX_FILES = len(ALLOWED_NAMES)
NORMAL_NAMES = tuple(sorted(GLOBAL_NAMES + tuple(
    "cases/" + case + "/" + name for case in CASE_IDS for name in
    (("INPUT.json", "ENTER.json", "CASE.json", "SOURCE.mni", "RESULT.mne")
     if case.startswith("P") else ("INPUT.json", "ENTER.json", "CASE.json", "ERROR.json")))))
COORDINATES = ("mean", "variance", "sqrt_L", "sqrt_U", "risk_L", "risk_U",
               "log_L", "log_U", "h_L", "h_U", "rhs_L", "rhs_U", "residual_L",
               "residual_U", "root_L", "root_U", "error_L", "error_U", "Dminus", "Dplus")


def record_limit(name):
    if name not in CAPS:
        raise ValueError("UNDECLARED_ARTIFACT_NAME")
    return CAPS[name]
