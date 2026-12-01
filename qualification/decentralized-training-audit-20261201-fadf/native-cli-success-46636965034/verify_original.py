"""Read the fixed successful Ubuntu artifact and Git source; execute no archived code."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import xml.etree.ElementTree as ET
import zipfile


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def git_blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--git-source", type=Path, required=True)
parser.add_argument("--output", type=Path, required=True)
args = parser.parse_args()
root = Path(__file__).resolve().parent
head = "2a27cc6eb7a8b42d4553437f54fe6f455398893a"
product = "a468dec1a7b91e39c82b82f989c292853ce87294"
tree = "6a094d9bae0478310d46ccb5a4fcb1601ed0622f"
expected_sha = "24dbe67c4c62a24236579e01bde94000c322f9638158be72a1285b35e972fd52"
raw = (root / "ORIGINAL.zip").read_bytes()
require(len(raw) == 459761 and digest(raw) == expected_sha, "original ZIP identity")
base = "native-cli-record-capture/"
with zipfile.ZipFile(root / "ORIGINAL.zip") as archive:
    names = archive.namelist()
    require(len(names) == len(set(names)) == 40, "ZIP member inventory")
    require(sum(row.file_size for row in archive.infolist()) <= 32 * 1024 * 1024,
            "ZIP expanded bound")
    for name in names:
        path = PurePosixPath(name)
        require(not path.is_absolute() and ".." not in path.parts and "\\" not in name,
                "unsafe archive member")
    manifest = json.loads(archive.read(base + "MANIFEST.json"))
    require(set(names) == {base + name for name in manifest} |
            {base + "MANIFEST.json", "capture-tmp-controls.log"}, "manifest coverage")
    for name, identity in manifest.items():
        body = archive.read(base + name)
        require(len(body) == identity["bytes"] and digest(body) == identity["sha256"],
                "manifest member differs: " + name)
    require(archive.read("capture-tmp-controls.log") == archive.read(base + "TEMP_CONTROLS.log"),
            "duplicate control log differs")

    def read_json(name):
        return json.loads(archive.read(base + name))

    source = read_json("SOURCE.json")
    require(source["commit"] == head and source["product_source"] == product and
            source["tree"] == tree, "source epoch binding")
    def git(*argv):
        return subprocess.check_output(["git", "--no-replace-objects", *argv], cwd=args.git_source)
    require(git("rev-parse", head + "^{tree}").decode().strip() == tree, "actual Git tree")
    compared = []
    for name, expected in source["files"].items():
        body = git("cat-file", "blob", head + ":" + name)
        require(digest(body) == expected, "reported source hash differs from actual Git: " + name)
        compared.append(dict(path=name, bytes=len(body), sha256=expected, git_blob_sha=git_blob(body)))
    require(len(compared) == 506, "selected source denominator")
    pins_path = "qualification/native-cli-record-capture-20261201-fadf/SOURCE_PINS.json"
    require(json.loads(git("cat-file", "blob", head + ":" + pins_path)) == source["source_pins"],
            "archived selected pin document differs from Git")
    execution = read_json("EXECUTION.json")
    require(execution["status"] == "completed" and not execution["preservation_errors"],
            "original failure status or preservation errors")
    require([row["name"] for row in execution["commands"]] ==
            ["preflight-format", "fixture-binaries", "cargo-metadata",
             "prepare-test-target-binaries", "all-seven-original-packages",
             "scoped-fix", "final-format", "diff-check"], "command phases")
    require([row["exit_code"] for row in execution["commands"]] == [0] * 8,
            "original command outcomes")
    require(execution["original_exception"] is None,
            "failure stage")
    frozen = read_json("FIXTURE_BINARIES.json")
    require(set(frozen) == {"codex", "hepta-infer-worker", "test_final_use_issuer"}, "three binaries")
    for phase in ["AFTER_NATIVE_TESTS", "AFTER_SCOPED_FIX", "AFTER_FINAL_FORMAT"]:
        require(read_json(phase + ".json") == frozen, "frozen binary identity at " + phase)
    issuer = archive.read(base + "FROZEN_test_final_use_issuer.bin")
    require(len(issuer) == frozen["test_final_use_issuer"]["bytes"] and
            digest(issuer) == frozen["test_final_use_issuer"]["sha256"], "retained issuer bytes")
    bindings = read_json("NEXTEST_WORKER_BINDINGS.json")
    require(bindings["binary_metadata_sha256"] == digest(archive.read(base + "NEXTEST_BINARIES.json")),
            "nextest metadata binding")
    metadata = read_json("NEXTEST_BINARIES.json")
    actual_entries = metadata["rust-build-meta"]["non-test-binaries"][bindings["package_id"]]
    for name, entry in bindings["entries"].items():
        require(entry in actual_entries and entry["name"] == name and entry["kind"] == "bin-exe",
                "actual non-test binary entry")
    require(set(bindings["entries"]) == {"test_final_use_issuer", "hepta-infer-worker"},
            "non-test binary binding denominator")
    cases = list(ET.fromstring(archive.read(base + "ORIGINAL.junit.xml")).iter("testcase"))
    identities = [(case.get("classname"), case.get("name")) for case in cases]
    require(len(cases) == len(set(identities)) == 1207, "unique original JUnit cases")
    failed = [dict(classname=c.get("classname"), name=c.get("name"),
                   failure=c.find("failure").text, stderr=c.findtext("system-err"))
              for c in cases if c.find("failure") is not None]
    require(not failed and not any(c.find("error") is not None or
            c.find("skipped") is not None for c in cases), "original JUnit failures")
    qualification = read_json("QUALIFICATION.json")
    required_names = [
        ("codex-hepta-infer-worker-host", "native_app_server::tests::capture_tests::capture_rejects_changed_payload_identity_transport_and_terminal"),
        ("codex-hepta-infer-worker-host", "native_app_server::tests::capture_tests::unsuccessful_settlement_and_capacity_never_publish_a_success_sample"),
        ("codex-hepta-infer-worker-host", "native_app_server::tests::replay_tests::native_turn_replay_rejects_context_external_inputs_and_expanded_memory"),
        ("codex-hepta-infer-worker-host", "native_app_server::tests::replay_tests::native_turn_replay_revalidates_exact_memory_cell_workspace_and_withdrawals"),
        ("codex-hepta-infer-worker-host", "native_app_server::tests::real_agentd_worker_accepts_fresh_context_and_rejects_final_use_tombstone"),
        ("codex-hepta-infer-worker-host", "native_app_server::tests::record_tests::native_record_concurrent_publish_is_private_and_create_only"),
        ("codex-hepta-infer-worker-host", "native_app_server::tests::record_tests::native_record_rejects_context_and_full_serialized_bounds_without_publication"),
        ("codex-hepta-infer-worker-host", "native_app_server::tests::record_tests::native_record_refuses_symlinks_public_parents_and_replaced_parent"),
        ("codex-hepta-infer-worker-host::native_capture_cli", "native_cli_capture_requires_opt_in_and_a_fresh_settled_success"),
        ("codex-hepta-infer-worker-host::native_capture_cli", "native_cli_capture_preflight_refuses_context_and_existing_destination"),
    ]
    require(qualification["required_native_cases"] == [list(row) for row in required_names],
            "ten predeclared original and new cases")
    required = [dict(package=c.get("classname"), name=c.get("name"), seconds=c.get("time"))
                for c in cases if (c.get("classname"), c.get("name")) in required_names]
    require(len(required) == 10 and qualification["status"] == "passed" and
            qualification["counts"] == dict(passed=1207, failed=0, skipped=13), "required native case outcome")
    require(qualification["authority"] == "DENY_ALL" and all(qualification[k] is False for k in
            ["training", "teacher_correctness", "semantic_encoder_adapter", "cold_rehydrate", "adoption", "reward", "tests_after_fix_or_fmt"]),
            "qualification scope was widened")
    log = archive.read(base + "logs/all-seven-original-packages.log").decode()
    summary = re.findall(r"Summary \[[^\]]+\] 1207 tests run: 1207 passed, 13 skipped", log)
    require(len(summary) == 1, "original nextest complete summary")
    cleanup = read_json("TEMP_ROOT.json")
    require(cleanup["cleaned"] is True and cleanup["root_exists"] is False and
            cleanup["cleanup_error"] is None, "owned temporary cleanup")
    require(read_json("CHANGED_PATHS.json") == [] and
            not archive.read(base + "FINAL_DIFF.patch") and not archive.read(base + "INDEX_DIFF.patch"),
            "original source diffs")
    original_log = gzip.decompress((root / "FULL_JOB.log.gz").read_bytes())
    require(len(original_log) == 160091 and
            digest(original_log) == "00035c80f27f71e6159d38c929888132efe513de7aaf5ef4f54178e2f1a66dd9" and
            git_blob(original_log) == "8516ee1e35dbe4adce7955e22d5929193fc78559", "job log gzip bytes")
    result = dict(status="verified_original_ubuntu_success", run=46636965034, job=142605915095,
                  artifact_id=15485605631, artifact_bytes=len(raw), artifact_sha256=expected_sha,
                  artifact_git_blob_sha=git_blob(raw), head=head, tree=tree, product_source=product,
                  zip_members=len(names), manifest_members=len(manifest), selected_git_sources=len(compared),
                  counts=dict(passed=1207, failed=0, skipped=13), failures=failed, required_native_cases=required,
                  fix_and_final_fmt_executed=True, post_test_binary_identity=frozen, cleanup=cleanup,
                  original_full_job_bytes=len(original_log), original_full_job_sha256=digest(original_log),
                  original_full_job_git_blob_sha=git_blob(original_log),
                  selected_source_byte_scope="Actual Git bytes match all 506 archived reported hashes; source bytes are not copied into this ZIP.",
                  binary_byte_scope="Only frozen issuer bytes retained; Codex and worker identities are hashes and sizes.",
                  native_model_or_archive_code_executed_by_reader=False,
                  reader_git_blob_sha=git_blob(Path(__file__).read_bytes()), compared_sources=compared)
    args.output.open("x").write(json.dumps(result, indent=2) + "\n")
    print(json.dumps({k: v for k, v in result.items() if k not in {"compared_sources", "failures"}}))
