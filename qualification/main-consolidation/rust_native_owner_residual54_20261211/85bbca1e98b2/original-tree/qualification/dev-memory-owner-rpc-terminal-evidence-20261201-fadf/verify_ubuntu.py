"""Read one frozen B success archive; never execute its source, binaries or tests."""

import argparse
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import stat
import xml.etree.ElementTree as ET
import zipfile

COMMIT = "b1785f328b5a99da77b50b1e8ffd09023b7959e2"
TREE = "466b10d3161a619d7152947c425486241b42472c"
PRODUCT = "334edfbecaeb394de846bf1a535a85ba4c63f0d4"
BASE = "a468dec1a7b91e39c82b82f989c292853ce87294"
ZIP_SHA = "bd849777990b4ca903c546aeb80ae513ba969cdf30c8f8e366b1e82ce3debe48"
PACKAGE = "codex-hepta-agentd"
PARENT_BINARY = PACKAGE + "::dev_memory_owner_rpc"
PARENT = "dev_owner_rpc_cross_uid_state_and_revocation"
REQUIRED = [
    (PACKAGE + "::dev_memory_current_owner", "dev_owner_cli_private_state_is_create_only_locked_and_secret_free"),
    (PACKAGE + "::dev_memory_current_owner", "dev_owner_cli_refuses_authority_drift_and_unresolved_publication"),
    (PACKAGE + "::dev_memory_current_owner", "dev_owner_cli_refuses_same_uid_public_key_file_and_linked_root"),
    (PACKAGE, "dev_memory_owner::transition_tests::dev_owner_ack_reply_loss_retains_exact_signed_ack_across_restart"),
    (PACKAGE, "dev_memory_owner::transition_tests::dev_owner_interrupted_pending_and_revoke_never_reopen_a_write"),
    (PACKAGE, "dev_memory_owner::transition_tests::dev_owner_rejects_wrong_nonce_lease_cut_role_and_operation_without_publication"),
    (PACKAGE, "dev_memory_owner::transition_tests::dev_owner_reopens_original_state_schema_without_rewriting_its_signature"),
    (PARENT_BINARY, "dev_owner_rpc_operator_has_no_client_grant_and_cleans_endpoint"),
    (PACKAGE + "::kernel_evidence_product", "signed_recovery_frontier_rejects_valid_older_database_image"),
]
IGNORED = {
    (PACKAGE + "::cognitive_product_e2e", "real_agentd_external_gpt53_spark_read_only_smoke"),
    (PACKAGE + "::cognitive_product_e2e", "real_agentd_loopback_provider_read_only_smoke"),
    (PACKAGE + "::cognitive_product_e2e", "real_agentd_remember_recall_correct_and_forget_revalidate_physical_sends"),
    (PACKAGE + "::cognitive_product_e2e", "two_real_agentd_app_servers_never_cross_recall"),
    (PACKAGE + "::optional_module_restart", "optional_module_process_entrypoint"),
    (PACKAGE + "::terminal_cell_owner", "durable_owner_history_and_concurrent_training_profile"),
    (PARENT_BINARY, PARENT), (PARENT_BINARY, "dev_owner_rpc_client_fixture"),
}


def require(value, message):
    if not value:
        raise ValueError(message)


def parse(raw):
    def pairs(rows):
        result = {}
        for key, value in rows:
            require(key not in result, "duplicate JSON key")
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError("nonfinite JSON")))


def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(),
                git_blob=hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest())


def clean(raw):
    return re.sub(r"\x1b\[[0-9;]*m", "", raw.decode("utf-8"))


