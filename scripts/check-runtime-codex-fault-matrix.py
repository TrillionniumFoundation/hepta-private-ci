#!/usr/bin/env python3
"""Validate the source fault contract, without claiming fault execution."""

from __future__ import annotations

import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
MATRIX = ROOT / "docs/modules/runtime.codex/FAULT_INJECTION_MATRIX.json"
ID_PATTERN = re.compile(r"RCX-FI-[0-9]{3}\Z")
REQUIRED_BOUNDARIES = {
    "before_local_reservation_append",
    "after_local_reservation_fsync",
    "before_and_after_local_dispatch_fsync",
    "owner_bound_dispatch_request_or_ack_loss",
    "after_owner_dispatched_before_effect_entry",
    "after_abort_pending_fsync_before_owner_abort",
    "owner_abort_request_or_ack_loss",
    "after_owner_abort_before_local_confirm",
    "final_use_token_entry",
    "app_server_socket_write_and_turn_start_ack",
    "after_turn_started_before_native_started_fsync",
    "cancel_intent_append_and_interrupt_ack",
    "terminal_observation_append_and_owner_terminal_ack",
    "thread_unsubscribe_and_client_shutdown",
    "ephemeral_history_unavailable_after_process_loss",
}
REQUIRED_FIELDS = {
    "id",
    "boundary",
    "owner",
    "fault",
    "expectedLocalState",
    "expectedOwnerState",
    "recovery",
    "forbidden",
    "repositoryEvidence",
    "targetHostRequired",
}


def fail(message: str) -> None:
    raise ValueError(message)


EXPECTED_BOUNDARIES = {
    "RCX-FI-001": "before_local_reservation_append",
    "RCX-FI-002": "after_local_reservation_fsync",
    "RCX-FI-003": "before_and_after_local_dispatch_fsync",
    "RCX-FI-004": "owner_bound_dispatch_request_or_ack_loss",
    "RCX-FI-005": "after_owner_dispatched_before_effect_entry",
    "RCX-FI-006": "after_abort_pending_fsync_before_owner_abort",
    "RCX-FI-007": "owner_abort_request_or_ack_loss",
    "RCX-FI-008": "after_owner_abort_before_local_confirm",
    "RCX-FI-009": "final_use_token_entry",
    "RCX-FI-010": "app_server_socket_write_and_turn_start_ack",
    "RCX-FI-011": "after_turn_started_before_native_started_fsync",
    "RCX-FI-012": "cancel_intent_append_and_interrupt_ack",
    "RCX-FI-013": "terminal_observation_append_and_owner_terminal_ack",
    "RCX-FI-014": "thread_unsubscribe_and_client_shutdown",
    "RCX-FI-015": "ephemeral_history_unavailable_after_process_loss",
}
REQUIRED_FORBIDDEN = {
    "RCX-FI-001": ["claim_dispatch", "consume_capacity_twice"],
    "RCX-FI-002": ["new_operation_id_to_bypass_capacity"],
    "RCX-FI-003": ["blind_turn_start", "declare_unsent_after_process_loss"],
    "RCX-FI-004": ["unbound_idempotent_ack_as_send_permit", "changed_owner_binding"],
    "RCX-FI-005": [
        "provider_terminal_observed",
        "turn_start",
        "capacity_release_before_owner_ack",
    ],
    "RCX-FI-006": ["thread_read_as_abort_proof", "turn_start"],
    "RCX-FI-007": ["changed_reason", "changed_owner_lineage", "changed_binding"],
    "RCX-FI-008": ["send", "invent_terminal_output"],
    "RCX-FI-009": ["refund_after_entry", "unsigned_fallback"],
    "RCX-FI-010": ["new_turn_start", "infer_not_applied"],
    "RCX-FI-011": ["pre_effect_abort", "duplicate_turn"],
    "RCX-FI-012": ["release_on_interrupt_ack", "late_success_upgrade"],
    "RCX-FI-013": ["different_terminal_phase", "missing_correlation_success"],
    "RCX-FI-014": ["rewrite_terminality", "silent_orphan_drop"],
    "RCX-FI-015": ["timeout_release", "manual_success", "changed_operation_id_replay"],
}
REAL_PROVIDER_IDS = set(
    ["RCX-FI-010", "RCX-FI-011", "RCX-FI-012", "RCX-FI-013", "RCX-FI-015"]
)


