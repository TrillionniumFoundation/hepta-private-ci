"""Execute and replay the current V6 public Rust API without replacing its provider."""

import json
from pathlib import Path
import tarfile
import tomllib

import consumer_qualification as Q
import qualification_custody as C
import sqlite_durable_session_v6_ci as V6
import sqlite_owned_resource_v7_ci as IO

P = V6.P
PACKAGE = "codex-utils-hia-native"
FEATURE = "sqlite-error-capture"
RUNTIME = "native-sqlite-durable-session-v6-runtime"
OUTPUT_ENVIRONMENT = "HIA_SQLITE_V6_PUBLIC_API_DIR"
RUNTIME_ARCHIVE = RUNTIME + "-pretest.tar.gz"
FILES_ARCHIVE = RUNTIME + "-files.tar.gz"
TEST_SOURCE = "codex-rs/utils/hia-native/tests/sqlite_durable_session_v6_public_api.rs"
TEST_BINARY = PACKAGE + "::sqlite_durable_session_v6_public_api"
CASES = (
    "compiled_artifact_identity_and_namespace_are_checked",
    "ordinary_public_session_opens_and_closes_its_real_resource",
    "durable_public_session_commits_and_reads_an_actual_registered_event",
)
CLASSIFIERS = (
    "original_commit_return_and_same_resource_ack_are_required_together",
    "other_owner_database_or_generation_cannot_supply_a_commit_receipt",
    "failed_active_commit_does_not_become_committed_or_rolled_back",
    "physical_disposal_cannot_supply_missing_business_commit_facts",
    "a_prior_cancel_or_live_statement_cannot_be_a_clean_commit_prestate",
    "exact_policy_refusal_is_not_entered_but_is_not_prior_attempt_recovery",
    "detached_frame_allocation_refusal_is_pre_entry_in_the_frozen_parent",
    "post_call_capture_failure_keeps_unknown_instead_of_reopening",
)
ROLE_FILES = {
    "bridge": "libhepta_sqlite_durable_session.so",
    "sqlite": "libsqlite3-locked-0.39.1-bridge.so",
    "policy": "direct-resource-policy.so",
}
OBSERVATIONS = (
    ("link-observation", *("wrong-image-rejected",) * 3, "relative-path-rejected"),
    (
        "link-observation",
        "ordinary-open",
        "ordinary-begin",
        "ordinary-rollback",
        "ordinary-close",
        "ordinary-destroyed",
    ),
    (
        "link-observation",
        "durable-open-profile",
        "writer-open",
        "writer-begin",
        "insert-prepare",
        "insert-step",
        "insert-observation",
        "insert-finalize",
        "commit-disposition",
        "commit",
        "writer-close",
        "durable-open-profile",
        "reader-open",
        "reader-begin",
        "sequence-prepare",
        "sequence-row",
        "sequence-done",
        "sequence-finalize",
        "head-prepare",
        "head-row",
        "head-done",
        "head-finalize",
        "reader-rollback",
        "reader-close",
        "detached-rows-after-session-and-library-drop",
    ),
)


def admit_inventory(path):
    data, ids = C.inventory_rows(path, PACKAGE)
    required = sorted(
        [[TEST_BINARY, case] for case in CASES]
        + [
            [PACKAGE, "sqlite_error_capture::durable::tests::" + case]
            for case in CLASSIFIERS
        ]
    )
    C.require(
        set(map(tuple, required)) <= set(map(tuple, ids)),
        "V6 lost an original classifier or actual public API test",
    )
    for binary, name in required:
        C.require(
            data["rust-suites"][binary]["testcases"][name]["ignored"] is False,
            "V6 required public or original test became ignored",
        )
    return {
        "required_test_ids": required,
        "public_api_test_ids": [[TEST_BINARY, case] for case in CASES],
        "original_classifier_count": len(CLASSIFIERS),
        "full_inventory_count": len(ids),
        "historical_pass_transferred": False,
    }


