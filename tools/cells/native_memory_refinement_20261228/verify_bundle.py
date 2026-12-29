"""Check retained identities and scopes without loading an ELF or rerunning SMT."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path


def need(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read_json(path):
    return json.loads(path.read_bytes())


def verify(root, check_manifest):
    evidence = root / "research/cell_rsi_audit_20261228/native_memory_refinement"
    for freeze in (evidence / "PREEXECUTION_FREEZE.json",
                   evidence / "candidate_2/PREEXECUTION_FREEZE.json"):
        for item in read_json(freeze)["files"]:
            data = (root / item["path"]).read_bytes()
            need(len(data) == item["bytes"] and sha(data) == item["sha256"], "Evidence requirement 01 failed")
    first = read_json(evidence / "candidate_1/NATIVE_EVIDENCE.json")
    need(first["outcome"] == "unsupported", "Evidence requirement 02 failed")
    need("int.shr.checked" in first["reason"] and first["queries"] == [], "Evidence requirement 03 failed")
    proof = read_json(evidence / "candidate_2/NATIVE_EVIDENCE.json")
    validation = proof["validation"]
    need(proof["outcome"] == "proved" and proof["deadline_met"], "Evidence requirement 04 failed")
    need(validation["ok"] and validation["complete"], "Evidence requirement 05 failed")
    need(validation["checker"]["producer_reemission_used"] is False, "Evidence requirement 06 failed")
    expected = ["sat", "unsat", "unsat", "unsat", "unsat"]
    need([item["result"] for item in validation["obligations"]] == expected, "Evidence requirement 07 failed")
    need([item["expected"] for item in validation["obligations"]] == expected, "Evidence requirement 08 failed")
    need(len(proof["queries"]) == 5, "Evidence requirement 09 failed")
    for query, obligation in zip(proof["queries"], validation["obligations"]):
        need(query["name"] == obligation["query_file"], "Evidence requirement 10 failed")
        actual = sha((evidence / "candidate_2/queries" / query["name"]).read_bytes())
        need(actual == query["sha256"] == obligation["query_sha256"], "Evidence requirement 11 failed")
    for name, key in (("CANONICAL.core.json", "core_sha256"),
                      ("MEMORY.o", "object_sha256"), ("MEMORY.so", "final_image_sha256")):
        need(sha((evidence / "candidate_2" / name).read_bytes()) == validation["subject"][key], "Evidence requirement 12 failed")
    source = read_json(evidence / "candidate_2/SOURCE.core.json")
    canonical = read_json(evidence / "candidate_2/CANONICAL.core.json")
    need(source == canonical, "Evidence requirement 13 failed")
    function = source["functions"][0]
    need(len(source["functions"]) == len(function["blocks"]) == 1, "Evidence requirement 14 failed")
    need(len(function["blocks"][0]["ops"]) == 64, "Evidence requirement 15 failed")
    need(function["effects"] == [], "Evidence requirement 16 failed")
    need([p["type"] for p in function["params"]] == ["u64"] * 4, "Evidence requirement 17 failed")
    claims = validation["claims"]
    need(claims["all_input_refinement_in_independent_model"], "Evidence requirement 18 failed")
    need(not claims["whole_language_soundness_proved"], "Evidence requirement 19 failed")
    need(not claims["python_checker_soundness_proved"], "Evidence requirement 20 failed")
    need(not claims["machine_checked_isa_refinement_proved"], "Evidence requirement 21 failed")
    replay = read_json(evidence / "replay_1/RESULT.json")
    freeze_path = evidence / "replay_1/REPLAY_FREEZE.json"
    replay_freeze = read_json(freeze_path)
    need(sha(freeze_path.read_bytes()) == replay["freeze_sha256"], "Evidence requirement 22 failed")
    script = root / "tools/cells/native_memory_refinement_20261228/replay_frozen_requests.py"
    need(sha(script.read_bytes()) == replay["replay_source_sha256"], "Evidence requirement 23 failed")
    need(replay["replay_source_sha256"] == replay_freeze["replay_source_sha256"], "Evidence requirement 24 failed")
    need(replay["native_image_sha256"] == validation["subject"]["final_image_sha256"], "Evidence requirement 25 failed")
    need(replay["attempted_calls"] == replay["returned_calls"] == replay["journaled_calls"] == 352724, "Evidence requirement 26 failed")
    need(replay["mismatch_count"] == 0 and replay["ok"], "Evidence requirement 27 failed")
    for field, original in (("request_journal", "original_request_sha256"),
                            ("return_journal", "original_return_sha256")):
        spec = replay[field]
        pieces = []
        for item in spec["parts"]:
            data = (evidence / "replay_1" / item["file"]).read_bytes()
            need(len(data) == item["bytes"] and sha(data) == item["sha256"], "Evidence requirement 28 failed")
            pieces.append(data)
        raw = gzip.decompress(b"".join(pieces))
        need(len(raw) == spec["bytes"] and sha(raw) == spec["sha256"] == replay[original], "Evidence requirement 29 failed")
    checked_files = 0
    if check_manifest:
        for item in read_json(evidence / "PUBLIC_FILES.json")["files"]:
            path = Path(item["path"])
            need(not path.is_absolute() and ".." not in path.parts, "Evidence requirement 30 failed")
            need("private" not in path.parts and "__pycache__" not in path.parts, "Evidence requirement 31 failed")
            raw = (root / path).read_bytes()
            need(len(raw) == item["bytes"] <= 512000 and sha(raw) == item["sha256"], "Evidence requirement 32 failed")
            checked_files += 1
    return {"schema": "hepta.mem-unsigned.bundle-verification.v1", "ok": True,
            "all_source_freezes_unchanged": True, "query_files_sha_verified": 5,
            "c1_unsupported_preserved": True, "c2_model_refinement_bound": True,
            "actual_saved_input_differential_calls": replay["returned_calls"],
            "differential_mismatches": replay["mismatch_count"],
            "public_files_checked": checked_files, "new_native_calls": 0,
            "new_solver_calls": 0, "new_training_or_scientific_samples": 0}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--check-manifest", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = verify(args.root.resolve(), args.check_manifest)
    text = json.dumps(result, sort_keys=True, indent=2) + "\n"
    if args.output:
        with args.output.open("x") as stream:
            stream.write(text)
    print(text, end="")
