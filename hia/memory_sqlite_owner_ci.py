"""Run the full Memory policy with the source-built V6 owner/retirement feature.

The ordinary hia-native Memory run and the V7 bridge run do not compile this
consumer. This additional profile preserves the original Memory parents and
workloads, retains the actual compiled executables, and requires their exact
JUnit identities. It does not switch or qualify the production writer route.
"""
from pathlib import Path
import shutil
import tomllib

import consumer_qualification as Q
import memory_fixture_policy as M
import qualification_custody as C
import sqlite_durable_session_v6_ci as V6
from runtime_test_support import owner_environment

PACKAGE = M.PACKAGE
FEATURE = PACKAGE + "/sqlite-error-capture"
RUNTIME = "native-memory-sqlite-owner"
SUFFIXES = ("-configuration", "-fixture-environment", "-compiled-custody",
            "-configuration-admission", "-posthash")
INPUTS_ENV = "HIA_SQLITE_ERROR_CAPTURE_INPUTS"
INPUTS_SHA_ENV = INPUTS_ENV + "_SHA256"
RECEIPT = "package/pic/rust-artifact-inputs.json"
REQUIRED_CASES = {
    "production_writer::sqlite_owner_worker::handoff_tests": (
        "actual_handoff_keeps_recovery_fence_after_last_store_drop_until_native_join",
        "actual_retirement_drains_acquisition_and_refuses_new_guarded_writes",
        "actual_unpolled_retirement_retains_recovery_fence_after_last_store_drop",
        "actual_native_unknown_retains_recovery_fence_after_disposal_and_join",
    ),
    "production_writer::sqlite_owner_worker::tests": (
        "actual_owner_keeps_loader_and_guard_until_joined_cleanup",
        "actual_lost_begin_rolls_back_before_the_next_command",
        "actual_lost_commit_keeps_insert_facts_and_suppresses_exactly_one_drop",
        "actual_lost_rollback_suppresses_its_matching_drop_once",
        "actual_unpolled_boundary_cancel_does_not_enqueue_begin_or_commit",
        "actual_failed_active_commit_keeps_primary_error_and_requires_drop_rollback",
        "actual_lost_prepare_finalizes_before_transaction_drop_rolls_back",
        "actual_queue_bound_is_preserved_while_owner_waits_for_ack",
        "actual_cancel_keeps_owned_statement_until_finalize_then_rollback",
        "actual_owned_rows_keep_full_bytes_integer_and_null_after_owner_join",
        "actual_startup_receiver_loss_closes_and_joins_before_guard_release",
        "actual_retirement_rejects_cursor_identity_and_wrong_database_guard",
        "actual_auto_rollback_disposal_keeps_unknown_and_the_original_guard",
        "actual_owner_unwind_keeps_original_panic_payload_and_guard",
        "actual_retirement_waits_for_checked_out_connection_before_handoff",
        "actual_cancelled_retirement_retains_lock_until_process_exit",
    ),
    "production_writer::sqlite_owner_worker::retirement::tests": (
        "actual_full_capacity_preserves_all_close_results_before_handoff",
        "actual_partial_capacity_refuses_without_opening_a_replacement",
        "actual_never_polled_retirement_keeps_original_guard",
        "actual_cancelled_partial_capture_keeps_guard_across_connection_drops",
        "actual_concurrent_pool_close_cannot_turn_partial_capture_into_handoff",
        "actual_close_failure_preserves_original_sqlx_error_and_refuses_handoff",
        "actual_cancelled_inflight_close_does_not_invent_its_missing_result",
        "actual_total_budget_expires_during_capture_without_releasing_authority",
        "actual_total_budget_expires_during_close_without_restarting_per_connection",
    ),
}


def required(repo):
    path = repo / "codex-rs/hepta-memory/Cargo.toml"
    if not path.exists():
        return False
    features = tomllib.loads(path.read_text()).get("features", {})
    if "sqlite-error-capture" not in features:
        return False
    C.require("hia-native" in features and "codex-utils-hia-native/sqlite-error-capture"
              in features["sqlite-error-capture"], "Memory owner V6 feature route changed")
    return True