def artifact_identities(summary):
    original = Path(summary["output_root"])
    bound = summary["sqlite_durable_session_v6"]
    C.require(
        bound["package"] == str(original / V6.ROOT / "package"),
        "V6 public consumer package was relocated",
    )
    result = {}
    for role, filename in ROLE_FILES.items():
        relative = "package/pic/artifacts/" + filename
        row = bound["members"][relative]
        C.require(
            row["path"] == str(original / V6.ROOT / relative),
            "V6 runtime artifact has the wrong original role",
        )
        result[role] = {key: row[key] for key in ("path", "bytes", "sha256")}
    C.require(
        result["bridge"]
        == {key: bound["bridge"][key] for key in ("path", "bytes", "sha256")}
        and result["bridge"]["sha256"] == bound["compiled_bridge_sha256"],
        "V6 runtime bridge differs from its compile-time admission",
    )
    return result


def runtime_environment(summary):
    original = Path(summary["output_root"])
    return {
        V6.ENVIRONMENT: str(original / V6.ROOT / "package"),
        OUTPUT_ENVIRONMENT: str(original / (RUNTIME + "-files")),
        "CODEX_HIA_NATIVE_LIB_DIR": str(original / "native"),
        "CARGO_TARGET_DIR": summary["cargo_targets"]["native"],
    }


def public_files(archive, members, summary, environment_record):
    """Admit actual retained observations; exact executed JUnit remains mandatory."""
    root = Path(summary["output_root"]) / (RUNTIME + "-files")
    required = {"environment.json"}
    for case in CASES:
        required.update({case + "/result.json", case + "/observations.jsonl"})
    databases = {CASES[1] + "/ordinary.sqlite", CASES[2] + "/durable.sqlite"}
    required.update(databases)
    allowed = required | {
        name + suffix for name in databases for suffix in ("-journal", "-wal", "-shm")
    }
    C.require(
        required <= set(members) <= allowed,
        "V6 runtime artifact inventory is incomplete or unexpected",
    )
    for name, row in members.items():
        C.require(
            row["path"] == str(root / name),
            "V6 runtime file escaped its original output role",
        )
    IO.verify_archive(archive, members)
    artifacts = artifact_identities(summary)
    with tarfile.open(archive, "r:gz") as retained:

        def read(name, limit):
            row = members[name]
            C.require(
                type(row["bytes"]) is int and 0 < row["bytes"] <= limit,
                "V6 control file has an invalid extent",
            )
            with retained.extractfile(name) as stream:
                value = stream.read(limit + 1)
            C.require(
                len(value) == row["bytes"], "V6 runtime control read is incomplete"
            )
            return value

        C.require(
            P.preparation.exact(
                P.preparation.decode(read("environment.json", 1024 * 1024)),
                environment_record,
            ),
            "V6 actual runtime environment record differs",
        )
        for case, roles in zip(CASES, OBSERVATIONS, strict=True):
            report = P.preparation.decode(read(case + "/result.json", 65536))
            C.require(
                type(report) is dict
                and set(report)
                == {
                    "schema",
                    "test",
                    "passed",
                    "rust_public_api_executed",
                    "production_writer_migrated",
                    "hermetic_host_runtime_claimed",
                    "namespace_id",
                    "artifacts",
                }
                and report["schema"] == "codex.hia.sqlite-v6-public-api.v1"
                and report["test"] == case
                and report["passed"] is True
                and report["rust_public_api_executed"] is True
                and report["production_writer_migrated"] is False
                and report["hermetic_host_runtime_claimed"] is False
                and type(report["namespace_id"]) is int
                and report["namespace_id"] > 0
                and P.preparation.exact(report["artifacts"], artifacts),
                "V6 actual public API case, image identity, or scope differs",
            )
            rows = [
                P.preparation.decode(line)
                for line in read(case + "/observations.jsonl", 1024 * 1024).splitlines()
            ]
            C.require(
                all(
                    type(row) is dict
                    and set(row) == {"role", "observed"}
                    and type(row["observed"]) is str
                    and row["observed"]
                    for row in rows
                )
                and [row["role"] for row in rows] == list(roles),
                "V6 actual public API observation sequence is incomplete",
            )
        for name in databases:
            C.require(
                members[name]["bytes"] >= 512, "V6 actual fixture database is empty"
            )
            with retained.extractfile(name) as stream:
                C.require(
                    stream.read(16) == b"SQLite format 3\x00",
                    "V6 runtime fixture is not a SQLite file",
                )
    return {
        "public_api_cases": list(CASES),
        "public_api_case_count": len(CASES),
        "actual_public_api_observations_retained": True,
        "production_writer_migrated": False,
        "hermetic_host_runtime_claimed": False,
    }


