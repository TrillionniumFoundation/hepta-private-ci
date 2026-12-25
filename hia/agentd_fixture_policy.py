"""Cover the offline Agentd suite using its existing, mutually exclusive profiles."""

import hashlib
import json
from pathlib import Path
import re
import tomllib


PACKAGE = "codex-hepta-agentd"
INVENTORY_SCHEMA = "codex.hia.agentd-profile-inventory.v1"
SELECTION_SCHEMA = "codex.hia.agentd-profile-selection.v1"
PLAN_SCHEMA = "codex.hia.agentd-offline-plan.v1"
PROFILES = ("production", "read-only", "qualification")
RESTART_BINARY = PACKAGE + "::optional_module_restart"
PRODUCT_BINARY = PACKAGE + "::cognitive_product_e2e"
HISTORY_BINARY = PACKAGE + "::terminal_cell_owner"
CHILD = (RESTART_BINARY, "optional_module_process_entrypoint")
PARENT = (RESTART_BINARY,
          "forty_first_service_survives_faults_replacement_retirement_and_real_process_restart")
HISTORY = (HISTORY_BINARY, "durable_owner_history_and_concurrent_training_profile")
EXTERNAL = (
    (PRODUCT_BINARY, "real_agentd_loopback_provider_read_only_smoke"),
    (PRODUCT_BINARY, "real_agentd_external_gpt53_spark_read_only_smoke"),
)
READ_ONLY = (
    (PRODUCT_BINARY, "real_agentd_local_memory_review_is_read_only_and_replayable"),
    (PRODUCT_BINARY, "real_agentd_local_memory_review_hides_host_tombstone_after_reopen"),
)
QUALIFICATION = (
    (PRODUCT_BINARY, "real_agentd_remember_recall_correct_and_forget_revalidate_physical_sends"),
    (PRODUCT_BINARY, "two_real_agentd_app_servers_never_cross_recall"),
)
PRODUCTION = ((PRODUCT_BINARY,
               "production::real_agentd_production_memory_mutations_survive_process_restart"),)
