import dataclasses
from fractions import Fraction as F
import hashlib
import json
import multiprocessing
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest import mock

from risk_budget_ledger import Indeterminate, Refusal, RiskLedger, RiskPlan, contract_digest
from sequential_utility import Contract, CostAxis, PairedUnit, replay

PLAN = RiskPlan("local-plan-v1", "c" * 64, F(1, 20), 8)
DIGEST = "d" * 64
CONTEXT = multiprocessing.get_context("spawn")


def write_event(path, **event):
    with Path(path).open("x", encoding="utf-8") as output:
        json.dump({"pid": os.getpid(), **event}, output, sort_keys=True)
        output.write("\n")
        output.flush()
        os.fsync(output.fileno())


def reserve_worker(path, trial, digest, barrier, output, timeout_ms):
    barrier.wait(timeout=20)
    try:
        value = RiskLedger.open(path, PLAN, timeout_ms=timeout_ms).reserve(trial, digest)
        output.put({"pid": os.getpid(), "trial": trial, "ordinal": value.ordinal,
                    "alpha": [str(value.alpha.numerator), str(value.alpha.denominator)]})
    except Refusal as error:
        output.put({"pid": os.getpid(), "refused": str(error),
                    "cause": str(error.__cause__)})


def fault_worker(path, phase, event_path):
    original_connect = sqlite3.connect

    class ActualCommitFault(sqlite3.Connection):
        def commit(self):
            if phase != "before":
                super().commit()
            write_event(event_path, phase=phase, in_transaction=self.in_transaction,
                        visible_rows=self.execute(
                            "SELECT count(*) FROM risk_reservations_v1").fetchone()[0])
            if phase == "exception":
                raise OSError("injected response failure after actual SQLite commit")
            os._exit(73 if phase == "before" else 74)

    with mock.patch("risk_budget_ledger.sqlite3.connect",
                    side_effect=lambda *a, **k: original_connect(*a, factory=ActualCommitFault, **k)):
        RiskLedger.open(path, PLAN).reserve("crash-trial", DIGEST)


def contract(**changes):
    value = Contract("trial", "a" * 64, "b" * 64, "frozen-population", "owned-cpu",
                     "source-component", F(1, 20), F(0), 8,
                     (CostAxis("cpu", "ns", F(100), F(1, 100)),))
    return dataclasses.replace(value, **changes)


def unit(**changes):
    value = PairedUnit(1, "unit-1", ("component-1",), "a" * 64, "b" * 64,
                      F(0), F(1), (F(0),), (F(0),))
    return dataclasses.replace(value, **changes)