def owner_tests(
    run, repository, config, environment, dependencies, owner_command, junit_result
):
    """Keep the complete current crate, original ignored cases and original profile."""
    expected_environment = runtime_environment(run.summary)
    working = Path(expected_environment[OUTPUT_ENVIRONMENT])
    env = {**environment, **expected_environment}

    def prepare(_):
        C.require(
            environment.get(V6.ENVIRONMENT) == expected_environment[V6.ENVIRONMENT]
            and environment.get("CODEX_HIA_NATIVE_LIB_DIR")
            == expected_environment["CODEX_HIA_NATIVE_LIB_DIR"],
            "V6 runtime environment differs from its actual provider",
        )
        V6.recheck(run.output, run.summary)
        C.require(
            not working.exists()
            and working.resolve() == working
            and not working.is_relative_to(run.output / V6.ROOT),
            "V6 runtime outputs are not fresh",
        )
        working.mkdir(mode=0o700)
        C.syncdir(working.parent)
        value = {
            "schema": "codex.hia.sqlite-v6-public-api-environment.v1",
            "environment": expected_environment,
            "provider": run.summary["sqlite_durable_session_v6"]["report"],
            "test_source": P.regular(repository / TEST_SOURCE),
        }
        row = C.put(
            working / "environment.json",
            (json.dumps(value, sort_keys=True) + "\n").encode(),
        )
        return {
            "record": row,
            "value": value,
            "provider_mutation_allowed": False,
            "supplemental_fixture_creation_required": True,
        }

    prepared = run.stage(RUNTIME + "-environment", depends=dependencies, check=prepare)
    inventory_command = [
        *Q.full_inventory_command(PACKAGE, False, config),
        "--features",
        FEATURE,
    ]
    captured = Q.capture_stage(
        run,
        repository,
        PACKAGE,
        True,
        config,
        env,
        (*dependencies, prepared),
        RUNTIME,
        command=inventory_command,
        selection_check=lambda item: admit_inventory(Path(item["stdout"])),
    )
    junit = Path(tomllib.loads(config.read_text())["store"]["dir"]) / "local/junit.xml"
    stored = run.output / "preserved" / RUNTIME
    provider = run.output / "reports" / (V6.STAGES[-1] + ".json")
    inputs = {}

    def before(_):
        V6.recheck(run.output, run.summary)
        C.verify_preserved(captured["result"]["preserved"], True)
        for name, path in (
            ("inventory.json", Path(captured["result"]["inventory"]["path"])),
            ("nextest.toml", config),
            ("provider.json", provider),
            ("public-api.rs", repository / TEST_SOURCE),
            ("environment.json", working / "environment.json"),
        ):
            row = P.regular(path)
            P.retain(path, stored / "inputs" / name, row)
            inputs[name] = {
                "original": row,
                "retained": P.regular(stored / "inputs" / name),
            }
        C.require(
            inputs["environment.json"]["original"] == prepared["result"]["record"],
            "V6 prepared environment changed before execution",
        )
        if junit.exists():
            row = P.regular(junit)
            P.retain(junit, stored / "inputs/previous-junit.xml", row)
            inputs["previous-junit.xml"] = {
                "source_observation": {
                    "location": row["path"],
                    **{key: row[key] for key in ("bytes", "sha256", "mode")},
                },
                "retained": P.regular(stored / "inputs/previous-junit.xml"),
            }
            junit.unlink()
            C.syncdir(junit.parent)
        retained = IO.seal(stored, run.output / RUNTIME_ARCHIVE)
        return {
            "retained": retained,
            "inputs": inputs,
            "environment": expected_environment,
            "full_compiled_inventory": True,
            "historical_pass_transferred": False,
        }

    pretest = run.stage(
        RUNTIME + "-pretest", depends=(*dependencies, prepared, captured), check=before
    )
    saved = run.output / "reports" / (RUNTIME + ".xml")

    def retain_junit():
        row = P.regular(junit)
        if saved.exists():
            C.require(
                IO.same_content(P.regular(saved), row),
                "V6 current JUnit changed after capture",
            )
        else:
            P.retain(junit, saved, row)
        return P.regular(saved)

    def result(item):
        retain_junit()
        exact = Q.verify_execution(captured, saved)
        return {
            **junit_result(saved, Path(item["stderr"])),
            "exact_execution": exact,
            "historical_pass_transferred": False,
        }

    invocation = [*owner_command(PACKAGE, False, config), "--features", FEATURE]
    tested = run.stage(
        RUNTIME,
        invocation,
        cwd=repository / "codex-rs",
        env=env,
        depends=(*dependencies, prepared, captured, pretest),
        check=result,
    )

    def after(item):
        # Preserve failures too. A missing new JUnit/report never inherits the old one.
        if junit.exists():
            item["execution_junit"] = retain_junit()
        files = IO.seal(working, run.output / FILES_ARCHIVE)
        item["runtime_files"] = files
        provider_result = V6.recheck(run.output, run.summary)
        binaries = C.verify_preserved(captured["result"]["preserved"], True)
        for name, row in pretest["result"]["inputs"].items():
            C.require(
                P.regular(Path(row["retained"]["path"])) == row["retained"],
                "V6 retained runtime input changed",
            )
            if name != "previous-junit.xml":
                C.require(
                    P.regular(Path(row["original"]["path"])) == row["original"],
                    "V6 current runtime input changed",
                )
        retained = pretest["result"]["retained"]
        C.require(
            P.regular(run.output / RUNTIME_ARCHIVE) == retained["archive"],
            "V6 pretest archive changed",
        )
        IO.verify_archive(run.output / RUNTIME_ARCHIVE, retained["members"])
        observed = public_files(
            run.output / FILES_ARCHIVE,
            files["members"],
            run.summary,
            prepared["result"]["value"],
        )
        C.require(
            IO.contents(working) == files["members"],
            "V6 runtime files changed during observation admission",
        )
        return {
            **provider_result,
            **binaries,
            "pretest_archive_verified": True,
            "runtime_files": files,
            "public_api": observed,
        }

    run.stage(
        RUNTIME + "-posthash",
        depends=(*dependencies, prepared, captured, pretest),
        check=after,
    )
    return tested