def verify(archive_path, git_path, recovered_path):
    raw = archive_path.read_bytes()
    require(len(raw) == 1099694 and identity(raw)["sha256"] == ZIP_SHA, "fixed original ZIP")
    archive = zipfile.ZipFile(io.BytesIO(raw))
    infos = archive.infolist()
    require(len(infos) == 212 and sum(i.file_size for i in infos) <= 32 * 1024 * 1024, "archive bound")
    files = {}
    for item in infos:
        name, path = item.filename, PurePosixPath(item.filename)
        require(name not in files and not item.is_dir() and not path.is_absolute()
                and ".." not in path.parts and path.as_posix() == name and "\\" not in name
                and not item.flag_bits & 1 and not stat.S_ISLNK(item.external_attr >> 16), "archive path")
        files[name] = archive.read(item)
    prefix = "dev-memory-owner-rpc-native/"
    require(all(n.startswith(prefix) or n == "owner-tmp-controls.log" for n in files), "outer scope")
    inner = {n[len(prefix):]: value for n, value in files.items() if n.startswith(prefix)}
    get = lambda name: parse(inner[name])
    manifest = get("MANIFEST.json")
    require(len(manifest) == 210 and set(manifest) == set(inner) - {"MANIFEST.json"}, "manifest denominator")
    for name, pin in manifest.items():
        require(type(pin["bytes"]) is int and len(inner[name]) == pin["bytes"]
                and identity(inner[name])["sha256"] == pin["sha256"], "manifest bytes: " + name)
    source, meta = get("SOURCE.json"), parse(git_path.read_bytes())
    require(meta["source_commit"] == COMMIT and meta["source_tree"] == TREE
            and meta["git_tree_entries"] == 12732 and meta["truncated"] is False, "actual Git input header")
    require(source["commit"] == COMMIT and source["tree"] == TREE
            and source["product_source"] == PRODUCT and source["format_base"] == BASE, "source header")
    require(len(meta["files"]) == 159 and set(source["files"]) == set(meta["files"])
            == {n[len("SOURCE_BEFORE/"):] for n in inner if n.startswith("SOURCE_BEFORE/")}, "159 selected sources")
    compared = []
    for name, pin in sorted(meta["files"].items()):
        value = identity(inner["SOURCE_BEFORE/" + name])
        require(pin["mode"] in ["100644", "100755"] and pin["bytes"] == value["bytes"]
                and pin["git_blob"] == value["git_blob"] and source["files"][name] == value["sha256"],
                "actual Git source: " + name)
        compared.append(dict(path=name, mode=pin["mode"], **value))
    pins = source["source_pins"]
    require(pins["product_source"] == PRODUCT and pins["format_base"] == BASE, "pin header")
    recovery = parse(recovered_path.read_bytes())
    require(recovery["source_commit"] == COMMIT and recovery["source_tree"] == TREE
            and recovery["git_tree_entries"] == 12732 and recovery["truncated"] is False,
            "recovered Git source header")
    recovered = {row["path"]: row for row in recovery["files"]}
    absent = set(pins["files"]) - set(meta["files"])
    require(len(recovery["files"]) == 2 and absent == set(recovered) == {
        "codex-rs/rustfmt.toml", "codex-rs/utils/cargo-bin/src/lib.rs"}, "two missing selected-source pins")
    restored = []
    for name, pin in pins["files"].items():
        if name in absent:
            row = recovered[name]
            value = identity(row["content"].encode("utf-8"))
            require(row["mode"] == "100644" and all(row[key] == value[key] for key in value),
                    "actual recovered Git source: " + name)
            restored.append(dict(path=name, mode=row["mode"], **value))
        else:
            value = identity(inner["SOURCE_BEFORE/" + name])
        require(value["bytes"] == pin["bytes"] and value["sha256"] == pin["sha256"]
                and value["git_blob"] == pin["git_blob"], "selected frozen pin: " + name)
    require(source["retries"] == 0 and source["test_threads"] == 2
            and source["original_command_timeout_seconds"] == 2700, "original execution bounds")
    require(inner["FINAL_DIFF.patch"] == b"" and inner["INDEX_DIFF.patch"] == b""
            and get("CHANGED_PATHS.json") == [], "post-tool source changed")
    controls = inner["TEMP_CONTROLS.log"]
    require(b"Ran 8 tests" in controls and controls.rstrip().endswith(b"OK")
            and files["owner-tmp-controls.log"] == controls, "owned temporary controls")
    temp = get("TEMP_ROOT.json")
    created, parent = temp["created"], temp["parent"]
    require(temp["cleaned"] is True and temp["root_exists"] is False and temp["cleanup_error"] is None,
            "owned temporary root cleanup")
    require(created["mode"] == "0o700" and type(created["uid"]) is int and created["uid"] > 0
            and type(created["device"]) is int and type(created["inode"]) is int
            and created["inode"] > 0 and created["path_bytes"] == len(created["path"].encode())
            and PurePosixPath(created["path"]).parent == PurePosixPath("/tmp")
            and PurePosixPath(created["path"]).name.startswith("hc-")
            and parent == dict(canonical=True, mode="0o1777", path="/tmp"), "owned temporary descriptor")
    inventory = get("NEXTEST_INVENTORY.json")
    cases = {}
    for binary_id, suite in inventory["rust-suites"].items():
        require(suite["binary-id"] == binary_id and suite["package-name"] == PACKAGE
                and suite["status"] == "listed", "unfiltered Agentd suite")
        for name, case in suite["testcases"].items():
            key = (binary_id, name)
            require(key not in cases and case["kind"] == "test" and type(case["ignored"]) is bool,
                    "inventory case identity")
            expected = dict(status="mismatch", reason="ignored") if case["ignored"] else dict(status="matches")
            require(case["filter-match"] == expected, "inventory filter")
            cases[key] = case["ignored"]
    active = {key for key, ignored in cases.items() if not ignored}
    require(len(cases) == inventory["test-count"] == 290 and len(active) == 282
            and {key for key, ignored in cases.items() if ignored} == IGNORED, "full 282 plus eight inventory")
    require(all(key in active for key in REQUIRED), "nine required active cases")
    require(b"<!DOCTYPE" not in inner["ORIGINAL.junit.xml"], "unexpected XML document type")
    actual = {}
    for case in ET.fromstring(inner["ORIGINAL.junit.xml"]).iter("testcase"):
        key = (case.get("classname"), case.get("name"))
        require(key in cases and key not in actual, "JUnit unique known case")
        require(not any(child.tag in {"failure", "error"} or "flaky" in child.tag.lower()
                        or "rerun" in child.tag.lower() for child in case), "failed/retried JUnit")
        skipped = case.find("skipped") is not None
        require(skipped == cases[key], "JUnit skip identity")
        actual[key] = dict(status="skipped" if skipped else "passed", seconds=case.get("time"))
    require({key for key, row in actual.items() if row["status"] == "passed"} == active, "every active case passed")
    summaries = re.findall(r"(?m)^\s*Summary\s+\[[^\]]+\]\s+(\d+)\s+tests?\s+run:\s*(.+)$",
                           clean(inner["logs/complete-original-agentd.log"]))
    require(summaries == [("282", "282 passed, 8 skipped")], "one original nextest summary")
    test_result = get("ORIGINAL_TEST_RESULT.json")
    result_cases = [dict(binary_id=key[0], name=key[1], **row) for key, row in sorted(actual.items())]
    require(test_result["cases"] == result_cases and test_result["counts"] == dict(passed=282, failed=0, skipped=8)
            and test_result["inventory_count"] == 290 and test_result["required"] == [list(k) for k in REQUIRED]
            and test_result["ignored_inventory"] == [list(k) for k in sorted(IGNORED)]
            and test_result["no_test_filters"] is True and test_result["retries"] == 0
            and test_result["junit_ignored_present"] == sum(v["status"] == "skipped" for v in actual.values()),
            "derived original report")
    frozen = get("FIXTURE_BINARIES.json")
    initial = get("INITIAL_FIXTURE_BINARIES.json")
    ordinary = {"codex", "codex-hepta-agentd", "hepta-agentd-browser", "hepta-dev-memory-owner"}
    require(set(initial) == ordinary and set(frozen) == ordinary | {"dev_memory_owner_rpc_test"}, "five binary scope")
    for label in ["FIXTURE_BINARIES.json", "INITIAL_FIXTURE_BINARIES.json",
                  "AFTER_NATIVE_TESTS.json", "AFTER_CROSS_UID_PARENT.json",
                  "AFTER_SCOPED_FIX.json", "AFTER_FINAL_FORMAT.json"]:
        snapshot = get(label)
        for name, pin in snapshot.items():
            require(type(pin["bytes"]) is int and pin["bytes"] > 0
                    and re.fullmatch("[0-9a-f]{64}", pin["sha256"]), "binary byte identity")
        if label not in {"INITIAL_FIXTURE_BINARIES.json", "FIXTURE_BINARIES.json"}:
            require(snapshot == frozen, "frozen binary phase: " + label)
    metadata = get("CARGO_METADATA.json")
    target = PurePosixPath(metadata["target_directory"])
    repo = target.parent.parent
    ids = [p["id"] for p in metadata["packages"] if p["name"] == PACKAGE]
    require(len(ids) == 1, "one actual Agentd package ID")
    build = inventory["rust-build-meta"]
    require(PurePosixPath(build["target-directory"]) == target, "target path")
    bindings = get("NEXTEST_OWNER_BINDINGS.json")
    require(bindings["package_id"] == ids[0]
            and bindings["binary_metadata_sha256"] == identity(inner["NEXTEST_INVENTORY.json"])["sha256"],
            "actual metadata identity")
    for name in ordinary:
        require(PurePosixPath(frozen[name]["path"]) == target / "debug" / name, "production binary path")
        if name != "codex":
            rows = [r for r in build["non-test-binaries"][ids[0]] if r["kind"] == "bin-exe" and r["name"] == name]
            require(len(rows) == 1 and bindings["entries"][name] == rows[0]
                    and target / rows[0]["path"] == PurePosixPath(frozen[name]["path"]), "actual non-test binding")
    require(set(bindings["entries"]) == ordinary - {"codex"}, "three non-test bindings")
    suite, binding = inventory["rust-suites"][PARENT_BINARY], get("CROSS_UID_BINARY_BINDING.json")
    require(suite["kind"] == "test" and suite["binary-name"] == "dev_memory_owner_rpc"
            and suite["package-id"] == ids[0] and PurePosixPath(suite["cwd"]) == repo / "codex-rs/hepta-agentd"
            and set(suite["testcases"]) == {PARENT, "dev_owner_rpc_client_fixture",
                                          "dev_owner_rpc_operator_has_no_client_grant_and_cleans_endpoint"},
            "same-binary parent suite")
    require(PurePosixPath(suite["binary-path"]).is_relative_to(target)
            and frozen["dev_memory_owner_rpc_test"]["path"] == suite["binary-path"]
            and binding == dict(binary_id=PARENT_BINARY, package_id=ids[0],
                metadata_sha256=identity(inner["NEXTEST_INVENTORY.json"])["sha256"],
                binary_path=suite["binary-path"], cwd=suite["cwd"], cases=suite["testcases"]), "parent binary binding")
    cross_log = clean(inner["logs/explicit-cross-uid-parent.log"])
    require(len(re.findall(r"(?m)^test " + PARENT + r" \.\.\. ok$", cross_log)) == 1
            and re.findall(r"(?m)^test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored; "
                           r"(\d+) measured; (\d+) filtered out;", cross_log) == [("1", "0", "0", "0", "2")],
            "one actual explicit parent")
    cross = get("CROSS_UID_RESULT.json")
    require(cross["case"] == PARENT and cross["passed"] == 1 and cross["failed"] == 0
            and cross["ignored"] == 0 and cross["filtered_out"] == 2
            and cross["exact_parent_executions"] == 1 and cross["child_invocations_checked_in_parent"] == 4
            and cross["worker_uid"] == 65534 and cross["rejected_uid"] == 65533, "cross-UID result")
    execution = get("EXECUTION.json")
    names = ["preflight-format", "fixture-binaries", "cargo-metadata", "complete-test-inventory",
             "complete-original-agentd", "explicit-cross-uid-parent", "scoped-fix", "final-format", "diff-check"]
    require(execution["status"] == "completed" and execution["original_exception"] is None
            and execution["preservation_errors"] == [] and [r["name"] for r in execution["commands"]] == names,
            "complete original command sequence")
    for command in execution["commands"]:
        name = command["name"]
        intent = get("logs/" + name + ".intent.json")
        require(command["exit_code"] == 0 and command["wall_seconds"] >= 0 and command["child_cpu_seconds"] >= 0
                and get("logs/" + name + ".json") == command
                and intent["name"] == name and intent["argv"] == command["argv"]
                and intent["environment_overrides"] == command["environment_overrides"]
                and intent["completion"] == "unknown until result", "command intent/result: " + name)
    commands = {r["name"]: r for r in execution["commands"]}
    exact = {
        "preflight-format": ["just", "fmt", "--check", "--base", BASE],
        "fixture-binaries": ["cargo", "build", "--locked", "-p", "codex-cli", "--bin", "codex",
                             "-p", PACKAGE, "--bin", PACKAGE, "--bin", "hepta-agentd-browser",
                             "--bin", "hepta-dev-memory-owner"],
        "complete-original-agentd": ["just", "test", "--locked", "-p", PACKAGE, "--test-threads", "2", "--retries", "0"],
        "explicit-cross-uid-parent": [suite["binary-path"], "--exact", PARENT, "--ignored", "--nocapture"],
        "scoped-fix": ["just", "fix", "-p", PACKAGE], "final-format": ["just", "fmt", "--base", BASE],
        "diff-check": ["git", "diff", "--check"],
    }
    for name, argv in exact.items():
        require(commands[name]["argv"] == argv, "original exact argv: " + name)
    require(commands["complete-test-inventory"]["argv"][4:] == [
        "cargo", "nextest", "list", "--locked", "-p", PACKAGE, "--cargo-metadata",
        commands["cargo-metadata"]["argv"][3], "--message-format", "json"],
        "inventory exact package selector")
    require(commands["cargo-metadata"]["argv"][4:] == [
        "cargo", "metadata", "--locked", "--no-deps", "--format-version=1"],
        "original Cargo metadata command")
    require(commands["explicit-cross-uid-parent"]["environment_overrides"] ==
            {"CARGO_BIN_EXE_hepta-dev-memory-owner": frozen["hepta-dev-memory-owner"]["path"],
             "RUST_MIN_STACK": "8388608"}, "explicit parent owner executable")
    for name in names:
        expected_cwd = suite["cwd"] if name == "explicit-cross-uid-parent" else str(repo / "codex-rs")
        require(get("logs/" + name + ".intent.json")["cwd"] == expected_cwd, "original command cwd")
    qualification = get("QUALIFICATION.json")
    require(qualification["status"] == "passed" and qualification["counts"] == test_result["counts"]
            and qualification["required_native_cases"] == [list(k) for k in REQUIRED]
            and qualification["complete_packages"] == [PACKAGE]
            and qualification["explicit_cross_uid_result"] == cross
            and qualification["tests_after_fix_or_fmt"] is False
            and qualification["authority"] == "DENY_ALL", "qualification result")
    for key in ["memory_rpc", "memory_mutation", "semantic_encoder_adapter", "teacher_correctness",
                "training", "cold_rehydrate", "adoption", "reward"]:
        require(qualification[key] is False, "scope exceeded: " + key)
    return dict(status="passed", artifact=15512979872, run=46694673041, job=142811263170,
                archive=identity(raw), archive_members=212, manifest_files=210,
                source_commit=COMMIT, source_tree=TREE, source_files=compared,
                source_scope="159 selected raw source files retained in the original ZIP; two pinned Git files separately recovered; not the whole dependency closure",
                recovered_git_sources=restored, recovery_input=identity(recovered_path.read_bytes()),
                source_git_input=identity(git_path.read_bytes()), inventory=290, active_passed=282,
                ignored_inventory=[list(k) for k in sorted(IGNORED)], required=[dict(binary_id=k[0], name=k[1], **actual[k]) for k in REQUIRED],
                explicit_parent=cross, frozen_binary_identities=frozen,
                prebuild_changed_before_freeze=[name for name in sorted(ordinary) if initial[name] != frozen[name]],
                binary_payloads_retained=False, commands=execution["commands"], temporary_root=temp,
                archive_code_execution=False, native_or_model_execution=False,
                memory_write_or_training_or_reward=False,
                cpu_scope="Original waited child CPU only; not complete host or billable cost",
                platform_scope="This fixed Ubuntu artifact only; other platform and previous failures remain separate")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--git-source", type=Path, required=True)
    parser.add_argument("--recovered-source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = verify(args.archive, args.git_source, args.recovered_source)
    raw = (json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
    with args.output.open("xb") as stream:
        stream.write(raw)
    print(json.dumps(dict(status="passed", report=identity(raw), active_passed=282, ignored=8,
                         explicit_parent_passed=1, archive_code_execution=False)))


if __name__ == "__main__":
    main()
