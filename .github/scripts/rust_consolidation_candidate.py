#!/usr/bin/env python3
"""Produce reviewable CI source and native evidence; never publish Git refs."""

import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import signal
import stat
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

TOOL_PATHS = {
    ".github/workflows/blob-size-policy.yml",
    "scripts/check_blob_size.py",
    ".github/workflows/rust-consolidation-candidate.yml",
    ".github/scripts/rust_consolidation_candidate.py",
    ".github/scripts/rust_consolidation_inventory.py",
    ".github/scripts/rust_consolidation_inventory_inputs.json",
    ".github/scripts/rust_consolidation_inventory_inputs.json.gz",
}
PACKAGES = (
    "codex-hepta-agentd",
    "codex-hepta-neuron",
    "codex-hepta-intelligence-eval",
    "codex-uds",
    "codex-hepta-learning-artifacts",
    "codex-hepta-infer-core",
    "codex-hepta-infer-worker-host",
    "codex-hepta-memory",
)


# Ordinary existing cases; every named required pass is checked in original JUnit.
INFER_SCOPES = (
    {
        "label": "infer_core",
        "package": "codex-hepta-infer-core",
        "expression": None,
        "required": (
            "validates_exact_scope_and_rejects_unknown_fields_nonfinite_or_unimplemented_media",
            "receipt_binds_actual_state_bytes_output_bytes_and_authority",
            "clone_is_shared_and_digest_matches_v1_domain",
            "refuses_invalid_and_swapped_payloads",
            "epochs_and_fences_fail_closed_for_all_cache_families",
            "no_global_eviction_scan_at_4096_scopes",
            "never_mix_scope_generation_or_fence",
            "immutable_payload_is_shared_without_vector_copy",
            "rejected_future_admission_cannot_poison_scheduler_clock",
            "rejected_future_capacity_does_not_advance_clock",
            "capacity_duplicate_and_expired_fail_closed",
            "cutover_drops_only_stale_scope",
            "scope_fence_cutover_preserves_unrelated_4096_cell_lanes",
            "cutover_only_churn_bounds_lazy_round_robin_tickets",
            "compatible_scope_lanes_coalesce_without_erasing_original_authority",
            "coalescing_cannot_mix_backend_generation_or_epoch",
            "compatible_coalescing_respects_global_scan_and_batch_limits",
            "affinity_index_fills_batch_without_scanning_unrelated_scopes",
            "physical_affinity_index_cleans_up_after_expiry_and_cutover",
            "stale_coalesced_slots_do_not_defer_a_ready_scope_behind_a_cold_scope",
            "coalesced_scope_reuses_its_stale_round_robin_slot_on_readmission",
            "repeated_cross_scope_coalescing_never_accumulates_duplicate_queue_slots",
        ),
    },
    {
        "label": "granite_worker",
        "package": "codex-hepta-infer-worker-host",
        "expression": "test(model_worker::granite_v5::tests) | "
        "test(model_worker::reviewed_granite_v6::tests) | "
        "test(model_worker::granite_shadow_v7::tests)",
        "required": (
            "python_rust_cross_language_complete_token_input_golden",
            "exported_tokens_are_executable_by_existing_sequence_reader_not_pooled",
            "changing_original_bytes_or_token_sequence_rejects_fake_cache_reuse",
            "forged_pretrained_identity_revision_or_material_is_rejected",
            "stale_cross_scope_oversized_and_missing_producer_claims_fail_closed",
            "padding_q24_limits_extra_fields_and_declared_ttl_fail",
            "admitted_review_and_export_compose_with_two_real_q24_cell_heads",
            "independent_digest_is_required_and_modified_review_cannot_reuse_it",
            "exact_producer_export_digest_is_required_before_tensor_parsing",
            "incomplete_or_self_promoting_reviewer_cannot_open_cell_execution",
            "rehashed_forged_contents_do_not_match_external_model_source_or_q24",
            "duplicate_missing_extra_or_oversized_review_fails_closed",
            "parent_source_scope_model_and_ttl_cannot_be_reinterpreted",
            "admitted_review_does_not_bypass_reader_head_compatibility_or_budget",
            "verified_bytes_feed_two_independent_heads_with_source_free_receipt",
            "owner_original_source_and_exact_file_digests_are_independently_fenced",
            "scope_generation_model_and_expiry_do_not_leak_between_calls",
            "altered_heads_and_resource_budgets_are_not_admitted",
            "untrusted_structure_missing_fields_and_oversized_admission_fail_closed",
            "changed_owner_resource_budget_binds_a_new_result_receipt",
        ),
    },
    {
        "label": "memory_infer_delta",
        "package": "codex-hepta-memory",
        "expression": "test(production_notes::tests) | test(production_writer::notes_owner::tests) | "
        "test(cognitive_store::schema_tests) | "
        "test(production_writer::hos2_tests::conflict_tests)",
        "required": (
            "exact_recovery_golden_binds_original_payload_and_full_terminal_receipt",
            "golden_bytes_enter_synchronously_and_bind_scope_predecessor_and_model_receipt",
            "mismatched_original_intent_is_rejected_before_private_channel_entry",
            "duplicate_unknown_and_oversized_request_fields_are_not_accepted",
            "exact_json_whitespace_is_preserved_in_payload_and_receipt_identity",
            "lost_ack_bad_revision_bad_digest_and_unknown_never_infer_success",
            "explicit_cas_refusal_is_not_applied_but_missing_observed_receipt_stays_unknown",
            "terminal_observation_reads_only_the_original_operation_receipt",
            "failed_terminal_persistence_never_acks_and_reopened_writer_retries_exact_retirement",
            "inherited_notes_settlement_preserves_complete_receipt_under_successor_fence",
            "committed_notes_observation_keeps_historical_grant_binding",
            "compiled_migrations_match_schema_oracle_and_weakened_trigger_is_rejected",
            "batched_schema_lookup_preserves_extra_same_name_missing_and_wrong_class",
            "observed_conflict_uses_original_rollback_after_still_indeterminate_and_blocks_later_query",
            "aborted_native_use_stops_the_live_original_owner_before_observation",
            "failed_conflict_append_keeps_the_live_original_owner_stopped",
            "known_request_rejection_disables_original_intent_at_dispatch_and_recovery",
            "retirement_rechecks_original_live_authority_after_sqlite_awaits",
        ),
    },
    {
        "label": "learning_state_history",
        "package": "codex-hepta-learning-artifacts",
        "expression": "test(production_owner::state_history_tests)",
        "required": (
            "idempotent_state_operation_cannot_change_attestation_or_predecessor",
            "tombstone_rejects_signed_historical_reload_and_rollback_after_reopen",
            "reopen_rejects_signed_history_gap_or_duplicate_head",
        ),
    },
)

