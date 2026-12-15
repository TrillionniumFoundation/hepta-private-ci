from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
import tempfile
import unittest

from control_engineering_v2 import (
    CompletionReceipt,
    EngineeringCapacity,
    EngineeringStore,
    EngineeringError,
    revoke_worker,
    EngineeringWorkPackage,
    HmacTrustStore,
    ReviewCapacity,
    WorkerHeartbeatReceipt,
    WorkerProfile,
    WorkerRegistrationReceipt,
    WorkerResultReceipt,
    WorkEnvelope,
    claim_assignment,
    expire_stale_claims,
    heartbeat_claim,
    observe_claim_completion,
    plan_engineering_work,
    register_worker,
    submit_worker_result,
    worker_capacity_usage,
)
from control_engineering_v2.control_plane import DENIED_AUTHORITIES


class WorkerLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.now = 1_000_000_000
        self.envelope = WorkEnvelope(
            "env",
            "a" * 40,
            "b" * 40,
            "c" * 64,
            "d" * 64,
            "developer-productivity",
            ("src",),
            tuple(sorted(DENIED_AUTHORITIES)),
            4,
            self.now + 10_000_000_000,
        )
        self.trust = HmacTrustStore(
            {
                ("engineering_worker_identity", "identity-key"): b"identity",
                ("worker-a", "worker-key"): b"worker",
                ("ci_executor", "ci-key"): b"ci",
            }
        )

    def register(self, store, capacity_units=4):
        value = WorkerRegistrationReceipt(
            "worker-a",
            "worker-key",
            ("python",),
            capacity_units,
            ("src",),
            "engineering_worker_identity",
            "identity-key",
            self.now - 1,
            self.now + 9_000_000_000,
        )
        value = replace(
            value,
            signature=self.trust.sign(value, value.issuer, value.signing_identity),
        )
        register_worker(store, value, self.trust, now_ns=self.now)

    def plan_and_lease(self, store):
        store.issue_work_envelope(self.envelope, now_ns=self.now)
        plan = plan_engineering_work(
            store,
            self.envelope,
            (
                EngineeringWorkPackage(
                    0,
                    "package-a",
                    (),
                    ("src/package-a",),
                    required_skills=("python",),
                    capacity_units=1,
                    ci_units=1,
                    review_roles=("architecture",),
                    expected_value_q32=100,
                ),
            ),
            (WorkerProfile("worker-a", ("python",), 4, ("src",)),),
            (),
            self.trust,
            EngineeringCapacity(1, (ReviewCapacity("architecture", 1),)),
            generation_id="generation-a",
            now_ns=self.now,
        )
        self.assertEqual(plan.assignments[0].worker_id, "worker-a")
        lease = store.acquire_path_lease(
            "lease-a",
            "env",
            "worker-a",
            ("src/package-a",),
            authority_epoch=1,
            expires_unix_ns=self.now + 8_000_000_000,
            now_ns=self.now + 1,
        )
        return plan, lease

    def heartbeat(self, claim, observed):
        value = WorkerHeartbeatReceipt(
            "worker-a",
            "worker-key",
            claim.claim_id,
            claim.claim_fence,
            claim.revision,
            observed,
            observed + 1_000_000_000,
        )
        return replace(
            value,
            signature=self.trust.sign(
                value, value.worker_id, value.worker_signing_identity
            ),
        )

    def result(self, claim, observed, outcome):
        value = WorkerResultReceipt(
            "worker-a",
            "worker-key",
            claim.claim_id,
            claim.claim_fence,
            claim.revision,
            "e" * 64,
            outcome,
            observed,
            observed + 1_000_000_000,
        )
        return replace(
            value,
            signature=self.trust.sign(
                value, value.worker_id, value.worker_signing_identity
            ),
        )

    def completion(self, store, claim, observed):
        generation = store.connection.execute(
            "SELECT semantic_digest FROM assignment_generations WHERE generation_id=?",
            (claim.generation_id,),
        ).fetchone()
        value = CompletionReceipt(
            claim.package_id,
            self.envelope.source_commit,
            self.envelope.source_tree,
            claim.generation_id,
            str(generation[0]),
            "e" * 64,
            "ci_executor",
            "ci-key",
            observed,
            observed + 1_000_000_000,
            True,
        )
        return replace(
            value,
            signature=self.trust.sign(value, value.issuer, value.signing_identity),
        )

    def test_revocation_rejects_boolean_revision_without_effects(self):
        with tempfile.TemporaryDirectory() as temporary:
            with EngineeringStore(Path(temporary) / "owner.sqlite3") as store:
                self.register(store)
                before = store.audit_anchor()
                with self.assertRaises(EngineeringError):
                    revoke_worker(
                        store, "worker-a", expected_revision=True, now_ns=self.now
                    )
                self.assertEqual(before, store.audit_anchor())
                self.assertEqual(
                    "active",
                    store.connection.execute(
                        "SELECT state FROM worker_registrations"
                    ).fetchone()[0],
                )

    def test_signed_worker_scalars_reject_aliases_and_overflow_atomically(self):
        for kind, field, invalid in (
            ("heartbeat", "claim_fence", True),
            ("heartbeat", "expected_revision", True),
            ("heartbeat", "expires_unix_ns", 2**63),
            ("result", "claim_fence", True),
            ("result", "expires_unix_ns", 2**63),
        ):
            with (
                self.subTest(kind=kind, field=field),
                tempfile.TemporaryDirectory() as temporary,
            ):
                with EngineeringStore(Path(temporary) / "owner.sqlite3") as store:
                    self.register(store)
                    self.plan_and_lease(store)
                    claim = claim_assignment(
                        store,
                        "generation-a",
                        "package-a",
                        "worker-a",
                        "lease-a",
                        heartbeat_ttl_ns=1_000_000_000,
                        now_ns=self.now + 2,
                    )
                    if kind == "result":
                        claim = heartbeat_claim(
                            store,
                            self.heartbeat(claim, self.now + 3),
                            self.trust,
                            heartbeat_ttl_ns=1_000_000_000,
                            now_ns=self.now + 3,
                        )
                    receipt = (
                        self.heartbeat(claim, self.now + 4)
                        if kind == "heartbeat"
                        else self.result(claim, self.now + 4, "success")
                    )
                    receipt = replace(receipt, **{field: invalid})
                    receipt = replace(
                        receipt,
                        signature=self.trust.sign(
                            receipt, receipt.worker_id, receipt.worker_signing_identity
                        ),
                    )
                    before = store.audit_anchor()
                    operation = (
                        heartbeat_claim if kind == "heartbeat" else submit_worker_result
                    )
                    with self.assertRaises(EngineeringError):
                        operation(
                            store,
                            receipt,
                            self.trust,
                            now_ns=self.now + 4,
                            **(
                                {"heartbeat_ttl_ns": 1_000_000_000}
                                if kind == "heartbeat"
                                else {}
                            ),
                        )
                    self.assertEqual(before, store.audit_anchor())
                    self.assertEqual(
                        claim.revision,
                        store.connection.execute(
                            "SELECT revision FROM worker_claims"
                        ).fetchone()[0],
                    )

    def test_worker_recovery_rejects_unrepresentable_time(self):
        with tempfile.TemporaryDirectory() as temporary:
            with EngineeringStore(Path(temporary) / "owner.sqlite3") as store:
                with self.assertRaises(EngineeringError):
                    expire_stale_claims(store, now_ns=2**63)

    def test_claim_heartbeat_worker_result_and_independent_completion(self):
        with tempfile.TemporaryDirectory() as temporary:
            with EngineeringStore(Path(temporary) / "engineering.sqlite3") as store:
                self.register(store)
                _plan, _lease = self.plan_and_lease(store)
                claim = claim_assignment(
                    store,
                    "generation-a",
                    "package-a",
                    "worker-a",
                    "lease-a",
                    heartbeat_ttl_ns=1_000_000_000,
                    now_ns=self.now + 2,
                )
                running = heartbeat_claim(
                    store,
                    self.heartbeat(claim, self.now + 3),
                    self.trust,
                    heartbeat_ttl_ns=1_000_000_000,
                    now_ns=self.now + 3,
                )
                submitted = submit_worker_result(
                    store,
                    self.result(running, self.now + 4, "success"),
                    self.trust,
                    now_ns=self.now + 4,
                )
                self.assertEqual(submitted.state, "result_submitted")
                self.assertNotEqual(submitted.state, "completed_observed")
                completed = observe_claim_completion(
                    store,
                    submitted.claim_id,
                    self.envelope,
                    self.completion(store, submitted, self.now + 5),
                    self.trust,
                    now_ns=self.now + 5,
                )
                self.assertEqual(completed.state, "completed_observed")

    def test_ack_loss_replays_are_idempotent_across_reopen(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "engineering.sqlite3"
            with EngineeringStore(path) as store:
                self.register(store)
                self.plan_and_lease(store)
                claim = claim_assignment(
                    store,
                    "generation-a",
                    "package-a",
                    "worker-a",
                    "lease-a",
                    heartbeat_ttl_ns=1_000_000_000,
                    now_ns=self.now + 2,
                )
                claim_anchor = store.audit_anchor()
                self.assertEqual(
                    claim_assignment(
                        store,
                        "generation-a",
                        "package-a",
                        "worker-a",
                        "lease-a",
                        heartbeat_ttl_ns=1_000_000_000,
                        now_ns=self.now + 2,
                    ),
                    claim,
                )
                self.assertEqual(store.audit_anchor(), claim_anchor)

                heartbeat = self.heartbeat(claim, self.now + 3)
                running = heartbeat_claim(
                    store,
                    heartbeat,
                    self.trust,
                    heartbeat_ttl_ns=1_000_000_000,
                    now_ns=self.now + 3,
                )
                heartbeat_anchor = store.audit_anchor()
                self.assertEqual(
                    heartbeat_claim(
                        store,
                        heartbeat,
                        self.trust,
                        heartbeat_ttl_ns=1_000_000_000,
                        now_ns=self.now + 3,
                    ),
                    running,
                )
                self.assertEqual(store.audit_anchor(), heartbeat_anchor)

                result = self.result(running, self.now + 4, "success")
                submitted = submit_worker_result(
                    store,
                    result,
                    self.trust,
                    now_ns=self.now + 4,
                )
                result_anchor = store.audit_anchor()
                self.assertEqual(
                    submit_worker_result(
                        store,
                        result,
                        self.trust,
                        now_ns=self.now + 4,
                    ),
                    submitted,
                )
                self.assertEqual(store.audit_anchor(), result_anchor)

                completion = self.completion(store, submitted, self.now + 5)
                completed = observe_claim_completion(
                    store,
                    submitted.claim_id,
                    self.envelope,
                    completion,
                    self.trust,
                    now_ns=self.now + 5,
                )
                completion_anchor = store.audit_anchor()
                self.assertEqual(
                    observe_claim_completion(
                        store,
                        submitted.claim_id,
                        self.envelope,
                        completion,
                        self.trust,
                        now_ns=self.now + 6,
                    ),
                    completed,
                )
                self.assertEqual(
                    submit_worker_result(
                        store,
                        result,
                        self.trust,
                        now_ns=self.now + 6,
                    ),
                    completed,
                )
                self.assertEqual(store.audit_anchor(), completion_anchor)
                self.assertEqual(
                    store.connection.execute(
                        "SELECT COUNT(*) FROM worker_completion_observations "
                        "WHERE claim_id=?",
                        (completed.claim_id,),
                    ).fetchone()[0],
                    1,
                )

            with EngineeringStore(path) as reopened:
                reopen_anchor = reopened.audit_anchor()
                replayed = observe_claim_completion(
                    reopened,
                    completed.claim_id,
                    self.envelope,
                    completion,
                    self.trust,
                    now_ns=self.now + 2_000_000_000,
                )
                self.assertEqual(replayed, completed)
                self.assertEqual(reopened.audit_anchor(), reopen_anchor)
                self.assertEqual(
                    reopened.connection.execute(
                        "SELECT COUNT(*) FROM worker_completion_observations "
                        "WHERE claim_id=?",
                        (completed.claim_id,),
                    ).fetchone()[0],
                    1,
                )

    def test_result_after_heartbeat_deadline_is_rejected_before_reconcile(self):
        with tempfile.TemporaryDirectory() as temporary:
            with EngineeringStore(Path(temporary) / "engineering.sqlite3") as store:
                self.register(store)
                self.plan_and_lease(store)
                claim = claim_assignment(
                    store,
                    "generation-a",
                    "package-a",
                    "worker-a",
                    "lease-a",
                    heartbeat_ttl_ns=10,
                    now_ns=self.now + 2,
                )
                running = heartbeat_claim(
                    store,
                    self.heartbeat(claim, self.now + 3),
                    self.trust,
                    heartbeat_ttl_ns=10,
                    now_ns=self.now + 3,
                )
                with self.assertRaisesRegex(ValueError, "claim_heartbeat_expired"):
                    submit_worker_result(
                        store,
                        self.result(running, self.now + 13, "success"),
                        self.trust,
                        now_ns=self.now + 13,
                    )

    def test_expired_claim_acknowledgement_does_not_redispatch_stale_fence(self):
        with tempfile.TemporaryDirectory() as temporary:
            with EngineeringStore(Path(temporary) / "engineering.sqlite3") as store:
                self.register(store)
                self.plan_and_lease(store)
                claim = claim_assignment(
                    store,
                    "generation-a",
                    "package-a",
                    "worker-a",
                    "lease-a",
                    heartbeat_ttl_ns=10,
                    now_ns=self.now + 2,
                )
                anchor = store.audit_anchor()
                with self.assertRaisesRegex(ValueError, "claim_heartbeat_expired"):
                    claim_assignment(
                        store,
                        "generation-a",
                        "package-a",
                        "worker-a",
                        "lease-a",
                        heartbeat_ttl_ns=10,
                        now_ns=self.now + 12,
                    )
                self.assertEqual(store.audit_anchor(), anchor)
                self.assertEqual(
                    worker_capacity_usage(store, "worker-a").reserved_units, 1
                )
                self.assertEqual(
                    expire_stale_claims(store, now_ns=self.now + 12), (claim.claim_id,)
                )
                retry = claim_assignment(
                    store,
                    "generation-a",
                    "package-a",
                    "worker-a",
                    "lease-a",
                    heartbeat_ttl_ns=10,
                    now_ns=self.now + 13,
                )
                self.assertEqual(
                    (retry.attempt, retry.claim_fence), (2, claim.claim_fence + 1)
                )

    def test_completion_cannot_extend_persisted_envelope_window(self):
        with tempfile.TemporaryDirectory() as temporary:
            with EngineeringStore(Path(temporary) / "engineering.sqlite3") as store:
                self.register(store)
                self.plan_and_lease(store)
                claim = claim_assignment(
                    store,
                    "generation-a",
                    "package-a",
                    "worker-a",
                    "lease-a",
                    heartbeat_ttl_ns=1_000_000_000,
                    now_ns=self.now + 2,
                )
                running = heartbeat_claim(
                    store,
                    self.heartbeat(claim, self.now + 3),
                    self.trust,
                    heartbeat_ttl_ns=1_000_000_000,
                    now_ns=self.now + 3,
                )
                submitted = submit_worker_result(
                    store,
                    self.result(running, self.now + 4, "success"),
                    self.trust,
                    now_ns=self.now + 4,
                )
                forged = replace(
                    self.envelope, expires_unix_ns=self.now + 20_000_000_000
                )
                anchor = store.audit_anchor()
                with self.assertRaisesRegex(
                    ValueError, "orchestration_envelope_binding_mismatch"
                ):
                    observe_claim_completion(
                        store,
                        submitted.claim_id,
                        forged,
                        self.completion(store, submitted, self.now + 5),
                        self.trust,
                        now_ns=self.now + 5,
                    )
                observed = self.now + 11_000_000_000
                with self.assertRaisesRegex(ValueError, "expired_envelope"):
                    observe_claim_completion(
                        store,
                        submitted.claim_id,
                        forged,
                        self.completion(store, submitted, observed),
                        self.trust,
                        now_ns=observed,
                    )
                self.assertEqual(store.audit_anchor(), anchor)
                self.assertEqual(
                    store.connection.execute(
                        "SELECT state,result_digest FROM worker_claims WHERE claim_id=?",
                        (claim.claim_id,),
                    ).fetchone()[:],
                    (submitted.state, submitted.result_digest),
                )
                self.assertEqual(
                    store.connection.execute(
                        "SELECT COUNT(*) FROM worker_completion_observations"
                    ).fetchone()[0],
                    0,
                )

    def test_timeout_requeues_but_semantic_failure_never_retries(self):
        with tempfile.TemporaryDirectory() as temporary:
            with EngineeringStore(Path(temporary) / "engineering.sqlite3") as store:
                self.register(store)
                self.plan_and_lease(store)
                first = claim_assignment(
                    store,
                    "generation-a",
                    "package-a",
                    "worker-a",
                    "lease-a",
                    heartbeat_ttl_ns=10,
                    now_ns=self.now + 2,
                )
                self.assertEqual(
                    expire_stale_claims(store, now_ns=self.now + 12),
                    (first.claim_id,),
                )
                second = claim_assignment(
                    store,
                    "generation-a",
                    "package-a",
                    "worker-a",
                    "lease-a",
                    heartbeat_ttl_ns=1_000_000_000,
                    now_ns=self.now + 13,
                )
                self.assertEqual(second.attempt, 2)
                running = heartbeat_claim(
                    store,
                    self.heartbeat(second, self.now + 14),
                    self.trust,
                    heartbeat_ttl_ns=1_000_000_000,
                    now_ns=self.now + 14,
                )
                failed = submit_worker_result(
                    store,
                    self.result(running, self.now + 15, "semantic_failure"),
                    self.trust,
                    now_ns=self.now + 15,
                )
                self.assertEqual(failed.state, "failed")
                with self.assertRaisesRegex(ValueError, "assignment_already_claimed"):
                    claim_assignment(
                        store,
                        "generation-a",
                        "package-a",
                        "worker-a",
                        "lease-a",
                        heartbeat_ttl_ns=1_000_000_000,
                        now_ns=self.now + 16,
                    )

    def test_cross_generation_capacity_is_atomic_persistent_and_released_once(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "engineering.sqlite3"
            with EngineeringStore(path) as store:
                self.register(store, capacity_units=1)
                store.issue_work_envelope(self.envelope, now_ns=self.now)
                plans = []
                for index in range(2):
                    package_id = f"package-{index}"
                    package_path = f"src/{package_id}"
                    generation_id = f"generation-{index}"
                    plan = plan_engineering_work(
                        store,
                        self.envelope,
                        (
                            EngineeringWorkPackage(
                                0,
                                package_id,
                                (),
                                (package_path,),
                                required_skills=("python",),
                                capacity_units=1,
                                ci_units=1,
                                review_roles=("architecture",),
                            ),
                        ),
                        (WorkerProfile("worker-a", ("python",), 1, ("src",)),),
                        (),
                        self.trust,
                        EngineeringCapacity(1, (ReviewCapacity("architecture", 1),)),
                        generation_id=generation_id,
                        now_ns=self.now + index,
                    )
                    self.assertEqual(len(plan.assignments), 1)
                    store.acquire_path_lease(
                        f"lease-{index}",
                        self.envelope.envelope_id,
                        "worker-a",
                        (package_path,),
                        authority_epoch=1,
                        expires_unix_ns=self.now + 8_000_000_000,
                        now_ns=self.now + index + 2,
                    )
                    plans.append((generation_id, package_id, f"lease-{index}"))

            def claim(value):
                generation_id, package_id, lease_id = value
                with EngineeringStore(path) as store:
                    try:
                        result = claim_assignment(
                            store,
                            generation_id,
                            package_id,
                            "worker-a",
                            lease_id,
                            heartbeat_ttl_ns=100,
                            now_ns=self.now + 10,
                        )
                        return ("claimed", result.claim_id, generation_id)
                    except ValueError as error:
                        return (str(error), "", generation_id)

            with ThreadPoolExecutor(max_workers=2) as executor:
                outcomes = list(executor.map(claim, plans))
            self.assertEqual(
                sorted(row[0] for row in outcomes),
                ["claimed", "worker_capacity_exhausted"],
            )
            winner = next(row for row in outcomes if row[0] == "claimed")
            loser = next(row for row in outcomes if row[0] != "claimed")

            with EngineeringStore(path) as reopened:
                usage = worker_capacity_usage(reopened, "worker-a")
                self.assertEqual((usage.reserved_units, usage.available_units), (1, 0))
                blocked_plan = plan_engineering_work(
                    reopened,
                    self.envelope,
                    (
                        EngineeringWorkPackage(
                            0,
                            "package-blocked",
                            (),
                            ("src/package-blocked",),
                            required_skills=("python",),
                            capacity_units=1,
                            ci_units=1,
                            review_roles=("architecture",),
                        ),
                    ),
                    (WorkerProfile("worker-a", ("python",), 1, ("src",)),),
                    (),
                    self.trust,
                    EngineeringCapacity(1, (ReviewCapacity("architecture", 1),)),
                    generation_id="generation-blocked",
                    now_ns=self.now + 20,
                )
                self.assertEqual(blocked_plan.assignments, ())
                self.assertEqual(
                    dict(blocked_plan.blocked)["package-blocked"],
                    "worker_skill_or_capacity",
                )
                self.assertEqual(
                    expire_stale_claims(reopened, now_ns=self.now + 111),
                    (winner[1],),
                )
                self.assertEqual(
                    expire_stale_claims(reopened, now_ns=self.now + 112),
                    (),
                )
                usage = worker_capacity_usage(reopened, "worker-a")
                self.assertEqual((usage.reserved_units, usage.available_units), (0, 1))
                retry = claim_assignment(
                    reopened,
                    loser[2],
                    next(value[1] for value in plans if value[0] == loser[2]),
                    "worker-a",
                    next(value[2] for value in plans if value[0] == loser[2]),
                    heartbeat_ttl_ns=1_000_000_000,
                    now_ns=self.now + 113,
                )
                self.assertEqual(retry.state, "claimed")
                self.assertEqual(
                    worker_capacity_usage(reopened, "worker-a").reserved_units, 1
                )

    def test_claim_requires_registered_assigned_worker_and_fenced_lease(self):
        with tempfile.TemporaryDirectory() as temporary:
            with EngineeringStore(Path(temporary) / "engineering.sqlite3") as store:
                self.plan_and_lease(store)
                with self.assertRaisesRegex(ValueError, "worker_not_active"):
                    claim_assignment(
                        store,
                        "generation-a",
                        "package-a",
                        "worker-a",
                        "lease-a",
                        heartbeat_ttl_ns=1_000_000_000,
                        now_ns=self.now + 2,
                    )


if __name__ == "__main__":
    unittest.main()
