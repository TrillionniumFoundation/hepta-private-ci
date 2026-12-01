"""Verify the fixed third Pong artifact without executing archived source or tests."""

import argparse
import json
from pathlib import Path
import re
import shutil

from readback_io import blob, decoded
from readback_io import git, require, save, sha, source_bytes, tree, unpack

COMMON = [
    "AGENTS.md", "justfile", "scripts/just-shell.py", "scripts/run-nextest.py",
    "scripts/format.py", "codex-rs/Cargo.toml", "codex-rs/Cargo.lock",
    "codex-rs/.cargo/config.toml", "codex-rs/.config/nextest.toml", "codex-rs/rust-toolchain.toml",
]
PREFIXES = dict(memory="memory-fanout-profile", session_windows="session-resume",
                pong="relay-pong", skills="skill-root-fixture")
WORKFLOWS = dict(memory="hepta-memory-fanout-profile-qualification.yml",
                 session_windows="hepta-session-resume-qualification.yml",
                 pong="hepta-relay-pong-qualification.yml", skills="hepta-skill-root-fixture.yml")
RETAINED = {
    "memory": ["AGENTS.md", "justfile", "scripts/run-nextest.py", "codex-rs/.config/nextest.toml",
               "codex-rs/hepta-memory/Cargo.toml", "codex-rs/hepta-memory/src/cognitive_runtime.rs",
               "codex-rs/hepta-memory/src/cognitive_runtime_tests.rs"],
    "session_windows": COMMON + [
        "codex-rs/exec-server/Cargo.toml", "codex-rs/exec-server/tests/process.rs",
        "codex-rs/exec-server/tests/common/exec_server.rs", "codex-rs/exec-server/tests/file_system/shared.rs",
        "codex-rs/exec-server/src/rpc.rs", "codex-rs/exec-server/src/client_recovery.rs",
        "codex-rs/exec-server/src/server/handler.rs", "codex-rs/exec-server/src/server/session_registry.rs",
        "codex-rs/exec-server/BUILD.bazel", "codex-rs/bwrap/Cargo.toml", "codex-rs/bwrap/build.rs",
        "codex-rs/linux-sandbox/src/bundled_bwrap.rs", "codex-rs/linux-sandbox/src/launcher.rs",
        "codex-rs/windows-sandbox-rs/Cargo.toml", "codex-rs/windows-sandbox-rs/src/helper_materialization.rs",
        "codex-rs/windows-sandbox-rs/src/setup.rs", ".github/workflows/rust-ci-full-nextest-platform.yml"],
    "pong": COMMON + ["codex-rs/exec-server/Cargo.toml",
        "codex-rs/exec-server/src/noise_relay/harness_tests.rs", "codex-rs/exec-server/src/noise_relay/harness.rs",
        "codex-rs/exec-server/src/connection.rs", "codex-rs/exec-server/src/client_transport.rs",
        "codex-rs/exec-server/src/websocket_pong_watchdog.rs", "codex-rs/websocket-client/src/dialer.rs"],
    "skills": COMMON + [".codespellignore", "codex-rs/ext/skills/Cargo.toml",
        "codex-rs/ext/skills/src/host_roots.rs", "codex-rs/ext/skills/src/host_roots_tests.rs",
        "codex-rs/config/src/project_root_markers.rs",
        "qualification/dense-kernel-router-20261201/PROTOCOL.json"],
}
CASES = {
    "memory": ["cognitive_runtime_tests::product_v2_reports_peer_truncation_before_aggregation"],
    "session_windows": ["exec_server_resumes_detached_session_without_killing_processes"],
    "pong": ["noise_relay::harness::tests::pong_keeps_harness_alive_until_peer_stops_responding"],
    "skills": ["host_roots::tests::repo_ancestry_without_project_marker_does_not_walk_parents",
               "host_roots::tests::repo_ancestry_stops_at_project_root_and_preserves_root_to_cwd_order"],
}
RETAINED["pong"].append("codex-rs/exec-server/src/local_file_system_authorized_read_tests.rs")
CASES["pong"].extend("local_file_system::authorized_read_tests::" + name for name in (
    "stable_handle_bounded_read_never_returns_oversize_prefix",
    "stable_handle_read_authorizes_resolved_symlink_target",
    "stable_handle_read_keeps_authorized_handle_after_later_hardlink",
    "stable_handle_read_applies_deny_glob_to_resolved_target",
    "stable_handle_read_rejects_hardlink_provenance_ambiguity",
))