AGENTD_INFER_EXPRESSION = "test(cpu_policy::tests) | test(hos2_device::tests) | test(final_use_issuer::tests) | test(grant_provider_worker::tests) | test(notes_bootstrap::tests) | test(notes_channel::tests) | test(notes_recovered_writer_persists_lost_reply_and_retires_without_replay) | test(real_run_owns_cell_queries_from_startup_through_generation_fence_and_exit) | test(actual_reconciler_asks_original_issuer_for_same_k_d_and_does_not_resend_unknown)"
AGENTD_INFER_REQUIRED = (
    "real_run_owns_cell_queries_from_startup_through_generation_fence_and_exit",
    "fixed_target_obeys_slew_bound_and_does_not_refill_same_budget",
    "feedback_requires_two_separated_same_direction_samples",
    "reversed_pressure_does_not_reuse_the_old_streak",
    "fast_polling_cannot_create_pressure_or_repeated_proposals",
    "old_future_and_replayed_measurements_are_refused",
    "event_loss_is_not_cleared_by_a_later_zero_count",
    "unknown_wait_reason_and_explicit_pause_do_not_raise_cap",
    "zero_budget_is_not_inferred_to_be_user_pause",
    "both_bounds_saturate_without_generating_equal_cap_writes",
    "changed_lifetime_and_counter_regression_are_refused",
    "another_valid_revision_starts_a_new_pressure_streak",
    "proposal_revalidates_original_sample_age_even_with_a_fresh_read",
    "retained_charge_above_a_lowered_cap_is_a_valid_observation",
    "fresh_native_usage_cannot_refresh_old_or_foreign_demand_evidence",
    "two_native_reads_cannot_reuse_one_demand_sample",
    "cpu_policy_final_use_installs_only_after_the_consumer_observation",
    "cpu_policy_final_use_refuses_changed_identity_revision_age_and_missing_proposal",
    "cpu_policy_final_use_retries_same_k_d_and_installs_once_with_a_fresh_proposal",
    "cpu_policy_final_use_never_turns_entered_transport_failure_into_non_entry",
    "cpu_policy_consumer_preserves_one_proposal_and_fences_observed_event_loss",
    "cpu_policy_consumer_preparation_event_loss_also_fences_later_admission",
    "cpu_policy_preparation_reads_original_device_and_never_installs_or_allocates_d",
    "cpu_policy_native_recheck_refuses_revision_drift_and_post_io_expiry",
    "original_authority_verifies_grants_without_trusting_the_provider_head",
    "wrong_peer_and_unbounded_timeouts_fail_before_any_request",
    "malformed_or_wrong_binding_responses_fence_the_channel_without_retry",
    "oversized_and_empty_frames_are_rejected_without_reading_a_body",
    "truncated_response_closes_the_channel_and_oversized_binding_writes_nothing",
    "total_deadline_is_not_extended_by_partial_response_progress",
    "concurrent_requests_do_not_interleave_and_complete_denial_can_be_observed",
    "cancelled_waiter_does_not_release_capacity_held_by_the_original_worker",
    "production_owner_request_and_a02_wire_vectors_match",
    "conflict_does_not_query_or_commit_the_previous_request_using_the_same_d",
    "successful_acknowledgement_matches_all_four_shared_history_values",
    "malformed_success_is_a_contradiction_and_lost_transport_reply_remains_unknown",
    "known_request_refusals_cannot_query_an_older_applied_delivery",
    "recovery_observes_original_manager_namespace_without_reinstalling_it",
    "changed_boot_and_inaccessible_history_remain_unavailable",
    "read_usage_correlates_observer_handle_without_consuming_delivery_sequence",
    "read_usage_accepts_boot_origin_and_full_unsigned_observation_range",
    "read_usage_rejects_impossible_single_cpu_snapshots",
    "read_usage_refusal_or_lost_reply_never_becomes_a_snapshot_or_retry",
    "read_usage_rejects_foreign_or_malformed_response_headers",
    "native_usage_requires_an_existing_manager_or_recovery_observe_handle",
    "bootstrap_golden_transfers_two_ordered_cloexec_endpoints_and_correlates_only_registration",
    "duplicate_unknown_wrong_identity_and_oversized_offers_close_received_descriptor",
    "absent_multiple_and_truncated_descriptor_sets_are_rejected_and_closed",
    "datagram_or_named_effect_descriptor_cannot_be_attached",
    "expired_deadline_cannot_receive_an_offer_or_emit_an_ack",
    "independent_recovery_survives_effect_loss_and_filters_late_datagrams",
    "lost_retirement_ack_can_retry_the_exact_datagram_and_cannot_send_effects",
    "inherited_socketpair_preserves_exact_frame_bytes",
    "named_socket_is_not_a_bootstrap_channel",
    "lost_reply_permanently_disables_further_effect_entry",
    "malformed_reply_prefix_closes_stream_without_accepting_a_later_reply",
    "invalid_bound_does_not_write_and_explicit_invalidation_is_permanent",
    "notes_recovered_writer_persists_lost_reply_and_retires_without_replay",
    "actual_reconciler_asks_original_issuer_for_same_k_d_and_does_not_resend_unknown",
)


def digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def write_json(path: Path, value: object) -> None:
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    temporary.replace(path)


class Evidence:
    def __init__(self, checkout: Path, out: Path, seconds: int = 9000):
        self.root = checkout.resolve()
        self.out = out.resolve()
        self.out.mkdir(parents=True, exist_ok=True)
        if self.out.is_relative_to(self.root):
            raise ValueError("evidence must remain outside the checkout")
        self.index = self.out.with_name(self.out.name + "-source-index")
        self.started = time.monotonic()
        self.budget = seconds
        self.summary = {"schema": "rust-consolidation-candidate.v1", "commands": []}
        summary = self.out / "summary.json"
        if summary.is_file():
            self.summary = json.loads(summary.read_text(encoding="utf-8"))

    def git(self, *args: str, index: bool = False) -> bytes:
        env = os.environ.copy()
        env.update({"GIT_OPTIONAL_LOCKS": "0", "GIT_NO_REPLACE_OBJECTS": "1"})
        if index:
            env["GIT_INDEX_FILE"] = str(self.index)
        return subprocess.check_output(
            ["git", "-c", "core.autocrlf=false", *args], cwd=self.root, env=env
        )

    def save(self) -> None:
        write_json(self.out / "summary.json", self.summary)

    def tree(self) -> str:
        self.git("read-tree", "HEAD", index=True)
        self.git("add", "-u", "--", index=True)
        return self.git("write-tree", index=True).decode().strip()

    def snapshot(self, label: str) -> dict:
        tree = self.tree()
        count = total = 0
        manifest = self.out / (label + ".inputs.jsonl.gz")
        with (
            manifest.open("wb") as raw,
            gzip.GzipFile(filename="", fileobj=raw, mode="wb", mtime=0) as output,
        ):
            entries = self.git("ls-files", "--stage", "-z", index=True).split(b"\0")
            for item in entries:
                if not item:
                    continue
                prefix, name = item.split(b"\t", 1)
                mode, expected, stage = prefix.decode().split()
                relative = name.decode("utf-8")
                path = self.root / relative
                if stage != "0" or mode == "160000":
                    raise ValueError(
                        "unmerged index or gitlink cannot qualify tracked bytes"
                    )
                info = path.lstat()
                if stat.S_ISLNK(info.st_mode):
                    data = os.fsencode(os.readlink(path))
                    raw_hash = hashlib.sha256(data).hexdigest()
                    blob = hashlib.sha1(
                        b"blob " + str(len(data)).encode() + b"\0" + data
                    ).hexdigest()
                    size = len(data)
                else:
                    if not stat.S_ISREG(
                        info.st_mode
                    ) or not path.resolve().is_relative_to(self.root):
                        raise ValueError(
                            "tracked input is not an in-checkout regular file: "
                            + relative
                        )
                    size = info.st_size
                    sha = hashlib.sha256()
                    git_hash = hashlib.sha1(b"blob " + str(size).encode() + b"\0")
                    with path.open("rb") as source:
                        for chunk in iter(lambda: source.read(1024 * 1024), b""):
                            sha.update(chunk)
                            git_hash.update(chunk)
                    raw_hash, blob = sha.hexdigest(), git_hash.hexdigest()
                if blob != expected:
                    raise ValueError(
                        "tracked raw bytes differ from candidate Git blob: " + relative
                    )
                output.write(
                    (
                        json.dumps(
                            {
                                "path": relative,
                                "mode": mode,
                                "bytes": size,
                                "git_blob": blob,
                                "sha256": raw_hash,
                            },
                            sort_keys=True,
                        )
                        + "\n"
                    ).encode()
                )
                count += 1
                total += size
        untracked = [
            os.fsdecode(p)
            for p in self.git("ls-files", "--others", "--exclude-standard", "-z").split(
                b"\0"
            )
            if p
        ]
        record = {
            "head": self.git("rev-parse", "HEAD").decode().strip(),
            "head_tree": self.git("rev-parse", "HEAD^{tree}").decode().strip(),
            "worktree_tree": tree,
            "tracked_files": count,
            "tracked_bytes": total,
            "inputs_file": manifest.name,
            "inputs_sha256": digest(manifest),
            "untracked_nonignored": untracked,
        }
        write_json(self.out / (label + ".source.json"), record)
        return record

    def run(
        self,
        label: str,
        command: list[str],
        *,
        cwd: Path | None = None,
        seconds: int = 1800,
        env_extra: dict | None = None,
        mutates: bool = False,
    ) -> int:
        before = self.tree()
        remaining = int(self.budget - (time.monotonic() - self.started))
        record = {
            "label": label,
            "argv": command,
            "cwd": str(cwd or self.root),
            "before_tree": before,
            "started_unix_ns": time.time_ns(),
        }
        if remaining <= 30:
            record.update(
                {"exit_code": None, "not_run": "overall evidence budget exhausted"}
            )
            self.summary["commands"].append(record)
            self.save()
            return 124
        timeout = min(seconds, remaining - 15)
        env = os.environ.copy()
        env.update(env_extra or {})
        stdout = self.out / (label + ".stdout.log")
        stderr = self.out / (label + ".stderr.log")
        print("START", label, flush=True)
        start = time.monotonic()
        with stdout.open("wb") as out, stderr.open("wb") as err:
            options = {"start_new_session": True} if os.name != "nt" else {}
            process = subprocess.Popen(
                command,
                cwd=cwd or self.root,
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=out,
                stderr=err,
                **options,
            )
            try:
                result = process.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                if os.name == "nt":
                    subprocess.run(
                        ["taskkill", "/PID", str(process.pid), "/T", "/F"],
                        stdout=err,
                        stderr=err,
                        check=False,
                    )
                else:
                    os.killpg(process.pid, signal.SIGTERM)
                    try:
                        process.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        os.killpg(process.pid, signal.SIGKILL)
                process.wait()
                result = 124
                record["timed_out"] = True
        after = self.tree()
        record.update(
            {
                "exit_code": result,
                "wall_seconds": time.monotonic() - start,
                "finished_unix_ns": time.time_ns(),
                "after_tree": after,
                "stdout": stdout.name,
                "stdout_sha256": digest(stdout),
                "stderr": stderr.name,
                "stderr_sha256": digest(stderr),
            }
        )
        (self.out / (label + ".diff.patch")).write_bytes(
            self.git("diff", "--binary", before, after, "--")
        )
        record["process_exit_code"] = result
        if not mutates and before != after:
            record["input_mutation"] = True
            result = 125
        record["exit_code"] = result
        self.summary["commands"].append(record)
        self.save()
        print("END", label, "exit", result, flush=True)
        return result

    def export(self) -> dict:
        current = self.snapshot("final")
        head = current["head"]
        tree = current["worktree_tree"]
        patch = self.out / "candidate.patch"
        patch.write_bytes(self.git("diff", "--binary", head, tree, "--"))
        files = []
        for path in self.git("diff", "--name-only", "-z", head, tree, "--").split(
            b"\0"
        ):
            if not path:
                continue
            relative = path.decode("utf-8")
            target = self.root / relative
            entry = {"path": relative, "deleted": not target.exists()}
            if target.is_file() and not target.is_symlink():
                content = target.read_bytes()
                entry.update(
                    {
                        "bytes": len(content),
                        "sha256": hashlib.sha256(content).hexdigest(),
                        "content": content.decode("utf-8"),
                    }
                )
            files.append(entry)
        write_json(self.out / "candidate-files.json", files)
        result = {
            "checkout_head": head,
            "candidate_tree": tree,
            "patch": patch.name,
            "patch_sha256": digest(patch),
            "files": "candidate-files.json",
            "files_sha256": digest(self.out / "candidate-files.json"),
            "tracked_inputs_sha256": current["inputs_sha256"],
            "changes_require_review": bool(files),
            "final_source": current,
        }
        write_json(self.out / "candidate-export.json", result)
        self.summary["export"] = result
        self.save()
        return result


