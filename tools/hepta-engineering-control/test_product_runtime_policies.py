from dataclasses import replace
import unittest

from control_engineering_v2 import (
    ClockSkewPolicy,
    DatabaseCapacityPolicy,
    EngineeringError,
    PredecessorBoundWorkerRegistrationRenewalReceipt,
    REFERENCE_CONTROL_CAPACITY_POLICY,
    WorkerHeartbeatReceipt,
    WorkerIdentityRenewalReceipt,
    WorkerResultReceipt,
)
from test_product_claim_admission import ProductClaimAdmissionTests


class ProductRuntimePolicyTests(unittest.TestCase):
    def setUp(self):
        self.fixture = ProductClaimAdmissionTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)

    def signed(self, receipt):
        issuer = getattr(receipt, "issuer", "worker")
        identity = getattr(receipt, "signing_identity", "worker-key")
        return replace(
            receipt, signature=self.fixture.trust.sign(receipt, issuer, identity)
        )

    def test_capacity_ceiling_keeps_acknowledgement_and_recovery_available(self):
        fixture = self.fixture
        first = fixture.plan("first", "src/first")
        pending = fixture.plan("pending", "src/pending")
        fixture.lease()
        claim = fixture.claim(first)
        anchor = fixture.product.audit_anchor()
        fixture.product.capacity_policy = replace(
            REFERENCE_CONTROL_CAPACITY_POLICY,
            migration_audit_events=anchor["sequence"],
            hard_audit_events=anchor["sequence"],
        )
        self.assertEqual(fixture.claim(first, now=fixture.now + 3), claim)
        self.assertEqual(fixture.product.plan_state(first.generation_id), first)
        with self.assertRaisesRegex(EngineeringError, "control_capacity_hard_limit"):
            fixture.claim(pending, now=fixture.now + 3)
        self.assertEqual(fixture.product.audit_anchor(), anchor)
        self.assertEqual(fixture.product.worker_capacity("worker").reserved_units, 1)
        heartbeat = self.signed(
            WorkerHeartbeatReceipt(
                "worker",
                "worker-key",
                claim.claim_id,
                claim.claim_fence,
                claim.revision,
                fixture.now + 4,
                fixture.now + 1000,
            )
        )
        running = fixture.product.heartbeat(
            heartbeat, heartbeat_ttl_ns=100, now_ns=fixture.now + 4
        )
        self.assertEqual(running.state, "running")
        fixture.product.startup_reconcile(now_ns=fixture.now + 5)
        self.assertTrue(fixture.product.ready)
        self.assertEqual(fixture.product.claim_state(claim.claim_id), running)

    def test_database_ceiling_rolls_back_an_addition_that_would_exceed_it(self):
        fixture = self.fixture
        first = fixture.plan("first", "src/first")
        pending = fixture.plan("pending", "src/pending")
        fixture.lease()
        claim = fixture.claim(first)
        fixture.product.capacity_policy = DatabaseCapacityPolicy(
            maximum_active_reservations=1
        )
        anchor = fixture.product.audit_anchor()
        self.assertFalse(fixture.product.database_capacity().hard_limit_exceeded)
        with self.assertRaisesRegex(
            EngineeringError, "database_capacity_exceeded:active_reservations"
        ):
            fixture.claim(pending, now=fixture.now + 3)
        self.assertEqual(fixture.product.audit_anchor(), anchor)
        self.assertEqual(fixture.product.worker_capacity("worker").reserved_units, 1)
        self.assertEqual(fixture.claim(first, now=fixture.now + 4), claim)

    def test_narrower_receipt_window_retains_exact_result_acknowledgement(self):
        fixture = self.fixture
        first = fixture.plan("first", "src/first")
        pending = fixture.plan("pending", "src/pending")
        fixture.lease()
        claim = fixture.claim(first)
        heartbeat = self.signed(
            WorkerHeartbeatReceipt(
                "worker",
                "worker-key",
                claim.claim_id,
                claim.claim_fence,
                claim.revision,
                fixture.now + 3,
                fixture.now + 1000,
            )
        )
        running = fixture.product.heartbeat(
            heartbeat, heartbeat_ttl_ns=100, now_ns=fixture.now + 3
        )
        receipt = self.signed(
            WorkerResultReceipt(
                "worker",
                "worker-key",
                running.claim_id,
                running.claim_fence,
                running.revision,
                "e" * 64,
                "success",
                fixture.now + 4,
                fixture.now + 1000,
            )
        )
        submitted = fixture.product.submit_result(receipt, now_ns=fixture.now + 4)
        fixture.product.clock_policy = ClockSkewPolicy(max_observation_age_ns=1)
        anchor = fixture.product.audit_anchor()
        self.assertEqual(
            fixture.product.submit_result(receipt, now_ns=fixture.now + 10), submitted
        )
        self.assertEqual(fixture.product.audit_anchor(), anchor)
        other = fixture.claim(pending, now=fixture.now + 10)
        stale_observation = self.signed(
            WorkerHeartbeatReceipt(
                "worker",
                "worker-key",
                other.claim_id,
                other.claim_fence,
                other.revision,
                fixture.now + 10,
                fixture.now + 1000,
            )
        )
        anchor = fixture.product.audit_anchor()
        with self.assertRaisesRegex(EngineeringError, "signed_observation_too_old"):
            fixture.product.heartbeat(
                stale_observation, heartbeat_ttl_ns=100, now_ns=fixture.now + 12
            )
        self.assertEqual(fixture.product.audit_anchor(), anchor)
        self.assertEqual(fixture.product.claim_state(other.claim_id), other)

    def test_distinct_signed_renewals_keep_one_owner_and_retained_receipt_identity(
        self,
    ):
        fixture = self.fixture
        row = fixture.product.store.connection.execute(
            "SELECT profile_digest FROM worker_registrations WHERE worker_id='worker'"
        ).fetchone()
        bound = self.signed(
            PredecessorBoundWorkerRegistrationRenewalReceipt(
                "worker",
                1,
                row[0],
                "worker-key",
                "worker-key-b",
                fixture.profile.skills,
                4,
                ("src",),
                "engineering_worker_identity",
                "identity-key",
                fixture.now + 1,
                fixture.envelope.expires_unix_ns + 100,
            )
        )
        digest = fixture.product.renew_worker(bound, now_ns=fixture.now + 1)
        identity = self.signed(
            WorkerIdentityRenewalReceipt(
                "worker",
                2,
                digest,
                "worker-key-b",
                "worker-key-c",
                fixture.profile.skills,
                4,
                ("src",),
                "engineering_worker_identity",
                "identity-key",
                fixture.now + 2,
                fixture.envelope.expires_unix_ns + 200,
                "scheduled_rotation",
            )
        )
        decision = fixture.product.renew_worker(identity, now_ns=fixture.now + 2)
        self.assertTrue(decision.key_rotated)
        self.assertEqual(decision.revision, 3)
        anchor = fixture.product.audit_anchor()
        self.assertEqual(
            fixture.product.renew_worker(bound, now_ns=fixture.now + 3), digest
        )
        replay = fixture.product.renew_worker(identity, now_ns=fixture.now + 4)
        self.assertEqual(replay, replace(decision, replayed=True))
        self.assertEqual(fixture.product.audit_anchor(), anchor)
        row = fixture.product.store.connection.execute(
            "SELECT worker_id,revision,worker_signing_identity FROM worker_registrations"
        ).fetchall()
        self.assertEqual(
            [tuple(value) for value in row], [("worker", 3, "worker-key-c")]
        )


if __name__ == "__main__":
    unittest.main()