def required_ids():
    return sorted([PACKAGE, prefix + "::" + case]
                  for prefix, cases in REQUIRED_CASES.items() for case in cases)


def inventory_command(config):
    return [*Q.full_inventory_command(PACKAGE, True, config), "--features", FEATURE]


def test_command(config, original):
    return [*original(PACKAGE, True, config), "--features", FEATURE]


def admit_inventory(repo, path):
    selected = M.admit_inventory(repo, path)
    C.require(set(map(tuple, required_ids())) <= set(map(tuple, selected["selected_test_ids"])),
              "compiled Memory inventory omits native owner or retirement cases")
    return selected


def expected_environment(output, target, bound):
    receipt = bound["members"][RECEIPT]
    C.require(receipt["path"] == str(output / V6.ROOT / RECEIPT),
              "Memory runtime receipt escaped the admitted V6 package")
    return {
        V6.ENVIRONMENT: str(output / V6.ROOT / "package"),
        INPUTS_ENV: receipt["path"], INPUTS_SHA_ENV: receipt["sha256"],
        "CODEX_HIA_NATIVE_LIB_DIR": str(output / "native"),
        "CARGO_TARGET_DIR": target,
        "HEPTA_MEMORY_CRASH_EVIDENCE_ROOT": str(output / "reports/memory-crash/sqlite-owner"),
    }


def owner_tests(run, repo, config, environment, dependencies, original, junit_result):
    config_path = run.output / (RUNTIME + "-memory-nextest.toml")
    configured = run.stage(RUNTIME + "-configuration", depends=dependencies,
        check=lambda _: M.write_configuration(config, config_path))
    if configured["status"] == "passed":
        config_sha = configured["result"]["sha256"]
        run.summary["external_configuration_hashes"][str(config_path)] = config_sha
    else:
        config_sha = None
    env = owner_environment(environment, PACKAGE, None)

    def prepare(_):
        V6.recheck(run.output, run.summary)
        bound = V6.recorded(run.output, run.summary)
        expected = expected_environment(run.output, run.summary["cargo_targets"]["native"], bound)
        C.require(environment.get(V6.ENVIRONMENT) == expected[V6.ENVIRONMENT]
                  and environment.get("CODEX_HIA_NATIVE_LIB_DIR") == expected["CODEX_HIA_NATIVE_LIB_DIR"],
                  "Memory owner inputs differ from this run's V6 provider")
        C.require(C.identity(expected[INPUTS_ENV]) == bound["members"][RECEIPT],
                  "Memory runtime artifact receipt changed after provider admission")
        prepared = M.owner_environment(env, Path(expected["HEPTA_MEMORY_CRASH_EVIDENCE_ROOT"]))
        prepared.update(expected)
        env.clear()
        env.update(prepared)
        return {"environment": expected, "fixture_sources": M.admit_sources(repo),
                "artifact_receipt": bound["members"][RECEIPT],
                "required_owner_test_ids": required_ids(), "production_writer_migrated": False}

    prepared = run.stage(RUNTIME + "-fixture-environment", depends=(*dependencies, configured), check=prepare)
    deps = (*dependencies, configured, prepared)
    command = inventory_command(config_path)
    if configured["status"] == "passed":
        captured = Q.capture_stage(run, repo, PACKAGE, True, config_path, env, deps, RUNTIME,
            command=command, selection_check=lambda item: admit_inventory(repo, Path(item["stdout"])))
    else:
        captured = run.stage(RUNTIME + "-compiled-custody", command,
                             cwd=repo / "codex-rs", env=env, depends=deps)
    junit = Path(tomllib.loads(config.read_text())["store"]["dir"]) / "local/junit.xml"
    saved = run.output / "reports" / (RUNTIME + ".xml")

    def before(_):
        M.admit_configuration(config_path, config_sha)
        M.admit_sources(repo)
        V6.recheck(run.output, run.summary)
        Q.check_selection(captured, captured["result"]["selection"])
        if junit.exists():
            shutil.copyfile(junit, run.output / "reports" / (RUNTIME + "-previous.xml"))
            junit.unlink()
        return {"configuration_sha256": config_sha, "required_owner_test_ids": required_ids()}

    admitted = run.stage(RUNTIME + "-configuration-admission", depends=(*deps, captured), check=before)

    def result(item):
        shutil.copyfile(junit, saved)
        selected = captured["result"]["selection"]
        exact = Q.verify_execution(captured, saved, selected["selected_test_ids"])
        M.admit_configuration(config_path, config_sha)
        return {**junit_result(saved, Path(item["stderr"]), selected), "exact_execution": exact,
                "required_owner_test_ids": required_ids(), "historical_pass_transferred": False,
                "production_writer_migrated": False}

    tested = run.stage(RUNTIME, test_command(config_path, original), cwd=repo / "codex-rs", env=env,
                       depends=(*deps, captured, admitted), check=result)

    def after(_):
        # Keep the failed run's fresh JUnit too; never replace it with an old pass.
        if junit.exists():
            if saved.exists():
                C.require(C.sha(saved) == C.sha(junit), "Memory current JUnit changed after capture")
            else:
                shutil.copyfile(junit, saved)
        M.admit_configuration(config_path, config_sha)
        M.admit_sources(repo)
        V6.recheck(run.output, run.summary)
        C.require(C.identity(env[INPUTS_ENV]) == prepared["result"]["artifact_receipt"],
                  "Memory runtime artifact receipt changed during execution")
        C.verify_preserved(captured["result"]["preserved"], True)
        return {"configuration_sha256": config_sha,
                "artifact_receipt": prepared["result"]["artifact_receipt"],
                "fixture_sources": M.SOURCES, "provider_unchanged": True}

    run.stage(RUNTIME + "-posthash", depends=(*deps, captured, admitted), check=after)
    return tested