def replay_runtime(repository, output, summary, owner_command):
    stages = {row["name"]: row for row in summary["stages"]}
    names = (
        RUNTIME + "-environment",
        RUNTIME + "-compiled-custody",
        RUNTIME + "-pretest",
        RUNTIME,
        RUNTIME + "-posthash",
    )
    C.require(
        all(name in stages and stages[name]["status"] == "passed" for name in names),
        "V6 full Rust public API runtime obligation did not complete",
    )
    prepared, capture, before, execution, after = (stages[name] for name in names)
    value = capture["result"]
    original = Path(summary["output_root"])
    for stage in (capture, execution):
        C.require(
            type(stage.get("returncode")) is int and stage["returncode"] == 0,
            "V6 original compiler or runtime command did not exit zero",
        )
        C.require(
            all(
                stage.get(role) == str(original / "logs" / (stage["name"] + "." + role))
                for role in ("stdout", "stderr")
            ),
            "V6 original command output role differs",
        )
    config = original / "nextest.toml"
    C.require(
        value["configuration"]["path"] == str(config)
        and value["configuration"]["sha256"]
        == summary["external_configuration_hashes"][str(config)]
        and capture["command"]
        == [*Q.full_inventory_command(PACKAGE, False, config), "--features", FEATURE]
        and execution["command"]
        == [*owner_command(PACKAGE, False, config), "--features", FEATURE]
        and capture["cwd"]
        == execution["cwd"]
        == str(Path(summary["source_root"]) / "codex-rs"),
        "V6 complete original inventory, configuration or execution command differs",
    )
    inventory = output / "logs" / (RUNTIME + "-compiled-custody.stdout")
    C.require(
        value["inventory"]["path"] == str(original / "logs" / inventory.name)
        and IO.same_content(P.regular(inventory), value["inventory"], mode=False),
        "V6 compiled inventory bytes or role differ",
    )
    inventory_data, ids = C.inventory_rows(inventory, PACKAGE)
    C.require(
        ids == value["compiled_test_ids"]
        and admit_inventory(inventory) == value["selection"],
        "V6 compiled public API/original identity set differs",
    )
    C.require(
        before["result"]["environment"] == runtime_environment(summary)
        and before["result"]["full_compiled_inventory"] is True
        and before["result"]["historical_pass_transferred"] is False
        and execution["result"]["historical_pass_transferred"] is False,
        "V6 original runtime environment or scope differs",
    )
    environment_path = original / (RUNTIME + "-files") / "environment.json"
    expected_record = {
        "schema": "codex.hia.sqlite-v6-public-api-environment.v1",
        "environment": runtime_environment(summary),
        "provider": summary["sqlite_durable_session_v6"]["report"],
        "test_source": prepared["result"]["value"]["test_source"],
    }
    C.require(
        prepared["result"]
        == {
            "record": prepared["result"]["record"],
            "value": expected_record,
            "provider_mutation_allowed": False,
            "supplemental_fixture_creation_required": True,
        }
        and prepared["result"]["record"]["path"] == str(environment_path)
        and expected_record["test_source"]["path"]
        == str(Path(summary["source_root"]) / TEST_SOURCE)
        and IO.same_content(
            P.regular(repository / TEST_SOURCE), expected_record["test_source"]
        ),
        "V6 original environment or current test source differs",
    )
    retained = before["result"]["retained"]
    archive = output / RUNTIME_ARCHIVE
    C.require(
        retained["all_bytes_modes_read_back"] is True
        and retained["archive"]["path"] == str(original / RUNTIME_ARCHIVE)
        and IO.same_content(P.regular(archive), retained["archive"], mode=False),
        "V6 pretest archive differs",
    )
    expected = {}
    saved_root = original / "preserved" / RUNTIME

    def add(row):
        path = Path(row["path"])
        C.require(
            path.is_relative_to(saved_root),
            "V6 pretest member escaped its retained role",
        )
        name = path.relative_to(saved_root).as_posix()
        C.require(name not in expected, "V6 duplicate pretest artifact")
        expected[name] = row

    bundle = value["preserved"]
    C.require(
        bundle["inventory"] == value["inventory"]
        and bundle["compiled_test_ids"] == ids
        and bundle["all_non_test_binaries_retained"] is True
        and bundle["non_test_binary_count"] == len(bundle["non_test_binaries"]),
        "V6 compiled ELF bundle binding differs",
    )
    metadata = inventory_data["rust-build-meta"]
    target = Path(summary["cargo_targets"]["native"])
    C.require(
        metadata["target-directory"] == str(target)
        and metadata.get("build-directory", str(target)) == str(target)
        and bundle["all_files_and_parent_directories_fsynced"] is True
        and bundle["non_test_metadata"] == metadata["non-test-binaries"]
        and sorted(row["binary_id"] for row in bundle["executables"])
        == sorted(inventory_data["rust-suites"]),
        "V6 retained executable census or actual target differs",
    )
    C.require(
        [(row["package_id"], row["metadata"]) for row in bundle["non_test_binaries"]]
        == [
            (package, item)
            for package, items in sorted(metadata["non-test-binaries"].items())
            for item in items
        ],
        "V6 retained helper census differs",
    )
    for row in [*bundle["executables"], *bundle["non_test_binaries"]]:
        add(row["preserved"])
        C.require(
            IO.same_content(row["original"], row["preserved"]),
            "V6 retained ELF differs",
        )
        actual = Path(row["original"]["path"])
        C.require(
            actual.is_absolute()
            and ".." not in actual.parts
            and actual.is_relative_to(target),
            "V6 executed artifact escaped its actual target",
        )
        if "binary_id" in row:
            suite = inventory_data["rust-suites"][row["binary_id"]]
            C.require(
                row["original"]["path"] == suite["binary-path"]
                and row["test_ids"]
                == sorted([row["binary_id"], name] for name in suite["testcases"]),
                "V6 retained test executable identity differs",
            )
        else:
            C.require(
                row["original"]["path"] == str(target / row["metadata"]["path"]),
                "V6 retained helper came from a different target path",
            )
    inputs = before["result"]["inputs"]
    required_inputs = {
        "inventory.json",
        "nextest.toml",
        "provider.json",
        "public-api.rs",
        "environment.json",
    }
    C.require(
        set(inputs) in (required_inputs, required_inputs | {"previous-junit.xml"}),
        "V6 pretest mandatory input inventory differs",
    )
    bound_inputs = {
        "inventory.json": value["inventory"],
        "nextest.toml": value["configuration"],
        "provider.json": summary["sqlite_durable_session_v6"]["report"],
        "public-api.rs": expected_record["test_source"],
        "environment.json": prepared["result"]["record"],
    }
    for name, row in inputs.items():
        if name == "previous-junit.xml":
            observation = row["source_observation"]
            C.require(
                set(observation) == {"location", "bytes", "sha256", "mode"}
                and Path(observation["location"]).is_absolute()
                and ".." not in Path(observation["location"]).parts,
                "V6 previous JUnit provenance differs",
            )
        else:
            observation = row["original"]
            C.require(
                observation == bound_inputs[name], "V6 pretest source input differs"
            )
        C.require(
            IO.same_content(observation, row["retained"])
            and row["retained"]["path"] == str(saved_root / "inputs" / name),
            "V6 retained control input differs",
        )
        add(row["retained"])
    C.require(
        retained["members"] == expected,
        "V6 pretest archive omitted or added an actual input",
    )
    IO.verify_archive(archive, expected)
    with tarfile.open(archive, "r:gz") as pretest:
        for row in [*bundle["executables"], *bundle["non_test_binaries"]]:
            name = Path(row["preserved"]["path"]).relative_to(saved_root).as_posix()
            with pretest.extractfile(name) as stream:
                C.require(
                    stream.read(4) == b"\x7fELF",
                    "V6 retained compiled artifact is not ELF",
                )
        if "previous-junit.xml" in inputs:
            with pretest.extractfile("inputs/nextest.toml") as stream:
                configuration = tomllib.loads(stream.read().decode())
            C.require(
                inputs["previous-junit.xml"]["source_observation"]["location"]
                == str(Path(configuration["store"]["dir"]) / "local/junit.xml"),
                "V6 historical JUnit location differs from its original configuration",
            )
        with pretest.extractfile("inputs/environment.json") as stream:
            C.require(
                P.preparation.exact(
                    P.preparation.decode(stream.read()), expected_record
                ),
                "V6 retained environment bytes differ",
            )
    expected_binaries = {
        "immutable_copies_verified": True,
        "current_target_verified": True,
        "executable_count": len(bundle["executables"]),
        "non_test_binary_count": len(bundle["non_test_binaries"]),
    }
    files = after["result"]["runtime_files"]
    C.require(
        after["runtime_files"] == files
        and files["all_bytes_modes_read_back"] is True
        and files["archive"]["path"] == str(original / FILES_ARCHIVE)
        and IO.same_content(
            P.regular(output / FILES_ARCHIVE), files["archive"], mode=False
        ),
        "V6 runtime artifact archive differs",
    )
    observed = public_files(
        output / FILES_ARCHIVE, files["members"], summary, expected_record
    )
    C.require(
        files["members"]["environment.json"] == prepared["result"]["record"],
        "V6 prepared environment was changed during execution",
    )
    C.require(
        value["actual_ELFs_after_execution"] == expected_binaries
        and after["result"]
        == {
            "source_provider_unchanged": True,
            "rust_consumer_qualified": False,
            **expected_binaries,
            "pretest_archive_verified": True,
            "runtime_files": files,
            "public_api": observed,
        },
        "V6 actual provider, ELF or public observation postflight differs",
    )
    exact = C.exact_junit(output / "reports" / (RUNTIME + ".xml"), ids)
    recorded = execution["result"]["exact_execution"]
    C.require(
        exact["executed_test_ids"] == recorded["executed_test_ids"]
        and exact["executed_test_count"] == recorded["executed_test_count"]
        and recorded["exact_compiled_multiset"] is True
        and recorded["retry_count"] == 0
        and IO.same_content(exact["junit"], recorded["junit"], mode=False),
        "V6 JUnit differs from its actual complete compiled execution",
    )
    return {
        "full_rust_owner_replayed": True,
        "executed_test_count": exact["executed_test_count"],
        **observed,
        "historical_pass_transferred": False,
    }
