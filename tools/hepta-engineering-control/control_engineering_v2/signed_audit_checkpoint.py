"""Externally signed audit checkpoints and chained owner-state anchors.

A checkpoint allows a trusted external prefix digest to replace a full audit
prefix rescan. The local verifier still proves every suffix event and the
current owner-state snapshot. The receipt is evidence only: it grants no merge,
release, runtime, or deployment authority.
"""

from dataclasses import asdict, dataclass
import hashlib
import re

from .audit_checkpoint import (
    AuditCheckpoint as TrustedAuditCheckpoint,
    AuditVerificationBudget,
    _read_snapshot,
    _require_anchor,
    verify_audit_suffix_page,
)
from .clock_policy import (
    ClockSkewPolicy,
    STRICT_CLOCK_POLICY,
    checked_now,
    validate_signed_window,
)
from .control_plane import (
    EngineeringError,
    EngineeringStore,
    ZERO_DIGEST,
    checked_id,
    checked_sha256,
    semantic_digest,
)
from .evidence import SignatureTrustStore
from .external_controls import _AUDIT_STATE_TABLES, _sql_value

_GIT_OID = re.compile(r"^[0-9a-f]{40}$")
MAX_CHECKPOINT_SUFFIX_ROWS = 1_000_000
MAX_CHECKPOINT_SUFFIX_BYTES = 64 * 1024 * 1024
_MAX_COUNTER = (1 << 63) - 1
AUDIT_CHECKPOINT_ISSUER = "external_audit_checkpoint"
OWNER_STATE_ANCHOR_ISSUER = "external_owner_state_anchor"


@dataclass(frozen=True)
class AuditCheckpointReceipt:
    source_commit: str
    source_tree: str
    sequence: int
    event_digest: str
    issuer: str
    signing_identity: str
    observed_unix_ns: int
    expires_unix_ns: int
    signature: str = ""


@dataclass(frozen=True)
class OwnerStateAnchorReceipt:
    source_commit: str
    source_tree: str
    anchor_sequence: int
    previous_anchor_digest: str
    audit_checkpoint_digest: str
    audit_sequence: int
    audit_event_digest: str
    store_snapshot_digest: str
    issuer: str
    signing_identity: str
    observed_unix_ns: int
    expires_unix_ns: int
    signature: str = ""


@dataclass(frozen=True)
class IncrementalAuditDecision:
    checkpoint_sequence: int
    verified_suffix_rows: int
    current_sequence: int
    current_event_digest: str
    checkpoint_digest: str
    runtime_authority: bool = False
    merge_authority: bool = False
    release_authority: bool = False


def _git_oid(value: str, label: str) -> str:
    if not isinstance(value, str) or _GIT_OID.fullmatch(value) is None:
        raise EngineeringError(label)
    return value


def _checkpoint_digest(receipt: AuditCheckpointReceipt) -> str:
    return semantic_digest(asdict(receipt))


def _verified_owner_state_snapshot_digest(store: EngineeringStore) -> str:
    """Digest owner tables after the caller has verified the audit suffix.

    ``external_controls.store_snapshot_digest`` intentionally performs a full
    audit-chain scan before hashing owner state. Calling it here would erase the
    scalability benefit of a signed checkpoint. This local helper implements the
    same deterministic table digest but relies on ``verify_audit_suffix`` having
    just established the current audit head.
    """

    tables = {
        str(row[0])
        for row in store.connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        )
    }
    if any(table not in tables for table in _AUDIT_STATE_TABLES):
        raise EngineeringError("audit_anchor_store_incomplete")

    digest = hashlib.sha256()
    for table in _AUDIT_STATE_TABLES:
        info = store.connection.execute(f'PRAGMA table_info("{table}")').fetchall()
        columns = tuple(str(row[1]) for row in info)
        primary = tuple(
            str(row[1])
            for row in sorted(
                (row for row in info if int(row[5]) > 0),
                key=lambda row: int(row[5]),
            )
        )
        if not columns:
            raise EngineeringError("audit_anchor_store_incomplete")
        order_columns = primary or columns
        order = ",".join(f'"{column}"' for column in order_columns)
        digest.update(
            semantic_digest({"table": table, "columns": columns}).encode("ascii")
        )
        digest.update(b"\n")
        rows = store.connection.execute(f'SELECT * FROM "{table}" ORDER BY {order}')
        for row in rows:
            body = {column: _sql_value(row[column]) for column in columns}
            digest.update(
                semantic_digest({"table": table, "row": body}).encode("ascii")
            )
            digest.update(b"\n")
    return digest.hexdigest()


