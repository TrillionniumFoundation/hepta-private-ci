"""Keep the complete App suite and bind every isolated child to its real parent."""

import hashlib
import json


PACKAGE = "codex-app-server"
BINARY = PACKAGE + "::external_session_observation_rpc"
WORKERS = ("configured_owner_child", "default_owner_child")
PARENT = "public_rpc_import_uses_explicit_observation_owner"
SOURCE = "codex-rs/app-server/tests/external_session_observation_rpc.rs"
SOURCE_SHA256 = "bb0979f6f2db6bc016dfc8f1664ec40b57df46e9cbcf762b16f3070159ac0861"
DRAIN_SOURCE = "codex-rs/app-server/src/drain_handle_tests.rs"
DRAIN_SOURCE_SHA256 = "0e7a344b7e655165c6cc10211d94174aec8cc0b7c4b46757728f0abc79518882"
DRAIN_PARENT = "drain_handle_tests::embedded_owner::drain_ack_waits_for_prompt_owner_release"
DRAIN_CHILD = "drain_handle_tests::embedded_owner::drain_ack_waits_for_prompt_owner_child"
SCHEMA = "codex.hia.app-server-fixture-selection.v2"
BASELINE_REVISION = "f46cb805edc6235d354ec45ae23ee1a82d681cd7"
# Compact JSON of the sorted [binary-id, test-name] pairs in both original,
# independently audited full JUnit records. This is an identity guard, not a
# claim that the current source has already executed those tests.
BASELINE_COUNT = 1345
BASELINE_IDS_SHA256 = "ba964ef3f5378f6d39a711ffab608edc7196ed9efc8d8e03a9cfd61f16f418ef"
COMMON_KERNEL_TESTS = (
    "lifecycle_keeps_error_until_start_and_clears_both_wait_counters",
    "silent_load_and_late_releases_keep_original_presence_semantics",
    "counters_saturate_independently_and_projection_prioritizes_load",
    "resolution_preserves_active_flags_order_duplicates_and_allocation",
)
NATIVE_KERNEL_TESTS = (
    "native_all_events_and_counter_boundaries_match_fixed_rust_oracle",
    "native_resolution_matches_original_for_all_statuses",
    "native_frame_rejections_preserve_output_and_input",
)

COMMON_LIFECYCLE_TESTS = (
    "effective_plugin_change::tests::retained_plugin_callback_does_not_keep_runtime_owners_alive",
    "effective_plugin_change::tests::queued_plugin_callback_does_not_retain_or_revive_retired_owners",
    "effective_plugin_change::tests::shutdown_joins_entered_plugin_work_before_releasing_runtime_owners",
    "effective_plugin_change::tests::shutdown_waits_for_entered_config_persistence_before_releasing_runtime_owners",
    "effective_plugin_change::tests::plugin_worker_shutdown_joins_pending_owner_before_returning",
    "thread_state::listener_shutdown_tests::shutdown_joins_a_listener_waiting_with_thread_state_locked",
    "thread_state::listener_shutdown_tests::shutdown_joins_listener_tasks_after_their_thread_entry_is_removed",
    "thread_state::listener_shutdown_tests::shutdown_rejects_late_listener_registration_without_polling_it",
    "thread_state::listener_shutdown_tests::shutdown_cancellation_keeps_the_drain_and_later_waiters_join_it",
    "otel_reloader::tests::shutdown_waits_for_retired_provider_after_current_provider_finishes",
)