def identity(evidence: Evidence, expected_source: str, format_base: str) -> None:
    for value in (expected_source, format_base, os.environ.get("GITHUB_SHA", "")):
        if not re.fullmatch(r"[0-9a-f]{40}", value):
            raise ValueError("source identities must be full commit SHA-1 values")
    head = evidence.git("rev-parse", "HEAD").decode().strip()
    if head != os.environ["GITHUB_SHA"]:
        raise ValueError("checkout HEAD differs from the workflow event")
    if (
        os.environ.get("GITHUB_REF")
        != "refs/heads/integration/rust-next-reviewed-five-5ad999"
    ):
        raise ValueError(
            "this workflow is restricted to the ordinary integration branch"
        )
    evidence.git("cat-file", "-e", expected_source + "^{commit}")
    evidence.git("cat-file", "-e", format_base + "^{commit}")
    changed = {
        os.fsdecode(p)
        for p in evidence.git(
            "diff", "--name-only", "-z", expected_source, head, "--"
        ).split(b"\0")
        if p
    }
    if not changed.issubset(TOOL_PATHS):
        raise ValueError(
            "workflow commit has unexpected product changes: "
            + repr(sorted(changed - TOOL_PATHS))
        )
    evidence.git("diff", "--cached", "--exit-code", "--")
    evidence.summary.update(
        {
            "checkout_head": head,
            "expected_product_source": expected_source,
            "format_base": format_base,
            "current_runner_sha256": digest(Path(__file__)),
            "platform": sys.platform,
            "machine": os.environ.get("RUNNER_ARCH"),
            "run_id": os.environ.get("GITHUB_RUN_ID"),
            "run_attempt": os.environ.get("GITHUB_RUN_ATTEMPT"),
            "controls": {
                name: os.environ.get(name)
                for name in (
                    "CARGO_BUILD_JOBS",
                    "CARGO_INCREMENTAL",
                    "CARGO_PROFILE_DEV_DEBUG",
                    "CARGO_PROFILE_TEST_DEBUG",
                    "CARGO_TARGET_DIR",
                )
            },
            "requested_no_test_relaxation": True,
        }
    )
    evidence.summary.setdefault("initial_runner_sha256", digest(Path(__file__)))
    evidence.save()