def verify_audit_checkpoint(
    store: EngineeringStore,
    receipt: AuditCheckpointReceipt,
    trust_store: SignatureTrustStore,
    *,
    expected_source_commit: str,
    expected_source_tree: str,
    clock_policy: ClockSkewPolicy = STRICT_CLOCK_POLICY,
    now_ns: int | None = None,
) -> str:
    if not isinstance(store, EngineeringStore):
        raise EngineeringError("audit_checkpoint_store_required")
    with _read_snapshot(store):
        if not isinstance(receipt, AuditCheckpointReceipt):
            raise EngineeringError("audit_checkpoint_required")
        _git_oid(expected_source_commit, "audit_checkpoint_expected_commit")
        _git_oid(expected_source_tree, "audit_checkpoint_expected_tree")
        if (
            receipt.source_commit != expected_source_commit
            or receipt.source_tree != expected_source_tree
        ):
            raise EngineeringError("audit_checkpoint_source_mismatch")
        if receipt.issuer != AUDIT_CHECKPOINT_ISSUER:
            raise EngineeringError("audit_checkpoint_issuer_role")
        checked_id(receipt.signing_identity, "audit_checkpoint_signing_identity")
        if (
            type(receipt.sequence) is not int
            or not 0 <= receipt.sequence <= _MAX_COUNTER
        ):
            raise EngineeringError("audit_checkpoint_sequence")
        checked_sha256(receipt.event_digest, "audit_checkpoint_event_digest")
        if receipt.sequence == 0:
            if receipt.event_digest != ZERO_DIGEST:
                raise EngineeringError("audit_checkpoint_zero_mismatch")
        else:
            row = store.connection.execute(
                "SELECT event_digest FROM audit_events WHERE sequence=?",
                (receipt.sequence,),
            ).fetchone()
            if row is None or str(row["event_digest"]) != receipt.event_digest:
                raise EngineeringError("audit_checkpoint_event_mismatch")
        if (
            type(receipt.observed_unix_ns) is not int
            or not 0 <= receipt.observed_unix_ns <= _MAX_COUNTER
            or type(receipt.expires_unix_ns) is not int
            or not 0 <= receipt.expires_unix_ns <= _MAX_COUNTER
            or not isinstance(receipt.signature, str)
            or not 1 <= len(receipt.signature) <= 16384
        ):
            raise EngineeringError("audit_checkpoint_receipt_bounds")
        now = checked_now(now_ns)
        if now > _MAX_COUNTER:
            raise EngineeringError("invalid_time")
        validate_signed_window(
            receipt.observed_unix_ns,
            receipt.expires_unix_ns,
            now,
            clock_policy,
            error_code="audit_checkpoint_stale",
        )
        if not trust_store.verify(
            receipt,
            receipt.issuer,
            receipt.signing_identity,
            receipt.signature,
        ):
            raise EngineeringError("audit_checkpoint_signature")
        return _checkpoint_digest(receipt)


