"""Named product owner composition for control.engineering.

One durable EngineeringStore owns coordination facts. The TEMP capacity monitor
is rebuildable connection-local data, never a second authority or result store.
No merge, release, deployment, or runtime capability authority is granted here.
"""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import asdict
import json
from pathlib import Path
from types import TracebackType
from typing import Iterable, Iterator

from .audit_checkpoint import (
    AuditCheckpoint,
    AuditReadCut,
    AuditSuffixPage,
    AuditVerificationBudget,
    create_audit_checkpoint,
    verify_audit_suffix,
    verify_audit_suffix_page,
)
from .capacity_policy import (
    StoreCapacityMonitor,
    StoreCapacityPolicy,
    evaluate_store_capacity,
)
from .capacity_admission import (
    ControlCapacityDecision,
    ControlCapacityPolicy,
    REFERENCE_CONTROL_CAPACITY_POLICY,
    evaluate_control_capacity,
)
from .database_capacity import (
    DatabaseCapacityDecision,
    DatabaseCapacityPolicy,
    evaluate_database_capacity,
)
from .clock_policy import ClockSkewPolicy as SignedClockSkewPolicy
from .clock_window_policy import ClockPolicy
from .control_plane import (
    _AuditAnchor,
    EngineeringError,
    EngineeringStore,
    LeaseReceipt,
    WorkEnvelope,
    bounded_tuple,
    semantic_digest,
)
from .evidence import SignatureTrustStore
from .integration_controller import (
    IntegrationQueueGeneration,
    IntegrationQueueItem,
    IntegrationStageReceipt,
    IntegrationTerminalReceipt,
    integration_queue_item,
    observe_integration_stage,
    publish_integration_queue,
    reconcile_integration_item,
)
from .orchestration import (
    CompletionReceipt,
    EngineeringAssignment,
    EngineeringCapacity,
    EngineeringPlan,
    EngineeringWorkPackage,
    MergeQueueProposal,
    WorkerProfile,
    issue_repository_work_envelope,
    plan_engineering_work,
)
from .time_policy import (
    ClockSkewPolicy,
    STRICT_CLOCK_SKEW_POLICY,
    validate_signed_window,
)
from .worker_registration import (
    WorkerRegistrationRenewalReceipt,
    renew_worker_registration,
)
from .worker_registration_binding import (
    WorkerRegistrationRenewalReceipt as PredecessorBoundWorkerRegistrationRenewalReceipt,
    renew_worker_registration as renew_predecessor_bound_worker_registration,
)
from .worker_identity import (
    WorkerRegistrationRenewalDecision,
    WorkerRegistrationRenewalReceipt as WorkerIdentityRenewalReceipt,
    renew_worker_registration as renew_worker_identity,
)
from .worker_lifecycle import (
    WorkerCapacityUsage,
    WorkerClaim,
    WorkerHeartbeatReceipt,
    WorkerRecoveryReport,
    WorkerRegistrationReceipt,
    WorkerResultReceipt,
    _load_plan,
    claim_assignment,
    heartbeat_claim,
    observe_claim_completion,
    recover_worker_lifecycle,
    register_worker,
    submit_worker_result,
    worker_capacity_usage,
    worker_claim,
    worker_completion_observation_digest,
)


