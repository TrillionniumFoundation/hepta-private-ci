#!/usr/bin/env python3
"""Validate the current intelligence contract and project bounded execution.

The current implementation map and all its truth boundaries remain intact.
A source declaration is not a passing test. A passing artifact requires every
exact named command record, unchanged source/log identity, and unique observed
passes for this contract's tests. It does not migrate the implementation map,
certify a target host, restore the retired legacy mapping schema, or establish
product activation, independent acceptance, or release.
"""

import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from typing import Any

from hepta_ci_exec import git as metadata_git
from hepta_ci_exec import identity as metadata_identity

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs/modules/intelligence.control"
NAMES = ("IMPLEMENTATION_MAP.json", "TEST_TRACEABILITY.json")
COMMANDS = {
    "fmt.json": ["cargo", "fmt", "--all", "--", "--check"],
    "ndu-tests.json": ["just", "test", "--locked", "-p", "codex-hepta-ndu"],
    "ndu-doc-tests.json": [
        "cargo",
        "test",
        "--locked",
        "-p",
        "codex-hepta-ndu",
        "--doc",
    ],
    "objective-tests.json": ["just", "test", "--locked", "-p", "codex-hepta-objective"],
    "intelligence-tests.json": [
        "just",
        "test",
        "--locked",
        "-p",
        "codex-hepta-intelligence",
    ],
    "ledger-tests.json": [
        "just",
        "test",
        "--locked",
        "-p",
        "codex-hepta-learning-ledger",
    ],
    "native-tests.json": [
        "just",
        "test",
        "--locked",
        "-p",
        "codex-hepta-infer-worker-host",
        "--lib",
    ],
    "operations-tests.json": [
        "just",
        "test",
        "--locked",
        "-p",
        "codex-hepta-operations",
    ],
    "agentd-default-tests.json": [
        "just",
        "test",
        "--locked",
        "-p",
        "codex-hepta-agentd",
        "--lib",
    ],
    "agentd-qualification-tests.json": [
        "just",
        "test",
        "--locked",
        "-p",
        "codex-hepta-agentd",
        "--lib",
        "--features",
        "qualification-legacy-learning-write",
    ],
    "agentd-all-targets.json": [
        "cargo",
        "check",
        "--locked",
        "-p",
        "codex-hepta-agentd",
        "--all-targets",
    ],
    "clippy.json": [
        "cargo",
        "clippy",
        "--locked",
        "-p",
        "codex-hepta-intelligence",
        "-p",
        "codex-hepta-agentd",
        "-p",
        "codex-hepta-operations",
        "-p",
        "codex-hepta-ndu",
        "--all-targets",
        "--",
        "-D",
        "warnings",
    ],
}
PACKAGE_RECORDS = {
    "codex-hepta-intelligence": "intelligence-tests.json",
    "codex-hepta-agentd": "agentd-default-tests.json",
    "codex-hepta-operations": "operations-tests.json",
    "codex-hepta-learning-ledger": "ledger-tests.json",
    "codex-hepta-infer-worker-host": "native-tests.json",
    "codex-hepta-ndu": "ndu-tests.json",
    "codex-hepta-objective": "objective-tests.json",
}
EXPECTED_TESTS = {
    "objective_owner_rejects_forbidden_and_undeclared_candidates_before_utility": [
        "codex-rs/hepta-agentd/src/intelligence_product_signed_tests.rs",
        "codex-hepta-agentd",
        "",
    ],
    "signed_evaluation_completes_existing_owner_preparation_and_run_admission": [
        "codex-rs/hepta-agentd/src/intelligence_product_signed_tests.rs",
        "codex-hepta-agentd",
        "",
    ],
    "signed_input_cannot_install_host_trust_or_change_actual_context": [
        "codex-rs/hepta-agentd/src/intelligence_product_signed_tests.rs",
        "codex-hepta-agentd",
        "",
    ],
    "decision_disposition_without_append_never_authorizes_physical_progression": [
        "codex-rs/hepta-agentd/src/intelligence_physical_admission_tests.rs",
        "codex-hepta-agentd",
        "",
    ],
    "provider_terminal_digest_requires_terminal_observation_and_binds_full_output": [
        "codex-rs/hepta-infer-worker-host/src/native_observation_validation_tests.rs",
        "codex-hepta-infer-worker-host",
        "",
    ],
    "strict_decoded_action_ids_are_the_canonical_allowed_set": [
        "codex-rs/hepta-objective/src/objective_function_v1_strict_tests.rs",
        "codex-hepta-objective",
        "",
    ],
    "checkpointed_objective_port_uses_published_action_ids_including_intrinsic_abstain": [
        "codex-rs/hepta-agentd/src/intelligence_objective_action_binding_tests.rs",
        "codex-hepta-agentd",
        "",
    ],
    "authenticated_replay_preserves_action_binding_without_source_readmission": [
        "codex-rs/hepta-agentd/src/intelligence_objective_action_binding_tests.rs",
        "codex-hepta-agentd",
        "",
    ],
    "unknown_physical_commit_is_not_classified_as_a_terminal_refusal": [
        "codex-rs/hepta-agentd/src/intelligence_learning_host_tests.rs",
        "codex-hepta-agentd",
        "",
    ],
    "committed_unacknowledged_fact_survives_a_poisoned_witness_and_expiry": [
        "codex-rs/hepta-agentd/src/intelligence_learning_host_tests.rs",
        "codex-hepta-agentd",
        "",
    ],
    "selected_action_must_be_legal_and_have_nonzero_propensity": [
        "codex-rs/hepta-intelligence/src/canonical_tests.rs",
        "codex-hepta-intelligence",
        "",
    ],
    "canonical_runner_uses_the_durable_running_generation_and_fence": [
        "codex-rs/hepta-agentd/src/intelligence_product_tests.rs",
        "codex-hepta-agentd",
        "",
    ],
    "worker_timeout_is_visible_while_active_and_after_late_completion": [
        "codex-rs/hepta-agentd/src/intelligence_observability_tests.rs",
        "codex-hepta-agentd",
        "",
    ],
    "stage_failure_classes_remain_separate": [
        "codex-rs/hepta-agentd/src/intelligence_observability_metrics_tests.rs",
        "codex-hepta-agentd",
        "",
    ],
    "run_phase_dwell_accumulates_exact_transitions": [
        "codex-rs/hepta-agentd/src/intelligence_observability_dwell_tests.rs",
        "codex-hepta-agentd",
        "",
    ],
    "same_phase_idempotent_replay_does_not_reset_dwell": [
        "codex-rs/hepta-agentd/src/intelligence_observability_dwell_tests.rs",
        "codex-hepta-agentd",
        "",
    ],
    "prepared_intent_survives_reopen_and_exact_retry_is_idempotent": [
        "codex-rs/hepta-agentd/src/intelligence_learning_outbox_tests.rs",
        "codex-hepta-agentd",
        "",
    ],
    "exact_outcome_codec_retains_stable_id_watermark_fields": [
        "codex-rs/hepta-agentd/src/intelligence_learning_host_tests.rs",
        "codex-hepta-agentd",
        "",
    ],
    "semantic_drift_for_same_intent_is_rejected": [
        "codex-rs/hepta-agentd/src/intelligence_learning_outbox_tests.rs",
        "codex-hepta-agentd",
        "",
    ],
    "constructor_requires_the_exact_existing_product_writer_arc": [
        "codex-rs/hepta-agentd/src/intelligence_learning_host_tests.rs",
        "codex-hepta-agentd",
        "",
    ],
    "prepared_public_envelope_mutations_cannot_replace_the_canonical_result": [
        "codex-rs/hepta-agentd/src/intelligence_prepared_integrity_tests.rs",
        "codex-hepta-agentd",
        "",
    ],
    "prepared_self_consistent_public_rehash_cannot_replace_signed_evaluation": [
        "codex-rs/hepta-agentd/src/intelligence_prepared_integrity_tests.rs",
        "codex-hepta-agentd",
        "",
    ],
    "prepared_mutation_is_rejected_before_durable_admission_and_compatibility_output": [
        "codex-rs/hepta-agentd/src/intelligence_prepared_integrity_tests.rs",
        "codex-hepta-agentd",
        "",
    ],
    "historical_ack_survives_expiry_without_authorizing_a_new_append": [
        "codex-rs/hepta-agentd/src/intelligence_learning_host_tests.rs",
        "codex-hepta-agentd",
        "",
    ],
    "exact_claim_never_consumes_an_older_queued_operation": [
        "codex-rs/hepta-operations/src/exact_claim_tests.rs",
        "codex-hepta-operations",
        "",
    ],
    "exact_claim_fences_lower_generation_and_allows_current_takeover": [
        "codex-rs/hepta-operations/src/exact_claim_tests.rs",
        "codex-hepta-operations",
        "",
    ],
    "independent_watchdog_observes_detached_work": [
        "codex-rs/hepta-agentd/src/intelligence_worker_watchdog_tests.rs",
        "codex-hepta-agentd",
        "",
    ],
    "explicit_hard_timeout_terminates_a_real_child_process": [
        "codex-rs/hepta-agentd/src/intelligence_hard_timeout_tests.rs",
        "codex-hepta-agentd",
        "",
    ],
    "utility_universe_rejects_foreign_and_missing_candidates": [
        "codex-rs/hepta-agentd/src/intelligence_product_signed_tests.rs",
        "codex-hepta-agentd",
        "",
    ],
    "utility_owner_rejects_foreign_and_missing_contributions_before_ndu": [
        "codex-rs/hepta-agentd/src/intelligence_product_signed_tests.rs",
        "codex-hepta-agentd",
        "",
    ],
    "guard_rejects_rollback_and_same_epoch_drift_and_survives_reopen": [
        "codex-rs/hepta-agentd/src/intelligence_authority_rollback_tests.rs",
        "codex-hepta-agentd",
        "",
    ],
    "real_owner_product_path_records_decision_outcome_and_reopens": [
        "codex-rs/hepta-agentd/src/intelligence_product_tests.rs",
        "codex-hepta-agentd",
        "qualification-legacy-learning-write",
    ],
}
REQUIRED_BINDINGS = [
    {
        "sourcePath": "codex-rs/hepta-agentd/src/intelligence_owner_ports.rs",
        "symbols": [
            "objective legal candidate binding",
            "allowed_action_ids",
            "validate_utility_universe(&expected, &actual)?",
        ],
    },
    {
        "sourcePath": "codex-rs/hepta-agentd/src/objective_publication_validation.rs",
        "symbols": ["allowed_action_ids", "validate_admission"],
    },
    {
        "sourcePath": "codex-rs/hepta-objective/src/objective_function_v1.rs",
        "symbols": ["pub fn allowed_action_ids", "decode_objective_function_v1"],
    },
    {
        "sourcePath": "codex-rs/hepta-agentd/src/intuition_policy_admission.rs",
        "symbols": [
            "require_physical_admission",
            "receipt.learning.is_none()",
            "receipt.production_record_id.is_none()",
        ],
    },
    {
        "sourcePath": "codex-rs/hepta-infer-worker-host/src/native_intelligence_closed_loop.rs",
        "symbols": ["native_provider_terminal_digest_v1"],
    },
    {
        "sourcePath": "codex-rs/hepta-infer-worker-host/src/native_observation_validation.rs",
        "symbols": ["native_provider_terminal_digest_v1", "terminal_observed"],
    },
    {
        "sourcePath": "codex-rs/hepta-ndu/src/lib.rs",
        "symbols": ["compile_fail", "#![deny(deprecated)]"],
    },
]
HISTORICAL_REQUIRED_NAMES = [
    "raw_candidate_order_does_not_change_canonical_identity",
    "malicious_selected_candidate_outside_legal_set_is_rejected",
    "zero_propensity_selection_is_rejected",
    "running_generation_differs_from_spawn_and_is_admitted",
    "forged_generation_or_fence_is_rejected_before_mutation",
    "worker_timeout_is_visible_after_late_completion",
    "stage_failure_classes_remain_separate",
    "run_phase_dwell_accumulates_exact_transitions",
    "same_phase_idempotent_replay_does_not_reset_dwell",
    "operation_ids_are_kind_separated_and_stable",
    "evidence_payload_rejects_role_substitution",
    "persisted_evidence_binding_rejects_signed_identity_substitution",
    "persisted_principal_binding_rejects_key_and_credential_substitution",
    "exact_destination_observation_binds_controller_identity",
    "learning_runtime_policy_is_bounded",
    "final_gate_rehashes_every_envelope_dependency",
    "final_gate_rejects_positive_propensity_substitution",
    "membership_gate_rejects_mutated_legal_support",
    "replay_verification_uses_current_time_not_frozen_event_time",
    "learning_clock_rollback_is_not_normalized_into_old_time",
    "recovery_and_dispatch_each_receive_a_bounded_share",
    "single_slot_alternates_instead_of_starving_new_work",
    "unsettled_cursor_visits_poison_prefix_and_later_scopes",
    "unused_claim_deferral_preserves_identity_and_fences_old_claim",
    "post_dispatch_claim_cannot_be_deferred_for_reexecution",
    "independent_watchdog_observes_detached_work",
    "explicit_hard_timeout_terminates_a_real_child_process",
    "actual_stage_outputs_fill_templates_but_reject_substitution",
    "utility_universe_rejects_foreign_and_missing_candidates",
    "guard_rejects_rollback_and_same_epoch_drift_and_survives_reopen",
]
REQUIRED_OPERATIONS = {
    "build_legal_candidates",
    "prepare_intelligence_run",
    "decide_boundary",
    "assemble_context",
    "validate_current_snapshot",
    "compile_and_publish_validated_objective_run_v1",
}
FALSE_CLAIMS = (
    "productExecutionProved",
    "targetHostQualified",
    "independentAcceptance",
    "activation",
    "release",
)
ANSI = re.compile(r"\x1b\[[0-9;]*m")