def junit(evidence: Evidence, label: str, required: tuple[str, ...]) -> dict:
    source = evidence.root / "codex-rs/target/nextest/local/junit.xml"
    target = evidence.out / (label + ".junit.xml")
    if not source.is_file():
        raise ValueError(label + " did not produce original JUnit")
    shutil.copyfile(source, target)
    root = ET.parse(target).getroot()
    cases = []
    for case in root.iter("testcase"):
        skipped = case.find("skipped") is not None
        failed = case.find("failure") is not None or case.find("error") is not None
        cases.append(
            {
                "name": case.get("name"),
                "classname": case.get("classname"),
                "time": case.get("time"),
                "skipped": skipped,
                "failed": failed,
                "retry_nodes": sum(
                    len(case.findall(tag))
                    for tag in (
                        "rerunFailure",
                        "rerunError",
                        "flakyFailure",
                        "flakyError",
                    )
                ),
            }
        )
    passed = [item for item in cases if not item["skipped"] and not item["failed"]]
    missing = [
        name
        for name in required
        if not any((item["name"] or "").endswith(name) for item in passed)
    ]
    command = next(
        row for row in reversed(evidence.summary["commands"]) if row["label"] == label
    )
    if (
        not command["started_unix_ns"]
        <= source.stat().st_mtime_ns
        <= command["finished_unix_ns"]
    ):
        raise ValueError(label + " JUnit timestamp is not from this command")
    record = {
        "file": target.name,
        "sha256": digest(target),
        "cases": cases,
        "passed": len(passed),
        "failed": sum(item["failed"] for item in cases),
        "skipped": sum(item["skipped"] for item in cases),
        "missing_required_passes": missing,
        "run_id": root.get("uuid"),
        "valid_pass": bool(passed)
        and not missing
        and not any(item["failed"] for item in cases)
        and command["exit_code"] == 0,
    }
    evidence.summary.setdefault("junit", {})[label] = record
    evidence.save()
    return record


def native_test(
    evidence: Evidence,
    label: str,
    package: str,
    expression: str | None = None,
    required: tuple[str, ...] = (),
    extra_env: dict | None = None,
) -> bool:
    old = evidence.root / "codex-rs/target/nextest/local/junit.xml"
    if old.exists():
        old.unlink()
    command = [
        "just",
        "test",
        "-p",
        package,
        "--lib",
        "--locked",
        "--test-threads",
        "2",
        "--success-output",
        "final",
    ]
    if expression:
        command.extend(["-E", expression])
    status = evidence.run(label, command, seconds=1800, env_extra=extra_env)
    try:
        receipt = junit(evidence, label, required)
    except (OSError, ValueError, ET.ParseError) as error:
        evidence.summary.setdefault("junit", {})[label] = {
            "valid_pass": False,
            "error": str(error),
        }
        evidence.save()
        return False
    return status == 0 and receipt["valid_pass"]


def codex_executable(
    evidence: Evidence,
    *,
    package_name: str = "codex-cli",
    manifest_relative: str = "codex-rs/cli/Cargo.toml",
    label: str = "build_required_codex",
    target_name: str = "codex",
) -> dict:
    metadata = json.loads(
        (evidence.out / "cargo_metadata_locked.stdout.log").read_text(encoding="utf-8")
    )
    packages = [
        p
        for p in metadata["packages"]
        if p["name"] == package_name
        and Path(p["manifest_path"]).resolve() == evidence.root / manifest_relative
    ]
    if len(packages) != 1:
        raise ValueError(
            "metadata did not identify the actual workspace executable package"
        )
    found = []
    for line in (
        (evidence.out / (label + ".stdout.log"))
        .read_text(encoding="utf-8")
        .splitlines()
    ):
        try:
            value = json.loads(line)
        except json.JSONDecodeError:
            continue
        if (
            value.get("reason") == "compiler-artifact"
            and value.get("package_id") == packages[0]["id"]
        ):
            if value.get("target", {}).get("name") == target_name and value.get(
                "executable"
            ):
                found.append(Path(value["executable"]).resolve())
    if len(set(found)) != 1:
        raise ValueError(
            "actual source-built executable artifact is missing or ambiguous"
        )
    executable = found[0]
    target = Path(metadata["target_directory"]).resolve()
    if not executable.is_relative_to(target):
        raise ValueError(
            "executable output escaped the declared Cargo target directory"
        )
    with executable.open("rb") as source:
        if source.read(4) != b"\x7fELF":
            raise ValueError("Linux source-built artifact is not an ELF executable")
    return {
        "path": str(executable),
        "sha256": digest(executable),
        "bytes": executable.stat().st_size,
        "package_id": packages[0]["id"],
        "target_name": target_name,
        "source_tree": evidence.tree(),
    }


