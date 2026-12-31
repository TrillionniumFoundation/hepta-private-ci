"""Fixed calls, original filenames and caps; no fixture is built here."""

DIRECT_POSITIVE = tuple("F_P%02d" % i for i in range(1, 11))
DIRECT_REJECT = tuple("F_R%02d" % i for i in range(1, 19))
ADAPTER_POSITIVE = ("A_P01", "A_P02")
ADAPTER_REJECT = tuple("A_R%02d" % i for i in range(1, 6))
CASE_IDS = DIRECT_POSITIVE + DIRECT_REJECT + ADAPTER_POSITIVE + ADAPTER_REJECT
POSITIVE_IDS = DIRECT_POSITIVE + ADAPTER_POSITIVE
COUNT = 35
PHASE_SECONDS = 300
CLEANUP_SECONDS = 15
CHECKER_SECONDS = 45
CALL_NS = 5_000_000_000
ADDRESS_SPACE = 512 * 1024 * 1024
FILE_SIZE = 2 * 1024 * 1024
TOTAL_BYTES = 32 * 1024 * 1024
MAX_FILES = 246
TYPED_CAP = 256 * 1024
SMALL_CAP = 8192
CHECK_CAP = 16384
LOG_CAP = 256 * 1024
METADATA_CAP = 512 * 1024
SOURCE_CAP = 2 * 1024 * 1024
CHECK_STEPS_PER_CASE = 131072
REFERENCE_BITS = 512

# None work means the top-level guard rejects before a Work instance exists.
DIRECT_ERRORS = (
    ("FLOOR_SPEC_TYPE", 1, 1), ("FLOOR_PROFILE_Q", 2, 2),
    ("FLOOR_PROFILE_BITS", 4, 4), ("FLOOR_STATE_COUNT", 7, 7),
    ("FLOOR_OUTCOME_TUPLE", 8, 8), ("FLOOR_DUPLICATE_OUTCOME", 12, 12),
    ("FLOOR_ENDPOINT_TYPE", 42, 42), ("FLOOR_KERNEL_SHAPE", 36, 36),
    ("FLOOR_COUNT_RANGE", 31, 31), ("FLOOR_COUNT_RANGE", 31, 31),
    ("FLOOR_COUNT_RANGE", 31, 31), ("FLOOR_ROW_SUM", 36, 36),
    ("FLOOR_ROW_SUM", 34, 34), ("FLOOR_GENERATION_DIGEST", 18, 18),
    ("WORK_LIMIT", 2, 1), ("DEADLINE", 1, 0),
    ("operation_limit outside affine-floor bound", None, None),
    ("deadline_ns must be a nonnegative exact int", None, None),
)
ADAPTER_ERRORS = (
    ("FLOOR_BACKEND_ENDPOINT_MISMATCH", 90, 90),
    ("FLOOR_BACKEND_ENDPOINT_MISMATCH", 109, 109),
    ("FLOOR_BACKEND_RADIUS_MISMATCH", 75, 75),
    ("FLOOR_BACKEND_GRID_DENOMINATOR", 81, 81),
    ("FLOOR_BRIDGE_IDENTITY_REQUIRED", 5, 5),
)
POSITIVE_WORK = (82, 105, 211, 211, 105, 279, 82, 211, 1117, 105, 124, 1439)
EXPECTED_ATTEMPTS = 4727
EXPECTED_COMPLETED = 4725

GLOBAL_FILES = (
    "SOURCE_BEFORE.json", "RESOURCE_BEFORE.json", "ADMISSION.json",
    "FIXTURE_DECLARATION.json", "CANDIDATE_EVENTS.jsonl", "CANDIDATE_SUMMARY.json",
    "CANDIDATE_SEAL.json", "CHECKER_IMPORT.json", "CHECKER_EVENTS.jsonl",
    "CHECKER_SUMMARY.json", "SOURCE_AFTER.json", "RESOURCE_AFTER.json",
    "QUALIFICATION.json", "ENTRY_RECEIPT.json",
)
CASE_FILES = ("ENTERED.json", "INPUT_BEFORE.json", "OUTCOME.json",
              "INPUT_AFTER.json", "DONE.json")
NORMAL_FILES = tuple(sorted(
    GLOBAL_FILES
    + tuple("cases/" + case + "/" + name for case in CASE_IDS for name in CASE_FILES)
    + tuple("cases/" + case + "/" + name for case in DIRECT_POSITIVE
            for name in ("SOURCE.json", "EVIDENCE.json"))
    + tuple("checks/" + case + ".json" for case in CASE_IDS)
))
ALLOWED_FILES = frozenset(NORMAL_FILES + ("FAILURE.json", "RETENTION_ERRORS.json"))
PRESEAL_FILES = tuple(sorted(
    ("SOURCE_BEFORE.json", "RESOURCE_BEFORE.json", "ADMISSION.json",
     "FIXTURE_DECLARATION.json", "CANDIDATE_EVENTS.jsonl", "CANDIDATE_SUMMARY.json")
    + tuple("cases/" + case + "/" + name for case in CASE_IDS for name in CASE_FILES)
    + tuple("cases/" + case + "/" + name for case in DIRECT_POSITIVE
            for name in ("SOURCE.json", "EVIDENCE.json"))
))
CHECKER_MODULES = ("q_decode", "q_reference", "q_anchors", "q_work", "q_wires",
                   "q_adapter", "q_direct", "q_reader", "q_checker")
SYNTHETIC_SOURCE = b"SYNTHETIC_QUANTIZED_BRIDGE_SOURCE_V1\n"
SYNTHETIC_EVIDENCE = b"SYNTHETIC_QUANTIZED_BRIDGE_EVIDENCE_V1\n"

def file_cap(name):
    if name.endswith(("INPUT_BEFORE.json", "INPUT_AFTER.json", "OUTCOME.json")):
        return TYPED_CAP
    if name.endswith(("SOURCE.json", "EVIDENCE.json")):
        return 16384
    if name.startswith("checks/"):
        return CHECK_CAP
    if name.endswith(("ENTERED.json", "DONE.json")):
        return SMALL_CAP
    if name.endswith(".jsonl"):
        return LOG_CAP
    return METADATA_CAP
