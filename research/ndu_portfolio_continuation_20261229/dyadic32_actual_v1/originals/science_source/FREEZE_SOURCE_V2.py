"""Author metadata freezer only. Never imports source, fixtures or candidates."""
from hashlib import sha256
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
META = {"SOURCE_FREEZE_V2.json", "SOURCE_LOCATIONS_V2.json",
        "SOURCE_CANDIDATE_V2.json", "AUTHOR_READBACK_V2.json"}
GROUPS = {
    "g1_retention_contract": ["__init__.py", "q_contract.py", "q_io.py", "q_snapshot.py"],
    "g2_admission_inputs_calls": ["q_admission.py", "q_inputs.py", "q_calls.py"],
    "g3_seal_and_entry": ["q_checker.py", "q_run.py", "q_entry.py"],
    "g4_independent_recovered_text": ["q_decode.py", "q_semantics.py", "q_anchors.py"],
}
PREFIX = "science_repo/dyadic_endpoint_qualification_v2/"


def identity(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "lines": len(raw.splitlines()), "sha256": sha256(raw).hexdigest()}


def write(name, value):
    raw = (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()
    with (ROOT / name).open("xb") as stream:
        stream.write(raw)
    return {"path": name, **identity(ROOT / name)}


def main():
    entries = list(ROOT.rglob("*"))
    paths = sorted(p for p in entries if p.is_file() and p.relative_to(ROOT).as_posix() not in META)
    if any(p.is_symlink() or "__pycache__" in p.parts for p in entries):
        raise ValueError("UNEXPECTED_SOURCE_ENTRY")
    before = [{"relative_path": p.relative_to(ROOT).as_posix(), **identity(p)} for p in paths]
    if len(paths) > 508 or sum(row["bytes"] for row in before) > 16 * 1024 * 1024:
        raise ValueError("SOURCE_TREE_CAPACITY")
    core_freeze = ROOT / "core/SOURCE_FREEZE_V3.json"
    if identity(core_freeze)["sha256"] != "d27b75c2346d89140c522f596b31ca39a8f067bde57b07e0b7d3337cdfb847d9":
        raise ValueError("CORE_FREEZE_PIN")
    for row in json.loads(core_freeze.read_bytes())["files"]:
        actual = identity(ROOT / "core" / row["path"])
        if any(actual[key] != row[key] for key in ("bytes", "lines", "sha256")):
            raise ValueError("CORE_PAYLOAD_PIN:" + row["path"])
    groups = []
    for name, files in GROUPS.items():
        lines = sum(identity(ROOT / (PREFIX + f))["lines"] for f in files)
        if name == "g3_seal_and_entry":
            lines += identity(ROOT / "qualify_dyadic.py")["lines"]
            paths_for_group = [PREFIX + f for f in files] + ["qualify_dyadic.py"]
        else:
            paths_for_group = [PREFIX + f for f in files]
        if lines >= 500:
            raise ValueError("HANDWRITTEN_GROUP_LIMIT")
        groups.append({"name": name, "paths": paths_for_group, "lines": lines})
    limits = json.loads((ROOT / "OUTPUT_LIMITS_V2.json").read_bytes())
    if limits["normal_files"] != 104 or limits["allowed_files"] != 108 or limits["sum_of_all_file_caps"] != 35192814:
        raise ValueError("DECLARED_OUTPUT_CONTRACT")
    freeze = {"schema": "hepta.dyadic.qualification-source-freeze.v2",
              "status": "SOURCE_ONLY_NOT_AST_OR_EXECUTED",
              "payload": before, "payload_files": len(before),
              "payload_bytes": sum(r["bytes"] for r in before),
              "python_files": sum(r["relative_path"].endswith(".py") for r in before),
              "new_handwritten_groups": groups,
              "old_qualification_v1_recovered": False,
              "candidate_imports": 0, "fixture_constructions": 0,
              "candidate_calls": 0, "backend_validate_calls": 0, "ast_parses": 0}
    freeze_pin = write("SOURCE_FREEZE_V2.json", freeze)
    locations_pin = write("SOURCE_LOCATIONS_V2.json", {
        "schema": "hepta.dyadic.qualification-source-locations.v2", "root": str(ROOT),
        "files": [{**row, "absolute_path": str(ROOT / row["relative_path"])} for row in before]})
    candidate_pin = write("SOURCE_CANDIDATE_V2.json", {
        "schema": "hepta.dyadic.qualification-candidate.v2", "status": "SOURCE_ONLY_NOT_AST_OR_EXECUTED",
        "root": str(ROOT), "entry": "qualify_dyadic.py",
        "source_freeze": freeze_pin, "source_locations": locations_pin,
        "protocol": "PRE_RUN_PROTOCOL_V2_ZH.md",
        "source_recovery": "SOURCE_RECOVERY_AND_REVISION_V2_ZH.md",
        "output_limits": "OUTPUT_LIMITS_V2.json", "work_contract": "FIXED_WORK_AND_INPUTS_V2.json",
        "future_cli": ["python3.12", "-B", "qualify_dyadic.py", "--source-root", str(ROOT),
                       "--source-freeze", str(ROOT / "SOURCE_FREEZE_V2.json"),
                       "--source-freeze-sha256", freeze_pin["sha256"], "--output", "<new-output-root-from-final-RUN>"],
        "actual_output_path": None, "actual_key": None, "actual_route": None,
        "needs_independent_source_review": True, "needs_final_RUN_gate": True,
        "candidate_calls": 0, "backend_calls": 0, "scientific_executions": 0})
    after = [{"relative_path": p.relative_to(ROOT).as_posix(), **identity(p)} for p in paths]
    if before != after:
        raise ValueError("SOURCE_CHANGED_DURING_METADATA_FREEZE")
    readback = write("AUTHOR_READBACK_V2.json", {
        "schema": "hepta.dyadic.qualification-author-readback.v2",
        "status": "PASS_METADATA_ONLY_NOT_AST", "before_equals_after": True,
        "payload_files_checked": len(before), "core_payloads_checked": 29,
        "freeze": freeze_pin, "locations": locations_pin, "candidate": candidate_pin,
        "groups": groups, "successful_author_freezes_of_this_full_source": 1,
        "earlier_incomplete_author_freeze_attempts": 1, "ast": 0, "candidate_imports": 0,
        "fixtures": 0, "quantizers": 0, "backend_validate": 0, "directional_moments": 0})
    print(json.dumps({"freeze": freeze_pin, "locations": locations_pin, "candidate": candidate_pin,
                      "readback": readback, "groups": groups,
                      "payload_files": len(before), "payload_bytes": freeze["payload_bytes"]}))


if __name__ == "__main__":
    main()