class EngineeringControlProduct:
    def __init__(
        self,
        database: str | Path,
        repository: str | Path,
        *,
        expected_repository: str,
        trust_store: SignatureTrustStore,
        clock_policy: ClockSkewPolicy
        | SignedClockSkewPolicy
        | ClockPolicy = STRICT_CLOCK_SKEW_POLICY,
        capacity_policy: ControlCapacityPolicy
        | DatabaseCapacityPolicy = REFERENCE_CONTROL_CAPACITY_POLICY,
    ) -> None:
        if isinstance(clock_policy, (SignedClockSkewPolicy, ClockPolicy)):
            clock_policy = ClockSkewPolicy(
                max_future_skew_ns=clock_policy.maximum_future_skew_ns,
                max_observation_age_ns=clock_policy.maximum_observation_age_ns,
                min_validity_ns=getattr(clock_policy, "minimum_validity_ns", 1),
                max_validity_ns=clock_policy.maximum_validity_ns,
            )
        if not isinstance(clock_policy, ClockSkewPolicy):
            raise EngineeringError("clock_policy_required")
        if not isinstance(
            capacity_policy, (ControlCapacityPolicy, DatabaseCapacityPolicy)
        ):
            raise EngineeringError("control_capacity_policy_required")
        self.repository = Path(repository).resolve()
        self.expected_repository = expected_repository
        self.trust_store = trust_store
        self.clock_policy = clock_policy
        self.capacity_policy = capacity_policy
        self.store = EngineeringStore(database)
        try:
            self._capacity_monitor = StoreCapacityMonitor(self.store)
        except BaseException:
            self.store.connection.close()
            raise
        self._startup_reconciled = False
        self._startup_recovery_report: WorkerRecoveryReport | None = None

    @classmethod
    def open_and_reconcile(
        cls,
        database: str | Path,
        repository: str | Path,
        *,
        expected_repository: str,
        trust_store: SignatureTrustStore,
        clock_policy: ClockSkewPolicy
        | SignedClockSkewPolicy
        | ClockPolicy = STRICT_CLOCK_SKEW_POLICY,
        capacity_policy: ControlCapacityPolicy
        | DatabaseCapacityPolicy = REFERENCE_CONTROL_CAPACITY_POLICY,
        now_ns: int | None = None,
    ) -> "EngineeringControlProduct":
        """Open the durable owner and complete startup recovery atomically.

        Product callers should prefer this constructor.  A returned object has
        validated/opened its store and reconciled stale registrations, leases,
        claims, envelopes and durable capacity reservations.  Failure closes the
        connection before the error escapes, so a partially reconciled owner is
        never returned to the caller.
        """
        product = cls(
            database,
            repository,
            expected_repository=expected_repository,
            trust_store=trust_store,
            clock_policy=clock_policy,
            capacity_policy=capacity_policy,
        )
        try:
            product.startup_reconcile(now_ns=now_ns)
        except BaseException:
            try:
                product.store.connection.rollback()
            finally:
                product.store.connection.close()
            raise
        return product

    @property
    def ready(self) -> bool:
        """Whether startup recovery completed for this process instance."""
        return self._startup_reconciled

    @property
    def startup_recovery_report(self) -> WorkerRecoveryReport:
        if not self._startup_reconciled or self._startup_recovery_report is None:
            raise EngineeringError("product_startup_reconciliation_required")
        return self._startup_recovery_report

    def __enter__(self) -> "EngineeringControlProduct":
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        if exc_type is None:
            self.store.close()
        else:
            self.store.connection.rollback()
            self.store.connection.close()

    def close(self) -> None:
        self.store.close()

    def capacity_status(
        self,
        *,
        now_ns: int | None = None,
    ) -> ControlCapacityDecision | DatabaseCapacityDecision:
        """Measure logical counts in one owner snapshot; file sizes are sampled."""
        with self.store._transaction():
            if isinstance(self.capacity_policy, DatabaseCapacityPolicy):
                return evaluate_database_capacity(self.store, self.capacity_policy)
            return evaluate_control_capacity(
                self.store, self.capacity_policy, now_ns=now_ns
            )

    def database_capacity(self) -> DatabaseCapacityDecision:
        policy = (
            self.capacity_policy
            if isinstance(self.capacity_policy, DatabaseCapacityPolicy)
            else DatabaseCapacityPolicy()
        )
        with self.store._transaction():
            return evaluate_database_capacity(self.store, policy)

    @contextmanager
    def _new_work(self, *, now_ns: int | None) -> Iterator[None]:
        """Reject new durable effects at the ceiling, while retaining exact acks.

        All admitted operations below are local owner transactions. At a hard
        ceiling an unchanged replay can return; any attempted SQLite mutation
        rolls back before its result can escape. Recovery, heartbeats and
        completion do not use this admission gate.
        """
        with self.store._transaction():
            decision = self.capacity_status(now_ns=now_ns)
            if isinstance(decision, DatabaseCapacityDecision):
                failure = (
                    "database_capacity_exceeded:"
                    + ",".join(decision.exceeded_dimensions)
                    if decision.hard_limit_exceeded
                    else None
                )
            else:
                failure = (
                    "control_capacity_hard_limit:"
                    + ",".join(decision.hard_limit_reasons)
                    if not decision.write_admitted
                    else None
                )
            changes = self.store.connection.total_changes
            yield
            if self.store.connection.total_changes != changes:
                if failure is not None:
                    raise EngineeringError(failure)
                after = self.capacity_status(now_ns=now_ns)
                if isinstance(after, DatabaseCapacityDecision):
                    if after.hard_limit_exceeded:
                        raise EngineeringError(
                            "database_capacity_exceeded:"
                            + ",".join(after.exceeded_dimensions)
                        )
                else:
                    dimensions = (
                        "database_bytes",
                        "wal_bytes",
                        "audit_events",
                        "active_claims",
                        "active_leases",
                    )
                    exceeded = tuple(
                        name
                        for name in dimensions
                        if getattr(after.measurement, name)
                        > getattr(self.capacity_policy, "hard_" + name)
                    )
                    if exceeded:
                        raise EngineeringError(
                            "control_capacity_hard_limit:" + ",".join(exceeded)
                        )

    @contextmanager
    def _receipt_window(self, *receipts: object, now_ns: int | None) -> Iterator[int]:
        """Narrow new observations without invalidating a retained acknowledgement.

        The owner still authenticates each exact receipt and immutable identity.
        A historical acknowledgement may return without writes. A window error
        rolls back any new observation before its result can be returned.
        """
        with self.store._transaction():
            now = self.store._now(now_ns)
            failure = None
            for receipt in receipts:
                try:
                    observed = getattr(receipt, "observed_unix_ns")
                    expires = getattr(receipt, "expires_unix_ns")
                except AttributeError:
                    raise EngineeringError("product_receipt_window_required") from None
                try:
                    validate_signed_window(
                        observed, expires, now, policy=self.clock_policy
                    )
                except EngineeringError as error:
                    if error.code == "invalid_time":
                        raise
                    failure = error
            changes = self.store.connection.total_changes
            yield now
            if failure is not None and self.store.connection.total_changes != changes:
                raise failure

    def capacity_state(
        self,
        policy: StoreCapacityPolicy = StoreCapacityPolicy(),
        *,
        calibrate: bool = False,
    ) -> dict[str, object]:
        if type(calibrate) is not bool:
            raise EngineeringError("invalid_capacity_calibration_request")
        if calibrate:
            self._capacity_monitor.reconcile()
        return evaluate_store_capacity(
            self.store, policy, monitor=self._capacity_monitor
        )

    def create_audit_checkpoint(self, *, now_ns: int | None = None) -> AuditCheckpoint:
        return create_audit_checkpoint(self.store, now_ns=now_ns)

    def verify_audit_suffix(
        self,
        checkpoint: AuditCheckpoint,
        *,
        budget: AuditVerificationBudget = AuditVerificationBudget(),
        through: AuditReadCut | None = None,
    ) -> dict[str, object]:
        return verify_audit_suffix(
            self.store, checkpoint, budget=budget, through=through
        )

    def verify_audit_suffix_page(
        self,
        checkpoint: AuditCheckpoint,
        *,
        budget: AuditVerificationBudget = AuditVerificationBudget(),
        through: AuditReadCut | None = None,
    ) -> AuditSuffixPage:
        return verify_audit_suffix_page(
            self.store, checkpoint, budget=budget, through=through
        )

    def renew_worker_registration(
        self,
        receipt: WorkerRegistrationRenewalReceipt,
        *,
        now_ns: int | None = None,
        clock_policy: ClockSkewPolicy = STRICT_CLOCK_SKEW_POLICY,
    ) -> str:
        with self._receipt_window(receipt, now_ns=now_ns) as now_ns:
            return renew_worker_registration(
                self.store,
                receipt,
                self.trust_store,
                now_ns=now_ns,
                clock_policy=clock_policy,
            )

    def renew_worker(
        self,
        receipt: WorkerRegistrationRenewalReceipt
        | PredecessorBoundWorkerRegistrationRenewalReceipt
        | WorkerIdentityRenewalReceipt,
        *,
        now_ns: int | None = None,
    ) -> str | WorkerRegistrationRenewalDecision:
        """Verify each signed renewal format without rewriting its receipt."""
        with self._receipt_window(receipt, now_ns=now_ns) as now_ns:
            if isinstance(receipt, WorkerRegistrationRenewalReceipt):
                return renew_worker_registration(
                    self.store,
                    receipt,
                    self.trust_store,
                    now_ns=now_ns,
                    clock_policy=self.clock_policy,
                )
            age = self.clock_policy.max_observation_age_ns
            validity = self.clock_policy.max_validity_ns
            if isinstance(receipt, PredecessorBoundWorkerRegistrationRenewalReceipt):
                return renew_predecessor_bound_worker_registration(
                    self.store,
                    receipt,
                    self.trust_store,
                    now_ns=now_ns,
                    clock_policy=SignedClockSkewPolicy(
                        self.clock_policy.max_future_skew_ns,
                        2**63 - 1 if age is None else age,
                        2**63 - 1 if validity is None else validity,
                    ),
                )
            if isinstance(receipt, WorkerIdentityRenewalReceipt):
                return renew_worker_identity(
                    self.store,
                    receipt,
                    self.trust_store,
                    now_ns=now_ns,
                    clock_policy=ClockPolicy(
                        maximum_future_skew_ns=self.clock_policy.max_future_skew_ns,
                        maximum_observation_age_ns=2**63 - 1 if age is None else age,
                        minimum_validity_ns=self.clock_policy.min_validity_ns,
                        maximum_validity_ns=2**63 - 1 if validity is None else validity,
                    ),
                )
            raise EngineeringError("worker_registration_renewal_required")

    def admit_repository_envelope(
        self,
        envelope: WorkEnvelope,
        *,
        now_ns: int | None = None,
    ) -> WorkEnvelope:
        with self._new_work(now_ns=now_ns):
            now_ns = self.store._now(now_ns)
            return issue_repository_work_envelope(
                self.repository,
                self.store,
                envelope,
                expected_repository=self.expected_repository,
                now_ns=now_ns,
            )

    def acquire_lease(
        self,
        lease_id: str,
        envelope_id: str,
        holder: str,
        paths: Iterable[str],
        *,
        authority_epoch: int,
        expires_unix_ns: int,
        now_ns: int | None = None,
    ) -> LeaseReceipt:
        with self._new_work(now_ns=now_ns):
            now_ns = self.store._now(now_ns)
            return self.store.acquire_path_lease(
                lease_id,
                envelope_id,
                holder,
                paths,
                authority_epoch=authority_epoch,
                expires_unix_ns=expires_unix_ns,
                now_ns=now_ns,
            )

    def plan_work(
        self,
        envelope: WorkEnvelope,
        packages: Iterable[EngineeringWorkPackage],
        workers: Iterable[WorkerProfile],
        completion_receipts: Iterable[CompletionReceipt],
        capacity: EngineeringCapacity,
        *,
        generation_id: str,
        now_ns: int | None = None,
    ) -> EngineeringPlan:
        completion_values = bounded_tuple(
            completion_receipts, 4096, "completed_limit_exceeded"
        )
        with (
            self._new_work(now_ns=now_ns),
            self._receipt_window(*completion_values, now_ns=now_ns) as now_ns,
        ):
            return plan_engineering_work(
                self.store,
                envelope,
                packages,
                workers,
                completion_values,
                self.trust_store,
                capacity,
                generation_id=generation_id,
                now_ns=now_ns,
            )

    def plan_state(self, generation_id: str) -> EngineeringPlan:
        """Recover the immutable plan, rather than recomputing historical choices."""

        with self.store._transaction():
            plan = _load_plan(self.store, generation_id)
            return EngineeringPlan(
                generation_id,
                plan["envelopeId"],
                tuple(
                    EngineeringAssignment(
                        **{**row, "review_roles": tuple(row["review_roles"])}
                    )
                    for row in plan["assignments"]
                ),
                tuple(tuple(row) for row in plan["blocked"]),
                tuple(plan["integrationOrder"]),
                tuple(MergeQueueProposal(**row) for row in plan["mergeQueue"]),
                semantic_digest(plan),
                plan["completionFrontierDigest"],
            )

    def observe_external_completion(
        self,
        claim_id: str,
        completion: CompletionReceipt,
        *,
        now_ns: int | None = None,
    ) -> WorkerClaim:
        """Bind an external completion observation to the claim-owned envelope."""

        with self._receipt_window(completion, now_ns=now_ns) as now_ns:
            row = self.store.connection.execute(
                "SELECT e.* FROM work_envelopes e "
                "JOIN assignment_generations a ON a.envelope_id=e.envelope_id "
                "JOIN worker_claims c ON c.generation_id=a.generation_id "
                "WHERE c.claim_id=?",
                (claim_id,),
            ).fetchone()
            if row is None:
                raise EngineeringError("unknown_worker_claim")
            envelope = WorkEnvelope(
                row["envelope_id"],
                row["source_commit"],
                row["source_tree"],
                row["objective_digest"],
                row["contract_digest"],
                row["owner"],
                tuple(json.loads(row["allowed_paths_json"])),
                tuple(json.loads(row["denied_authorities_json"])),
                row["maximum_assignments"],
                row["expires_unix_ns"],
                row["revision"],
            )
            if semantic_digest(asdict(envelope)) != row["semantic_digest"]:
                raise EngineeringError("completion_envelope_binding_mismatch")
            return observe_claim_completion(
                self.store,
                claim_id,
                envelope,
                completion,
                self.trust_store,
                now_ns=now_ns,
            )

    def startup_reconcile(
        self,
        *,
        now_ns: int | None = None,
    ) -> WorkerRecoveryReport:
        self._startup_reconciled = False
        report = recover_worker_lifecycle(self.store, now_ns=now_ns)
        self._capacity_monitor.reconcile()
        self._startup_recovery_report = report
        self._startup_reconciled = True
        return report

    def worker_capacity(self, worker_id: str) -> WorkerCapacityUsage:
        return worker_capacity_usage(self.store, worker_id)

    def register_worker(
        self,
        receipt: WorkerRegistrationReceipt,
        *,
        now_ns: int | None = None,
    ) -> str:
        with (
            self._new_work(now_ns=now_ns),
            self._receipt_window(receipt, now_ns=now_ns) as now_ns,
        ):
            return register_worker(
                self.store,
                receipt,
                self.trust_store,
                now_ns=now_ns,
            )

    def claim(
        self,
        generation_id: str,
        package_id: str,
        worker_id: str,
        lease_id: str,
        *,
        heartbeat_ttl_ns: int,
        now_ns: int | None = None,
    ) -> WorkerClaim:
        with self._new_work(now_ns=now_ns):
            now_ns = self.store._now(now_ns)
            if not self._startup_reconciled:
                raise EngineeringError("product_startup_reconciliation_required")
            return claim_assignment(
                self.store,
                generation_id,
                package_id,
                worker_id,
                lease_id,
                heartbeat_ttl_ns=heartbeat_ttl_ns,
                now_ns=now_ns,
            )

    def heartbeat(
        self,
        receipt: WorkerHeartbeatReceipt,
        *,
        heartbeat_ttl_ns: int,
        now_ns: int | None = None,
    ) -> WorkerClaim:
        with self._receipt_window(receipt, now_ns=now_ns) as now_ns:
            return heartbeat_claim(
                self.store,
                receipt,
                self.trust_store,
                heartbeat_ttl_ns=heartbeat_ttl_ns,
                now_ns=now_ns,
            )

    def submit_result(
        self,
        receipt: WorkerResultReceipt,
        *,
        now_ns: int | None = None,
    ) -> WorkerClaim:
        with self._receipt_window(receipt, now_ns=now_ns) as now_ns:
            return submit_worker_result(
                self.store,
                receipt,
                self.trust_store,
                now_ns=now_ns,
            )

    def observe_completion(
        self,
        claim_id: str,
        envelope: WorkEnvelope,
        completion: CompletionReceipt,
        *,
        now_ns: int | None = None,
    ) -> WorkerClaim:
        with self._receipt_window(completion, now_ns=now_ns) as now_ns:
            return observe_claim_completion(
                self.store,
                claim_id,
                envelope,
                completion,
                self.trust_store,
                now_ns=now_ns,
            )

    def claim_state(self, claim_id: str) -> WorkerClaim:
        return worker_claim(self.store, claim_id)

    def completion_observation_digest(self, claim_id: str) -> str:
        return worker_completion_observation_digest(self.store, claim_id)

    def publish_integration_queue(
        self,
        plan: EngineeringPlan,
        *,
        queue_generation_id: str,
        base_commit: str,
        base_tree: str,
        now_ns: int | None = None,
    ) -> IntegrationQueueGeneration:
        with self._new_work(now_ns=now_ns):
            now_ns = self.store._now(now_ns)
            return publish_integration_queue(
                self.store,
                plan,
                queue_generation_id=queue_generation_id,
                base_commit=base_commit,
                base_tree=base_tree,
                now_ns=now_ns,
            )

    def reconcile_integration(
        self,
        queue_generation_id: str,
        package_id: str,
        *,
        current_base_commit: str,
        current_base_tree: str,
        stage_receipt: IntegrationStageReceipt | None = None,
        terminal_outcome: str | None = None,
        terminal_receipt: IntegrationTerminalReceipt | None = None,
        now_ns: int | None = None,
    ) -> IntegrationQueueItem:
        receipts = tuple(
            value for value in (stage_receipt, terminal_receipt) if value is not None
        )
        with self._receipt_window(*receipts, now_ns=now_ns) as now_ns:
            if stage_receipt is not None:
                if terminal_outcome is not None or terminal_receipt is not None:
                    raise ValueError("integration_stage_terminal_mix")
                return observe_integration_stage(
                    self.store,
                    queue_generation_id,
                    package_id,
                    current_base_commit=current_base_commit,
                    current_base_tree=current_base_tree,
                    receipt=stage_receipt,
                    trust_store=self.trust_store,
                    now_ns=now_ns,
                )
            return reconcile_integration_item(
                self.store,
                queue_generation_id,
                package_id,
                current_base_commit=current_base_commit,
                current_base_tree=current_base_tree,
                terminal_outcome=terminal_outcome,
                terminal_receipt=terminal_receipt,
                trust_store=self.trust_store,
                now_ns=now_ns,
            )

    def integration_item(
        self, queue_generation_id: str, package_id: str
    ) -> IntegrationQueueItem:
        return integration_queue_item(self.store, queue_generation_id, package_id)

    def audit_anchor(self) -> _AuditAnchor:
        return self.store.audit_anchor()