def git(*args: str) -> str:
    return metadata_git(*args, repository=ROOT)


def load_json(path: Path) -> dict[str, Any]:
    def unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"duplicate JSON field: {key}")
            result[key] = value
        return result

    value = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)
    if not isinstance(value, dict):
        raise ValueError(f"expected object: {path}")
    return value


def source_text(relative: str) -> str:
    path = (ROOT / relative).resolve()
    if not path.is_relative_to(ROOT) or not path.is_file():
        raise ValueError(f"unavailable source: {relative}")
    git("ls-files", "--error-unmatch", "--", relative)
    return path.read_text(encoding="utf-8")


def validate_declarations() -> tuple[dict[str, Any], dict[str, Any]]:
    implementation, trace = (load_json(DOCS / name) for name in NAMES)
    for value in (implementation, trace):
        if value["module"] != "intelligence.control":
            raise ValueError("wrong module mapping")
        boundary = value["claimBoundary"]
        for field in FALSE_CLAIMS:
            if field in boundary and boundary[field] is not False:
                raise ValueError(f"source declarations cannot establish {field}")
    if implementation["schemaVersion"] != 3:
        raise ValueError("expected the current implementation-map schema")
    if implementation["productionImplementation"] is not False:
        raise ValueError("package tests cannot establish production implementation")
    operations = {row["operation"] for row in implementation["operations"]}
    if not REQUIRED_OPERATIONS.issubset(operations):
        raise ValueError("current canonical operation mapping omitted")
    contract = trace["executionContract"]
    if (
        contract["schema"] != "hepta.intelligence-control-execution-contract.v2"
        or contract["platform"] != "linux"
        or contract["sourceStatus"] != "implementation_present_execution_pending"
        or any(value is not False for value in contract["claimBoundary"].values())
    ):
        raise ValueError("tracked execution contract must remain source-only")
    if contract["sourceBindings"] != REQUIRED_BINDINGS:
        raise ValueError("required current source bindings changed")
    for binding in contract["sourceBindings"]:
        text = source_text(binding["sourcePath"])
        for symbol in binding["symbols"]:
            if symbol not in text:
                raise ValueError(
                    f"missing source symbol {symbol}: {binding['sourcePath']}"
                )
    seen: dict[str, list[str]] = {}
    for role in ("ordinaryProductTests", "qualificationOnlyTests"):
        for test in contract[role]:
            text = source_text(test["sourcePath"])
            name = test["name"]
            feature = test.get("requiredFeature", "")
            if name in seen or test["package"] not in PACKAGE_RECORDS:
                raise ValueError(f"duplicate or unknown package test: {name}")
            seen[name] = [test["sourcePath"], test["package"], feature]
            pattern = re.compile(
                r"(?P<attrs>(?:\s*#\[[^\n]+\]\s*)+)(?:async\s+)?fn\s+"
                + re.escape(name)
                + r"\s*\(",
                re.MULTILINE,
            )
            matches = list(pattern.finditer(text))
            if (
                len(matches) != 1
                or "test" not in matches[0]["attrs"]
                or "ignore" in matches[0]["attrs"]
            ):
                raise ValueError(f"missing, ambiguous or ignored mapped test: {name}")
            if test["executionStatus"] != "pending":
                raise ValueError("source declarations are not test executions")
            if role == "qualificationOnlyTests":
                if (
                    feature != "qualification-legacy-learning-write"
                    or test["package"] != "codex-hepta-agentd"
                    or feature not in matches[0]["attrs"]
                ):
                    raise ValueError("qualification test must bind its real feature")
            elif feature:
                raise ValueError("default test cannot require an undisclosed feature")
    for name, binding in EXPECTED_TESTS.items():
        if seen.get(name) != binding:
            raise ValueError(f"required current regression omitted or rebound: {name}")
    historical = contract["historicalRequiredTests"]
    entries = historical["entries"]
    if historical["allHistoricalNamesExecuted"] is not False:
        raise ValueError("current qualification cannot claim all historical names ran")
    if len(entries) != len(HISTORICAL_REQUIRED_NAMES) or {
        entry["historicalName"] for entry in entries
    } != set(HISTORICAL_REQUIRED_NAMES):
        raise ValueError("historical required-test disposition omitted or duplicated")
    for entry in entries:
        if entry["executionStatus"] != "source_mapping_only":
            raise ValueError("historical source mapping is not test execution")
        if any(name not in seen for name in entry["requiredCurrentTests"]):
            raise ValueError("historical successor regression omitted")
        if any(name not in COMMANDS for name in entry["commandRecords"]):
            raise ValueError("historical package obligation omitted")
    docs = contract["documentationTests"]
    if len(docs) != 1 or docs[0] != {
        "package": "codex-hepta-ndu",
        "sourcePath": "codex-rs/hepta-ndu/src/lib.rs",
        "commandRecord": "ndu-doc-tests.json",
        "purpose": "The public legacy evaluator remains deprecated; its compile-fail doctest is not executed by nextest.",
        "executionStatus": "pending",
    }:
        raise ValueError("NDU compatibility doctest obligation changed")
    return implementation, trace


