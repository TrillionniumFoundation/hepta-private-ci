"""Durable worker assignment lifecycle for the Engineering Control Plane.

Assignments are proposals until an authenticated worker is registered, a matching
fenced path lease exists, and a durable claim is committed. Worker-reported success
is never predecessor completion; only a separately signed CI completion receipt can
advance a claim to completed_observed.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
import json
import time

from .control_plane import (
    EngineeringError,
    EngineeringStore,
    MAX_ACTIVE_LEASES,
    WorkEnvelope,
    canonical_json,
    canonical_paths,
    checked_id,
    checked_sha256,
    path_is_within,
    path_sets_overlap,
    semantic_digest,
)
from .evidence import SignatureTrustStore
from .orchestration import CompletionReceipt, _verify_completion

MAX_CLAIM_ATTEMPTS = 3
MAX_HEARTBEAT_TTL_NS = 300 * 1_000_000_000
WORKER_IDENTITY_ISSUER = "engineering_worker_identity"


@dataclass(frozen=True)
class WorkerRegistrationReceipt:
    worker_id: str
    worker_signing_identity: str
    skills: tuple[str, ...]
    capacity_units: int
    allowed_paths: tuple[str, ...]
    issuer: str
    signing_identity: str
    observed_unix_ns: int
    expires_unix_ns: int
    signature: str = ""


@dataclass(frozen=True)
class WorkerHeartbeatReceipt:
    worker_id: str
    worker_signing_identity: str
    claim_id: str
    claim_fence: int
    expected_revision: int
    observed_unix_ns: int
    expires_unix_ns: int
    signature: str = ""


@dataclass(frozen=True)
class WorkerResultReceipt:
    worker_id: str
    worker_signing_identity: str
    claim_id: str
    claim_fence: int
    expected_revision: int
    result_digest: str
    outcome: str
    observed_unix_ns: int
    expires_unix_ns: int
    signature: str = ""


@dataclass(frozen=True)
class WorkerClaim:
    claim_id: str
    generation_id: str
    package_id: str
    worker_id: str
    lease_id: str
    attempt: int
    state: str
    claim_fence: int
    revision: int
    claimed_unix_ns: int
    last_heartbeat_unix_ns: int
    heartbeat_deadline_unix_ns: int
    result_digest: str | None
    failure_class: str | None


@dataclass(frozen=True)
class WorkerCapacityUsage:
    worker_id: str
    capacity_units: int
    reserved_units: int
    available_units: int
    active_claims: int


@dataclass(frozen=True)
class WorkerRecoveryReport:
    observed_unix_ns: int
    heartbeat_expired_claims: tuple[str, ...]
    reconciled_claims: tuple[tuple[str, str, str], ...]
    active_claims: tuple[str, ...]
    awaiting_completion_claims: tuple[str, ...]
    active_capacity_reservations: int


def _now(value: int | None) -> int:
    result = time.time_ns() if value is None else value
    if type(result) is not int or not 0 <= result <= 2**63 - 1:
        raise EngineeringError("invalid_time")
    return result


def _validate_worker_observation(
    receipt: WorkerHeartbeatReceipt | WorkerResultReceipt,
) -> None:
    # Python equality aliases bool/float to integer fences. Authenticate the
    # exact bounded wire scalars before comparing or persisting them.
    for value, label in (
        (receipt.worker_id, "worker_id"),
        (receipt.worker_signing_identity, "worker_signing_identity"),
        (receipt.claim_id, "claim_id"),
    ):
        checked_id(value, label)
    if any(
        type(value) is not int or not 1 <= value <= 2**63 - 1
        for value in (receipt.claim_fence, receipt.expected_revision)
    ):
        raise EngineeringError("invalid_worker_observation_identity")
    if any(
        type(value) is not int or not 0 <= value <= 2**63 - 1
        for value in (receipt.observed_unix_ns, receipt.expires_unix_ns)
    ):
        raise EngineeringError("invalid_time")


def _decode_json(value: object, code: str):
    try:
        raw = value if isinstance(value, str) else bytes(value).decode("utf-8")
        return json.loads(raw)
    except (TypeError, UnicodeDecodeError, json.JSONDecodeError):
        raise EngineeringError(code) from None


def _claim(row) -> WorkerClaim:
    return WorkerClaim(
        str(row["claim_id"]),
        str(row["generation_id"]),
        str(row["package_id"]),
        str(row["worker_id"]),
        str(row["lease_id"]),
        int(row["attempt"]),
        str(row["state"]),
        int(row["claim_fence"]),
        int(row["revision"]),
        int(row["claimed_unix_ns"]),
        int(row["last_heartbeat_unix_ns"]),
        int(row["heartbeat_deadline_unix_ns"]),
        None if row["result_digest"] is None else str(row["result_digest"]),
        None if row["failure_class"] is None else str(row["failure_class"]),
    )


def worker_capacity_usage(
    store: EngineeringStore,
    worker_id: str,
) -> WorkerCapacityUsage:
    checked_id(worker_id, "worker_id")
    registration = store.connection.execute(
        "SELECT capacity_units FROM worker_registrations WHERE worker_id=?",
        (worker_id,),
    ).fetchone()
    if registration is None:
        raise EngineeringError("unknown_worker")
    reservation = store.connection.execute(
        "SELECT COALESCE(SUM(capacity_units),0) AS reserved,COUNT(*) AS claims "
        "FROM worker_capacity_reservations WHERE worker_id=? AND state='active'",
        (worker_id,),
    ).fetchone()
    capacity = int(registration["capacity_units"])
    reserved = int(reservation["reserved"])
    if reserved > capacity:
        raise EngineeringError("worker_capacity_state_oversubscribed")
    return WorkerCapacityUsage(
        worker_id,
        capacity,
        reserved,
        capacity - reserved,
        int(reservation["claims"]),
    )


def _release_capacity_reservation(
    store: EngineeringStore,
    claim_id: str,
    *,
    reason: str,
    now: int,
) -> bool:
    row = store.connection.execute(
        "SELECT state FROM worker_capacity_reservations WHERE claim_id=?",
        (claim_id,),
    ).fetchone()
    if row is None:
        raise EngineeringError("worker_capacity_reservation_missing")
    if str(row["state"]) == "released":
        return False
    if str(row["state"]) != "active":
        raise EngineeringError("worker_capacity_reservation_state_mismatch")
    updated = store.connection.execute(
        "UPDATE worker_capacity_reservations SET state='released',"
        "released_unix_ns=?,release_reason=? WHERE claim_id=? AND state='active'",
        (now, reason, claim_id),
    )
    if updated.rowcount != 1:
        raise EngineeringError("worker_capacity_reservation_race")
    store._append_audit(
        "worker_capacity_released",
        {"claimId": claim_id, "reason": reason},
        now,
    )
    return True


def register_worker(
    store: EngineeringStore,
    receipt: WorkerRegistrationReceipt,
    trust_store: SignatureTrustStore,
    *,
    now_ns: int | None = None,
) -> str:
    if not isinstance(receipt, WorkerRegistrationReceipt):
        raise EngineeringError("worker_registration_required")
    checked_id(receipt.worker_id, "worker_id")
    checked_id(receipt.worker_signing_identity, "worker_signing_identity")
    if receipt.issuer != WORKER_IDENTITY_ISSUER:
        raise EngineeringError("worker_registration_issuer_role")
    if (
        type(receipt.capacity_units) is not int
        or not 1 <= receipt.capacity_units <= 1_000_000
        or not isinstance(receipt.skills, tuple)
        or len(receipt.skills) > 64
        or any(not isinstance(skill, str) for skill in receipt.skills)
        or len(set(receipt.skills)) != len(receipt.skills)
    ):
        raise EngineeringError("invalid_worker_profile")
    for skill in receipt.skills:
        checked_id(skill, "worker_skill")
    paths = canonical_paths(receipt.allowed_paths)
    if not (
        type(receipt.observed_unix_ns) is int
        and type(receipt.expires_unix_ns) is int
        and 0 <= receipt.observed_unix_ns < receipt.expires_unix_ns <= 2**63 - 1
    ):
        raise EngineeringError("worker_registration_stale")
    if not trust_store.verify(
        receipt, receipt.issuer, receipt.signing_identity, receipt.signature
    ):
        raise EngineeringError("worker_registration_signature")
    profile = {
        "workerId": receipt.worker_id,
        "workerSigningIdentity": receipt.worker_signing_identity,
        "skills": tuple(sorted(receipt.skills)),
        "capacityUnits": receipt.capacity_units,
        "allowedPaths": paths,
    }
    digest = semantic_digest(profile)
    with store._transaction():
        now = _now(now_ns)
        if not receipt.observed_unix_ns <= now < receipt.expires_unix_ns:
            raise EngineeringError("worker_registration_stale")
        current = store.connection.execute(
            "SELECT * FROM worker_registrations WHERE worker_id=?",
            (receipt.worker_id,),
        ).fetchone()
        if current is not None:
            if (
                str(current["profile_digest"]) != digest
                or str(current["worker_signing_identity"])
                != receipt.worker_signing_identity
                or int(current["expires_unix_ns"]) != receipt.expires_unix_ns
                or str(current["state"]) != "active"
            ):
                raise EngineeringError("worker_registration_conflict")
            return digest
        store.connection.execute(
            "INSERT INTO worker_registrations VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                receipt.worker_id,
                digest,
                receipt.worker_signing_identity,
                canonical_json(tuple(sorted(receipt.skills))),
                canonical_json(paths),
                receipt.capacity_units,
                receipt.issuer,
                receipt.signing_identity,
                receipt.observed_unix_ns,
                receipt.expires_unix_ns,
                "active",
                1,
                None,
                now,
            ),
        )
        store._append_audit(
            "worker_registered",
            {"workerId": receipt.worker_id, "profileDigest": digest},
            now,
        )
    return digest


def revoke_worker(
    store: EngineeringStore,
    worker_id: str,
    *,
    expected_revision: int,
    now_ns: int | None = None,
) -> None:
    checked_id(worker_id, "worker_id")
    if type(expected_revision) is not int or not 1 <= expected_revision < 2**63 - 1:
        raise EngineeringError("invalid_worker_registration_revision")
    with store._transaction():
        now = _now(now_ns)
        row = store.connection.execute(
            "SELECT state,revision FROM worker_registrations WHERE worker_id=?",
            (worker_id,),
        ).fetchone()
        if row is None:
            raise EngineeringError("unknown_worker")
        if int(row["revision"]) != expected_revision:
            raise EngineeringError("stale_worker_revision")
        if str(row["state"]) != "active":
            raise EngineeringError("worker_not_active")
        store.connection.execute(
            "UPDATE worker_registrations SET state='revoked',revision=?,"
            "recorded_unix_ns=? WHERE worker_id=? AND revision=?",
            (expected_revision + 1, now, worker_id, expected_revision),
        )
        claims = store.connection.execute(
            "SELECT claim_id FROM worker_claims WHERE worker_id=? "
            "AND state IN ('claimed','running') ORDER BY claim_fence",
            (worker_id,),
        ).fetchall()
        store.connection.execute(
            "UPDATE worker_claims SET state='failed',revision=revision+1,"
            "failure_class='worker_revoked',updated_unix_ns=? "
            "WHERE worker_id=? AND state IN ('claimed','running','retryable')",
            (now, worker_id),
        )
        for claim in claims:
            _release_capacity_reservation(
                store,
                str(claim["claim_id"]),
                reason="worker_revoked",
                now=now,
            )
        store._append_audit(
            "worker_revoked",
            {"workerId": worker_id, "revision": expected_revision + 1},
            now,
        )


def _load_plan(store: EngineeringStore, generation_id: str) -> dict[str, object]:
    checked_id(generation_id, "generation_id")
    row = store.connection.execute(
        "SELECT semantic_digest,plan_json FROM orchestration_generations "
        "WHERE generation_id=?",
        (generation_id,),
    ).fetchone()
    if row is None:
        raise EngineeringError("orchestration_generation_unknown")
    plan = _decode_json(row["plan_json"], "orchestration_generation_invalid")
    if not isinstance(plan, dict) or semantic_digest(plan) != str(
        row["semantic_digest"]
    ):
        raise EngineeringError("orchestration_generation_invalid")
    return plan


def claim_assignment(
    store: EngineeringStore,
    generation_id: str,
    package_id: str,
    worker_id: str,
    lease_id: str,
    *,
    heartbeat_ttl_ns: int,
    now_ns: int | None = None,
) -> WorkerClaim:
    checked_id(package_id, "package_id")
    checked_id(worker_id, "worker_id")
    checked_id(lease_id, "lease_id")
    if (
        type(heartbeat_ttl_ns) is not int
        or not 1 <= heartbeat_ttl_ns <= MAX_HEARTBEAT_TTL_NS
    ):
        raise EngineeringError("invalid_heartbeat_ttl")
    with store._transaction():
        now = _now(now_ns)
        plan = _load_plan(store, generation_id)
        assignments = plan.get("assignments")
        packages = plan.get("packages")
        workers = plan.get("workers")
        if not all(
            isinstance(value, list) for value in (assignments, packages, workers)
        ):
            raise EngineeringError("orchestration_generation_invalid")
        assignment = next(
            (
                row
                for row in assignments
                if isinstance(row, dict) and row.get("package_id") == package_id
            ),
            None,
        )
        if assignment is None:
            raise EngineeringError("package_not_assigned")
        if assignment.get("worker_id") != worker_id:
            raise EngineeringError("assignment_worker_mismatch")
        package = next(
            (
                row
                for row in packages
                if isinstance(row, dict) and row.get("package_id") == package_id
            ),
            None,
        )
        plan_worker = next(
            (
                row
                for row in workers
                if isinstance(row, dict) and row.get("worker_id") == worker_id
            ),
            None,
        )
        if package is None or plan_worker is None:
            raise EngineeringError("orchestration_generation_invalid")
        reservation_units = package.get("capacity_units")
        if (
            type(reservation_units) is not int
            or not 1 <= reservation_units <= 1_000_000
        ):
            raise EngineeringError("orchestration_generation_invalid")

        registration = store.connection.execute(
            "SELECT * FROM worker_registrations WHERE worker_id=?",
            (worker_id,),
        ).fetchone()
        if (
            registration is None
            or str(registration["state"]) != "active"
            or int(registration["expires_unix_ns"]) <= now
        ):
            raise EngineeringError("worker_not_active")
        expected_profile = {
            "workerId": worker_id,
            "workerSigningIdentity": str(registration["worker_signing_identity"]),
            "skills": tuple(sorted(plan_worker.get("skills", ()))),
            "capacityUnits": plan_worker.get("capacity_units"),
            "allowedPaths": tuple(plan_worker.get("allowed_paths", ())),
        }
        previous = store.connection.execute(
            "SELECT * FROM worker_claims WHERE generation_id=? AND package_id=? "
            "ORDER BY attempt DESC LIMIT 1",
            (generation_id, package_id),
        ).fetchone()
        if semantic_digest(expected_profile) != str(registration["profile_digest"]):
            # Capacity can be renewed while execution remains reserved. A
            # committed claim's acknowledgement does not allocate new work,
            # so retain that exact result while requiring every other planned
            # profile binding to still match the authenticated registration.
            replay_profile = dict(expected_profile)
            replay_profile["capacityUnits"] = int(registration["capacity_units"])
            if (
                previous is None
                or str(previous["worker_id"]) != worker_id
                or str(previous["lease_id"]) != lease_id
                or str(previous["state"])
                not in {"claimed", "running", "result_submitted", "completed_observed"}
                or semantic_digest(replay_profile)
                != str(registration["profile_digest"])
            ):
                raise EngineeringError("worker_profile_drift")
            worker_capacity_usage(store, worker_id)

        generation = store.connection.execute(
            "SELECT envelope_id FROM assignment_generations WHERE generation_id=?",
            (generation_id,),
        ).fetchone()
        if generation is None:
            raise EngineeringError("assignment_generation_unknown")
        envelope = store._get_envelope(str(generation["envelope_id"]), now)
        lease = store.connection.execute(
            "SELECT * FROM path_leases WHERE lease_id=?",
            (lease_id,),
        ).fetchone()
        if (
            lease is None
            or str(lease["state"]) != "active"
            or int(lease["expires_unix_ns"]) <= now
            or str(lease["envelope_id"]) != str(envelope["envelope_id"])
            or str(lease["holder"]) != worker_id
        ):
            raise EngineeringError("claim_lease_invalid")
        lease_paths = tuple(_decode_json(lease["paths_json"], "claim_lease_invalid"))
        package_paths = tuple(package.get("write_paths", ()))
        if not package_paths or any(
            not path_is_within(path, lease_paths) for path in package_paths
        ):
            raise EngineeringError("claim_lease_scope_mismatch")

        attempt = 1
        if previous is not None:
            previous_state = str(previous["state"])
            if previous_state != "retryable":
                same_assignment = (
                    str(previous["worker_id"]) == worker_id
                    and str(previous["lease_id"]) == lease_id
                )
                if previous_state == "failed":
                    raise EngineeringError("assignment_already_claimed")
                if same_assignment and previous_state in {
                    "claimed",
                    "running",
                    "result_submitted",
                    "completed_observed",
                }:
                    if (
                        previous_state in {"claimed", "running"}
                        and int(previous["heartbeat_deadline_unix_ns"]) <= now
                    ):
                        raise EngineeringError("claim_heartbeat_expired")
                    # Claim identity is immutable once committed. Heartbeats may
                    # legitimately advance the persisted heartbeat deadline, so
                    # an acknowledgement-loss replay must not compare the
                    # mutable deadline against the original claim request.
                    return _claim(previous)
                raise EngineeringError("assignment_replay_conflict")
            attempt = int(previous["attempt"]) + 1
        if attempt > MAX_CLAIM_ATTEMPTS:
            raise EngineeringError("claim_attempts_exhausted")
        active_claims = store.connection.execute(
            "SELECT c.generation_id,c.package_id FROM worker_claims c "
            "JOIN path_leases l ON l.lease_id=c.lease_id "
            "JOIN assignment_generations a ON a.generation_id=c.generation_id "
            "JOIN work_envelopes e ON e.envelope_id=a.envelope_id "
            "WHERE c.worker_id=? AND c.state IN ('claimed','running') "
            "AND c.heartbeat_deadline_unix_ns>? AND l.state='active' "
            "AND l.expires_unix_ns>? AND e.expires_unix_ns>? LIMIT ?",
            (worker_id, now, now, now, MAX_ACTIVE_LEASES + 1),
        ).fetchall()
        if len(active_claims) > MAX_ACTIVE_LEASES:
            raise EngineeringError("active_claim_path_limit_exceeded")
        for active in active_claims:
            active_plan = _load_plan(store, str(active["generation_id"]))
            active_packages = active_plan.get("packages")
            if not isinstance(active_packages, list):
                raise EngineeringError("orchestration_generation_invalid")
            active_package = next(
                (
                    row
                    for row in active_packages
                    if isinstance(row, dict)
                    and row.get("package_id") == active["package_id"]
                ),
                None,
            )
            if active_package is None:
                raise EngineeringError("orchestration_generation_invalid")
            active_paths = canonical_paths(active_package.get("write_paths", ()))
            if path_sets_overlap(package_paths, active_paths):
                raise EngineeringError("active_claim_path_conflict")
        usage = worker_capacity_usage(store, worker_id)
        if usage.reserved_units + reservation_units > usage.capacity_units:
            raise EngineeringError("worker_capacity_exhausted")
        fence = int(
            store.connection.execute(
                "SELECT COALESCE(MAX(claim_fence),0)+1 FROM worker_claims"
            ).fetchone()[0]
        )
        deadline = min(
            now + heartbeat_ttl_ns,
            int(lease["expires_unix_ns"]),
            int(registration["expires_unix_ns"]),
            int(envelope["expires_unix_ns"]),
        )
        if deadline <= now:
            raise EngineeringError("claim_window_exhausted")
        identity = {
            "generationId": generation_id,
            "packageId": package_id,
            "workerId": worker_id,
            "leaseId": lease_id,
            "attempt": attempt,
            "claimFence": fence,
            "heartbeatDeadlineUnixNs": deadline,
            "capacityUnits": reservation_units,
        }
        digest = semantic_digest(identity)
        claim_id = digest[:32]
        store.connection.execute(
            "INSERT INTO worker_claims VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                claim_id,
                generation_id,
                package_id,
                worker_id,
                lease_id,
                attempt,
                "claimed",
                fence,
                1,
                now,
                now,
                deadline,
                None,
                None,
                digest,
                now,
            ),
        )
        reservation_digest = semantic_digest(
            {
                "claimId": claim_id,
                "workerId": worker_id,
                "capacityUnits": reservation_units,
                "reservedUnixNs": now,
            }
        )
        store.connection.execute(
            "INSERT INTO worker_capacity_reservations VALUES(?,?,?,?,?,?,?,?)",
            (
                claim_id,
                worker_id,
                reservation_units,
                "active",
                now,
                None,
                None,
                reservation_digest,
            ),
        )
        store._append_audit(
            "worker_assignment_claimed",
            {
                "claimId": claim_id,
                "generationId": generation_id,
                "packageId": package_id,
                "workerId": worker_id,
                "attempt": attempt,
                "claimFence": fence,
                "capacityUnits": reservation_units,
                "workerReservedUnits": usage.reserved_units + reservation_units,
            },
            now,
        )
        row = store.connection.execute(
            "SELECT * FROM worker_claims WHERE claim_id=?",
            (claim_id,),
        ).fetchone()
    return _claim(row)


def _active_worker_and_claim(store, claim_id: str, now: int):
    checked_id(claim_id, "claim_id")
    claim = store.connection.execute(
        "SELECT * FROM worker_claims WHERE claim_id=?",
        (claim_id,),
    ).fetchone()
    if claim is None:
        raise EngineeringError("unknown_worker_claim")
    registration = store.connection.execute(
        "SELECT * FROM worker_registrations WHERE worker_id=?",
        (claim["worker_id"],),
    ).fetchone()
    if (
        registration is None
        or str(registration["state"]) != "active"
        or int(registration["expires_unix_ns"]) <= now
    ):
        raise EngineeringError("worker_not_active")
    lease = store.connection.execute(
        "SELECT * FROM path_leases WHERE lease_id=?",
        (claim["lease_id"],),
    ).fetchone()
    if (
        lease is None
        or str(lease["state"]) != "active"
        or int(lease["expires_unix_ns"]) <= now
        or str(lease["holder"]) != str(claim["worker_id"])
    ):
        raise EngineeringError("claim_lease_invalid")
    if (
        str(claim["state"]) in {"claimed", "running"}
        and int(claim["heartbeat_deadline_unix_ns"]) <= now
    ):
        raise EngineeringError("claim_heartbeat_expired")
    return claim, registration, lease


def heartbeat_claim(
    store: EngineeringStore,
    receipt: WorkerHeartbeatReceipt,
    trust_store: SignatureTrustStore,
    *,
    heartbeat_ttl_ns: int,
    now_ns: int | None = None,
) -> WorkerClaim:
    if not isinstance(receipt, WorkerHeartbeatReceipt):
        raise EngineeringError("worker_heartbeat_required")
    _validate_worker_observation(receipt)
    if (
        type(heartbeat_ttl_ns) is not int
        or not 1 <= heartbeat_ttl_ns <= MAX_HEARTBEAT_TTL_NS
    ):
        raise EngineeringError("invalid_heartbeat_ttl")
    with store._transaction():
        now = _now(now_ns)
        claim, registration, lease = _active_worker_and_claim(
            store, receipt.claim_id, now
        )
        if (
            receipt.worker_id != str(claim["worker_id"])
            or receipt.worker_signing_identity
            != str(registration["worker_signing_identity"])
            or receipt.claim_fence != int(claim["claim_fence"])
        ):
            raise EngineeringError("worker_heartbeat_binding")
        if not (
            type(receipt.observed_unix_ns) is int
            and type(receipt.expires_unix_ns) is int
            and int(claim["claimed_unix_ns"]) <= receipt.observed_unix_ns <= now
            and now < receipt.expires_unix_ns
        ):
            raise EngineeringError("worker_heartbeat_stale")
        if not trust_store.verify(
            receipt,
            receipt.worker_id,
            receipt.worker_signing_identity,
            receipt.signature,
        ):
            raise EngineeringError("worker_heartbeat_signature")
        generation = store.connection.execute(
            "SELECT envelope_id FROM assignment_generations WHERE generation_id=?",
            (claim["generation_id"],),
        ).fetchone()
        envelope = store._get_envelope(str(generation["envelope_id"]), now)
        deadline = min(
            receipt.observed_unix_ns + heartbeat_ttl_ns,
            receipt.expires_unix_ns,
            int(lease["expires_unix_ns"]),
            int(registration["expires_unix_ns"]),
            int(envelope["expires_unix_ns"]),
        )
        if deadline <= now:
            raise EngineeringError("claim_window_exhausted")
        receipt_digest = semantic_digest(asdict(receipt))
        current_revision = int(claim["revision"])
        if receipt.expected_revision != current_revision:
            observed = store.connection.execute(
                "SELECT prior_revision,resulting_revision FROM "
                "worker_heartbeat_observations WHERE claim_id=? AND receipt_digest=?",
                (receipt.claim_id, receipt_digest),
            ).fetchone()
            if (
                observed is not None
                and int(observed["prior_revision"]) == receipt.expected_revision
                and int(observed["resulting_revision"]) <= current_revision
            ):
                return _claim(claim)
            raise EngineeringError("worker_heartbeat_replay_conflict")
        if str(claim["state"]) not in {"claimed", "running"}:
            raise EngineeringError("claim_not_running")
        if current_revision >= 2**63 - 1:
            raise EngineeringError("worker_claim_revision_exhausted")
        revision = current_revision + 1
        store.connection.execute(
            "INSERT INTO worker_heartbeat_observations VALUES(?,?,?,?,?,?,?)",
            (
                receipt.claim_id,
                receipt_digest,
                receipt.expected_revision,
                revision,
                receipt.observed_unix_ns,
                receipt.expires_unix_ns,
                now,
            ),
        )
        store.connection.execute(
            "UPDATE worker_claims SET state='running',revision=?,"
            "last_heartbeat_unix_ns=?,heartbeat_deadline_unix_ns=?,updated_unix_ns=? "
            "WHERE claim_id=? AND revision=?",
            (
                revision,
                receipt.observed_unix_ns,
                deadline,
                now,
                receipt.claim_id,
                receipt.expected_revision,
            ),
        )
        store.connection.execute(
            "UPDATE worker_registrations SET last_heartbeat_unix_ns=? "
            "WHERE worker_id=?",
            (receipt.observed_unix_ns, receipt.worker_id),
        )
        store._append_audit(
            "worker_claim_heartbeat",
            {
                "claimId": receipt.claim_id,
                "receiptDigest": receipt_digest,
                "revision": revision,
            },
            now,
        )
        row = store.connection.execute(
            "SELECT * FROM worker_claims WHERE claim_id=?",
            (receipt.claim_id,),
        ).fetchone()
    return _claim(row)


def submit_worker_result(
    store: EngineeringStore,
    receipt: WorkerResultReceipt,
    trust_store: SignatureTrustStore,
    *,
    now_ns: int | None = None,
) -> WorkerClaim:
    if not isinstance(receipt, WorkerResultReceipt):
        raise EngineeringError("worker_result_required")
    _validate_worker_observation(receipt)
    checked_sha256(receipt.result_digest, "result_digest")
    if not isinstance(receipt.outcome, str) or receipt.outcome not in {
        "success",
        "infra_failure",
        "semantic_failure",
    }:
        raise EngineeringError("invalid_worker_outcome")
    with store._transaction():
        now = _now(now_ns)
        persisted = store.connection.execute(
            "SELECT * FROM worker_claims WHERE claim_id=?",
            (receipt.claim_id,),
        ).fetchone()
        if persisted is None:
            raise EngineeringError("unknown_worker_claim")
        persisted_state = str(persisted["state"])
        receipt_digest = semantic_digest(asdict(receipt))
        if persisted_state in {
            "result_submitted",
            "retryable",
            "failed",
            "completed_observed",
        }:
            observed = store.connection.execute(
                "SELECT receipt_digest FROM worker_result_observations WHERE claim_id=?",
                (receipt.claim_id,),
            ).fetchone()
            if (
                observed is not None
                and str(observed["receipt_digest"]) == receipt_digest
            ):
                return _claim(persisted)
            raise EngineeringError("worker_result_replay_conflict")

        claim, registration, _lease = _active_worker_and_claim(
            store, receipt.claim_id, now
        )
        if str(claim["state"]) != "running":
            raise EngineeringError("claim_not_running")
        if (
            receipt.worker_id != str(claim["worker_id"])
            or receipt.worker_signing_identity
            != str(registration["worker_signing_identity"])
            or receipt.claim_fence != int(claim["claim_fence"])
            or receipt.expected_revision != int(claim["revision"])
        ):
            raise EngineeringError("worker_result_binding")
        if not (
            type(receipt.observed_unix_ns) is int
            and type(receipt.expires_unix_ns) is int
            and int(claim["claimed_unix_ns"]) <= receipt.observed_unix_ns <= now
            and now < receipt.expires_unix_ns
        ):
            raise EngineeringError("worker_result_stale")
        if not trust_store.verify(
            receipt,
            receipt.worker_id,
            receipt.worker_signing_identity,
            receipt.signature,
        ):
            raise EngineeringError("worker_result_signature")
        if receipt.outcome == "success":
            state = "result_submitted"
            failure = None
        elif receipt.outcome == "infra_failure":
            state = (
                "retryable" if int(claim["attempt"]) < MAX_CLAIM_ATTEMPTS else "failed"
            )
            failure = "infrastructure"
        else:
            state = "failed"
            failure = "semantic"
        if int(claim["revision"]) >= 2**63 - 1:
            raise EngineeringError("worker_claim_revision_exhausted")
        revision = int(claim["revision"]) + 1
        store.connection.execute(
            "INSERT INTO worker_result_observations VALUES(?,?,?,?,?,?,?)",
            (
                receipt.claim_id,
                receipt_digest,
                receipt.outcome,
                receipt.result_digest,
                receipt.observed_unix_ns,
                receipt.expires_unix_ns,
                now,
            ),
        )
        store.connection.execute(
            "UPDATE worker_claims SET state=?,revision=?,result_digest=?,"
            "failure_class=?,updated_unix_ns=? WHERE claim_id=? AND revision=?",
            (
                state,
                revision,
                receipt.result_digest,
                failure,
                now,
                receipt.claim_id,
                receipt.expected_revision,
            ),
        )
        _release_capacity_reservation(
            store,
            receipt.claim_id,
            reason=(failure or "result_submitted"),
            now=now,
        )
        store._append_audit(
            "worker_result_submitted",
            {
                "claimId": receipt.claim_id,
                "state": state,
                "outcome": receipt.outcome,
                "receiptDigest": receipt_digest,
                "revision": revision,
            },
            now,
        )
        row = store.connection.execute(
            "SELECT * FROM worker_claims WHERE claim_id=?",
            (receipt.claim_id,),
        ).fetchone()
    return _claim(row)


def expire_stale_claims(
    store: EngineeringStore,
    *,
    now_ns: int | None = None,
) -> tuple[str, ...]:
    expired: list[str] = []
    with store._transaction():
        now = _now(now_ns)
        rows = store.connection.execute(
            "SELECT * FROM worker_claims WHERE state IN ('claimed','running') "
            "AND heartbeat_deadline_unix_ns<=? ORDER BY claim_fence",
            (now,),
        ).fetchall()
        for row in rows:
            state = (
                "retryable" if int(row["attempt"]) < MAX_CLAIM_ATTEMPTS else "failed"
            )
            revision = int(row["revision"]) + 1
            store.connection.execute(
                "UPDATE worker_claims SET state=?,revision=?,"
                "failure_class='heartbeat_timeout',updated_unix_ns=? "
                "WHERE claim_id=? AND revision=?",
                (state, revision, now, row["claim_id"], row["revision"]),
            )
            _release_capacity_reservation(
                store,
                str(row["claim_id"]),
                reason="heartbeat_timeout",
                now=now,
            )
            store._append_audit(
                "worker_claim_expired",
                {
                    "claimId": str(row["claim_id"]),
                    "state": state,
                    "revision": revision,
                },
                now,
            )
            expired.append(str(row["claim_id"]))
    return tuple(expired)


def recover_worker_lifecycle(
    store: EngineeringStore,
    *,
    now_ns: int | None = None,
) -> WorkerRecoveryReport:
    """Reconcile persisted claims at product startup without redispatching effects."""
    if not isinstance(store, EngineeringStore):
        raise EngineeringError("invalid_engineering_store")
    reconciled: list[tuple[str, str, str]] = []
    with store._transaction():
        now = _now(now_ns)
        store._expire_leases(now)
        heartbeat_expired = expire_stale_claims(store, now_ns=now)
        rows = store.connection.execute(
            "SELECT c.*,w.state AS worker_state,w.expires_unix_ns AS worker_expiry,"
            "l.state AS lease_state,l.expires_unix_ns AS lease_expiry,"
            "l.holder AS lease_holder,l.envelope_id AS lease_envelope,"
            "a.envelope_id AS generation_envelope,e.expires_unix_ns AS envelope_expiry "
            "FROM worker_claims c "
            "LEFT JOIN worker_registrations w ON w.worker_id=c.worker_id "
            "LEFT JOIN path_leases l ON l.lease_id=c.lease_id "
            "LEFT JOIN assignment_generations a ON a.generation_id=c.generation_id "
            "LEFT JOIN work_envelopes e ON e.envelope_id=a.envelope_id "
            "WHERE c.state IN ('claimed','running') ORDER BY c.claim_fence"
        ).fetchall()
        for row in rows:
            if (
                row["worker_state"] is None
                or row["lease_state"] is None
                or row["generation_envelope"] is None
                or row["envelope_expiry"] is None
                or str(row["lease_holder"]) != str(row["worker_id"])
                or str(row["lease_envelope"]) != str(row["generation_envelope"])
            ):
                raise EngineeringError("worker_recovery_state_invalid")
            reason: str | None = None
            retryable = False
            if int(row["envelope_expiry"]) <= now:
                reason = "envelope_expired"
            elif str(row["worker_state"]) != "active":
                reason = "worker_revoked"
            elif int(row["worker_expiry"]) <= now:
                reason = "worker_registration_expired"
            elif str(row["lease_state"]) != "active":
                reason = "lease_" + str(row["lease_state"])
                retryable = True
            elif int(row["lease_expiry"]) <= now:
                reason = "lease_expired"
                retryable = True
            if reason is None:
                continue
            state = (
                "retryable"
                if retryable and int(row["attempt"]) < MAX_CLAIM_ATTEMPTS
                else "failed"
            )
            revision = int(row["revision"]) + 1
            updated = store.connection.execute(
                "UPDATE worker_claims SET state=?,revision=?,failure_class=?,"
                "updated_unix_ns=? WHERE claim_id=? AND revision=? "
                "AND state IN ('claimed','running')",
                (
                    state,
                    revision,
                    reason,
                    now,
                    row["claim_id"],
                    row["revision"],
                ),
            )
            if updated.rowcount != 1:
                raise EngineeringError("worker_recovery_race")
            _release_capacity_reservation(
                store,
                str(row["claim_id"]),
                reason=reason,
                now=now,
            )
            store._append_audit(
                "worker_claim_startup_reconciled",
                {
                    "claimId": str(row["claim_id"]),
                    "state": state,
                    "reason": reason,
                    "revision": revision,
                },
                now,
            )
            reconciled.append((str(row["claim_id"]), state, reason))
        active_claims = tuple(
            str(row[0])
            for row in store.connection.execute(
                "SELECT claim_id FROM worker_claims "
                "WHERE state IN ('claimed','running') ORDER BY claim_fence"
            )
        )
        awaiting_completion = tuple(
            str(row[0])
            for row in store.connection.execute(
                "SELECT claim_id FROM worker_claims "
                "WHERE state='result_submitted' ORDER BY claim_fence"
            )
        )
        active_reservations = int(
            store.connection.execute(
                "SELECT COUNT(*) FROM worker_capacity_reservations WHERE state='active'"
            ).fetchone()[0]
        )
        if active_reservations != len(active_claims):
            raise EngineeringError("worker_capacity_reservation_state_mismatch")
    return WorkerRecoveryReport(
        now,
        tuple(heartbeat_expired),
        tuple(reconciled),
        active_claims,
        awaiting_completion,
        active_reservations,
    )


def observe_claim_completion(
    store: EngineeringStore,
    claim_id: str,
    envelope: WorkEnvelope,
    completion: CompletionReceipt,
    trust_store: SignatureTrustStore,
    *,
    now_ns: int | None = None,
) -> WorkerClaim:
    with store._transaction():
        now = _now(now_ns)
        claim = store.connection.execute(
            "SELECT * FROM worker_claims WHERE claim_id=?",
            (claim_id,),
        ).fetchone()
        if claim is None:
            raise EngineeringError("unknown_worker_claim")
        if (
            completion.generation_id != str(claim["generation_id"])
            or completion.package_id != str(claim["package_id"])
            or completion.result_digest != str(claim["result_digest"])
        ):
            raise EngineeringError("completion_claim_mismatch")
        result_observation = store.connection.execute(
            "SELECT receipt_digest FROM worker_result_observations WHERE claim_id=?",
            (claim_id,),
        ).fetchone()
        if result_observation is None:
            raise EngineeringError("worker_result_observation_missing")
        completion_digest = semantic_digest(asdict(completion))
        if str(claim["state"]) == "completed_observed":
            observed = store.connection.execute(
                "SELECT completion_digest FROM worker_completion_observations "
                "WHERE claim_id=?",
                (claim_id,),
            ).fetchone()
            if (
                observed is None
                or str(observed["completion_digest"]) != completion_digest
                or completion.issuer != "ci_executor"
                or completion.passed is not True
                or not trust_store.verify(
                    completion,
                    completion.issuer,
                    completion.signing_identity,
                    completion.signature,
                )
            ):
                raise EngineeringError("completion_replay_conflict")
            return _claim(claim)
        if str(claim["state"]) != "result_submitted":
            raise EngineeringError("worker_result_not_submitted")
        _verify_completion(completion, envelope, store, trust_store, now)
        existing_observation = store.connection.execute(
            "SELECT completion_digest FROM worker_completion_observations WHERE claim_id=?",
            (claim_id,),
        ).fetchone()
        if existing_observation is not None:
            if str(existing_observation["completion_digest"]) != completion_digest:
                raise EngineeringError("completion_replay_conflict")
            raise EngineeringError("completion_observation_state_mismatch")
        store.connection.execute(
            "INSERT INTO worker_completion_observations VALUES(?,?,?,?,?,?,?)",
            (
                claim_id,
                completion_digest,
                completion.issuer,
                completion.signing_identity,
                completion.observed_unix_ns,
                completion.expires_unix_ns,
                now,
            ),
        )
        if int(claim["revision"]) >= 2**63 - 1:
            raise EngineeringError("worker_claim_revision_exhausted")
        revision = int(claim["revision"]) + 1
        store.connection.execute(
            "UPDATE worker_claims SET state='completed_observed',revision=?,"
            "updated_unix_ns=? WHERE claim_id=? AND revision=?",
            (revision, now, claim_id, claim["revision"]),
        )
        _release_capacity_reservation(
            store,
            claim_id,
            reason="completion_observed",
            now=now,
        )
        store._append_audit(
            "worker_claim_completed_observed",
            {
                "claimId": claim_id,
                "completionDigest": completion_digest,
                "revision": revision,
            },
            now,
        )
        row = store.connection.execute(
            "SELECT * FROM worker_claims WHERE claim_id=?",
            (claim_id,),
        ).fetchone()
    return _claim(row)


def worker_claim(
    store: EngineeringStore,
    claim_id: str,
) -> WorkerClaim:
    checked_id(claim_id, "claim_id")
    row = store.connection.execute(
        "SELECT * FROM worker_claims WHERE claim_id=?",
        (claim_id,),
    ).fetchone()
    if row is None:
        raise EngineeringError("unknown_worker_claim")
    return _claim(row)


def worker_completion_observation_digest(
    store: EngineeringStore,
    claim_id: str,
) -> str:
    checked_id(claim_id, "claim_id")
    row = store.connection.execute(
        "SELECT completion_digest FROM worker_completion_observations WHERE claim_id=?",
        (claim_id,),
    ).fetchone()
    if row is None:
        raise EngineeringError("completion_observation_unknown")
    return checked_sha256(
        str(row["completion_digest"]), "completion_observation_digest"
    )