# These controls extend the restored lifecycle regressions. The embedded UDS
# parent owns its ignored child and requires actual owner-lock release before ACK.
REVIEWED_SHUTDOWN_TESTS = (
    "thread_state::listener_task_tests::listener_owner_drop_releases_tasks_that_hold_the_manager",
    "thread_state::listener_task_tests::timed_out_listener_drain_can_be_aborted_without_reopening_admission",
    "thread_state::listener_task_tests::listener_panic_is_not_a_successful_drain_receipt",
    DRAIN_PARENT,
    "effective_plugin_change::tests::completed_plugin_work_reports_successful_shutdown",
    "effective_plugin_change::tests::owner_requested_plugin_cancellation_reports_successful_shutdown",
    "effective_plugin_change::tests::panicked_plugin_work_does_not_report_successful_shutdown",
    "effective_plugin_change::tests::cancelled_entered_config_work_does_not_report_successful_shutdown",
    "thread_state::listener_shutdown_tests::clearing_listeners_keeps_a_prior_panic_as_a_failed_drain",
    "thread_state::listener_shutdown_tests::clearing_live_listeners_acknowledges_joined_owner_requested_cancellation",
    "thread_state::listener_shutdown_tests::clearing_listeners_preserves_an_earlier_forced_abort_failure",
    "otel_reloader::tests::failed_retired_provider_is_not_a_successful_shutdown",
    "thread_state::listener_shutdown_tests::clearing_listeners_reports_closed_drain_to_all_waiters",
    "thread_state::listener_shutdown_tests::clearing_listeners_reports_notification_before_successful_join",
    "in_process::tests::in_process_shutdown_rejects_missing_ack_after_releasing_runtime_owner",
    "in_process::tests::in_process_shutdown_rejects_runtime_panic_after_ack",
    "in_process::tests::in_process_shutdown_timeout_still_disposes_runtime_owner",
)


def fixture_sources():
    return {SOURCE: SOURCE_SHA256, DRAIN_SOURCE: DRAIN_SOURCE_SHA256}


def helper_parent_ids():
    return sorted([[[BINARY, child], [BINARY, PARENT]] for child in WORKERS]
                  + [[[PACKAGE, DRAIN_CHILD], [PACKAGE, DRAIN_PARENT]]])


def excluded_ids():
    return [child for child, _ in helper_parent_ids()]


def parent_ids():
    return [list(parent) for parent in sorted({tuple(parent) for _, parent in helper_parent_ids()})]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def native_features():
    # The original full consumer lane enabled the actual memory dependency.
    # The new owner additionally has its own native thread-status reducer.
    return [PACKAGE + "/hia-native", "codex-hepta-memory/hia-native"]


def command_arguments():
    excluded = " | ".join("(binary_id(=" + binary + ") & test(=" + name + "))"
                          for binary, name in excluded_ids())
    return ["--tests", "--run-ignored", "all", "--test-threads", "1", "-E",
            "not (" + excluded + ")", "--success-output", "final", "--failure-output", "final"]


def new_ids(native):
    names = COMMON_KERNEL_TESTS + (NATIVE_KERNEL_TESTS if native else ())
    identities = [[PACKAGE, "thread_status::kernel::tests::" + name] for name in names]
    return sorted(identities + [[PACKAGE, name]
                                for name in COMMON_LIFECYCLE_TESTS + REVIEWED_SHUTDOWN_TESTS])


def identities_sha256(identities):
    raw = json.dumps(sorted(identities), ensure_ascii=False, separators=(",", ":")).encode()
    return hashlib.sha256(raw).hexdigest()


def validate_selected(selected, native):
    additions = new_ids(native)
    require(selected == sorted(selected) and len({tuple(key) for key in selected}) == len(selected),
            "App selection contains duplicate or unsorted identities")
    require(all(key in selected for key in additions), "new App regression is missing")
    baseline = [key for key in selected if key not in additions]
    require(len(baseline) == BASELINE_COUNT and identities_sha256(baseline) == BASELINE_IDS_SHA256,
            "App identities differ from the complete f46 baseline plus reviewed regressions")
    require(all(parent in selected for parent in parent_ids()), "real isolated App parent is missing")
    return additions


