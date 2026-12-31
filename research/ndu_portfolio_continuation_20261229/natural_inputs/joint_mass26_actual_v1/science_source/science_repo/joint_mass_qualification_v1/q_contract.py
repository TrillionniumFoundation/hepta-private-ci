"""Fixed 26-case qualification contract; no candidate import."""

POSITIVE_IDS = (
    "P01_one_state_constant", "P02_nonsymmetric_critic",
    "P03_joint_b_and_kernel", "P04_tiny_positive_mass",
    "P05_first_order_support_birth", "P06_second_order_support_birth",
    "P07_duplicate_sensor_joint_law", "P08_full_shape",
)
NEGATIVE_SPECS = (
    ("R01_bool_not_fraction", "FRACTION_TYPE"),
    ("R02_mutable_belief", "BELIEF_TUPLE"),
    ("R03_state_count", "STATE_COUNT"),
    ("R04_duplicate_joint_id", "DUPLICATE_OUTCOME"),
    ("R05_negative_belief", "BELIEF_RANGE"),
    ("R06_belief_mass", "BELIEF_NORMALIZATION"),
    ("R07_negative_kernel", "KERNEL_RANGE"),
    ("R08_kernel_mass", "KERNEL_NORMALIZATION"),
    ("R09_belief_tangent", "BELIEF_TANGENT"),
    ("R10_kernel_tangent", "KERNEL_TANGENT"),
    ("R11_zero_radius", "FEASIBLE_RADIUS"),
    ("R12_belief_endpoint", "BELIEF_ENDPOINT"),
    ("R13_kernel_endpoint", "KERNEL_ENDPOINT"),
    ("R14_critic_box", "CRITIC_RANGE"),
    ("R15_denominator_bits", "INPUT_BITS_OR_DENOMINATOR"),
    ("R16_kernel_tuple_shape", "KERNEL_SHAPE"),
    ("R17_mid_second_branch_budget", "WORK_LIMIT"),
    ("R18_preexpired_deadline", "DEADLINE"),
)
CASE_IDS = POSITIVE_IDS + tuple(row[0] for row in NEGATIVE_SPECS)
PHASE_NS = 45_000_000_000
CALL_NS = 5_000_000_000
CANDIDATE_LIMIT = 4096
REFERENCE_LIMIT = 8192
FILE_CAP = 2 * 1024 * 1024
SCIENCE_TOTAL_CAP = 24 * 1024 * 1024
SCIENCE_FILE_CAP = 120
AS_BYTES = 512 * 1024 * 1024
WIRE_FRACTION_BITS = 4096
WIRE_NODE_CAP = 25000
WIRE_DEPTH_CAP = 32
TOP_FILES = (
    "SOURCE_BEFORE.json", "CASE_SEAL.json",
    "REFERENCE_MODULE.json", "REFERENCE_SEAL.json", "SOURCE_AFTER.json",
    "HOST_TIMING.json", "QUALIFICATION.json",
    "TERMINAL_GATE.json",
)
NORMAL_FILES = frozenset(
    TOP_FILES
    + tuple("cases/" + name + "/" + part + ".json"
            for name in CASE_IDS for part in ("ENTERED", "OBSERVED"))
    + tuple("partial/candidate_" + format(i, "02d") + ".json"
            for i in range(1, 27))
    + tuple("reference/" + name + "/" + part + ".json"
            for name in POSITIVE_IDS for part in ("ENTERED", "OBSERVED"))
    + tuple("partial/reference_" + format(i, "02d") + ".json"
            for i in range(1, 9))
)
ALLOWED_FILES = NORMAL_FILES | {"FAILURE.json"}
CORE_MODULES = {
    "joint_mass_sensitivity_v1": "science_repo/joint_mass_sensitivity_v1/__init__.py",
    "joint_mass_sensitivity_v1.contract": "science_repo/joint_mass_sensitivity_v1/contract.py",
    "joint_mass_sensitivity_v1.core": "science_repo/joint_mass_sensitivity_v1/core.py",
    "joint_mass_sensitivity_v1.work": "science_repo/joint_mass_sensitivity_v1/work.py",
}
FIXTURE_NAME = "_joint_mass_qualification_fixed_fixtures_v1"
REFERENCE_NAME = "_joint_mass_qualification_polynomial_reference_v2"
FIXTURE_PATH = "qualification_reference/fixtures.py"
REFERENCE_PATH = "qualification_reference/polynomial_reference.py"
QUALIFICATION_MODULES = (
    "__init__", "q_contract", "q_clock", "q_wire", "q_evidence",
    "q_admission", "q_checks", "q_collect", "q_oracle", "q_run", "qualify",
)
EXECUTION_FILES = (
    "RUN_QUALIFICATION.py", *CORE_MODULES.values(), FIXTURE_PATH, REFERENCE_PATH,
    *(("science_repo/joint_mass_qualification_v1/"
       + name + ".py") for name in QUALIFICATION_MODULES),
)
SOURCE_FILES = frozenset(EXECUTION_FILES + (
    "METHOD_AND_BOUNDS_V1_ZH.md", "QUALIFICATION_PLAN_V1_ZH.md",
    "API_AND_SCOPE_V1_ZH.md", "BASIS_REFERENCE_V1.json",
    "REVISION_V2.patch", "AUTHOR_BIT_GATE_REVISION_V2.md",
    "QUALIFICATION_PROTOCOL_V1_ZH.md", "CALL_AND_ARTIFACT_BUDGET_V1.json",
))
