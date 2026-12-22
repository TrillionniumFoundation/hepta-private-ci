"""Durable worker-profile and queue bindings to the authoritative plan."""

from dataclasses import asdict, replace
import json
from pathlib import Path
import tempfile
import unittest

from control_engineering_v2 import (
    EngineeringCapacity,
    EngineeringError,
    EngineeringStore,
    EngineeringWorkPackage,
    HmacTrustStore,
    WorkerProfile,
    WorkerRegistrationReceipt,
    WorkEnvelope,
    claim_assignment,
    integration_context_binding,
    integration_queue_item,
    plan_engineering_work,
    publish_integration_queue,
    register_worker,
    semantic_digest,
    worker_capacity_usage,
)
from control_engineering_v2.control_plane import DENIED_AUTHORITIES, canonical_json


class OrchestrationPlanBindingTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="hepta-plan-binding-")
        self.addCleanup(temporary.cleanup)
        self.path = Path(temporary.name) / "engineering.sqlite3"
        self.now = 1_000_000
        self.envelope = WorkEnvelope(
            "env", "a" * 40, "b" * 40, "c" * 64, "d" * 64, "owner",
            ("src",), tuple(sorted(DENIED_AUTHORITIES)), 4, self.now + 1_000,
        )
        self.trust = HmacTrustStore(
            {("engineering_worker_identity", "identity-key"): b"identity"}
        )
        self.packages = (
            EngineeringWorkPackage(
                0, "package-a", (), ("src/a",), required_skills=("python",),
                expected_value_q32=10,
            ),
            EngineeringWorkPackage(
                5, "package-z", (), ("src/z",), required_skills=("python",),
                expected_value_q32=100,
            ),
        )

    def register(self, store, skills):
        receipt = WorkerRegistrationReceipt(
            "worker", "worker-key", skills, 2, ("src",),
            "engineering_worker_identity", "identity-key",
            self.now - 1, self.now + 900,
        )
        receipt = replace(
            receipt,
            signature=self.trust.sign(
                receipt, receipt.issuer, receipt.signing_identity
            ),
        )
        signed_payload = asdict(receipt)
        digest = register_worker(store, receipt, self.trust, now_ns=self.now)
        self.assertEqual(asdict(receipt), signed_payload)
        return digest

    def plan(self, store, skills=("python", "rust")):
        store.issue_work_envelope(self.envelope, now_ns=self.now)
        plan = plan_engineering_work(
            store, self.envelope, self.packages,
            (WorkerProfile("worker", skills, 2, ("src",)),), (),
            self.trust, EngineeringCapacity(2, ()),
            generation_id="generation", now_ns=self.now,
        )
        self.assertEqual(plan.integration_order, ("package-z", "package-a"))
        return plan

    def claim(self, store, plan):
        store.acquire_path_lease(
            "lease-z", self.envelope.envelope_id, "worker", ("src/z",),
            authority_epoch=1, expires_unix_ns=self.now + 800,
            now_ns=self.now + 1,
        )
        return claim_assignment(
            store, plan.generation_id, "package-z", "worker", "lease-z",
            heartbeat_ttl_ns=100, now_ns=self.now + 2,
        )

    def publish(self, store, plan, queue_id="queue"):
        return publish_integration_queue(
            store, plan, queue_generation_id=queue_id,
            base_commit="e" * 40, base_tree="f" * 40,
            now_ns=self.now + 3,
        )

    def snapshot(self, store):
        return (
            tuple(store.connection.iterdump()),
            store.audit_anchor(),
            store.connection.total_changes,
        )

    def reject_plan(self, store, plan, queue_id="queue"):
        before = self.snapshot(store)
        with self.assertRaisesRegex(
            EngineeringError, "^orchestration_generation_mismatch$"
        ):
            self.publish(store, plan, queue_id)
        self.assertEqual(self.snapshot(store), before)

    def test_multiskill_worker_claim_accepts_either_registration_order(self):
        with EngineeringStore(self.path) as store:
            first = self.register(store, ("rust", "python"))
            self.assertEqual(self.register(store, ("python", "rust")), first)
            plan = self.plan(store, ("rust", "python"))
            try:
                claim = self.claim(store, plan)
            except EngineeringError as error:
                self.fail("multi-skill claim rejected: " + error.code)
            self.assertEqual(claim.state, "claimed")
            self.assertEqual(worker_capacity_usage(store, "worker").reserved_units, 1)

    def test_plan_replay_keeps_input_identity_and_unsorted_skills_survive_reopen(self):
        with EngineeringStore(self.path) as store:
            self.register(store, ("python", "rust"))
            plan = self.plan(store, ("rust", "python"))
            before = self.snapshot(store)
            self.assertEqual(self.plan(store, ("rust", "python")), plan)
            self.assertEqual(self.snapshot(store), before)
            # The request's persisted order remains part of generation identity.
            # Profile comparison must not rewrite this historical plan record.
            with self.assertRaisesRegex(EngineeringError, "^generation_identity_conflict$"):
                self.plan(store, ("python", "rust"))
            self.assertEqual(self.snapshot(store), before)
        with EngineeringStore(self.path) as reopened:
            try:
                claim = self.claim(reopened, plan)
            except EngineeringError as error:
                self.fail("persisted skill ordering rejected: " + error.code)
            self.assertEqual(claim.state, "claimed")
            self.assertEqual(worker_capacity_usage(reopened, "worker").reserved_units, 1)

    def test_changed_skill_membership_still_rejects_before_claim(self):
        for skills in (("python",), ("go", "python", "rust")):
            with self.subTest(skills=skills):
                path = self.path.with_name("skills-" + str(len(skills)) + ".sqlite3")
                with EngineeringStore(path) as store:
                    self.register(store, ("python", "rust"))
                    plan = self.plan(store, skills)
                    store.acquire_path_lease(
                        "lease-z", "env", "worker", ("src/z",), authority_epoch=1,
                        expires_unix_ns=self.now + 800, now_ns=self.now + 1,
                    )
                    before = self.snapshot(store)
                    with self.assertRaisesRegex(EngineeringError, "^worker_profile_drift$"):
                        claim_assignment(
                            store, plan.generation_id, "package-z", "worker", "lease-z",
                            heartbeat_ttl_ns=100, now_ns=self.now + 2,
                        )
                    self.assertEqual(self.snapshot(store), before)
                    self.assertEqual(worker_capacity_usage(store, "worker").reserved_units, 0)

    def test_queue_rejects_self_consistent_reordering_without_writes(self):
        with EngineeringStore(self.path) as store:
            plan = self.plan(store)
            reversed_plan = replace(
                plan,
                assignments=tuple(reversed(plan.assignments)),
                integration_order=tuple(reversed(plan.integration_order)),
                merge_queue=tuple(
                    replace(row, position=index + 1)
                    for index, row in enumerate(reversed(plan.merge_queue))
                ),
            )
            self.reject_plan(store, reversed_plan)

    def test_queue_rejects_self_consistent_omission_without_writes(self):
        with EngineeringStore(self.path) as store:
            plan = self.plan(store)
            reduced = replace(
                plan, assignments=plan.assignments[:1],
                integration_order=plan.integration_order[:1],
                merge_queue=plan.merge_queue[:1],
            )
            self.reject_plan(store, reduced)

    def test_queue_binds_remaining_public_plan_fields(self):
        with EngineeringStore(self.path) as store:
            plan = self.plan(store)
            variants = {
                "worker": replace(plan, assignments=(
                    replace(plan.assignments[0], worker_id="different"),
                    plan.assignments[1],
                )),
                "score": replace(plan, assignments=(
                    replace(plan.assignments[0], score_q32=101),
                    plan.assignments[1],
                )),
                "blocked": replace(plan, blocked=(("other", "worker_skill_or_capacity"),)),
                "envelope": replace(plan, envelope_id="different"),
                "frontier": replace(plan, completion_frontier_digest="9" * 64),
                "runtime-authority": replace(plan, runtime_authority=True),
                "merge-authority": replace(plan, merge_authority=True),
                "release-authority": replace(plan, release_authority=True),
            }
            for label, altered in variants.items():
                with self.subTest(field=label):
                    self.reject_plan(store, altered, "queue-" + label)

    def test_queue_rejects_changed_persisted_payload_with_unchanged_digest(self):
        with EngineeringStore(self.path) as store:
            plan = self.plan(store)
            row = store.connection.execute(
                "SELECT plan_json FROM orchestration_generations WHERE generation_id=?",
                (plan.generation_id,),
            ).fetchone()
            record = json.loads(bytes(row["plan_json"]).decode("utf-8"))
            record["capacity"]["ciUnits"] += 1
            with store._transaction():
                store.connection.execute(
                    "UPDATE orchestration_generations SET plan_json=? WHERE generation_id=?",
                    (canonical_json(record), plan.generation_id),
                )
            before = self.snapshot(store)
            with self.assertRaisesRegex(
                EngineeringError, "^orchestration_generation_invalid$"
            ):
                self.publish(store, plan)
            self.assertEqual(self.snapshot(store), before)

    def test_context_rejects_legacy_queue_order_even_with_matching_queue_digest(self):
        with EngineeringStore(self.path) as store:
            plan = self.plan(store)
            self.publish(store, plan)
            integration_context_binding(store, "queue", "package-z")
            order = tuple(reversed(plan.integration_order))
            record = {
                "queueGenerationId": "queue",
                "orchestrationGenerationId": plan.generation_id,
                "baseCommit": "e" * 40,
                "baseTree": "f" * 40,
                "items": [
                    {"position": index + 1, "packageId": package_id}
                    for index, package_id in enumerate(order)
                ],
            }
            # Construct the internally consistent queue the old publisher allowed.
            with store._transaction():
                store.connection.execute(
                    "UPDATE integration_queue_items SET position=position+2 "
                    "WHERE queue_generation_id='queue'"
                )
                for index, package_id in enumerate(order):
                    store.connection.execute(
                        "UPDATE integration_queue_items SET position=? "
                        "WHERE queue_generation_id=? AND package_id=?",
                        (index + 1, "queue", package_id),
                    )
                store.connection.execute(
                    "UPDATE integration_queue_generations SET semantic_digest=? "
                    "WHERE queue_generation_id=?",
                    (semantic_digest(record), "queue"),
                )
            before = self.snapshot(store)
            with self.assertRaisesRegex(
                EngineeringError, "^integration_queue_context_invalid$"
            ):
                integration_context_binding(store, "queue", "package-z")
            self.assertEqual(self.snapshot(store), before)

    def test_exact_plan_queue_preserves_priority_order_and_replays_after_reopen(self):
        with EngineeringStore(self.path) as store:
            plan = self.plan(store)
            queue = self.publish(store, plan)
            self.assertEqual(
                tuple(
                    integration_queue_item(store, "queue", package_id).position
                    for package_id in plan.integration_order
                ),
                (1, 2),
            )
            binding = integration_context_binding(store, "queue", "package-z")
            self.assertEqual(binding.orchestration_semantic_digest, plan.base_schedule_digest)
        with EngineeringStore(self.path) as reopened:
            before = self.snapshot(reopened)
            self.assertEqual(self.publish(reopened, plan), queue)
            self.assertEqual(integration_context_binding(reopened, "queue", "package-z"), binding)
            self.assertEqual(self.snapshot(reopened), before)


if __name__ == "__main__":
    unittest.main()