def admit_inventory(repo, path, native):
    source_hashes = {name: hashlib.sha256((repo / name).read_bytes()).hexdigest()
                     for name in fixture_sources()}
    require(source_hashes == fixture_sources(), "App subprocess fixture needs renewed source review")
    data = json.loads(path.read_text())
    suites = data.get("rust-suites")
    require(isinstance(suites, dict) and suites, "missing compiled App test inventory")
    selected, excluded = [], []
    workers = excluded_ids()
    for binary, suite in suites.items():
        require((binary == PACKAGE or binary.startswith(PACKAGE + "::"))
                and suite.get("binary-id") == binary and suite.get("package-name") == PACKAGE
                and suite.get("status") == "listed", "unexpected App test suite")
        cases = suite.get("testcases")
        require(isinstance(cases, dict), "missing App test cases")
        for name, case in cases.items():
            key = [binary, name]
            require(case.get("kind") == "test"
                    and case.get("filter-match") == {"status": "matches"},
                    "unexpected or filtered App test inventory entry")
            if key in workers:
                require(case.get("ignored") is True, "App child must remain explicitly ignored")
                excluded.append(key)
            else:
                require(case.get("ignored") is False,
                        "unreviewed ignored App test: " + binary + "::" + name)
                selected.append(key)
    selected.sort()
    require(sorted(excluded) == workers, "reviewed App workers are missing or duplicated")
    require(type(data.get("test-count")) is int
            and data["test-count"] == len(selected) + len(workers), "App inventory count differs")
    additions = validate_selected(selected, native)
    return {
        "schema": SCHEMA, "package": PACKAGE, "native": native,
        "inventory": str(path), "inventory_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "source": SOURCE, "source_sha256": source_hashes[SOURCE], "fixture_sources": source_hashes,
        "compiled_test_count": data["test-count"], "selected_test_count": len(selected),
        "selected_test_ids": selected, "excluded_fixture_count": len(workers),
        "excluded_fixture_ids": workers, "required_parent_ids": parent_ids(),
        "helper_parent_ids": helper_parent_ids(),
        "baseline_revision": BASELINE_REVISION, "baseline_ids_sha256": BASELINE_IDS_SHA256,
        "new_test_ids": additions, "retries": 0, "original_deadlines_unchanged": True,
        "historical_failure_reclassified": False,
    }


def admit_result(selection, cases, skipped, log):
    workers = excluded_ids()
    require(selection.get("schema") == SCHEMA and selection.get("package") == PACKAGE
            and type(selection.get("native")) is bool and selection.get("source") == SOURCE
            and selection.get("source_sha256") == SOURCE_SHA256
            and selection.get("fixture_sources") == fixture_sources(),
            "unbound App fixture selection")
    selected = selection.get("selected_test_ids", [])
    additions = validate_selected(selected, selection["native"])
    require(selection.get("excluded_fixture_ids") == workers
            and selection.get("excluded_fixture_count") == len(workers)
            and selection.get("required_parent_ids") == parent_ids()
            and selection.get("helper_parent_ids") == helper_parent_ids()
            and selection.get("selected_test_count") == len(selected)
            and selection.get("compiled_test_count") == len(selected) + len(workers)
            and selection.get("new_test_ids") == additions,
            "App child, parent, or inventory identity binding differs")
    actual = [[case.get("classname"), case.get("name")] for case in cases]
    require(len({tuple(key) for key in actual}) == len(actual) and sorted(actual) == selected,
            "App JUnit differs from the complete selected inventory")
    require(all(case.find(tag) is None for case in cases
                for tag in ("failure", "error", "skipped", "flakyFailure", "flakyError",
                            "rerunFailure", "rerunError")),
            "App JUnit contains unsuccessful or retried cases")
    require(skipped and all(int(count) == len(workers) for count in skipped),
            "nextest skip count differs from the reviewed parent-controlled App workers")
    # These four source-bound tests otherwise have successful early-return
    # branches for missing remote/network/zsh prerequisites. Never count those.
    require(log.count("using zsh path for zsh-fork test: ") == 4
            and "skipping zsh fork" not in log
            and "failed to fetch vendored zsh via dotslash:" not in log,
            "the four real App zsh workloads did not all reach their original assertions")
    return {"compiled_test_count": selection["compiled_test_count"],
            "executed_test_count": len(actual), "excluded_fixture_count": len(workers),
            "excluded_fixture_ids": workers, "required_parent_ids": parent_ids(),
            "helper_parent_ids": helper_parent_ids(), "fixture_sources": fixture_sources(),
            "selection_inventory": selection["inventory"],
            "selection_sha256": selection["inventory_sha256"],
            "fixture_source_sha256": SOURCE_SHA256, "new_test_ids": additions,
            "zsh_workloads_reached": 4, "historical_failure_reclassified": False}
