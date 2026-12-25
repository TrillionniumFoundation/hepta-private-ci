"""Audio's 23 tests in the same real worker-host lib artifact; two existing Owner commands."""
from hashlib import sha256
import re
import worker_checks as checks
from byte_inputs import require, raw_file

NAMES = [
    "audio_text_completion::tests::audio_report_completion_keeps_payload_identity_and_partial_work",
    "audio_text_completion::tests::audio_report_rejects_foreign_request_and_decision_bindings",
    "audio_text_completion::tests::audio_report_rejects_incomplete_decoder_media_and_cleanup",
    "audio_text_completion::tests::audio_report_rejects_changed_input_checkpoint_and_cost_rows",
    "audio_text_completion::tests::audio_report_rejects_stale_whole_artifact_digest",
    "audio_text_completion::tests::audio_report_reader_rejects_link_oversize_and_duplicate_known_field",
    "audio_text_completion::tests::audio_report_contract_rejects_refine_cancelled_and_foreign_payload",
    "audio_text_completion::tests::audio_report_existing_session_seals_or_stops_without_refunding_modeled_units",
    "audio_text_completion::tests::audio_report_zero_prefix_is_not_prompt_token_identity",
    "audio_text_completion::tests::audio_report_rejects_prompt_tokens_substituted_for_zero_prefix",
    "audio_text_completion::tests::audio_report_rejects_history_not_final_canvas_and_earlier_prefix_change",
    "audio_text_completion::tests::audio_report_rejects_linear_frontend_gap_with_valid_row_lengths",
    "audio_text_completion::owner_driver::tests::audio_owner_exact_memory_is_unsupported_without_attach",
    "audio_text_completion::owner_driver::tests::audio_owner_resource_grant_is_checked_before_attach",
    "audio_text_completion::owner_driver::tests::audio_owner_observation_never_claims_future_enforcement",
    "audio_text_completion::owner_driver::tests::audio_owner_cancel_consumes_one_create_only_attempt",
    "audio_text_completion::owner_driver::tests::audio_owner_partial_attach_is_never_replayed",
    "audio_text_completion::owner_driver::tests::audio_owner_exit_zero_without_echild_stays_indeterminate",
    "audio_text_completion::owner_driver::tests::audio_owner_ready_bytes_are_rechecked_before_attach",
    "audio_text_completion::owner_driver::tests::audio_owner_control_json_is_canonical_and_bound_to_source",
    "audio_text_completion::owner_driver::tests::audio_owner_terminal_invalidates_one_shot_residency",
    "audio_text_completion::owner_driver::tests::audio_owner_reaped_peak_is_cumulative_and_may_grow",
    "audio_text_completion::owner_driver::io::audio_owner_io_reserves_remaining_before_payload_read"
]
OBSERVED = {"passed": False, "status": "not_run", "list_status": "not_run",
    "run_status": "not_run", "listed_names": [], "actual_names": [],
    "passed_expected_names": [], "cases": {name: "not_run" for name in NAMES},
    "list_command": None, "run_command": None, "artifact": None,
    "first_error": None, "failed_stdout_observation_error": None}


def _artifact(artifacts, tree):
    artifact = artifacts["lib_test"]
    row = artifact["compiler_artifact"]
    target = row["target"]
    crate = tree / "codex-rs/hepta-infer-worker-host"
    require(row["reason"] == "compiler-artifact" and
        row["manifest_path"] == str(crate / "Cargo.toml") and
        target["name"] == "codex_hepta_infer_worker_host" and
        target["kind"] == ["lib"] and target["src_path"] == str(crate / "src/lib.rs") and
        row["profile"]["test"] is True and row["executable"] == artifact["path"] and
        artifact["path"] in row["filenames"] and
        type(artifact["pin"]["bytes"]) is int and artifact["pin"]["bytes"] > 0 and
        re.fullmatch("[0-9a-f]{64}", artifact["pin"]["sha256"]) is not None,
        "same_compiled_real_worker_lib_artifact")
    # The existing selector hashes this owned target file; the original finalizer rehashes it.
    OBSERVED["artifact"] = artifact
    return artifact["path"]