TMP_SOURCE = "ab037520e7eec04f6fbb6e457dcd866f832194a4"


def pin_matches(raw, pin):
    expected_sha = pin if isinstance(pin, str) else pin["sha256"]
    return sha(raw) == expected_sha and (isinstance(pin, str) or len(raw) == pin["bytes"])


def compare_sources(files, config, subject, output):
    kind = config["kind"]
    source = decoded(files["SOURCE.json"])
    require(source["commit"] == config["source"] and source["tree"] == config["tree"], "source receipt")
    workflow = ".github/workflows/" + WORKFLOWS[kind]
    producer = "qualification/" + PREFIXES[kind] + "-20261201-fadf/run_ci.py"
    retained = set(RETAINED[kind] + [workflow, producer])
    require({name.removeprefix("SOURCE_FILES/") for name in files if name.startswith("SOURCE_FILES/")}
            == retained, "retained actual source scope")
    paths = ()
    if kind == "memory":
        paths = ("AGENTS.md", "justfile", "scripts/format.py", "scripts/just-shell.py",
                 "scripts/run-nextest.py", "codex-rs/Cargo.toml", "codex-rs/Cargo.lock",
                 "codex-rs/rust-toolchain.toml", "codex-rs/.config/nextest.toml", "codex-rs/hepta-memory",
                 "qualification/memory-fanout-profile-20261201-fadf", workflow)
    entries = tree(subject, config["source"], paths)
    before = source["files"] if kind == "memory" else decoded(files["SOURCE_BEFORE.json"])
    require(set(entries) == set(before), "actual Git source snapshot coverage")
    verified = {}
    for name, raw, mode in source_bytes(subject, entries):
        actual, form = raw, "exact_git_bytes"
        if not pin_matches(actual, before[name]) and kind == "session_windows" and mode != "120000":
            require(b"\0" not in raw and b"\r" not in raw and b"\n" in raw, "unsupported checkout difference")
            actual, form = raw.replace(b"\n", b"\r\n"), "git_lf_to_checkout_crlf"
        require(pin_matches(actual, before[name]), "Git/source snapshot mismatch: " + name)
        if name in retained:
            require(files["SOURCE_FILES/" + name] == actual, "retained actual source mismatch: " + name)
        verified[name] = dict(git_blob=entries[name]["git_blob"], git_bytes=len(raw), git_sha256=sha(raw),
                              checkout_bytes=len(actual), checkout_sha256=sha(actual), comparison=form)
    if config["conclusion"] == "success":
        after_names = ["SOURCE_AFTER.json"] if kind == "memory" else [
            "SOURCE_AFTER_TESTS.json", "SOURCE_AFTER_FIX_FMT.json"]
        require(all(decoded(files[name]) == before for name in after_names), "post-command source changed")
    else:
        require("SOURCE_AFTER_TESTS.json" not in files and "SOURCE_AFTER_FIX_FMT.json" not in files,
                "unexpected post-failure source stage")
    require(not files["FINAL_SOURCE_DIFF.patch"] and not files["FINAL_SOURCE_STATUS.txt"], "final source changed")
    require(all(not raw for name, raw in files.items() if name.endswith(".status")), "snapshot status changed")
    save(output / "GIT_SOURCE_COMPARISON.json", verified)
    return source, verified, retained


