"""Frozen case identities, exact output names and bounded work."""
POSITIVE_IDS = (
    "P01_one_state_identity", "P02_stable_remainder_and_half_up_ties",
    "P03_zero_preservation_and_rare_support_loss", "P04_endpoint_birth_and_critic_motion",
    "P05_q61_r0_boundary", "P06_q1_r60_boundary", "P07_full_source_bit_width",
    "P08_full_shape_and_reversed_remainder_order",
)
REJECTION_CODES = (
    ("R01_bool_spec", "SPEC_TYPE"), ("R02_bool_fraction", "FRACTION_TYPE"),
    ("R03_bool_q", "PROFILE_Q"), ("R04_qr_bit_budget", "PROFILE_BITS"),
    ("R05_parameter_step_mismatch", "STEP_MISMATCH"),
    ("R06_mutable_belief", "BELIEF_SHAPE"),
    ("R07_duplicate_outcome", "DUPLICATE_OUTCOME"),
    ("R08_kernel_shape", "KERNEL_SHAPE"), ("R09_negative_belief", "BELIEF_RANGE"),
    ("R10_belief_mass", "BELIEF_NORMALIZATION"),
    ("R11_kernel_mass", "KERNEL_NORMALIZATION"), ("R12_critic_box", "CRITIC_RANGE"),
    ("R13_source_bit_overflow", "INPUT_BITS_OR_DENOMINATOR"),
    ("R14_opaque_evidence_capacity", "UPSTREAM_EVIDENCE_CAP"),
    ("R15_preexpired_deadline", "DEADLINE"),
    ("R16_budget_before_second_check", "WORK_LIMIT"),
)
REJECTION_IDS = tuple(x[0] for x in REJECTION_CODES)
CASE_IDS = POSITIVE_IDS + REJECTION_IDS
CONTROL_NAMES = (
    "SOURCE_BEFORE.json", "SOURCE_AFTER.json", "MODULE_BEFORE.json", "MODULE_AFTER.json",
    "RESOURCE_BEFORE.json", "RESOURCE_AFTER.json", "ENTRY_RECEIPT.json", "CALL_EVENTS.jsonl",
    "QUALIFICATION.json", "TERMINAL_GATE.json", "SCIENCE_MANIFEST.json",
    "CANDIDATE_SEAL.json", "POSTSEAL_SEAL.json", "inputs/INPUT_MANIFEST.json",
    "inputs/INPUT_AFTER.json", "postseal/REFUSAL_CHECKS.json",
)
CAPS = {name: 65536 for name in CONTROL_NAMES}
for name in CASE_IDS:
    CAPS["inputs/" + name + ".bin"] = 65536
    CAPS["candidate/" + name + ".json"] = 65536
CAPS["inputs/P07_full_source_bit_width.bin"] = 262144
CAPS["inputs/R13_source_bit_overflow.bin"] = 131072
CAPS["inputs/R14_opaque_evidence_capacity.bin"] = 1114112
for name in POSITIVE_IDS:
    CAPS["candidate/" + name + ".result.bin"] = 2097152
    CAPS["candidate/" + name + ".source.wire"] = 524287
    CAPS["candidate/" + name + ".evidence.wire"] = 524287
    CAPS["postseal/" + name + ".backend.json"] = 32768
    CAPS["postseal/" + name + ".checks.json"] = 131072
NORMAL_NAMES = tuple(sorted(CAPS))
CAPS.update({"candidate/UNEXPECTED_RETURN.bin": 2097152,
             "candidate/UNEXPECTED_SOURCE.wire": 524287,
             "candidate/UNEXPECTED_EVIDENCE.wire": 524287, "FAILURE.json": 65536})
ALLOWED_NAMES = frozenset(CAPS)
MAX_FILES = 108
TOTAL_LIMIT = 41943040
FILE_LIMIT = 2097152
ADDRESS_SPACE = 536870912
PHASE_NS = 180_000_000_000
CALL_NS = 5_000_000_000
CANDIDATE_WORK_LIMIT = 65536
BACKEND_WORK_LIMIT = 4096
ASSERTION_LIMIT = 200000
SEMANTIC_CHECK_LIMIT = ASSERTION_LIMIT
SNAPSHOT_BIT_LIMIT = 524352
WIRE_LIMIT = 524287
ATTEMPT_SUM_LIMIT = 1605664
FREEZE_SCHEMA = "hepta.dyadic.qualification-source-freeze.v2"
CORE_FREEZE_SHA = "d27b75c2346d89140c522f596b31ca39a8f067bde57b07e0b7d3337cdfb847d9"
META_NAMES = frozenset(("SOURCE_FREEZE_V2.json", "SOURCE_LOCATIONS_V2.json",
                       "SOURCE_CANDIDATE_V2.json", "AUTHOR_READBACK_V2.json"))


def record_limit(name: str) -> int:
    if name not in CAPS:
        raise ValueError("UNDECLARED_ARTIFACT:" + name)
    return CAPS[name]