RETRIEVAL_CAPTURE = (
    PACKAGE + "::native_retrieval_terminal_capture_durable",
    "retrieval_v2_uses_real_started_owner_and_cold_query_without_replaying_v1",
)
SAME_DOMAIN_CHILD = (
    PACKAGE + "::native_retrieval_terminal_capture_durable",
    "same_domain_candidate_loop::cold_child_reopens_admitted_host_and_revalidates_original_selection",
)
SAME_DOMAIN_PARENT = (
    PACKAGE + "::native_retrieval_terminal_capture_durable",
    "same_domain_candidate_loop::same_query_memory_choices_reach_physical_learning_actual_evaluation_and_cold_selected_rank",
)
REQUIRED = (
    SAME_DOMAIN_PARENT,
    PARENT, HISTORY, RETRIEVAL_CAPTURE,
    (PACKAGE, "cognitive_context::core::tests::context_reads_real_owner_content_and_removes_committed_tombstones"),
    (PACKAGE, "cognitive_context::core::tests::final_use_binds_complete_owner_cut_not_only_memory_snapshot"),
    (PACKAGE, "cognitive_retrieval_learning::tests::same_rpc_and_observation_replays_idempotently"),
)
SOURCES = {
    "codex-rs/hepta-agentd/tests/support/native_same_domain_rank_loop.rs":
        "9d81c9f8fa10d4c2ddd805ae2f2ba26d3c809048f49cb1ed3e67e6db440ff15a",
    "codex-rs/hepta-agentd/tests/support/native_same_domain_rank_loop_cold.rs":
        "e69dee4a8cb014f01540bf17d948156b7d64022337e15733ee5327d922bb4cf2",
    "codex-rs/hepta-agentd/tests/optional_module_restart.rs":
        "e73173a477410aede2ef598272a404302e81106a16b294fd834fe06a2fc141ef",
    "codex-rs/hepta-agentd/tests/cognitive_product_e2e.rs":
        "6d43ae72639d487f40a908b130d3daa8feade16f9db136d107ddabf58ff101c3",
    "codex-rs/hepta-agentd/tests/cognitive_product_e2e/production_tests.rs":
        "69443b933fdf99e821fb00ae429f48b2425391e05e3e4aac923081489fdd17b5",
    "codex-rs/hepta-agentd/tests/terminal_cell_owner.rs":
        "6d50e1111989791738ce9a250e5ee629e8519528617fd533987d1bed0eb890d5",
    "codex-rs/hepta-agentd/tests/cognitive_product_e2e/production_supervisor.rs":
        "24dcba999e150f532c433b37337a669bb1f969c41e5316e6a2673ac110179637",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def ids(values):
    return sorted(list(key) for key in values)


def excluded_ids():
    return ids((CHILD, SAME_DOMAIN_CHILD, *EXTERNAL))


def provider_obligations():
    return [
        {"test_id": list(EXTERNAL[0]), "qualified": False,
         "required_environment": ["HEPTA_LOCAL_PROVIDER_BASE_URL", "HEPTA_LOCAL_PROVIDER_MODEL"]},
        {"test_id": list(EXTERNAL[1]), "qualified": False,
         "required_environment": ["HEPTA_EXTERNAL_CODEX_AUTH_JSON"]},
    ]


def feature_arguments(profile):
    require(profile in PROFILES, "unknown Agentd profile")
    if profile == "read-only":
        return ["--no-default-features"]
    if profile == "qualification":
        return ["--features", PACKAGE + "/qualification-cognitive-write"]
    return []


def configuration_overrides():
    # The original ignored test includes 64/256/1024-record history, training,
    # recovery and four concurrent owners. It explicitly is not a latency SLO.
    # Reserve every nextest slot without changing its own worker count or any
    # product deadline. Use the same bounded watchdog as other durable owners.
    return ("\n[[profile.local.overrides]]\n"
            "filter = 'binary_id(=" + HISTORY[0] + ") & test(=" + HISTORY[1] + ")'\n"
            'slow-timeout = { period = "30s", terminate-after = 20 }\n'
            'threads-required = "num-test-threads"\n'
            "retries = 0\n")


def write_configuration(original, output):
    original_text = original.read_text()
    before = tomllib.loads(original_text)
    # Nextest uses the first matching profile-local override for each setting.
    # Put this exact case first and retain every existing rule in its old order.
    offset = original_text.find("[[profile.local.overrides]]")
    if offset == -1:
        offset = len(original_text)
    text = original_text[:offset] + configuration_overrides() + "\n" + original_text[offset:]
    after = tomllib.loads(text)
    expected = tomllib.loads(configuration_overrides())["profile"]["local"]["overrides"]
    overrides = after["profile"]["local"].pop("overrides")
    require(overrides[:1] == expected,
            "Agentd history watchdog overrides differ")
    if "overrides" in before["profile"]["local"]:
        after["profile"]["local"]["overrides"] = overrides[1:]
    else:
        require(len(overrides) == 1, "unexpected Agentd local overrides")
    require(after == before, "Agentd configuration changed unrelated settings")
    with output.open("x") as stream:
        stream.write(text)
    return {"path": str(output), "sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
            "original_sha256": hashlib.sha256(original.read_bytes()).hexdigest(),
            "history_test_id": list(HISTORY), "history_watchdog_seconds": 600,
            "history_exclusive": True, "workloads_and_internal_deadlines_unchanged": True}


def inventory_command(profile, native, config):
    command = ["cargo", "nextest", "list", "--locked", "-p", PACKAGE,
               "--config-file", str(config), "--profile", "local",
               "--ignore-default-filter", "--run-ignored", "all",
               "--message-format", "json", *feature_arguments(profile)]
    if native:
        command.extend(["--features", PACKAGE + "/hia-native"])
    return command


def command_arguments(selection):
    # Positive, exact IDs admit profile-specific tests without running the same
    # test under an incompatible writer profile. The ignored history case runs.
    clauses = []
    for binary in sorted({key[0] for key in selection["selected_test_ids"]}):
        selected = [key[1] for key in selection["selected_test_ids"] if key[0] == binary]
        filtered = [key[1] for key in selection["filtered_test_ids"] if key[0] == binary]
        clause = "binary_id(=" + binary + ")"
        if filtered:
            positive = " | ".join("test(=" + name + ")" for name in selected)
            negative = "not (" + " | ".join("test(=" + name + ")" for name in filtered) + ")"
            clause += " & (" + min((positive, negative), key=len) + ")"
        clauses.append("(" + clause + ")")
    expression = " | ".join(clauses)
    require(expression, "empty Agentd selection")
    return [*feature_arguments(selection["profile"]), "--run-ignored", "all",
            "-E", expression, "--success-output", "immediate"]


def admit_inventory(repo, path, profile):
    features = feature_arguments(profile)
    cargo = tomllib.loads((repo / "codex-rs/hepta-agentd/Cargo.toml").read_text())
    declared = cargo.get("features", {})
    require(cargo.get("package", {}).get("name") == PACKAGE
            and declared.get("default") == ["production-cognitive-write"]
            and declared.get("production-cognitive-write") == []
            and declared.get("qualification-cognitive-write") == ["production-cognitive-write"],
            "Agentd writer profiles need renewed review")
    observed = {name: hashlib.sha256((repo / name).read_bytes()).hexdigest()
                for name in SOURCES}
    require(observed == SOURCES, "Agentd fixture source needs renewed review")
    data = json.loads(path.read_text())
    suites = data.get("rust-suites")
    require(isinstance(suites, dict) and suites, "missing compiled Agentd inventory")
    ignored = {CHILD, SAME_DOMAIN_CHILD, *EXTERNAL, HISTORY,
               *(READ_ONLY if profile == "qualification" else QUALIFICATION)}
    compiled = []
    for binary, suite in suites.items():
        require(suite.get("binary-id") == binary and suite.get("package-name") == PACKAGE
                and suite.get("status") == "listed", "unexpected Agentd test suite")
        cases = suite.get("testcases")
        # Cargo can compile a target whose existing cfg leaves no test cases.
        require(isinstance(cases, dict), "missing Agentd test cases")
        for name, case in cases.items():
            key = (binary, name)
            require(case.get("kind") == "test" and
                    case.get("filter-match") == {"status": "matches"},
                    "unreviewed filtered Agentd test: " + binary + "::" + name)
            require(case.get("ignored") is (key in ignored),
                    "Agentd ignored identity differs: " + binary + "::" + name)
            compiled.append(key)
    require(type(data.get("test-count")) is int and data["test-count"] == len(compiled),
            "compiled Agentd inventory count differs")
    require(set((*REQUIRED, *READ_ONLY, *QUALIFICATION, CHILD, SAME_DOMAIN_CHILD, *EXTERNAL)) <= set(compiled),
            "required Agentd context, learning, history, product or restart test is missing")
    if profile == "production":
        require(set(PRODUCTION) <= set(compiled),
                "required Agentd production process round trip is missing")
    else:
        require(not set(PRODUCTION) & set(compiled),
                "production-only Agentd round trip leaked into a different writer profile")
    return {
        "schema": INVENTORY_SCHEMA, "package": PACKAGE, "profile": profile,
        "feature_arguments": features, "source_hashes": observed,
        "cargo_sha256": hashlib.sha256((repo / "codex-rs/hepta-agentd/Cargo.toml").read_bytes()).hexdigest(),
        "inventory": str(path), "inventory_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "compiled_binary_ids": sorted(suites),
        "compiled_test_count": len(compiled), "compiled_test_ids": ids(compiled),
    }


def plan_selections(inventories):
    require(set(inventories) == set(PROFILES), "all three Agentd inventories are required")
    require(len({row.get("cargo_sha256") for row in inventories.values()}) == 1,
            "Agentd Cargo features changed across profile inventories")
    compiled = {}
    for profile, row in inventories.items():
        require(row.get("schema") == INVENTORY_SCHEMA and row.get("package") == PACKAGE
                and row.get("profile") == profile and row.get("source_hashes") == SOURCES
                and row.get("feature_arguments") == feature_arguments(profile),
                "unbound Agentd profile inventory")
        values = row["compiled_test_ids"]
        require(values == sorted(values) and len({tuple(key) for key in values}) == len(values)
                and row.get("compiled_test_count") == len(values)
                and row.get("compiled_binary_ids") == sorted(set(row.get("compiled_binary_ids", [])))
                and {key[0] for key in values} <= set(row["compiled_binary_ids"]),
                "Agentd inventory IDs differ")
        compiled[profile] = {tuple(key) for key in values}
    excluded = {CHILD, SAME_DOMAIN_CHILD, *EXTERNAL}
    reserved = excluded | set(READ_ONLY) | set(QUALIFICATION)
    selected = {"production": compiled["production"] - reserved}
    # Preserve cfg-only cases as well as the four profile-specific product cases.
    selected["read-only"] = ((compiled["read-only"] - reserved - selected["production"])
                             | set(READ_ONLY))
    selected["qualification"] = ((compiled["qualification"] - reserved
                                   - selected["production"] - selected["read-only"])
                                  | set(QUALIFICATION))
    offline = set.union(*compiled.values()) - excluded
    require(set.union(*selected.values()) == offline
            and sum(map(len, selected.values())) == len(offline),
            "Agentd profile union lost or duplicated tests")
    require(set((*REQUIRED, *PRODUCTION)) <= selected["production"],
            "Agentd owner parents and production round trip must run in production")
    selections = {}
    for profile, values in selected.items():
        require(values and values <= compiled[profile], "Agentd test assigned to an absent profile")
        row = inventories[profile]
        listed_binaries = {key[0] for key in values}
        filtered = compiled[profile] - values
        selections[profile] = {
            **row, "schema": SELECTION_SCHEMA,
            "selected_test_ids": ids(values), "selected_test_count": len(values),
            "filtered_test_ids": ids(filtered), "filtered_test_count": len(filtered),
            "reported_test_skip_count": sum(key[0] in listed_binaries for key in filtered),
            "skipped_binary_ids": sorted(set(row["compiled_binary_ids"]) - listed_binaries),
            "excluded_test_ids": excluded_ids(),
            "same_domain_child_parent_ids": [list(SAME_DOMAIN_CHILD), list(SAME_DOMAIN_PARENT)],
            "provider_obligations": provider_obligations(), "whole_product_qualified": False,
        }
    return {"schema": PLAN_SCHEMA, "profiles": selections,
            "offline_test_ids": ids(offline), "offline_test_count": len(offline),
            "excluded_test_ids": excluded_ids(), "child_parent_ids": [list(CHILD), list(PARENT)],
            "same_domain_child_parent_ids": [list(SAME_DOMAIN_CHILD), list(SAME_DOMAIN_PARENT)],
            "provider_obligations": provider_obligations(), "whole_product_qualified": False}


def admit_result(selection, cases, skipped, log):
    profile = selection.get("profile")
    require(selection.get("schema") == SELECTION_SCHEMA and selection.get("package") == PACKAGE
            and profile in PROFILES and selection.get("source_hashes") == SOURCES
            and selection.get("feature_arguments") == feature_arguments(profile),
            "unbound Agentd selection")
    require(selection.get("excluded_test_ids") == excluded_ids()
            and selection.get("same_domain_child_parent_ids")
                == [list(SAME_DOMAIN_CHILD), list(SAME_DOMAIN_PARENT)]
            and selection.get("provider_obligations") == provider_obligations()
            and selection.get("whole_product_qualified") is False,
            "Agentd provider scope differs")
    selected, filtered = selection["selected_test_ids"], selection["filtered_test_ids"]
    require(selected == sorted(selected) and filtered == sorted(filtered)
            and len({tuple(key) for key in selected + filtered}) == len(selected) + len(filtered)
            and sorted(selected + filtered) == selection["compiled_test_ids"]
            and selection["selected_test_count"] == len(selected)
            and selection["filtered_test_count"] == len(filtered)
            and selection["compiled_test_count"] == len(selected) + len(filtered),
            "Agentd selection counts differ")
    actual = [[case.get("classname"), case.get("name")] for case in cases]
    require(len({tuple(key) for key in actual}) == len(actual) and sorted(actual) == selected,
            "Agentd JUnit cases differ from compiled selection")
    require(not any(key in actual for key in excluded_ids()),
            "Agentd child or provider counted as independently qualified")
    listed_binaries = {key[0] for key in selected}
    expected_test_skips = sum(key[0] in listed_binaries for key in filtered)
    expected_binary_skips = sorted(set(selection["compiled_binary_ids"]) - listed_binaries)
    require(selection.get("reported_test_skip_count") == expected_test_skips
            and selection.get("skipped_binary_ids") == expected_binary_skips,
            "Agentd skipped-binary selection differs")
    require((bool(skipped) or expected_test_skips == 0)
            and all(int(count) == expected_test_skips for count in skipped),
            "Agentd skip count differs from its exact profile selection")
    binaries = re.findall(r"(\d+)\s+(?:binary|binaries)\s+skipped\b", log)
    require((bool(binaries) or not expected_binary_skips)
            and all(int(count) == len(expected_binary_skips) for count in binaries),
            "Agentd binary skip count differs from its compiled inventory")
    return {"profile": profile, "executed_test_ids": selected, "executed_test_count": len(actual),
            "compiled_test_count": selection["compiled_test_count"],
            "filtered_test_count": len(filtered), "filtered_test_ids": filtered,
            "reported_test_skip_count": expected_test_skips,
            "skipped_binary_ids": expected_binary_skips,
            "selection_inventory": selection["inventory"],
            "selection_sha256": selection["inventory_sha256"], "fixture_source_hashes": SOURCES,
            "same_domain_child_parent_ids": [list(SAME_DOMAIN_CHILD), list(SAME_DOMAIN_PARENT)],
            "provider_obligations": provider_obligations(), "whole_product_qualified": False}


def admit_coverage(repo, plan, results):
    require(plan.get("schema") == PLAN_SCHEMA and set(results) == set(PROFILES),
            "incomplete Agentd profile results")
    # Re-read the exact inventories and fixture sources after execution so a
    # cached or edited selection cannot become an offline qualification receipt.
    current = plan_selections({profile: admit_inventory(
        repo, Path(plan["profiles"][profile]["inventory"]), profile) for profile in PROFILES})
    require(current == plan, "Agentd inputs changed during profile execution")
    executed = []
    for profile in PROFILES:
        row = results[profile]
        require(row.get("profile") == profile
                and row.get("executed_test_ids") == plan["profiles"][profile]["selected_test_ids"]
                and row.get("same_domain_child_parent_ids")
                    == [list(SAME_DOMAIN_CHILD), list(SAME_DOMAIN_PARENT)]
                and row.get("whole_product_qualified") is False,
                "Agentd profile execution differs")
        executed.extend(row["executed_test_ids"])
    require(sorted(executed) == plan["offline_test_ids"], "Agentd offline result union differs")
    return {"profile_count": len(PROFILES), "executed_test_count": len(executed),
            "excluded_test_ids": excluded_ids(), "child_parent_ids": [list(CHILD), list(PARENT)],
            "same_domain_child_parent_ids": [list(SAME_DOMAIN_CHILD), list(SAME_DOMAIN_PARENT)],
            "provider_obligations": provider_obligations(), "whole_product_qualified": False}