def original_outcomes(files, config):
    kind = config["kind"]
    record = decoded(files["EXECUTION.json" if kind == "memory" else "RESULT.json"])
    commands = record["commands"]
    native = "original-complete-memory-package" if kind == "memory" else "original-full-package"
    rows = [row for row in commands if row["name"] == native]
    require(len(rows) == 1 and record["tests_after_fix_fmt"] is False, "original native command scope")
    for row in commands:
        require(decoded(files[row["name"] + ".json"]) == row, "command receipt mismatch")
    success = config["conclusion"] == "success"
    require((rows[0]["exit_code"] == 0) == success, "original command conclusion")
    require((record.get("status", record.get("outcome")) == "passed") == success, "original wrapper conclusion")
    require((record.get("failure", record.get("error")) is None) == success, "original failure custody")
    names = [row["name"] for row in commands]
    expected_tail = [native, "scoped-fix", "final-format", "diff-check"] if kind == "memory" else [
        native, "fix", "fmt", "diff-check"]
    require(names[-len(expected_tail):] == expected_tail if success else names[-1] == native,
            "original test/fix/format order")
    require(all(row["exit_code"] == 0 for row in commands if row["name"] != native), "other original command failed")
    log = re.sub(r"\x1b\[[0-9;]*m", "", files[native + ".log"].decode("utf-8", errors="replace"))
    summaries = re.findall(r"(?m)^\s*Summary\s+\[[^\]]+\]\s+(\d+)\s+tests?\s+run:\s*(.+)$", log)
    require(len(summaries) == 1, "original complete summary")
    counts = dict(passed=0, failed=0, skipped=0)
    counts.update({key: int(value) for value, key in re.findall(
        r"(\d+)\s+(passed|failed|skipped)\b", summaries[0][1])})
    require(counts == config["counts"] and int(summaries[0][0]) == counts["passed"] + counts["failed"],
            "original full-package denominator differs")
    before_summary = re.split(r"(?m)^\s*Summary\s+\[", log, maxsplit=1)[0]
    case_lines = {}
    for case in CASES[kind]:
        matches = re.findall(r"(?m)^\s*(?:PASS|FAIL|SKIP|TIMEOUT|SIGABRT)\b[^\n]*\b"
                             + re.escape(case) + r"\s*$", before_summary)
        require(len(matches) == 1, "original required-case observation: " + case)
        require(not success or matches[0].strip().startswith("PASS"), "required case did not pass")
        case_lines[case] = matches[0].strip()
    failures = re.findall(r"(?m)^\s*(?:FAIL|TIMEOUT|SIGABRT)\b[^\n]*$", before_summary)
    if kind == "memory":
        qualification = decoded(files["QUALIFICATION.json"])
        require(qualification["status"] == "passed" and qualification["counts"] == {
            key: value for key, value in counts.items() if key != "failed"}
            and qualification["authority"] == "DENY_ALL" and qualification["learning_or_reward"] is False,
            "Memory qualification scope")
        report = decoded(files["TEST_REPORT.json"])
        require(report["required_passes"] == 1 and report["command_exit_code"] == 0, "Memory actual case report")
    elif kind != "skills":
        require(record["model_calls"] == 0 and record["learning_or_reward_claim"] is False, "original model scope")
    else:
        require(record["learning_or_reward_claim"] is False, "original scope")
    return dict(original_result=record, original_counts=counts, original_case_lines=case_lines,
                original_failure_lines=failures, original_summary=summaries[0])


def temporary_controls(files, config, subject):
    if not config.get("outer_controls"):
        return None
    for name in ["short_tmp.py", "test_short_tmp.py"]:
        path = "qualification/native-cell-canonical-tmp-20261201/" + name
        actual = git(subject, "cat-file", "blob", TMP_SOURCE + ":" + path)
        require(actual == files[name], "actual temporary helper Git bytes")
    controls = files["TEMP_CONTROLS.log"]
    require(b"Ran 8 tests" in controls and controls.rstrip().endswith(b"OK"), "original temporary controls")
    state = decoded(files["TEMP_ROOT.json"])
    require(state["cleaned"] is True and state["root_exists"] is False and state["cleanup_error"] is None,
            "original owned cleanup")
    return dict(source=TMP_SOURCE, controls_sha256=sha(controls), state=state,
                scope="Owned canonical fixture only; not default long-path production behavior.")