class RiskLedgerTests(unittest.TestCase):
    def setUp(self):
        retained = os.environ.get("HEPTA_RISK_LEDGER_EVIDENCE")
        if retained:
            self.directory = Path(retained) / self._testMethodName
            self.directory.mkdir(parents=True, exist_ok=False)
        else:
            temporary = tempfile.TemporaryDirectory()
            self.addCleanup(temporary.cleanup)
            self.directory = Path(temporary.name)
        self.path = self.directory / "ledger.sqlite"

    def race(self, requests, *, timeout_ms=5000):
        barrier, output = CONTEXT.Barrier(len(requests) + 1), CONTEXT.Queue()
        children = [CONTEXT.Process(target=reserve_worker,
                    args=(str(self.path), trial, digest, barrier, output, timeout_ms))
                    for trial, digest in requests]
        results = []
        try:
            for child in children:
                child.start()
            barrier.wait(timeout=20)
            for _ in children:
                results.append(output.get(timeout=20))
            for child in children:
                child.join(timeout=20)
                self.assertEqual(child.exitcode, 0)
            self.assertEqual(len({row["pid"] for row in results}), len(children))
            return results
        finally:
            for child in children:
                if child.is_alive():
                    child.terminate()
                    child.join(timeout=5)
            write_event(self.directory / "race.json", results=results,
                        children=[{"pid": c.pid, "exitcode": c.exitcode} for c in children])
            output.close()
            output.join_thread()

    def test_exact_budget_and_cold_recovery(self):
        ledger = RiskLedger.create(self.path, PLAN)
        for index in range(1, PLAN.maximum_trials + 1):
            allocation = ledger.reserve(f"trial-{index}", DIGEST)
            self.assertEqual(allocation.alpha, PLAN.global_alpha / (index * (index + 1)))
            snapshot = RiskLedger.open(self.path, PLAN).snapshot()
            self.assertEqual(snapshot.spent_alpha, PLAN.global_alpha * F(index, index + 1))
            self.assertEqual(snapshot.remaining_alpha, PLAN.global_alpha / (index + 1))
        self.assertEqual(snapshot.allocations[-1], allocation)

    def test_retry_conflict_and_exhaustion_do_not_allocate(self):
        plan = dataclasses.replace(PLAN, maximum_trials=1)
        ledger = RiskLedger.create(self.path, plan)
        first = ledger.reserve("trial", DIGEST)
        before = ledger.snapshot()
        self.assertEqual(RiskLedger.open(self.path, plan).reserve("trial", DIGEST), first)
        for trial, digest in (("trial", "e" * 64), ("new-trial", DIGEST)):
            with self.assertRaises(Refusal):
                ledger.reserve(trial, digest)
            self.assertEqual(ledger.snapshot(), before)

    def test_plan_is_frozen_across_open(self):
        ledger = RiskLedger.create(self.path, PLAN)
        ledger.reserve("trial", DIGEST)
        for changes in ({"plan_id": "other"}, {"protocol_sha256": "e" * 64},
                        {"global_alpha": F(1, 10)}, {"maximum_trials": 7}):
            with self.subTest(changes=changes), self.assertRaises(Refusal):
                RiskLedger.open(self.path, dataclasses.replace(PLAN, **changes))
        self.assertEqual(RiskLedger.open(self.path, PLAN).snapshot(), ledger.snapshot())

    def test_invalid_plan_and_timeout_create_no_file(self):
        changes = [{"global_alpha": x} for x in (True, 0.05, F(0), F(1), F(1, 2**128))]
        changes += [{"maximum_trials": x} for x in (True, 0, 4097)]
        changes += [{"plan_id": "x" * 129}, {"protocol_sha256": "X" * 64}]
        for values in changes:
            with self.subTest(values=values), self.assertRaises(Refusal):
                RiskLedger.create(self.path, dataclasses.replace(PLAN, **values))
            self.assertFalse(self.path.exists())
        for timeout in (True, -1, 10001):
            with self.assertRaises(Refusal):
                RiskLedger.create(self.path, PLAN, timeout_ms=timeout)
            self.assertFalse(self.path.exists())

    def test_unrepresentable_next_share_does_not_consume_ordinal(self):
        plan = dataclasses.replace(PLAN, global_alpha=F(1, 2**126 + 1))
        ledger = RiskLedger.create(self.path, plan)
        first = ledger.reserve("first", DIGEST)
        before = ledger.snapshot()
        with self.assertRaisesRegex(Refusal, "128 bits"):
            ledger.reserve("second", DIGEST)
        self.assertEqual(ledger.snapshot(), before)
        self.assertEqual(ledger.reserve("first", DIGEST), first)

    def test_malformed_request_does_not_change_prefix(self):
        ledger = RiskLedger.create(self.path, PLAN)
        before = ledger.snapshot()
        for trial, digest in (("", DIGEST), ("x" * 129, DIGEST), ("with space", DIGEST),
                              ("trial", "A" * 64), ("trial", True)):
            with self.subTest(trial=trial, digest=digest), self.assertRaises(Refusal):
                ledger.reserve(trial, digest)
            self.assertEqual(ledger.snapshot(), before)

    def test_missing_foreign_and_existing_files_are_not_initialized(self):
        with self.assertRaises(Refusal):
            RiskLedger.open(self.path, PLAN)
        self.assertFalse(self.path.exists())
        self.path.write_bytes(b"")
        with self.assertRaises(Refusal):
            RiskLedger.open(self.path, PLAN)
        with self.assertRaises(Refusal):
            RiskLedger.create(self.path, PLAN)
        self.assertEqual(self.path.read_bytes(), b"")
        foreign = self.directory / "foreign.sqlite"
        with sqlite3.connect(foreign) as connection:
            connection.execute("CREATE TABLE unrelated (value TEXT)")
        original = foreign.read_bytes()
        with self.assertRaises(Refusal):
            RiskLedger.open(foreign, PLAN)
        self.assertEqual(foreign.read_bytes(), original)

    def test_changed_schema_prefix_or_amount_is_refused(self):
        changes = ("UPDATE risk_reservations_v1 SET numerator='999'",
                   "UPDATE risk_reservations_v1 SET numerator='01'",
                   "UPDATE risk_reservations_v1 SET ordinal=2",
                   "UPDATE risk_plan_v1 SET payload='{}'",
                   "CREATE TABLE extra (value TEXT)")
        for index, statement in enumerate(changes):
            path = self.directory / f"changed-{index}.sqlite"
            RiskLedger.create(path, PLAN).reserve("trial", DIGEST)
            with sqlite3.connect(path) as connection:
                connection.execute(statement)
            with self.subTest(statement=statement), self.assertRaises(Refusal):
                RiskLedger.open(path, PLAN)

    def test_two_processes_get_distinct_ordinals(self):
        ledger = RiskLedger.create(self.path, PLAN)
        results = self.race((("trial-a", DIGEST), ("trial-b", "e" * 64)))
        self.assertEqual({row["ordinal"] for row in results}, {1, 2})
        self.assertEqual({row["trial"] for row in results}, {"trial-a", "trial-b"})
        self.assertEqual(ledger.snapshot().spent_alpha, PLAN.global_alpha * F(2, 3))

    def test_two_processes_same_request_get_one_allocation(self):
        ledger = RiskLedger.create(self.path, PLAN)
        results = self.race((("same", DIGEST), ("same", DIGEST)))
        self.assertEqual([{k: v for k, v in row.items() if k != "pid"} for row in results],
                         [{"trial": "same", "ordinal": 1, "alpha": ["1", "40"]}] * 2)
        self.assertEqual(len(ledger.snapshot().allocations), 1)

    def test_two_processes_conflicting_request_cannot_both_succeed(self):
        ledger = RiskLedger.create(self.path, PLAN)
        results = self.race((("same", DIGEST), ("same", "e" * 64)))
        self.assertEqual(sum("ordinal" in row for row in results), 1)
        self.assertEqual(sum("refused" in row for row in results), 1)
        self.assertEqual(len(ledger.snapshot().allocations), 1)

    def test_real_write_lock_refuses_without_consuming_then_recovers(self):
        ledger = RiskLedger.create(self.path, PLAN)
        blocker = sqlite3.connect(self.path, isolation_level=None)
        try:
            blocker.execute("BEGIN IMMEDIATE")
            write_event(self.directory / "held-lock.json", in_transaction=blocker.in_transaction)
            results = self.race((("blocked", DIGEST),), timeout_ms=0)
            self.assertIn("locked", results[0]["cause"])
        finally:
            blocker.rollback()
            blocker.close()
        self.assertEqual(len(ledger.snapshot().allocations), 0)
        self.assertEqual(ledger.reserve("blocked", DIGEST).ordinal, 1)

    def test_actual_commit_boundary_process_crashes(self):
        for phase, exitcode, retained_rows in (("before", 73, 0), ("after", 74, 1)):
            with self.subTest(phase=phase):
                path = self.directory / f"{phase}.sqlite"
                event_path = self.directory / f"{phase}-event.json"
                RiskLedger.create(path, PLAN)
                child = CONTEXT.Process(target=fault_worker, args=(str(path), phase, str(event_path)))
                child.start()
                child.join(timeout=20)
                if child.is_alive():
                    child.terminate()
                    child.join(timeout=5)
                write_event(self.directory / f"{phase}-process.json",
                            child_pid=child.pid, child_exitcode=child.exitcode)
                self.assertEqual(child.exitcode, exitcode)
                event = json.loads(event_path.read_text())
                self.assertEqual((event["pid"], event["in_transaction"], event["visible_rows"]),
                                 (child.pid, phase == "before", 1))
                sidecars = []
                for artifact in sorted(self.directory.glob(path.name + "*")):
                    raw = artifact.read_bytes()
                    sidecars.append({"name": artifact.name, "bytes": len(raw),
                                     "sha256": hashlib.sha256(raw).hexdigest()})
                    (self.directory / (artifact.name + ".before-reopen")).write_bytes(raw)
                ledger = RiskLedger.open(path, PLAN)
                self.assertEqual(len(ledger.snapshot().allocations), retained_rows)
                recovered = ledger.reserve("crash-trial", DIGEST)
                self.assertEqual(recovered.ordinal, 1)
                self.assertEqual(ledger.reserve("crash-trial", DIGEST), recovered)
                self.assertEqual(ledger.reserve("next", DIGEST).ordinal, 2)
                write_event(self.directory / f"{phase}-recovery.json", child_pid=child.pid,
                            child_exitcode=child.exitcode, sidecars_before_reopen=sidecars,
                            committed_before_retry=retained_rows, recovered_ordinal=1)

    def test_exception_after_actual_commit_is_indeterminate(self):
        RiskLedger.create(self.path, PLAN)
        with self.assertRaises(Indeterminate):
            fault_worker(str(self.path), "exception", str(self.directory / "fault.json"))
        ledger = RiskLedger.open(self.path, PLAN)
        retained = ledger.snapshot().allocations
        self.assertEqual(len(retained), 1)
        self.assertEqual(ledger.reserve("crash-trial", DIGEST), retained[0])
        self.assertEqual(ledger.reserve("next", DIGEST).ordinal, 2)

    def test_complete_contract_binding_and_exact_alpha_guard(self):
        ledger = RiskLedger.create(self.path, PLAN)
        frozen = contract()
        digest = contract_digest(frozen)
        allocation = ledger.reserve(frozen.trial_id, digest)
        assigned = dataclasses.replace(frozen, alpha=allocation.alpha)
        result = ledger.replay_reserved(assigned, (unit(),))
        self.assertEqual(result.diagnostic, replay(assigned, (unit(),)))
        self.assertEqual(result.allocation, allocation)
        self.assertEqual(contract_digest(contract(minimum_gain=0)), digest)
        changes = ({"trial_id": "other"}, {"parent_sha256": "e" * 64},
                   {"candidate_sha256": "e" * 64}, {"population_id": "other"},
                   {"cost_protocol_id": "other"}, {"unit_kind": "disjoint-batch"},
                   {"minimum_gain": F(1, 100)}, {"maximum_units": 7},
                   {"costs": (CostAxis("cpu", "ns", F(99), F(1, 100)),)},
                   {"stakes": (F(1, 2),)})
        for change in changes:
            with self.subTest(change=change):
                changed = dataclasses.replace(assigned, **change)
                self.assertNotEqual(contract_digest(changed), digest)
                with self.assertRaises(Refusal):
                    ledger.replay_reserved(changed, ())
        with self.assertRaises(Refusal):
            ledger.replay_reserved(frozen, (unit(),))
        with self.assertRaises(Refusal):
            ledger.replay_reserved(assigned, (unit(candidate_sha256="e" * 64),))

    def test_different_streams_remain_diagnostics_without_continuity_authority(self):
        ledger = RiskLedger.create(self.path, PLAN)
        frozen = contract()
        allocation = ledger.reserve(frozen.trial_id, contract_digest(frozen))
        frozen = dataclasses.replace(frozen, alpha=allocation.alpha)
        before = ledger.snapshot()
        one = ledger.replay_reserved(frozen, (unit(),))
        other = ledger.replay_reserved(frozen, (unit(candidate_quality=F(0)),))
        self.assertNotEqual(one.diagnostic, other.diagnostic)
        self.assertEqual(ledger.snapshot(), before)
        for result in (one, other):
            self.assertEqual((result.stream_prefix_persisted,
                              result.statistical_process_continuity_verified,
                              result.evaluation_execution_authorized,
                              result.production_adoption_authorized,
                              result.production_reward_authorized), (False,) * 5)


if __name__ == "__main__":
    unittest.main()