def validate_matrix(value: object, root: pathlib.Path) -> dict[str, object]:
    if not isinstance(value, dict):
        fail("fault matrix must be an object")
    if set(value) != {
        "schema",
        "schemaVersion",
        "module",
        "claimBoundary",
        "boundaries",
    }:
        fail("fault matrix top-level fields changed")
    if value.get("schema") != "hepta.runtime-codex.fault-injection-matrix.v2":
        fail("unexpected fault matrix schema")
    if type(value.get("schemaVersion")) is not int or value["schemaVersion"] != 2:
        fail("fault matrix version mismatch")
    if value.get("module") != "runtime.codex":
        fail("fault matrix module mismatch")
    claim = value.get("claimBoundary")
    expected_claims = {
        "repositoryTestsAreSourceEvidence",
        "targetHostKillEvidenceRequired",
        "realProviderEvidenceRequired",
    }
    if not isinstance(claim, dict) or set(claim) != expected_claims:
        fail("fault matrix claim boundary changed")
    if any(flag is not True for flag in claim.values()):
        fail("fault matrix claim boundary must remain fail-closed")

    boundaries = value.get("boundaries")
    if not isinstance(boundaries, list) or len(boundaries) != 15:
        fail("fault matrix must retain exactly the fifteen original boundaries")
    ids: set[str] = set()
    names: set[str] = set()
    root = root.resolve()
    for index, entry in enumerate(boundaries):
        if not isinstance(entry, dict):
            fail(f"boundary {index} is not an object")
        missing = REQUIRED_FIELDS - entry.keys()
        unknown = entry.keys() - (REQUIRED_FIELDS | {"realProviderRequired"})
        if missing or unknown:
            fail(
                f"boundary {index} missing={sorted(missing)} unknown={sorted(unknown)}"
            )
        identifier = entry["id"]
        name = entry["boundary"]
        if not isinstance(identifier, str) or not ID_PATTERN.fullmatch(identifier):
            fail(f"invalid boundary id at index {index}")
        if not isinstance(name, str) or EXPECTED_BOUNDARIES.get(identifier) != name:
            fail(f"fault boundary identity changed: {identifier}")
        if identifier in ids or name in names:
            fail(f"duplicate fault boundary identity: {identifier}/{name}")
        ids.add(identifier)
        names.add(name)
        for field in (
            "boundary",
            "owner",
            "fault",
            "expectedLocalState",
            "expectedOwnerState",
            "recovery",
        ):
            text = entry[field]
            if not isinstance(text, str) or not text.strip() or len(text) > 512:
                fail(f"invalid {field} for {identifier}")
        forbidden = entry["forbidden"]
        evidence = entry["repositoryEvidence"]
        for field, items in (
            ("forbidden", forbidden),
            ("repositoryEvidence", evidence),
        ):
            if (
                not isinstance(items, list)
                or not items
                or not all(isinstance(item, str) and item.strip() for item in items)
            ):
                fail(f"invalid {field} for {identifier}")
        if not set(REQUIRED_FORBIDDEN[identifier]).issubset(forbidden):
            fail(f"fault matrix omitted forbidden outcomes for {identifier}")
        for relative in evidence:
            path = pathlib.PurePosixPath(relative)
            if (
                path.is_absolute()
                or path.as_posix() != relative
                or ".." in path.parts
                or "\\" in relative
            ):
                fail(f"invalid repository evidence path {relative} for {identifier}")
            actual = (root / relative).resolve()
            if not actual.is_relative_to(root) or not actual.is_file():
                fail(f"missing repository evidence {relative} for {identifier}")
        if entry["targetHostRequired"] is not True:
            fail(f"{identifier} incorrectly self-certifies target-host evidence")
        if (
            identifier in REAL_PROVIDER_IDS
            and entry.get("realProviderRequired") is not True
        ):
            fail(f"{identifier} omitted its real-provider gate")
        if (
            "realProviderRequired" in entry
            and entry["realProviderRequired"] is not True
        ):
            fail(f"{identifier} has an invalid real-provider gate")

    if ids != set(EXPECTED_BOUNDARIES) or names != REQUIRED_BOUNDARIES:
        fail("fault matrix omitted or added a required identity")
    return {
        "module": "runtime.codex",
        "validatedBoundaries": len(boundaries),
        "schemaValidationOnly": True,
        "runtimeFaultsExecuted": False,
        "targetHostEvidenceRequired": True,
        "realProviderEvidenceRequired": True,
    }


def unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    value: dict[str, object] = {}
    for key, item in pairs:
        if key in value:
            fail(f"duplicate JSON field: {key}")
        value[key] = item
    return value


def main() -> int:
    value = json.loads(
        MATRIX.read_text(encoding="utf-8"), object_pairs_hook=unique_object
    )
    print(json.dumps(validate_matrix(value, ROOT), sort_keys=True))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, json.JSONDecodeError) as error:
        print(f"runtime.codex fault matrix invalid: {error}", file=sys.stderr)
        raise SystemExit(1)