def verify_audit_suffix(
    store: EngineeringStore,
    receipt: AuditCheckpointReceipt,
    trust_store: SignatureTrustStore,
    *,
    expected_source_commit: str,
    expected_source_tree: str,
    maximum_suffix_rows: int = MAX_CHECKPOINT_SUFFIX_ROWS,
    maximum_payload_bytes: int = MAX_CHECKPOINT_SUFFIX_BYTES,
    clock_policy: ClockSkewPolicy = STRICT_CLOCK_POLICY,
    now_ns: int | None = None,
) -> IncrementalAuditDecision:
    """Verify one signed prefix and a bounded suffix in a single read snapshot."""
    if not isinstance(store, EngineeringStore):
        raise EngineeringError("audit_checkpoint_store_required")
    if (
        type(maximum_suffix_rows) is not int
        or not 1 <= maximum_suffix_rows <= MAX_CHECKPOINT_SUFFIX_ROWS
    ):
        raise EngineeringError("audit_checkpoint_suffix_limit")
    if (
        type(maximum_payload_bytes) is not int
        or not 1 <= maximum_payload_bytes <= MAX_CHECKPOINT_SUFFIX_BYTES
    ):
        raise EngineeringError("audit_checkpoint_suffix_payload_limit")
    with _read_snapshot(store):
        checkpoint_digest = verify_audit_checkpoint(
            store,
            receipt,
            trust_store,
            expected_source_commit=expected_source_commit,
            expected_source_tree=expected_source_tree,
            clock_policy=clock_policy,
            now_ns=now_ns,
        )
        # This placeholder is carried only through the audit reader; it never
        # claims owner-state verification. The signed owner anchor below hashes
        # every durable table separately in this same snapshot.
        current = TrustedAuditCheckpoint(
            receipt.sequence,
            receipt.event_digest,
            ZERO_DIGEST,
            receipt.observed_unix_ns,
        )
        through = None
        count = payload_bytes = 0
        while True:
            if count >= maximum_suffix_rows:
                raise EngineeringError("audit_checkpoint_suffix_limit")
            if payload_bytes >= maximum_payload_bytes:
                raise EngineeringError("audit_checkpoint_suffix_payload_limit")
            page = verify_audit_suffix_page(
                store,
                current,
                budget=AuditVerificationBudget(
                    maximum_events=min(4096, maximum_suffix_rows - count),
                    maximum_payload_bytes=min(
                        8 * 1024 * 1024, maximum_payload_bytes - payload_bytes
                    ),
                ),
                through=through,
            )
            count += page.verified_events
            payload_bytes += page.verified_payload_bytes
            current = page.next_checkpoint
            through = page.through
            if page.complete:
                return IncrementalAuditDecision(
                    receipt.sequence,
                    count,
                    current.sequence,
                    current.event_digest,
                    checkpoint_digest,
                )


def _validate_owner_anchor_fields(receipt: OwnerStateAnchorReceipt) -> None:
    if not isinstance(receipt, OwnerStateAnchorReceipt):
        raise EngineeringError("owner_state_anchor_required")
    _git_oid(receipt.source_commit, "owner_state_anchor_source_commit")
    _git_oid(receipt.source_tree, "owner_state_anchor_source_tree")
    checked_id(receipt.signing_identity, "owner_state_anchor_signing_identity")
    if (
        type(receipt.anchor_sequence) is not int
        or not 1 <= receipt.anchor_sequence <= _MAX_COUNTER
        or type(receipt.audit_sequence) is not int
        or not 0 <= receipt.audit_sequence <= _MAX_COUNTER
        or type(receipt.observed_unix_ns) is not int
        or not 0 <= receipt.observed_unix_ns <= _MAX_COUNTER
        or type(receipt.expires_unix_ns) is not int
        or not 0 <= receipt.expires_unix_ns <= _MAX_COUNTER
        or not isinstance(receipt.signature, str)
        or not 1 <= len(receipt.signature) <= 16384
    ):
        raise EngineeringError("owner_state_anchor_bounds")
    for value, name in (
        (receipt.previous_anchor_digest, "previous_anchor_digest"),
        (receipt.audit_checkpoint_digest, "audit_checkpoint_digest"),
        (receipt.audit_event_digest, "audit_event_digest"),
        (receipt.store_snapshot_digest, "store_snapshot_digest"),
    ):
        checked_sha256(value, name)
    if receipt.audit_sequence == 0 and receipt.audit_event_digest != ZERO_DIGEST:
        raise EngineeringError("owner_state_anchor_zero_mismatch")