def replay(repo, root, summary, original):
    stages = {item["name"]: item for item in summary["stages"]}
    C.require(all(stages[RUNTIME + suffix]["status"] == "passed" for suffix in ("", *SUFFIXES)),
              "Memory V6 owner/retirement runtime did not complete")
    captured = stages[RUNTIME + "-compiled-custody"]
    prepared = stages[RUNTIME + "-fixture-environment"]["result"]
    config = Path(captured["result"]["configuration"]["path"])
    origin = Path(summary["output_root"])
    C.require(config == origin / (RUNTIME + "-memory-nextest.toml")
              and captured["command"] == inventory_command(config)
              and stages[RUNTIME]["command"] == test_command(config, original)
              and captured["cwd"] == stages[RUNTIME]["cwd"] == str(Path(summary["source_root"]) / "codex-rs"),
              "Memory owner feature, full inventory or execution command changed")
    bound = V6.recorded(root, summary)
    expected = expected_environment(origin, summary["cargo_targets"]["native"], bound)
    C.require(prepared == {"environment": expected, "fixture_sources": M.SOURCES,
                          "artifact_receipt": bound["members"][RECEIPT],
                          "required_owner_test_ids": required_ids(), "production_writer_migrated": False},
              "Memory V6 runtime provider or original fixture binding differs")
    config_sha = captured["result"]["configuration"]["sha256"]
    M.admit_configuration(root / config.name, config_sha)
    C.require(stages[RUNTIME + "-configuration-admission"]["result"] == {
        "configuration_sha256": config_sha, "required_owner_test_ids": required_ids()}
        and stages[RUNTIME + "-posthash"]["result"] == {
            "configuration_sha256": config_sha, "artifact_receipt": prepared["artifact_receipt"],
            "fixture_sources": M.SOURCES, "provider_unchanged": True},
        "Memory pretest or post-execution input admission differs")
    selected = admit_inventory(repo, root / "logs" / (RUNTIME + "-compiled-custody.stdout"))
    original_selection = captured["result"]["selection"]
    C.require(original_selection["inventory"] == captured["result"]["inventory"]["path"]
              and {**selected, "inventory": original_selection["inventory"]} == original_selection,
              "Memory compiled selection changed in transport")
    Q.check_selection(captured, selected)
    result = stages[RUNTIME]["result"]
    C.require(result["required_owner_test_ids"] == required_ids()
              and result["historical_pass_transferred"] is False
              and result["production_writer_migrated"] is False, "Memory runtime scope differs")
    return selected