def validate_command_record(
    path: Path, command: list[str], head: str, lane: str
) -> tuple[dict[str, Any], str]:
    record = load_json(path)
    if (
        record.get("command") != command
        or record.get("tested_sha") != head
        or record.get("lane") != lane
    ):
        raise ValueError(f"command/source/lane mismatch: {path.name}")
    if (
        record.get("status") != "passed"
        or record.get("command_exit_code") != 0
        or record.get("exit_code") != 0
    ):
        raise ValueError(f"command did not pass: {path.name}")
    if (
        record.get("timed_out") is not False
        or record.get("output_limit_exceeded") is not False
    ):
        raise ValueError(f"incomplete command: {path.name}")
    before, after = record.get("before"), record.get("after")
    if (
        not isinstance(before, dict)
        or before != after
        or before.get("commit") != head
        or before.get("dirty") is not False
    ):
        raise ValueError(f"dirty or changed checkout: {path.name}")
    if lane == "source-head" and record.get("source_sha") != head:
        raise ValueError("wrong source head")
    if lane == "base-merge" and before.get("parents") != [
        record.get("base_sha"),
        record.get("source_sha"),
    ]:
        raise ValueError("wrong merge parents")
    log_name = record.get("log_file")
    if not isinstance(log_name, str) or Path(log_name).name != log_name:
        raise ValueError("invalid command log path")
    log = path.parent / log_name
    if log.is_symlink() or not log.is_file():
        raise ValueError("command log missing or symlinked")
    raw = log.read_bytes()
    if len(raw) != record.get("log_bytes") or hashlib.sha256(
        raw
    ).hexdigest() != record.get("log_sha256"):
        raise ValueError("command log digest mismatch")
    text = ANSI.sub("", raw.decode("utf-8", errors="replace"))
    if command[1] == "test" and (
        record.get("observed_failed_tests") != 0
        or record.get("observed_passed_tests", 0) < 1
    ):
        raise ValueError("no actual passing test summary")
    return record, text


