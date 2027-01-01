"""One fixed 22-call qualification namespace and bounded originals."""

CASE_IDS = tuple(f"P{i:02d}" for i in range(1, 9)) + tuple(f"R{i:02d}" for i in range(1, 15))
POSITIVE_IDS = CASE_IDS[:8]
TOP = ("SOURCE_BEFORE.json", "CANDIDATE_SEAL.json", "REFERENCE_MODULE.json",
       "QUALIFICATION.json", "SOURCE_AFTER.json", "RESOURCE.json")
NORMAL = set(TOP)
NORMAL.update(f"cases/{case}/{name}.json" for case in CASE_IDS
              for name in ("INPUT", "WORK", "OUTCOME", "CHECK"))
NORMAL.update(f"cases/{case}/{name}.json" for case in POSITIVE_IDS
              for name in ("REFERENCE", "REFERENCE_CHECK", "RETURNED"))
NORMAL.update(f"events/{i:03d}.json" for i in range(62))
ALLOWED = NORMAL | {"FAILURE.json", "SECONDARY.json"}\
    | {f"cases/{case}/RETURNED.json" for case in CASE_IDS}
TOTAL_BYTES = 128 * 1024 * 1024
FILE_COUNT = 256


def file_limit(path):
    if path not in ALLOWED:
        raise ValueError("UNDECLARED_PATH")
    if path.endswith("/WORK.json"):
        return 4 * 1024 * 1024
    if path.endswith(("/REFERENCE.json", "/RETURNED.json")):
        return 1024 * 1024
    if path in ("FAILURE.json", "SECONDARY.json"):
        return 4 * 1024 * 1024
    return 64 * 1024
