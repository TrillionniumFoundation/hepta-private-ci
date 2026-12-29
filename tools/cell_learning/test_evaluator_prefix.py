"""Finite prefix controls; explicit invocation only, no model/native campaigns."""
import argparse
from dataclasses import replace
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import unittest

from evaluator_prefix import Indeterminate, PrefixLedger, Refusal
import prefix_codec as wire
import prefix_fixture as fixture
import sequential_utility as sequential

ROOT = None
PINS = ()
HERE = Path(__file__).resolve().parent


class PrefixControls(unittest.TestCase):
    def setUp(self):
        self.children = []

    def tearDown(self):
        for child, streams, path, label in self.children:
            if child.poll() is None:
                child.kill()
                child.wait(timeout=10)
                fixture.record(path / (label + ".cleanup.json"), {"pid": child.pid, "forced_cleanup": True})
            for stream in streams:
                if not stream.closed:
                    stream.close()

    def case(self, suffix="", **options):
        path = ROOT / (self._testMethodName + suffix)
        owner, ledger, plan = fixture.create_case(path, PINS, **options)
        return path, owner, ledger, plan

    def rows(self, path, table):
        with sqlite3.connect(path / "prefix.sqlite") as connection:
            return connection.execute("SELECT * FROM " + table + " ORDER BY 1").fetchall()

    def provider_count(self, path):
        with sqlite3.connect(path / "provider.sqlite") as connection:
            return connection.execute("SELECT COUNT(*) FROM fixture_calls").fetchone()[0]

    def child(self, path, operation, intent_file, label):
        argv = [sys.executable, str(HERE / "prefix_fixture.py"), str(path), operation, str(intent_file), label]
        streams = ((path / (label + ".stdout")).open("wb"), (path / (label + ".stderr")).open("wb"))
        process = subprocess.Popen(argv, stdout=streams[0], stderr=streams[1])
        fixture.record(path / (label + ".launch.json"), {"argv": argv, "pid": process.pid})
        result = (process, streams, path, label)
        self.children.append(result)
        return result

    def join(self, task):
        process, streams, path, label = task
        code = process.wait(timeout=30)
        for stream in streams:
            stream.close()
        fixture.record(path / (label + ".finish.json"), {
            "pid": process.pid, "exit_code": code,
            "stdout_sha256": sha256((path / (label + ".stdout")).read_bytes()).hexdigest(),
            "stderr_sha256": sha256((path / (label + ".stderr")).read_bytes()).hexdigest(),
        })
        return code

    def release(self, path, labels, *, computed=False):
        for label in labels:
            fixture.wait_file(path / (("computed-" if computed else "ready-") + label))
        fixture.record(path / ("FINISH_GO" if computed else "GO"), {"release": True})

    def retain_crash_files(self, path, label):
        destination = path / label
        destination.mkdir()
        for name in ("prefix.sqlite", "prefix.sqlite-journal"):
            source = path / name
            if source.exists():
                shutil.copy2(source, destination / name)

    def sealed(self, path, owner, ledger, tag="one", maximum_units=8):
        contract, _ = fixture.trial(path, owner, ledger, maximum_units=maximum_units)
        intent = fixture.make_intent(owner, contract.trial_id, tag)
        owner.prepare_next(contract.trial_id, intent)
        fixture.original_provider(path, intent)
        fixture.seal_from_original(path, owner, contract, intent)
        return contract, intent, fixture.save_intent(path, intent)

    def test_p01_registration_is_one_frozen_process(self):
        path, owner, ledger, plan = self.case()
        contract, stream = fixture.trial(path, owner, ledger)
        before = ledger.snapshot()
        original = owner.register(contract, stream)
        self.assertEqual(owner.register(contract, stream), original)
        for changed in (replace(contract, alpha=Fraction(1, 10)),
                        replace(contract, candidate_sha256=fixture.digest("changed-candidate")),
                        replace(contract, maximum_units=7)):
            with self.assertRaises(Refusal):
                owner.register(changed, stream)
        for changed in (replace(stream, stream_id="other-stream"),
                        replace(stream, protocol_sha256=fixture.digest("other-protocol")),
                        replace(stream, source_owner_id="other-source-owner")):
            with self.assertRaises(Refusal):
                owner.register(contract, changed)
        with self.assertRaises(Refusal):
            PrefixLedger.open(path / "prefix.sqlite", object(), plan)
        self.assertEqual(ledger.snapshot(), before)
        self.assertEqual(len(self.rows(path, "prefix_trials_v1")), 1)

    def test_p02_distinct_processes_compete_for_next_intent(self):
        path, owner, ledger, _ = self.case()
        contract, _ = fixture.trial(path, owner, ledger)
        intents = [fixture.make_intent(owner, contract.trial_id, tag) for tag in ("a", "b")]
        tasks = [self.child(path, "prepare-race", fixture.save_intent(path, item, tag), tag)
                 for item, tag in zip(intents, ("a", "b"), strict=True)]
        self.release(path, ("a", "b"))
        self.assertEqual(sorted(self.join(task) for task in tasks), [0, 3])
        self.assertEqual((owner.read_current(contract.trial_id).state,
                          len(self.rows(path, "prefix_attempts_v1")), self.provider_count(path)), ("PENDING", 1, 0))

    def test_p03_same_request_does_not_consume_twice(self):
        path, owner, ledger, _ = self.case()
        contract, _ = fixture.trial(path, owner, ledger)
        intent = fixture.make_intent(owner, contract.trial_id, "same")
        name = fixture.save_intent(path, intent)
        tasks = [self.child(path, "prepare-race", name, tag) for tag in ("a", "b")]
        self.release(path, ("a", "b"))
        self.assertEqual([self.join(task) for task in tasks], [0, 0])
        self.assertEqual(len(self.rows(path, "prefix_attempts_v1")), 1)
        original = fixture.original_provider(path, intent)
        with self.assertRaises(Refusal):
            fixture.original_provider(path, intent)
        self.assertEqual(fixture.original_provider(path, intent, recover=True), original)
        self.assertEqual(self.provider_count(path), 1)
        fixture.seal_from_original(path, owner, contract, intent)
        first = owner.finish(contract.trial_id, intent.attempt_id)
        self.assertEqual(owner.finish(contract.trial_id, intent.attempt_id), first)
        self.assertEqual(owner.read_current(contract.trial_id).committed_units, 1)

    def test_p04_real_exit_before_prepare_commit(self):
        path, owner, ledger, _ = self.case()
        contract, _ = fixture.trial(path, owner, ledger)
        intent = fixture.make_intent(owner, contract.trial_id, "before")
        task = self.child(path, "prepare-before", fixture.save_intent(path, intent), "crash")
        self.assertEqual(self.join(task), 73)
        self.retain_crash_files(path, "before-cold-recovery")
        cold, _, _ = fixture.reopen(path)
        self.assertEqual((cold.read_current(contract.trial_id).state,
                          len(self.rows(path, "prefix_attempts_v1")), self.provider_count(path)), ("READY", 0, 0))
        cold.prepare_next(contract.trial_id, intent)
        self.assertEqual(cold.read_current(contract.trial_id).state, "PENDING")

    def test_p05_lost_prepare_response_is_not_a_new_permit(self):
        path, owner, ledger, _ = self.case()
        contract, _ = fixture.trial(path, owner, ledger)
        intent = fixture.make_intent(owner, contract.trial_id, "after")
        self.assertEqual(self.join(self.child(path, "prepare-after", fixture.save_intent(path, intent), "crash")), 74)
        cold, _, _ = fixture.reopen(path)
        self.assertEqual(cold.prepare_next(contract.trial_id, intent), wire.canonical(wire.intent_wire(intent)))
        with self.assertRaises(Refusal):
            cold.prepare_next(contract.trial_id, fixture.make_intent(cold, contract.trial_id, "replacement"))
        self.assertEqual(self.provider_count(path), 0)
        cold.close_failed(contract.trial_id, "UNRESOLVED_CONSUMPTION", fixture.digest("unknown-call"))
        self.assertEqual(cold.read_current(contract.trial_id).state, "CLOSED_FAILED")

    def test_p06_original_provider_receipt_recovery(self):
        path, owner, ledger, _ = self.case()
        contract, _ = fixture.trial(path, owner, ledger)
        intent = fixture.make_intent(owner, contract.trial_id, "provider")
        owner.prepare_next(contract.trial_id, intent)
        self.assertEqual(self.join(self.child(path, "provider-after", fixture.save_intent(path, intent), "crash")), 75)
        cold, _, _ = fixture.reopen(path)
        self.assertEqual(cold.read_current(contract.trial_id).state, "PENDING")
        fixture.seal_from_original(path, cold, contract, intent)
        cold.finish(contract.trial_id, intent.attempt_id)
        self.assertEqual((self.provider_count(path), cold.read_current(contract.trial_id).committed_units), (1, 1))

    def test_p07_unavailable_or_incomplete_result_cannot_be_skipped(self):
        path, owner, ledger, _ = self.case()
        contract, _ = fixture.trial(path, owner, ledger)
        intent = fixture.make_intent(owner, contract.trial_id, "unavailable")
        owner.prepare_next(contract.trial_id, intent)
        fixture.original_provider(path, intent)
        (path / "provider.sqlite").rename(path / "provider.sqlite.unavailable")
        with self.assertRaises(sqlite3.OperationalError):
            fixture.original_provider(path, intent, recover=True)
        owner.close_failed(contract.trial_id, "ORIGINAL_RECEIPT_UNAVAILABLE", fixture.digest("unavailable-original"))
        with self.assertRaises(Refusal):
            owner.prepare_next(contract.trial_id, fixture.make_intent(owner, contract.trial_id, "new-sample"))
        self.assertFalse(owner.read_current(contract.trial_id).current_complete)
        path2, owner2, ledger2, _ = self.case("-incomplete")
        contract2, _ = fixture.trial(path2, owner2, ledger2)
        intent2 = fixture.make_intent(owner2, contract2.trial_id, "incomplete")
        owner2.prepare_next(contract2.trial_id, intent2)
        unit, identities, pin = fixture.observation(contract2, intent2, fixture.original_provider(path2, intent2))
        with self.assertRaises(Refusal):
            owner2.seal_fixture(contract2.trial_id, intent2.attempt_id,
                                replace(unit, candidate_costs=(Fraction(1),)), identities, pin)
        self.assertEqual(owner2.read_current(contract2.trial_id).state, "PENDING")

    def test_p08_sealed_bytes_survive_real_exit(self):
        path, owner, ledger, _ = self.case()
        contract, _ = fixture.trial(path, owner, ledger)
        intent = fixture.make_intent(owner, contract.trial_id, "sealed")
        owner.prepare_next(contract.trial_id, intent)
        fixture.original_provider(path, intent)
        self.assertEqual(self.join(self.child(path, "seal-after", fixture.save_intent(path, intent), "crash")), 74)
        cold, _, _ = fixture.reopen(path)
        self.assertEqual(cold.read_current(contract.trial_id).state, "SEALED")
        first = cold.finish(contract.trial_id, intent.attempt_id)
        self.assertEqual(cold.finish(contract.trial_id, intent.attempt_id), first)
        self.assertEqual(self.provider_count(path), 1)

    def test_p09_lost_committed_prefix_response_is_exact_retry(self):
        path, owner, ledger, _ = self.case()
        contract, intent, name = self.sealed(path, owner, ledger)
        self.assertEqual(self.join(self.child(path, "finish-after", name, "crash")), 74)
        self.retain_crash_files(path, "after-prefix-before-readback")
        cold, _, _ = fixture.reopen(path)
        current = cold.read_current(contract.trial_id)
        self.assertEqual(cold.finish(contract.trial_id, intent.attempt_id), current.original_receipt)
        self.assertEqual((current.committed_units, current.historical_diagnostic.duplicate_replays), (1, 0))

    def test_p10_actual_commit_then_exception_is_indeterminate(self):
        path, owner, ledger, _ = self.case()
        contract, intent, _ = self.sealed(path, owner, ledger)
        with fixture.fault_commit(path, "response-error", path / "actual-commit-witness.json"):
            with self.assertRaises(Indeterminate) as result:
                owner.finish(contract.trial_id, intent.attempt_id)
        fixture.record(path / "indeterminate.json", {"error": str(result.exception),
                                                     "cause": str(result.exception.__cause__)})
        cold, _, _ = fixture.reopen(path)
        self.assertEqual(cold.read_current(contract.trial_id).committed_units, 1)
        self.assertEqual(cold.finish(contract.trial_id, intent.attempt_id),
                         cold.read_current(contract.trial_id).original_receipt)

    def test_p11_real_finish_race_and_terminal_fencing(self):
        path, owner, ledger, _ = self.case()
        contract, intent, name = self.sealed(path, owner, ledger)
        tasks = [self.child(path, "finish-race", name, label) for label in ("a", "b")]
        self.release(path, ("a", "b"))
        self.release(path, ("a", "b"), computed=True)
        self.assertEqual([self.join(task) for task in tasks], [0, 0])
        self.assertEqual(owner.read_current(contract.trial_id).committed_units, 1)
        other, owner2, ledger2, _ = self.case("-stale")
        contract2, intent2, name2 = self.sealed(other, owner2, ledger2)
        task = self.child(other, "finish-stale", name2, "stale")
        self.release(other, ("stale",))
        fixture.wait_file(other / "computed-stale")
        owner2.close_failed(contract2.trial_id, "OWNER_CANCELLED", fixture.digest("cancel-after-compute"))
        self.release(other, ("stale",), computed=True)
        self.assertEqual(self.join(task), 3)
        current = owner2.read_current(contract2.trial_id)
        self.assertEqual((current.state, current.committed_units, current.current_complete), ("CLOSED_FAILED", 0, False))

    def test_p12_history_cannot_be_replaced_or_truncated(self):
        path, owner, ledger, _ = self.case()
        contract, stream = fixture.trial(path, owner, ledger)
        first_intent, first_receipt = fixture.completed(path, owner, contract, "first")
        fixture.completed(path, owner, contract, "second")
        self.assertEqual(owner.finish(contract.trial_id, first_intent.attempt_id), first_receipt)
        with self.assertRaises(Refusal):
            owner.register(contract, replace(stream, stream_id="restart"))
        original = fixture.original_provider(path, first_intent, recover=True)
        unit, identities, pin = fixture.observation(contract, first_intent, original)
        before = self.rows(path, "prefix_claims_v1")
        with self.assertRaises(Refusal):
            owner.seal_fixture(contract.trial_id, first_intent.attempt_id,
                               replace(unit, candidate_quality=Fraction(0)), identities, pin)
        self.assertEqual(self.rows(path, "prefix_claims_v1"), before)
        fixture.record(path / "before-truncation.json", {"attempts": self.rows(path, "prefix_attempts_v1")})
        with sqlite3.connect(path / "prefix.sqlite") as connection:
            connection.execute("DELETE FROM prefix_attempts_v1 WHERE attempt_id=?", (first_intent.attempt_id,))
        with self.assertRaises(Refusal):
            fixture.reopen(path)

    def test_p13_global_ids_and_atomic_failed_seal(self):
        path, owner, ledger, _ = self.case()
        first_contract, _ = fixture.trial(path, owner, ledger)
        first, _ = fixture.completed(path, owner, first_contract, "original")
        owner.stop(first_contract.trial_id, "OPTIONAL_STOP", fixture.digest("stop-original"))
        second_contract, _ = fixture.trial(path, owner, ledger, name="trial-two")
        second = fixture.make_intent(owner, second_contract.trial_id, "second")
        shared = tuple(sorted((("cluster_id", "renamed-cluster"),
                               next(item for item in first.source_identities if item[0] == "source_event_sha256"))))
        for conflict in (replace(second, source_identities=shared),
                         replace(second, attempt_id=first.attempt_id), replace(second, call_id=first.call_id)):
            with self.assertRaises(Refusal):
                owner.prepare_next(second_contract.trial_id, conflict)
        owner.prepare_next(second_contract.trial_id, second)
        original = fixture.original_provider(path, second)
        unit, identities, pin = fixture.observation(second_contract, second, original)
        first_raw = fixture.original_provider(path, first, recover=True)
        first_unit, _, first_pin = fixture.observation(first_contract, first, first_raw)
        old_outcome = tuple(sorted((*second.source_identities, ("outcome_receipt_sha256", first_pin))))
        before = self.rows(path, "prefix_claims_v1")
        with self.assertRaises(Refusal):
            owner.seal_fixture(second_contract.trial_id, second.attempt_id,
                               replace(unit, source_components=wire.identities(old_outcome)), old_outcome, first_pin)
        # New outcome token INSERT occurs before the duplicate unit-id UPDATE fails.
        with self.assertRaises(Refusal):
            owner.seal_fixture(second_contract.trial_id, second.attempt_id,
                               replace(unit, unit_id=first_unit.unit_id), identities, pin)
        self.assertEqual(self.rows(path, "prefix_claims_v1"), before)
        self.assertIsNone(json.loads(owner.read_attempt(second_contract.trial_id, second.attempt_id))["sealed"])
        changed = tuple(sorted((("cluster_id", "replacement"),
                                ("source_event_sha256", fixture.digest("new-event")),
                                ("outcome_receipt_sha256", pin))))
        with self.assertRaises(Refusal):
            owner.seal_fixture(second_contract.trial_id, second.attempt_id,
                               replace(unit, source_components=wire.identities(changed)), changed, pin)
        owner.seal_fixture(second_contract.trial_id, second.attempt_id, unit, identities, pin)
        owner.finish(second_contract.trial_id, second.attempt_id)

    def test_p14_fixture_closure_cannot_claim_native_or_historical_admission(self):
        path, owner, ledger, _ = self.case()
        contract, _ = fixture.trial(path, owner, ledger)
        intent = fixture.make_intent(owner, contract.trial_id, "historical")
        raw = fixture.original_provider(path, intent)
        unit, identities, pin = fixture.observation(contract, intent, raw)
        with self.assertRaises(Refusal):
            owner.seal_fixture(contract.trial_id, intent.attempt_id, unit, identities, pin)
        with self.assertRaises(Refusal):
            owner.seal_native(contract.trial_id, intent.attempt_id, ())
        owner.prepare_next(contract.trial_id, intent)
        with self.assertRaises(Refusal):
            owner.seal_fixture(contract.trial_id, intent.attempt_id,
                               replace(unit, source_components=unit.source_components[:-1]), identities, pin)
        self.assertEqual(owner.read_current(contract.trial_id).committed_units, 0)
        # Local syntax cannot authenticate when an external owner actually exposed data.
        owner.seal_fixture(contract.trial_id, intent.attempt_id, unit, identities, pin)
        owner.finish(contract.trial_id, intent.attempt_id)
        readback = owner.read_current(contract.trial_id)
        self.assertFalse(readback.statistical_process_continuity_verified or readback.source_authenticated)
        fixture.record(path / "EXPOSURE_BOUNDARY.json", {
            "fixture_outcome_preceded_intent": True, "posthoc_fixture_syntax_accepted": True,
            "prospective_or_release_authority_granted": False,
            "scope": "actual prospective exposure order remains an external owner condition",
        })

    def test_p15_real_lock_and_joint_resource_limits(self):
        path, owner, ledger, _ = self.case()
        contract, _ = fixture.trial(path, owner, ledger)
        intent = fixture.make_intent(owner, contract.trial_id, "locked")
        lock = sqlite3.connect(path / "prefix.sqlite", isolation_level=None)
        lock.execute("BEGIN IMMEDIATE")
        try:
            task = self.child(path, "prepare-once", fixture.save_intent(path, intent), "locked")
            self.assertEqual(self.join(task), 3)
            self.assertIn("locked", (path / "locked.stdout").read_text())
        finally:
            lock.rollback()
            lock.close()
        owner.prepare_next(contract.trial_id, intent)
        self.assertEqual(owner.read_current(contract.trial_id).state, "PENDING")
        quota, limited, risk, _ = self.case("-quota", payload_budget=wire.ATTEMPT_RESERVE + 65536)
        first_contract, _ = fixture.trial(quota, limited, risk)
        pending = fixture.make_intent(limited, first_contract.trial_id, "reserved")
        limited.prepare_next(first_contract.trial_id, pending)
        second_contract, _ = fixture.trial(quota, limited, risk, name="trial-two")
        with self.assertRaises(Refusal):
            limited.prepare_next(second_contract.trial_id,
                                 fixture.make_intent(limited, second_contract.trial_id, "over-budget"))
        self.assertEqual(limited.read_current(first_contract.trial_id).state, "PENDING")
        limited.close_failed(first_contract.trial_id, "NO_REFUND", fixture.digest("retain-capacity"))
        with self.assertRaises(Refusal):
            limited.prepare_next(second_contract.trial_id,
                                 fixture.make_intent(limited, second_contract.trial_id, "still-over-budget"))
        counted, owner3, risk3, _ = self.case("-count", maximum_attempts=1, maximum_trials=1)
        contract3, _ = fixture.trial(counted, owner3, risk3)
        done, receipt = fixture.completed(counted, owner3, contract3, "single")
        self.assertEqual(owner3.read_current(contract3.trial_id).state, "READY")
        with self.assertRaises(Refusal):
            owner3.prepare_next(contract3.trial_id, fixture.make_intent(owner3, contract3.trial_id, "past-count"))
        self.assertEqual(owner3.finish(contract3.trial_id, done.attempt_id), receipt)
        with self.assertRaises(Refusal):
            fixture.trial(counted, owner3, risk3, name="over-trial-limit")
        self.assertEqual(len(risk3.snapshot().allocations), 2)
        horizon, owner4, risk4, _ = self.case("-horizon")
        contract4, _ = fixture.trial(horizon, owner4, risk4, maximum_units=1)
        fixture.completed(horizon, owner4, contract4, "complete")
        self.assertEqual(owner4.read_current(contract4.trial_id).state, "COMPLETE")
        with self.assertRaises(Refusal):
            owner4.prepare_next(contract4.trial_id, fixture.make_intent(owner4, contract4.trial_id, "past-horizon"))
        bulky = tuple(sorted([("cluster_id", f"x{index:03d}" + "a" * 124) for index in range(250)]
                             + [("source_event_sha256", fixture.digest("large-intent"))]))
        with self.assertRaises(Refusal):
            wire.intent_wire(replace(intent, source_identities=bulky))
        sample = sequential.replay(contract, ())
        huge = Fraction(1 << (wire.MAX_RECEIPT * 4), 1)
        with self.assertRaises(Refusal):
            wire.diagnostic_wire(replace(sample, capitals=(huge,), mixture=huge))

    def test_p16_actual_source_and_terminal_readback_boundaries(self):
        path, owner, ledger, plan = self.case()
        contract, _ = fixture.trial(path, owner, ledger, maximum_units=16)
        with self.assertRaises(Refusal):
            PrefixLedger.open(path / "missing.sqlite", ledger, plan)
        with self.assertRaises(Refusal):
            PrefixLedger.open(path / "prefix.sqlite", ledger, replace(plan, owner_id="rebound"))
        with self.assertRaises(Refusal):
            PrefixLedger.open(path / "prefix.sqlite", ledger,
                              replace(plan, profile_sha256=fixture.digest("different-profile")))
        clone = path / "changed-source"
        clone.mkdir()
        for name in (*wire.SOURCE_NAMES, "prefix_fixture.py"):
            shutil.copy2(HERE / name, clone / name)
        with (clone / "sequential_utility.py").open("a") as stream:
            stream.write("\n# Deliberate isolated source-drift fixture.\n")
        probe = "from pathlib import Path; from prefix_fixture import reopen; import sys; reopen(Path(sys.argv[1]))"
        command = [sys.executable, "-c", probe, str(path)]
        proc = subprocess.run(command, cwd=clone, capture_output=True, timeout=30)
        (path / "actual-source.stdout").write_bytes(proc.stdout)
        (path / "actual-source.stderr").write_bytes(proc.stderr)
        fixture.record(path / "actual-source.command.json", {"argv": command, "cwd": str(clone),
                        "exit_code": proc.returncode, "changed_source_sha256":
                        sha256((clone / "sequential_utility.py").read_bytes()).hexdigest()})
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn(b"actual source bytes differ", proc.stderr)
        receipts = [fixture.completed(path, owner, contract, "positive-" + str(index)) for index in range(12)]
        crossed = owner.read_current(contract.trial_id)
        self.assertEqual((crossed.historical_diagnostic.first_crossing, crossed.current_complete), (12, True))
        pending = fixture.make_intent(owner, contract.trial_id, "unfinished-after-crossing")
        owner.prepare_next(contract.trial_id, pending)
        owner.close_failed(contract.trial_id, "CENSORED_ORIGINAL", fixture.digest("failed-original-after-crossing"))
        failed = owner.read_current(contract.trial_id)
        self.assertEqual((failed.state, failed.current_complete, failed.historical_diagnostic.first_crossing),
                         ("CLOSED_FAILED", False, 12))
        self.assertEqual(owner.finish(contract.trial_id, receipts[-1][0].attempt_id), receipts[-1][1])
        with self.assertRaises(Refusal):
            owner.stop(contract.trial_id, "HIDE_FAILURE", fixture.digest("invalid-stop"))
        with self.assertRaises(Refusal):
            owner.prepare_next(contract.trial_id, fixture.make_intent(owner, contract.trial_id, "restart"))
        self.assertFalse(failed.statistical_process_continuity_verified or failed.holdout_release_authorized
                         or failed.production_reward_authorized or failed.source_authenticated)
        stopped, other, other_risk, _ = self.case("-stopped")
        other_contract, _ = fixture.trial(stopped, other, other_risk)
        fixture.completed(stopped, other, other_contract, "stop")
        other.stop(other_contract.trial_id, "OPTIONAL_STOP", fixture.digest("optional-stop"))
        self.assertEqual(other.read_current(other_contract.trial_id).state, "CLOSED_STOPPED")
        with self.assertRaises(Refusal):
            other.prepare_next(other_contract.trial_id, fixture.make_intent(other, other_contract.trial_id, "after-stop"))
        corrupt = path / "foreign.sqlite"
        shutil.copy2(path / "prefix.sqlite", corrupt)
        with sqlite3.connect(corrupt) as connection:
            connection.execute("CREATE TABLE unrelated (value TEXT)")
        with self.assertRaises(Refusal):
            PrefixLedger.open(corrupt, ledger, plan)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--evidence-root", required=True)
    parser.add_argument("--source-freeze", required=True)
    args = parser.parse_args()
    frozen = json.loads(Path(args.source_freeze).read_text())
    for item in frozen["files"]:
        if sha256(Path(item["path"]).read_bytes()).hexdigest() != item["sha256"]:
            raise RuntimeError("actual source differs from pre-execution freeze")
    PINS = tuple(tuple(item) for item in frozen["source_pins"])
    ROOT = Path(args.evidence_root).resolve()
    ROOT.mkdir(parents=True, exist_ok=False)
    unittest.main(argv=[sys.argv[0], "-v"])
