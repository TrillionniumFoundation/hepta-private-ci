"""Run the fixed chat owner, wire and real queue qualification commands."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sys

from scripts import hepta_ci_exec


QUEUE_TESTS = frozenset(
    {
        "exact_reconcile_is_one_idempotent_queue_admission",
        "two_queue_services_across_state_runtimes_submit_one_exact_binding",
        "caller_abort_after_core_started_keeps_exact_authority_until_persistence",
        "core_error_after_started_never_releases_ambiguous_dispatch",
        "rollout_flush_before_dispatch_db_completion_recovers_without_resubmit",
        "exact_reconcile_rejects_expected_digest_drift_without_a_row",
        "raw_queue_store_enqueue_cannot_bypass_reconcile_reservation",
        "exact_reconcile_conflicting_payload_fails_before_second_admission",
        "persisted_admission_reconciles_compressed_rollout",
    }
)
OWNER_TESTS = frozenset(
    {
        "chat::uds_tests::real_uds_owner_roundtrip_stream_reconcile_cancel_and_revalidation",
        "chat::uds_tests::real_uds_lost_ack_reconnect_never_creates_second_admission",
        "chat::uds_tests::real_uds_rejects_wrong_initialized_home_before_thread_access",
        "chat::uds_tests::real_uds_approval_is_explicitly_denied_and_visible",
        "chat::live::tests::persisted_rows_and_new_active_turn_cannot_regress_to_stale_cache",
        "chat::live::tests::cached_older_same_turn_never_displaces_a_full_authoritative_page",
        "chat::live::tests::complete_raw_item_membership_and_partial_pages_block_old_cache_insertion",
        "chat::live::tests::persisted_final_row_wins_even_when_matching_turn_proof_omits_its_id",
        "chat::http::tests::verifier_runs_for_every_request_and_principals_cannot_cross",
        "chat::http::tests::rejects_cross_origin_csrf_method_media_type_and_size",
        "chat::http::tests::rejects_session_generation_and_json_authority_smuggling",
    }
)
WIRE_TESTS = frozenset(
    {
        ("hepta-control-core::chat_transport", name)
        for name in (
            "response_is_bound_to_session_generation_thread_and_result_kind",
            "oversized_and_duplicate_observations_are_rejected_before_render",
        )
    }
    | {
        ("hepta-control-core::chat_transport_contract_tests", name)
        for name in (
            "sends_require_exact_bounded_identity_and_content",
            "read_pages_and_cursors_are_bounded",
            "wire_has_one_explicit_command_and_rejects_unknown_authority_fields",
            "reconciliation_is_distinct_from_new_send_and_does_not_claim_completion",
            "response_validation_rejects_cross_session_scope_and_excess_pages",
        )
    }
)


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def passed_names(log: str) -> set[tuple[str, str]]:
    """Keep each named PASS on one line, with or without nextest's counter."""
    text = re.sub(r"\x1b\[[0-9;]*m", "", log)
    return set(
        re.findall(
            r"^[ \t]*(?:TRY \d+[ \t]+)?PASS[ \t]+\[[^\]\r\n]+\][ \t]+"
            r"(?:\([ \t]*\d+/\d+\)[ \t]+)?([^\s()]+)[ \t]+(\S+)[ \t]*\r?$",
            text,
            re.MULTILINE,
        )
    )


def verify_result(
    receipt: dict,
    output: Path,
    command: list[str],
    source: dict,
    required: frozenset[tuple[str, str]],
    *,
    exact: bool = False,
) -> None:
    if (
        receipt.get("status") != "passed"
        or receipt.get("exit_code") != 0
        or receipt.get("command_exit_code") != 0
        or receipt.get("timed_out") is not False
        or receipt.get("output_limit_exceeded") is not False
        or receipt.get("observed_failed_tests") != 0
        or receipt.get("command") != command
        or receipt.get("before") != source
        or receipt.get("after") != source
        or source.get("dirty") is not False
        or receipt.get("tested_sha") != source.get("commit")
    ):
        raise ValueError("chat command failed or changed its fixed source/command")
    name = receipt.get("log_file", "")
    if not name or Path(name).name != name:
        raise ValueError("chat log must be an adjacent immutable file")
    path = output / name
    if path.is_symlink() or digest(path) != receipt.get("log_sha256"):
        raise ValueError("chat command log differs from its receipt")
    log = path.read_text(encoding="utf-8", errors="strict")
    names = passed_names(log)
    if not required <= names or (exact and names != required):
        raise ValueError("chat qualification did not execute every required test")
    if required and re.search(r"(?im)^\s*skipping\b", log):
        raise ValueError("a required chat fixture skipped its prerequisites")
    passed, failed = hepta_ci_exec.observed_test_counts(log)
    if (
        failed
        or passed != receipt.get("observed_passed_tests")
        or passed < len(required)
        or (exact and passed != len(required))
    ):
        raise ValueError("chat test count does not match the complete retained log")