def ui_presentation_test(evidence):
    manifest = evidence.root / "apps/hepta-control-ui/rust/Cargo.toml"
    config = manifest.parent / ".config/nextest.toml"
    before_config = digest(config)
    command = [
        "just",
        "test",
        "--manifest-path",
        str(manifest),
        "-p",
        "hepta-robrix-ui",
        "--no-default-features",
        "--lib",
        "--locked",
        "--test-threads",
        "2",
        "--success-output",
        "final",
        "-E",
        "test(presentation::tests)",
    ]
    result = evidence.run("ui_presentation", command, seconds=1800)
    record = next(
        row
        for row in reversed(evidence.summary["commands"])
        if row["label"] == "ui_presentation"
    )
    if record.get("not_run"):
        return False
    output = (evidence.out / record["stdout"]).read_text(errors="replace") + (
        evidence.out / record["stderr"]
    ).read_text(errors="replace")
    required = "explicit_tab_selection_closes_navigation_only_after_an_accepted_action"
    required_pass = any(
        re.search(r"^\s*PASS\s+\[[^]]+\].*" + required + r"$", line)
        for line in output.splitlines()
    )
    summaries = [line for line in output.splitlines() if "Summary [" in line]
    counts = [re.search(r"(\d+) tests run: (\d+) passed", line) for line in summaries]
    all_passed = any(
        match and int(match[1]) > 0 and match[1] == match[2] for match in counts
    )
    valid = (
        result == 0 and required_pass and all_passed and digest(config) == before_config
    )
    evidence.summary["ui_presentation"] = {
        "source_config": str(config.relative_to(evidence.root)),
        "source_config_sha256": before_config,
        "features": "no-default-features; presentation data layer",
        "required_case": required,
        "required_pass_observed": required_pass,
        "summary_lines": summaries,
        "valid_pass": valid,
        "evidence_format": "original nextest console log; workspace config emits no JUnit",
    }
    evidence.save()
    return valid


def native_worker_memory_test(evidence):
    windows_host = sys.platform == "win32"
    label = (
        "native_worker_memory_windows" if windows_host else "native_worker_memory_linux"
    )
    required = [
        "test_worker_import_does_not_require_the_unix_resource_module",
        "test_current_process_peak_measurement_is_positive_bytes",
        "test_failed_windows_measurement_preserves_the_os_error"
        if windows_host
        else "test_unix_resource_units_are_preserved",
    ]
    result = evidence.run(
        label,
        [
            sys.executable,
            "-m",
            "unittest",
            "discover",
            "-s",
            "scripts",
            "-p",
            "test_memory_cell_native_worker.py",
            "-v",
        ],
        seconds=120,
    )
    command = next(
        row for row in reversed(evidence.summary["commands"]) if row["label"] == label
    )
    if command.get("not_run"):
        return False
    output = (evidence.out / command["stdout"]).read_text(errors="replace") + (
        evidence.out / command["stderr"]
    ).read_text(errors="replace")
    lines = output.splitlines()
    passes = {
        name: any(
            re.fullmatch(re.escape(name) + r" \([^)]*\) \.\.\. ok", line)
            for line in lines
        )
        for name in required
    }
    summary = [
        line
        for line in lines
        if line.startswith("Ran ") or line.startswith("OK") or line.startswith("FAILED")
    ]
    counts = [re.match(r"Ran (\d+) tests? in ", line) for line in lines]
    ran = max((int(match[1]) for match in counts if match), default=0)
    valid = result == 0 and ran == 4 and all(passes.values())
    evidence.summary[label] = {
        "platform": sys.platform,
        "run_count": ran,
        "required_passes": passes,
        "skip_lines": [line for line in lines if " ... skipped " in line],
        "summary_lines": summary,
        "valid_pass": valid,
        "evidence_format": "original verbose unittest log with required native cases",
    }
    evidence.save()
    return valid