def verify_owner_state_anchor(
    store: EngineeringStore,
    receipt: OwnerStateAnchorReceipt,
    checkpoint: AuditCheckpointReceipt,
    trust_store: SignatureTrustStore,
    *,
    expected_source_commit: str,
    expected_source_tree: str,
    previous_anchor: OwnerStateAnchorReceipt | None = None,
    clock_policy: ClockSkewPolicy = STRICT_CLOCK_POLICY,
    now_ns: int | None = None,
) -> str:
    if not isinstance(store, EngineeringStore):
        raise EngineeringError("audit_checkpoint_store_required")
    with _read_snapshot(store):
        if not isinstance(receipt, OwnerStateAnchorReceipt):
            raise EngineeringError("owner_state_anchor_required")
        _validate_owner_anchor_fields(receipt)
        decision = verify_audit_suffix(
            store,
            checkpoint,
            trust_store,
            expected_source_commit=expected_source_commit,
            expected_source_tree=expected_source_tree,
            clock_policy=clock_policy,
            now_ns=now_ns,
        )
        if receipt.issuer != OWNER_STATE_ANCHOR_ISSUER:
            raise EngineeringError("owner_state_anchor_issuer_role")
        checked_id(receipt.signing_identity, "owner_state_anchor_signing_identity")
        checked_sha256(
            receipt.audit_checkpoint_digest,
            "owner_state_anchor_checkpoint_digest",
        )
        checked_sha256(
            receipt.audit_event_digest,
            "owner_state_anchor_event_digest",
        )
        if (
            receipt.source_commit != expected_source_commit
            or receipt.source_tree != expected_source_tree
            or receipt.audit_checkpoint_digest != decision.checkpoint_digest
            or receipt.audit_sequence != decision.current_sequence
            or receipt.audit_event_digest != decision.current_event_digest
        ):
            raise EngineeringError("owner_state_anchor_binding")
        if (
            type(receipt.anchor_sequence) is not int
            or not 1 <= receipt.anchor_sequence <= _MAX_COUNTER
        ):
            raise EngineeringError("owner_state_anchor_sequence")
        checked_sha256(receipt.previous_anchor_digest, "previous_anchor_digest")
        checked_sha256(receipt.store_snapshot_digest, "store_snapshot_digest")
        if previous_anchor is None:
            if (
                receipt.anchor_sequence != 1
                or receipt.previous_anchor_digest != ZERO_DIGEST
            ):
                raise EngineeringError("owner_state_anchor_predecessor")
        else:
            _validate_owner_anchor_fields(previous_anchor)
            _require_anchor(
                store.connection,
                previous_anchor.audit_sequence,
                previous_anchor.audit_event_digest,
            )
            if (
                previous_anchor.issuer != OWNER_STATE_ANCHOR_ISSUER
                or previous_anchor.source_commit != expected_source_commit
                or previous_anchor.source_tree != expected_source_tree
                or previous_anchor.expires_unix_ns <= previous_anchor.observed_unix_ns
                or previous_anchor.expires_unix_ns < receipt.observed_unix_ns
                or not trust_store.verify(
                    previous_anchor,
                    previous_anchor.issuer,
                    previous_anchor.signing_identity,
                    previous_anchor.signature,
                )
            ):
                raise EngineeringError("owner_state_anchor_predecessor")
            previous_digest = semantic_digest(asdict(previous_anchor))
            if (
                receipt.anchor_sequence != previous_anchor.anchor_sequence + 1
                or receipt.previous_anchor_digest != previous_digest
                or receipt.observed_unix_ns < previous_anchor.observed_unix_ns
                or receipt.audit_sequence < previous_anchor.audit_sequence
            ):
                raise EngineeringError("owner_state_anchor_predecessor")
        now = checked_now(now_ns)
        if now > _MAX_COUNTER:
            raise EngineeringError("invalid_time")
        validate_signed_window(
            receipt.observed_unix_ns,
            receipt.expires_unix_ns,
            now,
            clock_policy,
            error_code="owner_state_anchor_stale",
        )
        if not trust_store.verify(
            receipt,
            receipt.issuer,
            receipt.signing_identity,
            receipt.signature,
        ):
            raise EngineeringError("owner_state_anchor_signature")
        if receipt.store_snapshot_digest != _verified_owner_state_snapshot_digest(
            store
        ):
            raise EngineeringError("owner_state_anchor_snapshot_mismatch")
        return semantic_digest(asdict(receipt))