def run(output: Path, targets: Path) -> int:
    root = Path(__file__).resolve().parents[1]
    output = output.resolve()
    targets = targets.resolve()
    if output.is_relative_to(root) or targets.is_relative_to(root):
        raise ValueError(
            "qualification output and build targets must be outside source"
        )
    output.mkdir(parents=True, exist_ok=False)
    os.chdir(root)
    source = hepta_ci_exec.identity()
    if source["dirty"] or source["commit"] != os.environ.get("TESTED_SHA"):
        raise ValueError("chat qualification requires the exact clean tested source")
    just = shutil.which("just")
    if just is None:
        raise ValueError("the repository just test entry point is unavailable")
    os.environ["CARGO_TARGET_DIR"] = str(targets)
    os.environ["CARGO_TERM_COLOR"] = "never"
    rows = []

    def gate(name, command, required=frozenset(), *, exact=False):
        os.chdir(root / "codex-rs")
        path = output / f"{name}.json"
        status = hepta_ci_exec.run(path, command, minimum_tests=len(required))
        receipt = json.loads(path.read_text())
        error = None
        try:
            verify_result(receipt, output, command, source, required, exact=exact)
        except (OSError, ValueError) as problem:
            error = str(problem)
        rows.append(
            {
                "name": name,
                "receipt": path.name,
                "receipt_sha256": digest(path),
                "passed": status == 0 and error is None,
                "error": error,
            }
        )
        (output / "progress.json").write_text(json.dumps(rows, indent=2) + "\n")
        return rows[-1]["passed"]

    for name, package, binary in (
        ("genuine-cli", "codex-cli", "codex"),
        ("stdio-host", "codex-hepta-matrixd", "hepta-agent-chat-host"),
    ):
        if not gate(
            name, ["cargo", "build", "--locked", "-p", package, "--bin", binary]
        ):
            return 1
    binaries = {
        name: {
            "path": str(targets / "debug" / name),
            "sha256": digest(targets / "debug" / name),
        }
        for name in ("codex", "hepta-agent-chat-host")
    }
    (output / "binaries.json").write_text(
        json.dumps({"source": source, "binaries": binaries}, indent=2) + "\n"
    )
    os.environ["CARGO_BIN_EXE_codex"] = binaries["codex"]["path"]
    gate(
        "complete-matrixd",
        [just, "test", "--locked", "-p", "codex-hepta-matrixd", "--no-capture"],
        frozenset(("codex-hepta-matrixd", name) for name in OWNER_TESTS),
    )
    gate(
        "complete-control-core",
        [
            just,
            "test",
            "--locked",
            "--manifest-path",
            "../apps/hepta-control-ui/rust/Cargo.toml",
            "--config-file",
            "../apps/hepta-control-ui/rust/.config/nextest.toml",
            "-p",
            "hepta-control-core",
            "--no-capture",
        ],
        WIRE_TESTS,
    )
    gate(
        "real-queue-core",
        [
            just,
            "test",
            "--locked",
            "-p",
            "codex-queue-extension",
            "--test",
            "queue_service",
            "-E",
            " | ".join(f"test(={name})" for name in sorted(QUEUE_TESTS)),
            "--no-capture",
        ],
        frozenset(
            ("codex-queue-extension::queue_service", name) for name in QUEUE_TESTS
        ),
        exact=True,
    )
    os.chdir(root)
    if hepta_ci_exec.identity() != source:
        raise ValueError("chat source changed during qualification")
    for value in binaries.values():
        if digest(Path(value["path"])) != value["sha256"]:
            raise ValueError("a genuine runtime binary changed during qualification")
    result = {
        "source": source,
        "steps": rows,
        "passed": all(row["passed"] for row in rows),
        "live_provider_qualified": False,
        "external_deployment_qualified": False,
        "release_or_activation_authority": False,
    }
    (output / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, sort_keys=True))
    return 0 if result["passed"] else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--targets", required=True, type=Path)
    args = parser.parse_args()
    try:
        return run(args.output, args.targets)
    except (OSError, ValueError) as error:
        print(f"chat qualification rejected: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
