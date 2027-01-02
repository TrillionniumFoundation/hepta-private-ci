#!/usr/bin/env python3
"""Read the original failed qualification; never launch candidate code."""
from pathlib import Path, PurePosixPath
import hashlib
import json
import stat
import zipfile

ROOT = Path(__file__).resolve().parent
ARCHIVE = ROOT / "ORIGINAL_ARTIFACT.zip"
EXPECTED_SHA = "bfd1047e3b608c6147ece40cefeb7c95be3187d82fc99ea249ad014a7ee2d70f"
CONTROL = ROOT.parent.parent / "hepta-a77714-r30" / "artifact_selection17_control_r0"


def require(value, message):
    if not value:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def main():
    data = ARCHIVE.read_bytes()
    require(len(data) == 13601945 and digest(data) == EXPECTED_SHA, "original artifact identity")
    original_index = json.loads((ROOT / "ORIGINAL_ARTIFACT_MEMBER_INDEX.json").read_text())
    with zipfile.ZipFile(ARCHIVE) as archive:
        members = archive.infolist()
        require(len(members) == 72 and len({x.filename for x in members}) == 72, "complete unique members")
        require(sum(x.file_size for x in members) < 512 * 1024 * 1024, "expanded limit")
        for member in members:
            parts = PurePosixPath(member.filename)
            require(not parts.is_absolute() and all(p not in (".", "..") for p in parts.parts), "safe member")
            require(not member.is_dir() and member.file_size < 64 * 1024 * 1024, "bounded regular payload")
            require(stat.S_IFMT(member.external_attr >> 16) in (0, stat.S_IFREG), "no links or special entries")
            body = archive.read(member)
            row = original_index["files"][member.filename]
            require(len(body) == row["bytes"] and digest(body) == row["sha256"] and member.CRC == row["crc32"], "original member identity")

        def read(tail):
            names = [n for n in archive.namelist() if n.endswith("/" + tail)]
            require(len(names) == 1, "unique original " + tail)
            return archive.read(names[0])

        failure = json.loads(read("FAILURE.json"))
        calls = json.loads(read("CALLS.json"))
        outer = json.loads(read("OUTER_RESULT.json"))
        intent = json.loads(read("INTENT.json"))
        require(failure["status"] == "failed", "original failure")
        require(failure["error"] == "source mismatch: codex-rs/hepta-intelligence-eval/src/structural_comparison_tests.rs:git_blob", "specific source refusal")
        require(failure["tests_observed_before_failure"] == [] and failure["new_HIA_calls"] == 0, "no tests or HIA before refusal")
        require(failure["complete_test_archive_available"] is False, "no test archive claim")
        labels = ["rustc_version", "cargo_version", "just_version", "nextest_version", "fmt_initial", "metadata", "scoped_fix"]
        require([x["label"] for x in calls] == labels, "exact seven commands")
        for call in calls:
            require(call["returncode"] == 0 and call["reaped"] is True and call["complete_original_group_closed"] is True, "original command closed")
            require(call["automatic_retries"] == 0 and call["failure"] is None, "no retries or hidden command failure")
        require(outer["returncode"] == 1 and outer["accepted"] is False and outer["cgroup_closed"] is True and outer["cgroup_observed_empty"] is True, "closed failed service")
        require(intent["run_id"] == "53304223597" and intent["attempt"] == "1" and intent["commit"] == "b987e0703a9bc942e70d8ec011eadf9305238905", "original run binding")
        require(intent["source"] == "dcf5832b31b24b0d8463a5d5b29901f5515d0f44", "fixed source binding")
        for name, tail in [("PROTOCOL.json", "PROTOCOL.json"), ("SOURCE_CAPSULE.json", "INPUT_SOURCE_CAPSULE.json"), ("artifact-selection17-gate-r0.yml", "EXECUTED_WORKFLOW.yml")]:
            require(read(tail) == (CONTROL / name).read_bytes(), "full published control bytes " + name)
        stderr = read("scoped_fix.stderr").decode()
        require("Fixed hepta-intelligence-eval/src/structural_comparison_tests.rs (2 fixes)" in stderr, "actual Clippy report")
        require("Finished `dev` profile" in stderr, "original build terminal")
        require(not any(n.endswith("scoped_fix.source-capsule.json") for n in archive.namelist()), "do not reconstruct missing post-fix source")
        require(len(failure["formatted_states"]) == 1 and failure["formatted_states"][0]["label"] == "fmt_initial", "only first formatting snapshot available")
        result = {
            "schema": "hepta.artifact-selection17.original-failure-readback.r0",
            "status": "original_failure_fully_preserved_and_read",
            "qualification_passed": False,
            "run": 53304223597,
            "attempt": 1,
            "job": 165076687394,
            "control_commit": intent["commit"],
            "source_commit": intent["source"],
            "artifact": {"id": 18467863719, "bytes": len(data), "sha256": EXPECTED_SHA, "members": 72, "all_member_CRC_and_SHA256_read": True},
            "cause": failure["error"],
            "original_commands": [{key: x[key] for key in ("label", "returncode", "elapsed_seconds", "reaped", "complete_original_group_closed", "automatic_retries")} for x in calls],
            "Clippy_reported_fixes_in_baseline_structural_comparison_tests": 2,
            "exact_post_fix_modified_bytes_available": False,
            "complete_fmt_initial_capture_available": True,
            "required_tests_observed": 0,
            "required_tests_passed": 0,
            "original_HIA_calls": 0,
            "outer_returncode": 1,
            "service_cgroup_observed_empty": True,
            "original_worker_elapsed_seconds": failure["elapsed_seconds"],
            "original_outer_elapsed_seconds": outer["elapsed_before_publication_seconds"],
            "new_candidate_executions_in_this_reader": 0,
            "scope": "Preserve failure and diagnose mutation scope; neither test acceptance nor model improvement."
        }
        out = ROOT / "ORIGINAL_FAILURE_READBACK_R0.json"
        out.write_text(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
        print(json.dumps({"status": result["status"], "members": 72, "commands": len(calls), "required_tests_observed": 0, "qualification_passed": False, "result_sha256": digest(out.read_bytes())}))


if __name__ == "__main__":
    main()
