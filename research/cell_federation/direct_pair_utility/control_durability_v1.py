"""D09-D16: one namespace, real process races, retained originals, and revocation."""
from dataclasses import replace
from fractions import Fraction
from hashlib import sha256

from control_base_v1 import ControlBase
from control_support_v1 import (
    Context, DirectPairPrefix, host, old, old_owner, raw_json, wait_for, wire,
)
from risk_budget_ledger import contract_digest


class DurabilityControls(ControlBase):
    def test_D09_source_call_cost_claims_survive_terminals(self):
        context = self.ready("permanent-source-and-call")
        self.successful(context)
        context.owner.close("trial-one", "STOPPED", "registered-stop", sha256(b"registered-stop").hexdigest())
        stopped = context.owner.readback("trial-one")
        self.assertEqual(stopped.state, "CLOSED_STOPPED")
        self.assertIsNone(stopped.unresolved_attempt_id)
        self.assertEqual(stopped.committed_units, 1)
        self.assertFalse(stopped.current_complete)
        self.assertFalse(stopped.production_reward_authorized)
        context.register("trial-two")
        before = self.claims(context)
        self.deny("same-real-source-after-stop",
                  lambda: context.prepare("trial-two", "source-reuse", cohort=0))
        self.assertEqual(self.claims(context), before)
        self.deny("same-controller-call-after-stop",
                  lambda: context.prepare("trial-two", "call-reuse", cohort=1, call_id="controller:attempt-one"))
        self.assertEqual(self.claims(context), before)
        self.assertEqual(context.sql_counts()["prefix_attempts_v1"], 1)
        self.snapshot(context, "terminal-claims-not-released")

        costs = self.ready("permanent-cost")
        _, first, first_report = self.successful(costs)
        costs.register("trial-two")
        costs.prepare("trial-two", "cost-reuse", cohort=1)
        preclaims = self.claims(costs)
        actual_verify = costs.host.verify

        def deliberately_duplicate_one_cost(*args):
            # Explicit in-process fault injection after the actual native
            # verifier. This is solely a SQL uniqueness control, not a claimed
            # authenticated production report.
            actual = actual_verify(*args)
            (costs.root / "actual-native-report-before-fault.json").write_bytes(actual)
            row = wire.decoded(actual, wire.MAX_REPORT)
            row["cost_receipt_sha256"] = sorted(set((*row["cost_receipt_sha256"],
                                                     first_report["cost_receipt_sha256"][0])))
            changed = wire.canonical(row, wire.MAX_REPORT)
            (costs.root / "test-only-duplicate-cost-report.json").write_bytes(changed)
            return changed

        costs.host.verify = deliberately_duplicate_one_cost
        try:
            self.deny("existing-cost-token-rejected-atomically",
                      lambda: costs.owner.execute_once("trial-two", "cost-reuse"))
        finally:
            costs.host.verify = actual_verify
        saved = costs.state()[1]["cost-reuse"]
        self.assertIsNotNone(saved["original"])
        self.assertIsNotNone(saved["report"])
        self.assertIsNone(saved["sealed"])
        self.assertEqual(self.claims(costs), preclaims)
        new_report = wire.decoded(saved["report"], wire.MAX_REPORT)
        new_outcomes = old.identities(tuple(tuple(row) for row in new_report["source_identities"]))
        all_tokens = {token for token, _ in self.claims(costs)}
        self.assertFalse((set(new_outcomes) - set(old.identities(saved["intent"].source_identities))) & all_tokens)
        costs.owner.close("trial-two", "FAILED", "cost-conflict", sha256(b"cost-conflict").hexdigest())
        self.assertEqual(self.claims(costs), preclaims)
        self.snapshot(costs, "failed-seal-no-partial-new-claims")

    def test_D10_exact_retry_reads_original_and_separate_costs(self):
        context = self.ready()
        original_result, saved, _ = self.successful(context)
        intent, request = saved["intent"], saved["request"]
        initial = self.counts(context)
        original_receipt, original_postlude = saved["receipt"], saved["postlude"]
        context.owner.prepare_next("trial-one", intent, request)
        self.assertEqual(self.counts(context), initial)
        self.deny("changed-identity-retry",
                  lambda: context.owner.prepare_next("trial-one", replace(intent, call_id="other-controller"), request))
        reopened = Context.open(context.root)
        again = reopened.owner.execute_once("trial-one", "attempt-one")
        self.assertEqual((again.original_receipt, again.original_postlude), (original_receipt, original_postlude))
        self.assertEqual(again.committed_units, 1)
        self.assertEqual(len(reopened.risk.snapshot().allocations), 1)
        self.assertTrue(again.current_complete)
        self.assertNotEqual(again.completion_call_id, original_result.completion_call_id)
        for role in ("Parent", "Candidate", "Observer"):
            self.assertEqual(self.counts(context)[role], initial[role])
        calls = [context.root / "host-archive" / name for name, kind in context.commands() if kind == "completion-cost"]
        self.assertEqual(len(calls), 2)
        for call in calls:
            measured = wire.decoded((call / "completion.finish.json").read_bytes(), wire.MAX_POSTLUDE)
            self.assertEqual(measured["completion_call_id"], call.name)
            self.assertGreater(measured["wall_ns"], 0)
            self.assertGreaterEqual(measured["current_process_cpu_ns"], 0)
            self.assertFalse(measured["full_lifecycle_net_utility_established"])
        self.snapshot(reopened, "same-original-distinct-replay-cost")

    def test_D11_two_process_claim_race_and_old_writer_ordering(self):
        context = self.ready("claim-race", candidate={"offset": 1, "sleep_ms": 100})
        children = [context.child("race", "race-one"), context.child("race", "race-two")]
        for child in children:
            wait_for(child[1] / "ready.json")
        raw_json(context.root / "go.json", {"release_two_actual_processes": True})
        for child in children:
            Context.join(child, (0,))
        completed = Context.open(context.root).owner.execute_once("trial-one", "attempt-one")
        self.assertTrue(completed.current_complete)
        self.assertEqual(completed.committed_units, 1)
        self.assertEqual({role: self.counts(context)[role] for role in ("Parent", "Candidate", "Observer")},
                         {"Parent": 1, "Candidate": 1, "Observer": 1})
        self.assertEqual([kind for _, kind in context.commands()].count("bridge-verify"), 1)
        self.snapshot(context, "two-process-one-execution")

        successor_first = self.context("transfer-before-old-writer", transfer=False)
        child = successor_first.child("legacy-write", "old-handle")
        wait_for(child[1] / "ready.json")
        successor_first.owner = DirectPairPrefix.transfer_empty(
            successor_first.legacy, successor_first.direct_plan, successor_first.host)
        raw_json(successor_first.root / "go.json", {"old_handle_predates_transfer": True})
        Context.join(child, (2,))
        self.assertEqual(successor_first.sql_counts()["prefix_trials_v1"], 0)
        # The old caller can reserve risk before discovering the closed schema.
        # That orphan reservation is retained; no alpha is refunded or reused.
        self.assertEqual(len(successor_first.risk.snapshot().allocations), 1)
        self.deny("old-reader-after-transfer", lambda: old_owner.PrefixLedger.open(
            successor_first.root / "prefix.sqlite", successor_first.risk, successor_first.legacy_plan))
        self.snapshot(successor_first, "old-writer-cannot-cross-successor")

        old_first = self.context("old-writer-before-transfer", transfer=False)
        child = old_first.child("legacy-write", "old-original-writer")
        wait_for(child[1] / "ready.json")
        raw_json(old_first.root / "go.json", {"old_original_write_first": True})
        Context.join(child, (0,))
        self.deny("nonempty-original-namespace-cannot-transfer",
                  lambda: DirectPairPrefix.transfer_empty(old_first.legacy, old_first.direct_plan, old_first.host))
        with old_first.legacy._transaction(write=False) as connection:
            self.assertEqual(len(old_first.legacy._state(connection)[0]), 1)
        self.no_execution(old_first)
        self.note("old-original-remains-owner", {
            "risk_ordinals": [row.ordinal for row in old_first.risk.snapshot().allocations],
            "new_namespace_not_created": True,
        })

    def test_D12_claim_commit_crash_orphan_risk_and_joint_bounds(self):
        crash = self.ready("after-claim")
        child = crash.child("after-claim", "killed-after-claim")
        Context.join(child, (73,))
        self.no_execution(crash)
        restored = Context.open(crash.root)
        result = restored.owner.execute_once("trial-one", "attempt-one")
        self.assertEqual((result.state, result.committed_units), ("EXECUTION_CLAIMED", 0))
        self.assertFalse(result.current_complete)
        self.no_execution(crash)
        self.snapshot(restored, "claim-without-original-stays-pending")

        uncertain = self.ready("commit-ack-lost")
        commit = uncertain.owner._commit
        def committed_but_lost_ack(connection):
            commit(connection)
            raise OSError("finite fixture: claim COMMIT returned but acknowledgement was lost")
        uncertain.owner._commit = committed_but_lost_ack
        self.deny("actual-committed-claim-lost-ack",
                  lambda: uncertain.owner.execute_once("trial-one", "attempt-one"), (wire.risk.Indeterminate,))
        self.deny("poisoned-owner-refuses-reuse", lambda: uncertain.owner.readback("trial-one"))
        self.no_execution(uncertain)
        restored = Context.open(uncertain.root)
        self.assertEqual(restored.owner.execute_once("trial-one", "attempt-one").state, "EXECUTION_CLAIMED")
        self.no_execution(restored)
        self.snapshot(restored, "uncertain-claim-recovered-without-provider")

        orphan = self.context("risk-only-orphan")
        contract = orphan.contract()
        allocated = orphan.risk.reserve(contract.trial_id, contract_digest(contract))
        self.assertEqual(orphan.sql_counts()["prefix_trials_v1"], 0)
        restored = Context.open(orphan.root)
        bound, _ = restored.register()
        self.assertEqual((bound.alpha, len(restored.risk.snapshot().allocations)), (allocated.alpha, 1))
        self.assertEqual(restored.risk.reserve(contract.trial_id, contract_digest(contract)), allocated)
        self.snapshot(restored, "two-database-orphan-never-refunded")

        for name, options in [("count-bound", {"maximum_attempts": 1}),
                              ("payload-bound", {"payload_budget": wire.ATTEMPT_RESERVE + 65536})]:
            bounded = self.ready(name, **options)
            bounded.register("trial-two")
            before = self.claims(bounded)
            self.deny(name + "-refusal", lambda: bounded.prepare("trial-two", "beyond-bound", cohort=1))
            self.assertEqual(self.claims(bounded), before)
            self.assertEqual(bounded.sql_counts()["prefix_attempts_v1"], 1)
            self.assertEqual(bounded.owner.readback("trial-one").state, "PREPARED")
            self.no_execution(bounded)
            self.snapshot(bounded, name + "-existing-fence-retained")

    def test_D13_crash_between_arms_keeps_partial_original(self):
        context = self.ready()
        child = context.child("after-arm-one", "between-arms")
        Context.join(child, (74,))
        self.assertEqual({role: self.counts(context)[role] for role in ("Parent", "Candidate", "Observer")},
                         {"Parent": 1, "Candidate": 0, "Observer": 0})
        original = context.state()[1]["attempt-one"]
        archive = context.root / "host-archive" / ("execution-" + sha256(original["claim"].encode()).hexdigest())
        self.assertTrue((archive / "arm-Parent.json").is_file())
        self.assertFalse((archive / "original.json").exists())
        self.assertIsNone(original["original"])
        before = self.counts(context)
        restored = Context.open(context.root)
        result = restored.owner.execute_once("trial-one", "attempt-one")
        self.assertEqual((result.state, result.committed_units), ("EXECUTION_CLAIMED", 0))
        self.assertEqual(self.counts(context), before)
        restored.owner.close("trial-one", "FAILED", "incomplete-two-arm-call", sha256(b"partial").hexdigest())
        self.assertFalse(restored.owner.readback("trial-one").current_complete)
        self.snapshot(restored, "partial-actual-parent-cost-preserved")

    def test_D14_crash_after_original_recovers_without_actions(self):
        context = self.ready()
        child = context.child("after-original", "before-verifier")
        Context.join(child, (75,))
        saved, _ = self.original(context)
        raw_original = saved["original"]
        self.assertIsNone(saved["report"])
        self.assertIsNone(saved["receipt"])
        before = self.counts(context)
        restored = Context.open(context.root)
        result, saved, _ = self.successful(restored)
        self.assertEqual(saved["original"], raw_original)
        self.assertEqual(result.committed_units, 1)
        for role in ("Parent", "Candidate", "Observer"):
            self.assertEqual(self.counts(restored)[role], before[role])
        phases = [restored.root / "host-archive" / name for name, kind in restored.commands() if kind == "completion-cost"]
        self.assertEqual(len(phases), 2)
        self.assertFalse((phases[0] / "completion.finish.json").exists())
        self.assertTrue((phases[1] / "completion.finish.json").is_file())
        self.snapshot(restored, "original-only-recovery-and-unknown-crash-tail")

    def test_D15_complete_original_sync_ack_uncertainty(self):
        context = self.ready()
        publish = host.publish
        def publish_then_lose_ack(path, data):
            publish(path, data)
            if path.name == "original.json":
                raise OSError("finite fixture: complete original fsync finished; return acknowledgement lost")
        host.publish = publish_then_lose_ack
        try:
            self.deny("complete-original-ack-loss",
                      lambda: context.owner.execute_once("trial-one", "attempt-one"), (wire.risk.Indeterminate,))
        finally:
            host.publish = publish
        self.deny("poisoned-original-handle", lambda: context.owner.readback("trial-one"))
        paths = list((context.root / "host-archive").glob("execution-*/original.json"))
        self.assertEqual(len(paths), 1)
        path = paths[0]
        before_bytes, before_inode = path.read_bytes(), path.stat().st_ino
        before = self.counts(context)
        restored = Context.open(context.root)
        result, saved, _ = self.successful(restored)
        self.assertEqual(saved["original"], before_bytes)
        self.assertEqual((path.read_bytes(), path.stat().st_ino), (before_bytes, before_inode))
        self.assertEqual(result.committed_units, 1)
        for role in ("Parent", "Candidate", "Observer"):
            self.assertEqual(self.counts(restored)[role], before[role])
        self.snapshot(restored, "same-file-cold-resync-no-new-action")

    def test_D16_real_revoke_and_historical_crossing_boundary(self):
        revoked = self.ready("actual-owner-revocation", fault="revoke-before-final")
        saved, _ = self.failed_original(revoked, "revoke-after-actual-compare")
        marker = revoked.root / "fleet" / "compared-before-real-revoke.json"
        self.assertTrue(marker.is_file())
        comparison = wire.decoded(marker.read_bytes(), wire.MAX_REPORT)
        self.assertEqual(comparison["observed_pairs"], 2)
        self.assertEqual(comparison["stage"], "after-actual-compare-before-actual-owner-revoke-and-final-read")
        self.assertFalse(comparison["production_reward_authorized"])
        self.assertIsNone(saved["report"])
        self.snapshot(revoked, "actual-sql-owner-revocation-refuses-currentness")

        history = self.context("historical-diagnostic", alpha=Fraction(4, 5))
        history.register(maximum_units=3, stakes=(Fraction(1),))
        # These constants are a predeclared deterministic wiring fixture, not a
        # scientific null rejection or a statistically authorized reward.
        for index, attempt in enumerate(("attempt-one", "attempt-two")):
            history.prepare(attempt_id=attempt, cohort=index)
            self.successful(history, attempt=attempt)
        prior = history.owner.readback("trial-one", require_current=True)
        receipt = wire.decoded(prior.original_receipt, wire.MAX_RECEIPT)
        self.assertEqual(receipt["diagnostic"]["first_crossing"], 2)
        self.assertFalse(receipt["diagnostic"]["production_reward_authorized"])
        history.prepare(attempt_id="attempt-three", cohort=2)
        pending = history.owner.readback("trial-one")
        self.assertFalse(pending.current_complete)
        self.assertEqual(pending.original_receipt, prior.original_receipt)
        self.deny("historical-crossing-cannot-hide-pending-tail",
                  lambda: history.owner.readback("trial-one", require_current=True))
        self.deny("pending-tail-cannot-be-stopped",
                  lambda: history.owner.close("trial-one", "STOPPED", "bad-stop", sha256(b"bad-stop").hexdigest()))
        claims = self.claims(history)
        history.owner.close("trial-one", "FAILED", "retained-pending-tail", sha256(b"pending-tail").hexdigest())
        self.assertEqual(self.claims(history), claims)
        self.deny("failed-trial-cannot-create-fresh-execution",
                  lambda: history.owner.execute_once("trial-one", "attempt-three"))
        final = history.owner.readback("trial-one")
        self.assertEqual((final.state, final.committed_units), ("CLOSED_FAILED", 2))
        self.assertFalse(final.current_complete)
        self.assertEqual(final.original_receipt, prior.original_receipt)
        self.snapshot(history, "historical-crossing-retained-without-current-authority")