def observed_test_name(text: str, name: str) -> str:
    text = ANSI.sub("", text)
    # Nextest summaries select nextest's own PASS rows, never a nested test's
    # printed libtest transcript. Legacy libtest records remain readable.
    if re.search(r"Summary[^\n]*\d+ tests? run:", text):
        passed = set(
            re.findall(
                r"^\s*PASS\s+\[[^\]\n]+\]\s+(?:\(\d+/\d+\)\s+)?"
                r"[^\s]+\s+([A-Za-z0-9_:]+)\s*$",
                text,
                re.MULTILINE,
            )
        )
    else:
        passed = set(
            re.findall(
                r"^test\s+([A-Za-z0-9_:]+)\s+\.\.\.\s+ok\s*$",
                text,
                re.MULTILINE,
            )
        )
    matches = {
        value for value in passed if value == name or value.endswith("::" + name)
    }
    if len(matches) != 1:
        raise ValueError(f"mapped test not uniquely observed passing: {name}")
    return next(iter(matches))


def project_execution(
    implementation: dict[str, Any],
    trace: dict[str, Any],
    head: str,
    lane: str,
    status: str,
    records: Path | None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    if status == "passed" and records is None:
        raise ValueError("a pass requires the real command-record directory")
    implementation, trace = copy.deepcopy(implementation), copy.deepcopy(trace)
    contract = trace["executionContract"]
    evidence = {
        "schema": "hepta.intelligence-control-execution-evidence.v2",
        "commit": head,
        "lane": lane,
        "executionStatus": status,
        "scope": "named current regressions and exact package commands only",
        "allRequiredCommandsPassed": False,
        "allHistoricalNamesExecuted": False,
        "implementationMapMigrated": False,
        "productExecutionProved": False,
        "targetHostQualified": False,
        "independentAcceptance": False,
        "activation": False,
        "release": False,
    }
    if status == "passed":
        executed = {
            name: validate_command_record(records / name, command, head, lane)
            for name, command in COMMANDS.items()
        }
        for role, legacy in (
            ("ordinaryProductTests", False),
            ("qualificationOnlyTests", True),
        ):
            for test in contract[role]:
                record_name = (
                    "agentd-qualification-tests.json"
                    if legacy
                    else PACKAGE_RECORDS[test["package"]]
                )
                record, text = executed[record_name]
                test["observedTestName"] = observed_test_name(text, test["name"])
                test["executionStatus"] = "passed"
                test["commandRecord"] = record_name
                test["logSha256"] = record["log_sha256"]
        for test in contract["documentationTests"]:
            record, _ = executed[test["commandRecord"]]
            test["executionStatus"] = "passed"
            test["logSha256"] = record["log_sha256"]
        evidence["allRequiredCommandsPassed"] = True
        evidence["commandRecords"] = {
            name: {"command": command, "logSha256": executed[name][0]["log_sha256"]}
            for name, command in COMMANDS.items()
        }
    paths = {binding["sourcePath"] for binding in contract["sourceBindings"]}
    for role in (
        "ordinaryProductTests",
        "qualificationOnlyTests",
        "documentationTests",
    ):
        paths.update(test["sourcePath"] for test in contract[role])
    evidence["observedSourceObjects"] = [
        {"path": path, "object": git("rev-parse", f"{head}:{path}")}
        for path in sorted(paths)
    ]
    for value in (implementation, trace):
        value["executionEvidence"] = copy.deepcopy(evidence)
    # Do not rewrite current operations, observedAtHead, sourceObjects, or any
    # module-wide truth field to disguise a pending implementation-map migration.
    return implementation, trace


def write_pair(directory: Path, values: tuple[dict[str, Any], dict[str, Any]]) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    for name, value in zip(NAMES, values):
        (directory / name).write_text(
            json.dumps(value, indent=2) + "\n", encoding="utf-8"
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-head")
    parser.add_argument(
        "--execution-status", choices=("pending", "passed", "failed"), default="pending"
    )
    parser.add_argument(
        "--lane", choices=("tracked", "source-head", "base-merge"), default="tracked"
    )
    parser.add_argument("--command-records", type=Path)
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--write-tracked", action="store_true")
    parser.add_argument("--check-tracked", action="store_true")
    args = parser.parse_args()
    values = validate_declarations()
    if args.lane != "tracked":
        head = (
            args.source_head or os.environ.get("TESTED_SHA") or git("rev-parse", "HEAD")
        )
        if (
            head != git("rev-parse", "HEAD")
            or metadata_identity(repository=ROOT)["dirty"]
        ):
            raise ValueError(
                "execution projection requires the unchanged exact checkout"
            )
        records = args.command_records
        values = project_execution(
            *values, head, args.lane, args.execution_status, records
        )
    elif args.execution_status != "pending":
        raise ValueError("tracked mappings cannot claim execution")
    if args.write_tracked:
        if args.lane != "tracked":
            raise ValueError(
                "exact execution artifacts cannot overwrite tracked declarations"
            )
        write_pair(DOCS, values)
    if args.output_dir:
        if args.output_dir.resolve().is_relative_to(ROOT):
            raise ValueError("execution artifacts must be outside the source checkout")
        write_pair(args.output_dir, values)
    if not (args.check_tracked or args.write_tracked or args.output_dir):
        print(
            json.dumps(
                {"implementation": values[0], "traceability": values[1]}, indent=2
            )
        )


if __name__ == "__main__":
    try:
        main()
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        subprocess.CalledProcessError,
    ) as error:
        raise SystemExit(f"intelligence mapping rejected: {error}") from error