def linux(evidence: Evidence, expected_source: str, format_base: str) -> bool:
    identity(evidence, expected_source, format_base)
    before = evidence.snapshot("before")
    evidence.summary["before"] = before
    nextest_config = evidence.root / "codex-rs/.config/nextest.toml"
    nextest_digest = digest(nextest_config)
    ui_nextest_config = (
        evidence.root / "apps/hepta-control-ui/rust/.config/nextest.toml"
    )
    ui_nextest_digest = digest(ui_nextest_config)
    evidence.summary["original_ui_nextest_config_sha256"] = ui_nextest_digest
    evidence.summary["original_nextest_config_sha256"] = nextest_digest
    if before["worktree_tree"] != before["head_tree"] or before["untracked_nonignored"]:
        raise ValueError("candidate checkout is not initially clean")
    evidence.save()
    cargo = evidence.root / "codex-rs"
    success = True
    phases = (
        ("versions_rust", ["rustc", "-Vv"], cargo, 60, False),
        ("versions_nextest", ["cargo", "nextest", "--version"], cargo, 60, False),
        ("versions_deny", ["cargo", "deny", "--version"], cargo, 60, False),
        ("format_initial", ["just", "fmt", "--all"], evidence.root, 600, True),
        (
            "cargo_metadata_generate",
            ["cargo", "metadata", "--format-version=1"],
            cargo,
            900,
            True,
        ),
        (
            "cargo_metadata_locked",
            ["cargo", "metadata", "--format-version=1", "--locked"],
            cargo,
            900,
            False,
        ),
        (
            "cargo_deny",
            [
                "cargo",
                "deny",
                "--log-level",
                "warn",
                "--manifest-path",
                "./codex-rs/Cargo.toml",
                "--all-features",
                "check",
            ],
            evidence.root,
            1800,
            False,
        ),
        ("bazel_lock_update", ["just", "bazel-lock-update"], evidence.root, 1800, True),
        (
            "clippy_fix",
            [
                "just",
                "fix",
                *[arg for package in PACKAGES for arg in ("-p", package)],
                "--locked",
            ],
            evidence.root,
            3000,
            True,
        ),
        (
            "ui_clippy_fix",
            [
                "just",
                "fix",
                "--manifest-path",
                str(evidence.root / "apps/hepta-control-ui/rust/Cargo.toml"),
                "--no-default-features",
                "-p",
                "hepta-robrix-ui",
                "--lib",
                "--locked",
            ],
            evidence.root,
            1800,
            True,
        ),
        ("format_final", ["just", "fmt", "--all"], evidence.root, 600, True),
        ("format_check", ["just", "fmt-check"], evidence.root, 600, False),
        ("bazel_lock_check", ["just", "bazel-lock-check"], evidence.root, 900, False),
    )
    for label, command, cwd, seconds, mutates in phases:
        success = (
            evidence.run(
                label,
                command,
                cwd=cwd,
                seconds=seconds,
                mutates=mutates,
                env_extra={"CARGO_NET_GIT_FETCH_WITH_CLI": "false"}
                if label == "cargo_deny"
                else None,
            )
            == 0
        ) and success
    if (
        digest(nextest_config) != nextest_digest
        or digest(ui_nextest_config) != ui_nextest_digest
    ):
        raise ValueError("the original nextest retry/timeout configuration changed")
    prepared = evidence.snapshot("pre_native")
    evidence.summary["pre_native"] = prepared
    evidence.save()
    success = (
        native_test(
            evidence, "native24_neuron", PACKAGES[1], "test(hcsn_native24_cyclic)"
        )
        and success
    )
    success = (
        native_test(
            evidence,
            "ope_eval",
            PACKAGES[2],
            required=(
                "maximum_ess_requires_equal_original_propensity_ratios",
                "maximum_depth_ess_requires_equal_original_ratios_at_every_depth",
            ),
        )
        and success
    )
    success = (
        native_test(
            evidence,
            "uds_linux",
            PACKAGES[3],
            required=(
                "regular_file_path_is_not_stale_socket_path",
                "bound_listener_path_is_stale_socket_path",
                "stopped_listener_path_can_be_cleaned_and_rebound",
            ),
        )
        and success
    )
    success = (
        native_test(
            evidence,
            "learning_artifacts_drain",
            "codex-hepta-learning-artifacts",
            "test(owner_service_drain_) | test(owner_service_durable_drain_) | test(owner_service_invalid_durable_drain_)",
            required=(
                "owner_service_durable_drain_survives_reopen_and_exact_retry",
                "owner_service_invalid_durable_drain_does_not_acknowledge_or_reopen",
                "owner_service_drain_recovers_unpublished_staging_only_after_taking_the_writer_fence",
                "owner_service_drain_finishes_only_its_complete_installed_staging_link_on_reopen",
                "owner_service_drain_preserves_foreign_staging_content_on_live_and_cold_refusal",
                "owner_service_drain_preserves_invalid_final_content_before_staging_cleanup",
                "owner_service_drain_refuses_a_staging_directory_without_removing_it",
                "owner_service_drain_refuses_a_staging_symlink_without_touching_its_target",
                "owner_service_drain_refuses_a_foreign_staging_hardlink_without_unlinking_it",
            ),
        )
        and success
    )
    for scope in INFER_SCOPES:
        success = (
            native_test(
                evidence,
                scope["label"],
                scope["package"],
                scope["expression"],
                scope["required"],
            )
            and success
        )
    success = ui_presentation_test(evidence) and success
    success = native_worker_memory_test(evidence) and success
    research = evidence.run(
        "build_granite_shadow",
        [
            "cargo",
            "build",
            "--locked",
            "-p",
            "codex-hepta-infer-worker-host",
            "--bin",
            "hepta-granite-v3-shadow",
            "--message-format=json-render-diagnostics",
        ],
        cwd=cargo,
        seconds=1800,
    )
    if research == 0:
        evidence.summary["research_binary"] = codex_executable(
            evidence,
            package_name="codex-hepta-infer-worker-host",
            manifest_relative="codex-rs/hepta-infer-worker-host/Cargo.toml",
            label="build_granite_shadow",
            target_name="hepta-granite-v3-shadow",
        )
        evidence.summary["research_binary_executed"] = False
        evidence.save()
    else:
        success = False
    build = evidence.run(
        "build_required_codex",
        [
            "cargo",
            "build",
            "--locked",
            "-p",
            "codex-cli",
            "--bin",
            "codex",
            "--message-format=json-render-diagnostics",
        ],
        cwd=cargo,
        seconds=3600,
    )
    runtime_env = None
    if build == 0:
        binary = codex_executable(evidence)
        evidence.summary["required_runtime_binary"] = binary
        evidence.save()
        runtime_env = {
            "CARGO_BIN_EXE_codex": binary["path"],
            "HEPTA_COGNITIVE_TEST_CODEX_EXE": binary["path"],
        }
        success = (
            native_test(
                evidence,
                "native24_agentd",
                PACKAGES[0],
                "test(native24)",
                (
                    "native24_research_cold_load_and_real_memory_revocation_destroy_the_resident",
                    "native24_research_scope_payload_and_signed_selection_fail_closed",
                    "native24_research_bootstrap_rejects_wrong_scope_and_workspace",
                    "native24_unpublished_input_is_bounded_and_missing_authority_never_returns_a_model",
                ),
                runtime_env,
            )
            and success
        )
        success = (
            native_test(
                evidence,
                "agentd_infer_ordinary",
                PACKAGES[0],
                AGENTD_INFER_EXPRESSION,
                AGENTD_INFER_REQUIRED,
                runtime_env,
            )
            and success
        )
    else:
        success = False
        evidence.summary["native24_not_run"] = (
            "required source-built Codex CLI did not complete"
        )
        evidence.summary["agentd_infer_not_run"] = (
            "required source-built Codex CLI did not complete"
        )
    after = evidence.snapshot("post_native")
    stable = (
        prepared["worktree_tree"] == after["worktree_tree"]
        and prepared["inputs_sha256"] == after["inputs_sha256"]
    )
    if runtime_env:
        binary = evidence.summary["required_runtime_binary"]
        stable = stable and digest(Path(binary["path"])) == binary["sha256"]
    if "research_binary" in evidence.summary:
        binary = evidence.summary["research_binary"]
        stable = stable and digest(Path(binary["path"])) == binary["sha256"]
    evidence.summary.update(
        {
            "post_native": after,
            "native_inputs_unchanged": stable,
            "all_requested_commands_passed": success and stable,
            "native_tested_tree": prepared["worktree_tree"],
        }
    )
    evidence.save()
    return success and stable


