"""Fixed 10-positive/22-rejection qualification; no candidate import."""

POSITIVE_IDS = (
    "P01_zero_critic_direction_compatibility",
    "P02_critic_only",
    "P03_nonsymmetric_moving_critic",
    "P04_first_order_birth_with_moving_critic",
    "P05_second_order_birth_with_moving_critic",
    "P06_rare_positive_moving_critic",
    "P07_full_shape_all_directions",
    "P08_genuine_degree_five",
    "P09_antisymmetric_critic_direction",
    "P10_full_64_bit_critic_direction",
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
    ("R15_kernel_tuple_shape", "KERNEL_SHAPE"),
    ("R16_critic_direction_shape", "CRITIC_DIRECTION_SHAPE"),
    ("R17_critic_direction_bool", "FRACTION_TYPE"),
    ("R18_critic_direction_bits", "INPUT_BITS_OR_DENOMINATOR"),
    ("R19_critic_endpoint_upper", "CRITIC_ENDPOINT"),
    ("R20_critic_endpoint_lower", "CRITIC_ENDPOINT"),
    ("R21_mid_second_branch_budget", "WORK_LIMIT"),
    ("R22_preexpired_deadline", "DEADLINE"),
)
REFERENCE_STEPS = (4297, 94, 292, 567, 562, 183, 4297, 292, 292, 94)
REFERENCE_TOTAL_STEPS = 10970
CASE_IDS = POSITIVE_IDS + tuple(row[0] for row in NEGATIVE_SPECS)
PHASE_NS = 240_000_000_000
CALL_NS = 5_000_000_000
CANDIDATE_LIMIT = 4096
REFERENCE_LIMIT = 8192
FILE_CAP = 2 * 1024 * 1024
SCIENCE_TOTAL_CAP = 32 * 1024 * 1024
SCIENCE_FILE_CAP = 135
AS_BYTES = 512 * 1024 * 1024
WIRE_FRACTION_BITS = 4096
WIRE_NODE_CAP = 25000
WIRE_DEPTH_CAP = 32
POSITIVE_CHECK_CAP = 128
REJECTION_CHECK_CAP = 64
REFERENCE_CHECK_CAP = 192
CHECK_NAME_CAP = 96
TOP_FILES = (
    "SOURCE_BEFORE.json", "CASE_SEAL.json",
    "REFERENCE_MODULE.json", "REFERENCE_SEAL.json", "SOURCE_AFTER.json",
    "HOST_TIMING.json", "QUALIFICATION.json", "TERMINAL_GATE.json",
)
NORMAL_FILES = frozenset(
    TOP_FILES
    + tuple("cases/" + name + "/" + part + ".json"
            for name in CASE_IDS for part in ("ENTERED", "OBSERVED"))
    + tuple("partial/candidate_" + format(i, "02d") + ".json"
            for i in range(1, 33))
    + tuple("reference/" + name + "/" + part + ".json"
            for name in POSITIVE_IDS for part in ("ENTERED", "OBSERVED"))
    + tuple("partial/reference_" + format(i, "02d") + ".json"
            for i in range(1, 11))
)
ALLOWED_FILES = NORMAL_FILES | {"FAILURE.json"}
CORE_MODULES = {
    "joint_mass_trainable_critic_v1": "science_repo/joint_mass_trainable_critic_v1/__init__.py",
    "joint_mass_trainable_critic_v1.contract": "science_repo/joint_mass_trainable_critic_v1/contract.py",
    "joint_mass_trainable_critic_v1.core": "science_repo/joint_mass_trainable_critic_v1/core.py",
    "joint_mass_trainable_critic_v1.work": "science_repo/joint_mass_trainable_critic_v1/work.py",
}
FIXTURE_NAME = "_trainable_critic_qualification_fixed_fixtures_v1"
REFERENCE_NAME = "_trainable_critic_qualification_degree5_reference_v1"
FIXTURE_PATH = "qualification_reference/fixtures.py"
REFERENCE_PATH = "qualification_reference/polynomial_reference.py"
QUALIFICATION_MODULES = (
    "__init__",
    "q_contract",
    "q_clock",
    "q_wire",
    "q_evidence",
    "q_admission",
    "q_checks",
    "q_compare",
    "q_anchors",
    "q_collect",
    "q_oracle",
    "q_run",
    "qualify",
)
EXECUTION_FILES = (
    "RUN_QUALIFICATION.py", *CORE_MODULES.values(), FIXTURE_PATH, REFERENCE_PATH,
    *(("science_repo/trainable_critic_qualification_v1/"
       + name + ".py") for name in QUALIFICATION_MODULES),
)
SOURCE_FILES = frozenset(EXECUTION_FILES + (
    "QUALIFICATION_PROTOCOL_V1_ZH.md",
    "FIXTURE_WIRE_BOUNDS_V1_ZH.md",
    "COMPARISON_RULES_V1_ZH.md",
    "CALL_AND_ARTIFACT_BUDGET_V1.json",
    "DERIVATION_MAP_V1.json",
    "DEPENDENCY_GRAPH_V1.json",
    "AUTHOR_SOURCE_REVIEW_V1.json",
    "basis/ROOT_CORE_SOURCE_FREEZE_V1.json",
    "basis/DEGREE5_REFERENCE_SOURCE_FREEZE_V1.json",
    "basis/DEGREE5_REFERENCE_SOURCE_CANDIDATE_V1.json",
    "basis/JOINT26_SOURCE_FREEZE_V1.json",
    "basis/METHOD_REFERENCE_AND_ANCHORS_V1_ZH.md",
    "basis/HAND_ANCHORS_V1.json",
    "source_history/joint26_qualification/__init__.py.source",
    "source_history/joint26_qualification/q_contract.py.source",
    "source_history/joint26_qualification/q_clock.py.source",
    "source_history/joint26_qualification/q_wire.py.source",
    "source_history/joint26_qualification/q_evidence.py.source",
    "source_history/joint26_qualification/q_admission.py.source",
    "source_history/joint26_qualification/q_checks.py.source",
    "source_history/joint26_qualification/q_collect.py.source",
    "source_history/joint26_qualification/q_oracle.py.source",
    "source_history/joint26_qualification/q_run.py.source",
    "source_history/joint26_qualification/qualify.py.source",
    "source_history/joint26_qualification/RUN_QUALIFICATION.py.source",
))