def _observe_run(raw):
    text = raw.decode("utf-8", "strict")
    actual = re.findall(r"^test (\S+) \.\.\.(.*)$", text, flags=re.MULTILINE)
    OBSERVED["actual_names"] = [name for name, _ in actual]
    for name, tail in actual:
        require(name in NAMES and OBSERVED["actual_names"].count(name) == 1,
                "audio_observed_names_are_expected_unique")
        value = tail.strip()
        OBSERVED["cases"][name] = {"ok": "passed", "FAILED": "failed",
            "ignored": "ignored", "": "incomplete"}.get(value, "unresolved")
    OBSERVED["passed_expected_names"] = [
        name for name in NAMES if OBSERVED["cases"][name] == "passed"]
    return text


def run_audio_tests(artifacts, tree, output, env, deadline, meter):
    require(OBSERVED["status"] == "not_run", "one_audio_qualification_attempt")
    OBSERVED["status"] = "started"
    original_commands = len(checks.OBSERVED)
    try:
        executable = _artifact(artifacts, tree)
        cwd, logs = tree / "codex-rs/hepta-infer-worker-host", output / "commands"
        OBSERVED["list_status"] = "started"
        streams, item = checks.command(
            [executable, "audio_text_completion::", "--list", "--color", "never"],
            cwd, env, logs, "audio_23_list", deadline, 10, 1024 ** 2, meter)
        OBSERVED["list_command"] = item
        text = streams["stdout"].decode("utf-8", "strict")
        listed = re.findall(r"^(\S+): test$", text, flags=re.MULTILINE)
        OBSERVED["listed_names"] = listed
        require(len(listed) == 23 and sorted(listed) == sorted(NAMES),
                "audio_list_exact_23_names")
        lines = [line for line in text.splitlines() if line]
        require(lines.count("23 tests, 0 benchmarks") == 1 and len(lines) == 24 and
                all(line == "23 tests, 0 benchmarks" or line.endswith(": test")
                    for line in lines) and streams["stderr"] == b"",
                "audio_complete_listing_not_zero_or_benchmarks")
        OBSERVED["list_status"] = "completed"
        OBSERVED["run_status"] = "started"
        # Once the real test harness starts, unseen test outcomes remain unobserved.
        OBSERVED["cases"] = {name: "unobserved" for name in NAMES}
        streams, item = checks.command(
            [executable, "audio_text_completion::", "--test-threads=1",
             "--color", "never", "--format", "pretty"],
            cwd, env, logs, "audio_23_run", deadline, 30, 1024 ** 2, meter)
        OBSERVED["run_command"] = item
        text = _observe_run(streams["stdout"])
        require(len(OBSERVED["actual_names"]) == 23 and
                len(OBSERVED["passed_expected_names"]) == 23,
                "audio_run_exact_23_passed")
        require(len(re.findall(r"^running 23 tests$", text, flags=re.MULTILINE)) == 1 and
                len(re.findall(r"^test result: ok\. 23 passed; 0 failed; 0 ignored; 0 measured; "
                               r"[0-9]+ filtered out; finished in [0-9.]+s$", text,
                               flags=re.MULTILINE)) == 1,
                "audio_actual_nonzero_complete_test_result")
        require(len(checks.OBSERVED) == original_commands + 2 and
                all(item["complete"] is True for item in checks.OBSERVED[-2:]),
                "audio_two_closed_original_owner_commands")
        OBSERVED.update(passed=True, status="completed", run_status="completed")
        return dict(OBSERVED)
    except BaseException as exc:
        OBSERVED["first_error"] = {"type": type(exc).__name__, "message": str(exc)}
        OBSERVED["status"] = "incomplete"
        if OBSERVED["list_status"] == "started":
            OBSERVED["list_status"] = "incomplete"
        if OBSERVED["run_status"] == "started":
            OBSERVED["run_status"] = "incomplete"
        # Keep the original failed receipt and any independently re-read stdout prefix.
        # This observation cannot replace the primary failure or make the group pass.
        if len(checks.OBSERVED) > original_commands:
            item = checks.OBSERVED[-1]
            if item["name"] == "audio_23_list":
                OBSERVED["list_command"] = item
            elif item["name"] == "audio_23_run":
                OBSERVED["run_command"] = item
                if item["stdout_pin"] is not None:
                    try:
                        raw = raw_file(output / "commands/audio_23_run.stdout.bin",
                                       deadline, 1024 ** 2)
                        require({"bytes": len(raw), "sha256": sha256(raw).hexdigest()} ==
                                item["stdout_pin"], "audio_failed_stdout_same_original_pin")
                        _observe_run(raw)
                    except BaseException as observation:
                        OBSERVED["failed_stdout_observation_error"] = {
                            "type": type(observation).__name__, "message": str(observation)}
        raise