def windows(
    evidence: Evidence, expected_source: str, format_base: str, candidate: Path
) -> bool:
    identity(evidence, expected_source, format_base)
    before = evidence.snapshot("before")
    if before["worktree_tree"] != before["head_tree"] or before["untracked_nonignored"]:
        raise ValueError("Windows checkout is not initially clean")
    exported = json.loads(
        (candidate / "candidate-export.json").read_text(encoding="utf-8")
    )
    patch = candidate / "candidate.patch"
    if (
        exported["checkout_head"] != before["head"]
        or digest(patch) != exported["patch_sha256"]
    ):
        raise ValueError("candidate artifact is not bound to this checkout")
    if patch.stat().st_size:
        evidence.git("apply", "--check", str(patch))
        evidence.git("apply", "--binary", str(patch))
    if evidence.tree() != exported["candidate_tree"]:
        raise ValueError("Windows candidate tree differs from Linux artifact")
    prepared = evidence.snapshot("pre_native")
    evidence.summary.update(
        {
            "before": before,
            "pre_native": prepared,
            "linux_candidate_tree": exported["candidate_tree"],
        }
    )
    evidence.save()
    success = native_test(
        evidence,
        "uds_windows",
        "codex-uds",
        required=(
            "regular_file_path_is_not_stale_socket_path",
            "bound_listener_path_is_stale_socket_path",
            "stopped_listener_path_can_be_cleaned_and_rebound",
        ),
    )
    success = native_worker_memory_test(evidence) and success
    after = evidence.snapshot("post_native")
    stable = (
        prepared["worktree_tree"] == after["worktree_tree"]
        and prepared["inputs_sha256"] == after["inputs_sha256"]
    )
    evidence.summary.update(
        {
            "post_native": after,
            "native_inputs_unchanged": stable,
            "all_requested_commands_passed": success and stable,
            "native_tested_tree": prepared["worktree_tree"],
        }
    )
    evidence.save()
    return success and stable


def finalize(evidence: Evidence, expected_source: str, format_base: str) -> None:
    identity(evidence, expected_source, format_base)
    exported = evidence.export()
    evidence.summary["export_matches_tested_tree"] = exported[
        "candidate_tree"
    ] == evidence.summary.get("native_tested_tree")
    evidence.summary["qualification_complete"] = bool(
        evidence.summary.get("all_requested_commands_passed")
        and evidence.summary["export_matches_tested_tree"]
        and not exported["final_source"]["untracked_nonignored"]
    )
    evidence.summary["partial_files_are_not_an_atomic_global_snapshot"] = True
    evidence.save()
    entries = [
        {
            "path": str(p.relative_to(evidence.out)),
            "bytes": p.stat().st_size,
            "sha256": digest(p),
        }
        for p in sorted(evidence.out.rglob("*"))
        if p.is_file() and p.name != "OUTPUT_SHA256.json"
    ]
    write_json(evidence.out / "OUTPUT_SHA256.json", entries)
    if os.environ.get("GITHUB_OUTPUT"):
        with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as output:
            output.write("candidate_ready=true\n")
            output.write("candidate_tree=" + exported["candidate_tree"] + "\n")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("linux", "windows", "finalize"))
    parser.add_argument("--checkout", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--expected-source", required=True)
    parser.add_argument("--format-base", required=True)
    parser.add_argument("--candidate", type=Path)
    args = parser.parse_args()
    evidence = Evidence(
        args.checkout, args.out, seconds=9000 if args.mode == "linux" else 2400
    )
    try:
        if args.mode == "finalize":
            finalize(evidence, args.expected_source, args.format_base)
            return 0
        if args.mode == "linux":
            result = linux(evidence, args.expected_source, args.format_base)
        else:
            if args.candidate is None:
                raise ValueError("Windows needs the Linux candidate artifact")
            result = windows(
                evidence, args.expected_source, args.format_base, args.candidate
            )
        return 0 if result else 1
    except Exception as error:
        evidence.summary["runner_error"] = {
            "type": type(error).__name__,
            "message": str(error),
        }
        evidence.summary["all_requested_commands_passed"] = False
        evidence.save()
        print(
            "Candidate evidence incomplete:",
            type(error).__name__,
            str(error),
            file=sys.stderr,
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
