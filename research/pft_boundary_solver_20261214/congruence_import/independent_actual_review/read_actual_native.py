"""Read the returned native archive and frozen sources; never run Rust/tests."""

import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import zipfile


ROOT = Path(__file__).resolve().parents[2]
ACTUAL = ROOT / "runtime-audit/native-congruence-validation-20261214"
OUT = Path(__file__).resolve().parent
COMMIT = "a06881fde377c0fd875db6b84f28ab9e2830dd12"


def record(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def main():
    manifest_bytes = (ACTUAL / "validation_bundle_manifest.json").read_bytes()
    manifest = json.loads(manifest_bytes)
    checks = []

    def check(name, condition):
        checks.append({"name": name, "passed": bool(condition)})
        assert condition, name

    archive_path = ACTUAL / "validation_bundle.zip"
    check("archive_actual_bytes_sha", record(archive_path.read_bytes()) == {
        key: manifest["archive"][key] for key in ("bytes", "sha256")})
    with zipfile.ZipFile(archive_path) as archive:
        names = archive.namelist()
        check("archive_has_no_duplicate_member", len(names) == len(set(names)))
        check("archive_exactly_matches_manifest_names", set(names) == {item["path"] for item in manifest["files"]})
        for item in manifest["files"]:
            name = item["path"]
            pure = PurePosixPath(name)
            check("safe_relative_member:" + name, not pure.is_absolute() and ".." not in pure.parts)
            data = archive.read(name)
            check("archive_member_identity:" + name, record(data) == {
                key: item[key] for key in ("bytes", "sha256")})
            check("extracted_member_identical:" + name, data == (ACTUAL / "extracted" / name).read_bytes())
    run = json.loads((ACTUAL / "extracted/RUN_MANIFEST.json").read_bytes())
    source = json.loads((ACTUAL / "extracted/SOURCE_MANIFEST.json").read_bytes())
    native = json.loads((ACTUAL / "extracted/NATIVE_SOURCE_MANIFEST.json").read_bytes())
    stages = json.loads((ACTUAL / "extracted/SOURCE_STAGE_ATTESTATION.json").read_bytes())
    check("run_matches_archive_manifest", run == manifest["run"])
    check("source_run_commit_binding", run["commit"] == source["commit"] == stages["commit"] == COMMIT)
    check("exact_three_stages", [row["stage"] for row in run["stages"]] == ["test", "fix", "fmt"])
    check("actual_zero_stage_exit_codes", all(row["returncode"] == 0 for row in run["stages"]))
    check("no_recorded_run_failure", run["failure"] is None)
    check("post_format_rerun_not_claimed", run["tests_repeated_after_fix_fmt"] is False and stages["tests_repeated_after_fix_fmt"] is False)
    for row in run["stages"]:
        check("stage_observation:" + row["stage"], row == json.loads((ACTUAL / "extracted" / (row["stage"] + ".observation.json")).read_bytes()))
        for stream in ("stdout", "stderr"):
            data = (ACTUAL / "extracted" / (row["stage"] + "." + stream + ".txt")).read_bytes()
            check("stage_log_identity:" + row["stage"] + ":" + stream, record(data) == row[stream])
    stderr = (ACTUAL / "extracted/test.stderr.txt").read_text()
    match = re.search(r"Summary \[\s*([\d.]+)s\] (\d+) tests run: (\d+) passed, (\d+) skipped", stderr)
    check("actual_summary_present", match is not None)
    check("actual_summary_338_338_0", tuple(map(int, match.groups()[1:])) == (338, 338, 0))
    passes = [line for line in stderr.splitlines() if re.search(r"\bPASS \[", line)]
    check("actual_338_pass_records", len(passes) == 338)
    new_test_lines = [line for line in passes if "head_congruence_moments::tests::" in line]
    check("actual_four_new_test_pass_records", len(new_test_lines) == 4)
    source_rows = []
    for item in stages["sources"]:
        path = item["path"]
        filename = path.replace("/", "__") + ".txt"
        pre = (ACTUAL / "extracted/pre-format-sources" / filename).read_bytes()
        post = (ACTUAL / "extracted/post-format-sources" / filename).read_bytes()
        check("pre_source_binding:" + path, record(pre) == item["pre"] == native["files"][path] == source["sources"][path])
        check("post_source_binding:" + path, record(post) == item["post"])
        git_bytes = subprocess.run(["git", "-C", str(ROOT / "hepta-private-ci"), "show", COMMIT + ":" + path],
                                   check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout
        check("pre_source_equals_actual_fixed_git_blob:" + path, git_bytes == pre)
        source_rows.append({"path": path, "pre": record(pre), "post": record(post), "bytes_changed": pre != post})
    source_name = "codex-rs__hepta-neuron__src__head_congruence_moments.rs.txt"
    check("new_admission_core_equals_previously_reviewed_candidate",
          (ACTUAL / "extracted/pre-format-sources" / source_name).read_bytes()
          == (OUT / "head_congruence_moments.rs.txt").read_bytes())
    check("only_expected_format_paths_changed", {item["path"] for item in source_rows if item["bytes_changed"]}
          == {"codex-rs/hepta-neuron/src/head_congruence_moments_tests.rs", "codex-rs/hepta-neuron/src/lib.rs"})
    report = {
        "schema": "hepta.audit.congruence.actual-native-readback.v1",
        "commit": COMMIT, "archive": record(archive_path.read_bytes()), "manifest": record(manifest_bytes),
        "member_count": len(manifest["files"]), "checks": checks, "checks_count": len(checks),
        "all_checks_passed": all(item["passed"] for item in checks),
        "actual_tests": {"run": 338, "passed": 338, "skipped": 0, "summary_seconds": float(match.group(1)),
                         "new_test_pass_records": new_test_lines},
        "source_stage_readback": source_rows,
        "test_stage_elapsed_seconds": run["stages"][0]["elapsed_seconds"],
        "fix_fmt_after_test": True, "tests_repeated_after_fix_fmt": False,
        "native_code_or_qualifiers_executed_by_this_readback": False,
        "network_or_cloud_requested_by_this_readback": False,
        "git_commands_scope": "read-only git show of four source blobs at the fixed tested commit",
    }
    target = OUT / "ACTUAL_NATIVE_READBACK.json"
    with target.open("x") as handle:
        json.dump(report, handle, ensure_ascii=False, indent=2, sort_keys=True)
        handle.write("\n")
    print(json.dumps({"checks": len(checks), "passed": report["all_checks_passed"],
                      "members": len(manifest["files"]), "actual_tests": report["actual_tests"]}))


if __name__ == "__main__":
    main()
