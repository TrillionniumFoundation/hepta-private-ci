"""Fixed saved-data menu; no adaptive precision, input choice, or solver call."""

SCHEMA = "ndu.saved-control.enclosure-qualification.v1"
CASES = (
    ("M0_asymmetric_initial", 621829,
     "e180568226d4f035065d894a5c4f0e7b405c17684d9d6c02d9bbee1b68e60621"),
    ("M1_four_targets_binding", 729453,
     "48a5028b3ed03cb1df9834c30f5761f197000b7a4d94afd1cb22078124e5b67f"),
    ("M2_overshoot_stop", 11801,
     "e38678c44a250bb7ba76c1d83fc86ee77e4211968763f7672722e18ae7a620eb"),
    ("M3_distinct_D_L", 176100,
     "835f00de44c447c2c818631178ce7888a0766642b3c9f1ca97e4c0947b367c19"),
)
AUXILIARY = (
    "fraction_add_subtract_multiply",
    "fraction_positive_negative_division",
    "fraction_square_crossing_zero",
    "square_root_integer_inequalities",
    "transcendental_zero_identities",
    "transcendental_analytic_rational_bounds",
    "reject_nonpositive_ratio_denominator",
    "reject_different_work_context",
    "reject_division_containing_zero",
    "reject_negative_square_root",
    "reject_log1p_domain",
    "reject_exponential_argument_cap",
    "reject_dyadic_beyond_input_precision",
)
OUTPUTS = tuple(name + ".enclosure.json" for name, _, _ in CASES) + (
    "AUXILIARY.json", "INPUT_BINDING.json", "RESULT.json")
RUNTIME_FILES = (
    "source/enclosure/__init__.py", "source/enclosure/arithmetic.py",
    "source/enclosure/transcendental.py", "source/enclosure/model.py",
    "source/enclosure/constants.py", "source/interval_config.py",
    "source/interval_evidence.py", "source/interval_checks.py",
    "source/interval_qualify.py")
CORE_RECORDS = ("PROOF.md", "METHOD.json", "INPUTS.json", "CORE_SOURCE_FREEZE.json")
INPUT_FILES = tuple("inputs/" + name + ".candidate.json" for name, _, _ in CASES)
FROZEN_FILES = RUNTIME_FILES + CORE_RECORDS + INPUT_FILES
MAIN_SECONDS = 480
CASE_SECONDS = 120
AUXILIARY_SECONDS = 30
MAX_READ_BYTES = 8 * 1024 * 1024
MAX_READ_FILE_BYTES = 2 * 1024 * 1024
MAX_OUTPUT_FILE_BYTES = 2 * 1024 * 1024
MAX_OUTPUT_BYTES = 12 * 1024 * 1024
MAX_WORK_CHECKPOINTS = 10_000_006
EXPECTED_PRECISION = 160
ORIGINAL_GAP_THRESHOLD = 1e-8
PLAN = {
    "fixed_saved_cases": 4, "auxiliary_groups": 13,
    "saved_forward_attempts_at_most": 4,
    "constant_bound_attempts_at_most": 4,
    "saved_root_centers_at_most": 20,
    "new_control_solves": 0, "new_root_searches": 0,
    "model_calls": 0, "training_updates": 0,
    "output_files": 7,
    "checkpoint_scope": "explicit interval/series checkpoints and their integer operands",
    "not_counted_as_checkpoints": "all Python/bigint instructions or I/O bytes",
    "failure_root_scope": "only root_records returned by evaluate_saved are available",
}