def main(args):
    output = args.output.resolve()
    subject = args.git_repository.resolve()
    require(not output.is_relative_to(subject), "readback output inside original source")
    output.mkdir(parents=True, exist_ok=False)
    for name in ["verify_local.py", "readback_io.py", "ARTIFACTS.json"]:
        shutil.copyfile(Path(__file__).with_name(name), output / name)
    try:
        configs = decoded(Path(__file__).with_name("ARTIFACTS.json").read_bytes())
        matches = [row for row in configs if row["artifact_id"] == args.artifact_id]
        require(len(matches) == 1, "fixed artifact selection")
        config = matches[0]
        require(git(subject, "rev-parse", config["source"] + "^{tree}").decode().strip() == config["tree"],
                "actual original Git tree")
        # Read exact Git objects; the unrelated worktree and its HEAD remain untouched.
        metadata_set = decoded(args.metadata.read_bytes())
        metadata = next(row for row in metadata_set["artifacts"] if row["id"] == args.artifact_id)
        job = next(row for row in metadata_set["jobs"] if row["id"] == config["job_id"])
        require(metadata["size_in_bytes"] == config["bytes"]
                and metadata["digest"] == "sha256:" + config["sha256"] and not metadata["expired"]
                and metadata["workflow_run"]["id"] == config["run_id"]
                and metadata["workflow_run"]["head_sha"] == config["source"], "original artifact metadata")
        require(job["run_id"] == config["run_id"] and job["status"] == "completed"
                and job["conclusion"] == config["conclusion"], "original job")
        save(output / "ORIGINAL_ARTIFACT_METADATA.json", metadata)
        save(output / "ORIGINAL_JOB_METADATA.json", job)
        with args.archive.open("rb") as stream:
            raw = stream.read(config["bytes"] + 1)
        require(len(raw) == config["bytes"] and sha(raw) == config["sha256"], "original archive byte identity")
        with (output / "ORIGINAL.zip").open("xb") as stream:
            stream.write(raw)
        files, manifest, mapping = unpack(raw, config)
        source, verified, retained = compare_sources(files, config, subject, output)
        outcomes = original_outcomes(files, config)
        temporary = temporary_controls(files, config, subject)
        peer = None
        if config.get("cancelled_peer_job"):
            peer = next(row for row in metadata_set["jobs"] if row["id"] == config["cancelled_peer_job"])
            require(peer["run_id"] == config["run_id"] and peer["conclusion"] == "cancelled", "original peer state")
            save(output / "ORIGINAL_CANCELLED_PEER.json", peer)
            peer = dict(job_id=peer["id"], conclusion="cancelled", cancellation_reason="UNKNOWN")
        result = dict(status="artifact_only_readback_passed", fixed=config,
            reader_files={name: dict(sha256=sha((output / name).read_bytes()),
                                     git_blob=blob((output / name).read_bytes()))
                          for name in ["verify_local.py", "readback_io.py", "ARTIFACTS.json"]},
            archive_git_blob=blob(raw), manifest=manifest, manifest_path_mapping=mapping,
            original_source=source, compared_git_files=len(verified),
            source_comparison_sha256=sha((output / "GIT_SOURCE_COMPARISON.json").read_bytes()),
            retained_git_source={name: verified[name] for name in sorted(retained)},
            crlf_checkout_paths=[name for name, row in verified.items() if row["comparison"] != "exact_git_bytes"],
            temporary=temporary, cancelled_peer=peer, archive_contents_executed=False,
            new_native_tests=0, new_model_executions=0, qualification_result_reclassified=False,
            separate_rog_operation="native-replay-build-artifact-read-46601937482-fadf-v1 remains UNKNOWN",
            **outcomes)
        save(output / "READBACK.json", result)
        print(json.dumps(dict(status=result["status"], artifact_id=args.artifact_id,
            archive_git_blob=blob(raw), archive_sha256=sha(raw), archive_bytes=len(raw),
            manifest_entries=len(manifest), compared_git_files=len(verified), retained_git_files=len(retained),
            crlf_checkout_files=len(result["crlf_checkout_paths"]), original_counts=outcomes["original_counts"],
            original_case_lines=outcomes["original_case_lines"], cancelled_peer=peer,
            archive_contents_executed=False, new_native_tests=0, new_model_executions=0), sort_keys=True), flush=True)
    except BaseException as error:
        save(output / "READ_FAILURE.json", dict(type=type(error).__name__, message=str(error),
             archive_contents_executed=False, new_native_tests=0, new_model_executions=0))
        raise
    finally:
        save(output / "MANIFEST.json", {path.relative_to(output).as_posix(): dict(
            bytes=path.stat().st_size, sha256=sha(path.read_bytes()))
            for path in sorted(output.rglob("*")) if path.is_file()})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifact-id", type=int, required=True)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--metadata", type=Path, required=True)
    parser.add_argument("--git-repository", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    main(parser.parse_args())
