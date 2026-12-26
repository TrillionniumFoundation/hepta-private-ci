"""Exercise actual SQLite transactions, original models and native processes."""

import base64
from dataclasses import replace
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import unittest

import numpy as np

from trial_fixture import (TrialCellOwner, admit, arguments, components, digest,
    invoke, original, prepare, write_json)
from trial_contract import CellError, PendingTrial, PolicyCellOwner
from trial_owner import RequestConflict
from study import NO_AUX, contract_for, no_auxiliary_state, qualify_policy, target_plan
from hepta_cells.semantic_component import SemanticComponent

HERE = Path(__file__).resolve().parent


class TrialOwnerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = Path(os.environ["HEPTA_TRIAL_CASES"])
        cls.cases.mkdir(parents=True, exist_ok=False)

    def setUp(self):
        self.root = self.cases / self._testMethodName
        self.owner, self.kernel = prepare(self.root, max_trials=3)

    def tearDown(self):
        if self.owner is not None:
            self.owner._verify_accounting()
            self.assertEqual(self.owner.db.execute("PRAGMA integrity_check").fetchall()[0][0], "ok")
            write_json(self.root / "FINAL_ACCOUNTING.json", {"allowance": self.owner.allowance(),
                "parent_process_native_calls": self.kernel.native_calls,
                "trials": self.owner.db.execute("SELECT count(*) FROM learning_trials_v1").fetchone()[0],
                "history": self.owner.db.execute("SELECT count(*) FROM learning_trial_history_v1").fetchone()[0],
                "integrity_check": "ok"})
            self.owner.close()

    def close(self):
        self.owner.close()
        self.owner = None

    def run_admitted(self, args, execute):
        admit(self.owner, args)
        return self.owner.run_trial(*args, execute)

    def fault(self, mode, expected):
        self.close()
        with (self.root / (mode + ".stdout")).open("x") as out, (self.root / (mode + ".stderr")).open("x") as err:
            result = subprocess.run([sys.executable, "-B", str(HERE / "fault_worker.py"), str(self.root), mode],
                stdout=out, stderr=err, timeout=30)
        write_json(self.root / (mode + ".process.json"), {"returncode": result.returncode, "expected": expected})
        self.assertEqual(result.returncode, expected, (self.root / (mode + ".stderr")).read_text())
        self.owner = TrialCellOwner(self.root / "owner.sqlite")
        return arguments(self.root, name="trial:" + mode, tag=mode, maximum={"native5": 3, "native7": 1})

    def test_native_dimensions_reservation_restart_exact_replay(self):
        args = arguments(self.root)
        protected = PolicyCellOwner._owned_rows_digest(self.owner)

        def execute(meter):
            self.assertEqual(self.owner.allowance()["meters"]["native5"]["held"], 3)
            self.assertEqual(self.owner.allowance()["meters"]["native7"]["held"], 2)
            return [invoke(meter, self.kernel, width) for width in (5, 7, 5)]

        receipt = self.run_admitted(args, execute)
        self.assertEqual(receipt["outcome"]["issued"], {"host_sgd": 0, "native5": 2, "native7": 1})
        self.assertEqual(receipt["released_proven_unused"], {"host_sgd": 0, "native5": 1, "native7": 1})
        self.assertEqual(PolicyCellOwner._owned_rows_digest(self.owner), protected)
        self.assertEqual(self.kernel.native_calls, 3)
        self.close()
        self.owner = TrialCellOwner(self.root / "owner.sqlite", trial_admit=lambda _: False)
        self.assertEqual(self.owner.run_trial(*args, lambda _: self.fail("replay executed")), receipt)
        self.assertEqual(self.owner.trial_receipt(args[0]), receipt)
        write_json(self.root / "EXPECTED_RECEIPT.json", receipt)

    def test_raised_call_is_charged_and_alias_cannot_retry(self):
        args = arguments(self.root)

        def execute(meter):
            invoke(meter, self.kernel, 5)

            def raised():
                self.kernel.transition([0] * 5, [0] * 5, [0] * 5, 0)
                raise ValueError("known result transport failure after native return")

            return meter.invoke("native5", self.kernel.identity_digest, {"width": 5}, raised)

        receipt = self.run_admitted(args, execute)
        self.assertEqual(receipt["outcome"]["status"], "failed")
        self.assertEqual(receipt["outcome"]["issued"]["native5"], 2)
        self.assertEqual(receipt["outcome"]["returned_successfully"]["native5"], 1)
        self.assertEqual(self.kernel.native_calls, 2)
        alias = arguments(self.root, name="renamed-trial")
        with self.assertRaises(RequestConflict):
            self.run_admitted(alias, lambda _: self.fail("alias reran work"))

    def test_exact_admission_profile_source_and_actual_semantic_budget(self):
        args = list(arguments(self.root))
        admit(self.owner, args)
        changed_work = dict(args[2], configuration_digest=digest("unqualified configuration"))
        with self.assertRaises(CellError):
            self.owner.run_trial(*args[:2], changed_work, *args[3:], lambda _: self.fail("unqualified work"))
        args[6]["mem"]["train_steps"] = args[5]["mem"][1]._cell.budget.max_train_steps + 1
        with self.assertRaisesRegex(CellError, "SemanticBudget"):
            self.owner.run_trial(*args, lambda _: self.fail("over-budget work"))
        args = list(arguments(self.root))
        args[4] = digest("unadmitted profile")
        with self.assertRaisesRegex(CellError, "allowlist"):
            self.owner.run_trial(*args, lambda _: self.fail("unadmitted profile"))
        args = list(arguments(self.root))
        args[1]["policy_epoch"] += 1
        with self.assertRaisesRegex(CellError, "stale"):
            self.run_admitted(args, lambda _: self.fail("stale source"))
        parent = components(self.root)["mem"][1]
        changed = parent._invocation_cell()
        changed.budget = replace(changed.budget, max_train_steps=1)
        same_identity = SemanticComponent(parent._pool, changed, parent.bundle)
        self.assertEqual(same_identity.identity, parent.identity)
        args = list(arguments(self.root))
        args[5] = {"mem": (original.partition("mem"), same_identity)}
        with self.assertRaisesRegex(CellError, "SemanticBudget"):
            self.owner.run_trial(*args, lambda _: self.fail("different cap"))
        self.assertEqual(self.owner.db.execute("SELECT count(*) FROM learning_trials_v1").fetchone()[0], 0)

    def test_full_vector_rollback_and_failed_trials_use_row_capacity(self):
        before = self.owner.allowance()
        too_large = arguments(self.root, maximum={"native5": 1, "native7": 9})
        with self.assertRaisesRegex(CellError, "remaining allowance"):
            self.run_admitted(too_large, lambda _: self.fail("reservation failed"))
        self.assertEqual(self.owner.allowance(), before)
        for index in range(3):
            args = arguments(self.root, name="known-failure:" + str(index), tag=str(index))
            receipt = self.run_admitted(args, lambda _: (_ for _ in ()).throw(ValueError("no invocation issued")))
            self.assertEqual(receipt["outcome"]["status"], "failed")
        self.assertEqual(self.owner.allowance(), before)
        with self.assertRaisesRegex(CellError, "capacity"):
            self.run_admitted(arguments(self.root, name="fourth", tag="fourth"), lambda _: self.fail("history was evicted"))

    def test_meter_refuses_wrong_dimensions_and_stops_before_extra_dispatch(self):
        args = arguments(self.root, maximum={"native5": 1})
        receipt = self.run_admitted(args, lambda meter: [invoke(meter, self.kernel, 5), invoke(meter, self.kernel, 5)])
        self.assertEqual(receipt["outcome"]["status"], "failed")
        self.assertEqual(self.kernel.native_calls, 1)
        wrong = arguments(self.root, name="wrong-dimensions", tag="different")
        receipt = self.run_admitted(wrong, lambda meter: meter.invoke("native5", self.kernel.identity_digest,
            {"width": 7}, lambda: self.fail("incorrect primitive dispatched")))
        self.assertEqual(receipt["outcome"]["issued"], {"host_sgd": 0, "native5": 0, "native7": 0})
        self.assertEqual(self.kernel.native_calls, 1)

    def test_original_candidate_producer_charged_without_adoption(self):
        contradictory = arguments(self.root, maximum={"host_sgd": 2})
        with self.assertRaisesRegex(CellError, "training steps"):
            self.owner.run_trial(*contradictory, lambda _: self.fail("two 64-step operations admitted as 64 steps"))
        args = list(arguments(self.root, maximum={"host_sgd": 2}))
        args[6]["mem"]["train_steps"] = 128
        parent = args[5]["mem"][1]
        rows = original.source_rows(self.root, "mem", parent)
        inputs = [np.asarray(row["payload"]["inputs"][0], dtype=np.float64) for row in rows]
        labels = (np.asarray(inputs)[:, 0] > 0).astype(np.int64)
        before = self.owner.policy_snapshot()

        def execute(meter):
            contract = meter.catalog["host_sgd"]
            candidate, result = meter.invoke("host_sgd", contract["identity_digest"], contract["dimensions"],
                parent.propose, inputs, labels, artifact_id="artifact:mem:metered", evaluation_profile=original.PROFILE,
                steps=64, learning_rate=0.2)
            original.save_model(self.root, "mem", "metered", candidate)
            return {"candidate_identity": candidate.identity.digest, "training_receipt": result.training_receipt}

        receipt = self.run_admitted(args, execute)
        self.assertEqual(receipt["outcome"]["status"], "completed")
        self.assertEqual(receipt["outcome"]["issued"]["host_sgd"], 1)
        self.assertEqual(receipt["training_steps_reserved"], {"mem": 128})
        self.assertEqual(receipt["training_steps_issued"], {"mem": 64})
        self.assertEqual(receipt["released_proven_unused"]["host_sgd"], 1)
        self.assertFalse(receipt["adoption_authority"])
        self.assertEqual(self.owner.policy_snapshot(), before)

    def test_process_exit_before_dispatch_keeps_full_reservation(self):
        args = self.fault("before", 81)
        held = self.owner.allowance()
        self.assertEqual(held["meters"]["native5"], {"total": 8, "held": 3, "charged": 0, "available": 5})
        self.assertEqual(held["meters"]["native7"]["held"], 1)
        with self.assertRaises(PendingTrial):
            self.owner.run_trial(*args, lambda _: self.fail("ambiguous work restarted"))
        _, checksum = admit(self.owner, args)
        for index in range(2):
            with self.assertRaises(PendingTrial):
                self.owner.reconcile_trial(args[0], checksum, "read:" + str(index), digest("unknown"), lambda _: None)
        with self.assertRaises(PendingTrial):
            self.owner.reconcile_trial(args[0], checksum, "read:third", digest("unknown"), lambda _: self.fail("readback exceeded bound"))
        self.assertEqual(self.owner.allowance(), held)

    def test_process_exit_after_native_call_blocks_alias_run_and_policy(self):
        args = self.fault("after-call", 82)
        marker = json.loads((self.root / "after-call.native.json").read_text())
        self.assertEqual(marker["native_calls"], 1)
        held = self.owner.allowance()
        self.assertEqual(held["meters"]["native5"]["held"], 3)
        alias = arguments(self.root, name="new-id", tag="after-call", maximum={"native5": 3, "native7": 1})
        with self.assertRaises(RequestConflict):
            self.run_admitted(alias, lambda _: self.fail("same work was renamed"))
        cell = components(self.root, "alternate-run")["mem"]
        self.owner.create(cell[0], cell[1], budget=original.BUDGET, total_work_units=original.TOTAL)
        changed = arguments(self.root, name="different-config", tag="changed-config", run="alternate-run")
        with self.assertRaises(PendingTrial):
            self.run_admitted(changed, lambda _: self.fail("unresolved logical Cell retried"))
        target = target_plan(self.owner, original.load_model(self.root, "mem", "policy-candidate"))
        source = self.owner.policy_snapshot()
        evaluation = qualify_policy(self.owner, self.root, source, target)
        with self.assertRaises(PendingTrial):
            self.owner.migrate_policy("blocked-policy", source, target, contract_for(target), digest(evaluation),
                transition_state=no_auxiliary_state, transition_state_digest=NO_AUX)
        self.assertEqual(self.owner.allowance(), held)

    def test_readback_requires_complete_sequence_then_exact_replay(self):
        args = self.fault("after-proof", 83)
        file = self.root / "RECOVERABLE_OUTCOME.json"
        outcome = json.loads(file.read_text())
        incomplete = dict(outcome)
        raw = base64.b64decode(outcome["sequence_b64"])[:-1]
        incomplete.update(sequence_b64=base64.b64encode(raw).decode(), sequence_sha256=hashlib.sha256(raw).hexdigest())
        held = self.owner.allowance()
        with self.assertRaises(PendingTrial):
            self.owner.reconcile_trial(args[0], outcome["request_digest"], "incomplete", digest(incomplete), lambda _: incomplete)
        self.assertEqual(self.owner.allowance(), held)
        reader_calls = []

        def readback(request):
            self.assertEqual(digest(request), outcome["request_digest"])
            reader_calls.append(1)
            return json.loads(file.read_text())

        checksum = hashlib.sha256(file.read_bytes()).hexdigest()
        receipt = self.owner.reconcile_trial(args[0], outcome["request_digest"], "complete", checksum, readback)
        self.assertEqual(receipt["outcome"], outcome)
        self.assertEqual(receipt["released_proven_unused"], {"host_sgd": 0, "native5": 2, "native7": 1})
        self.assertEqual(self.owner.reconcile_trial(args[0], outcome["request_digest"], "complete", checksum, readback), receipt)
        self.assertEqual(reader_calls, [1])
        self.assertEqual(self.owner.run_trial(*args, lambda _: self.fail("readback reran execution")), receipt)

    def test_process_exit_after_commit_replays_persisted_receipt(self):
        args = self.fault("after-commit", 84)
        expected = json.loads((self.root / "after-commit.receipt.json").read_text())
        self.assertEqual(self.owner.run_trial(*args, lambda _: self.fail("lost acknowledgment reran")), expected)
        self.assertEqual(self.owner.allowance()["meters"]["native5"], {"total": 8, "held": 0, "charged": 1, "available": 7})

    def test_readback_counters_must_match_issued_sequence(self):
        args = self.fault("after-proof", 83)
        outcome = json.loads((self.root / "RECOVERABLE_OUTCOME.json").read_text())
        inconsistent = {**outcome, "issued": dict.fromkeys(outcome["issued"], 0),
                        "returned_successfully": dict.fromkeys(outcome["issued"], 0)}
        held = self.owner.allowance()
        with self.assertRaises(PendingTrial):
            self.owner.reconcile_trial(args[0], outcome["request_digest"], "counts-missing", digest(inconsistent), lambda _: inconsistent)
        self.assertEqual(self.owner.allowance(), held)
        receipt = self.owner.reconcile_trial(args[0], outcome["request_digest"], "complete", digest(outcome), lambda _: outcome)
        self.assertEqual(receipt["outcome"]["issued"]["native5"], 1)

    def test_policy_epoch_and_hook_cannot_replenish_allowance(self):
        args = arguments(self.root)
        receipt = self.run_admitted(args, lambda meter: invoke(meter, self.kernel, 5))
        before = self.owner.allowance()
        source = self.owner.policy_snapshot()
        target = target_plan(self.owner, original.load_model(self.root, "mem", "policy-candidate"))
        evaluation = qualify_policy(self.owner, self.root, source, target)

        def incorrect_auxiliary_hook(conn, prior, accepted, operation):
            conn.execute("UPDATE learning_trial_budget_v1 SET charged=0")
            return {"mistaken_budget_reset": operation}

        with self.assertRaisesRegex(CellError, "protected owner rows"):
            self.owner.migrate_policy("bad-hook", source, target, contract_for(target), digest(evaluation),
                transition_state=incorrect_auxiliary_hook, transition_state_digest=NO_AUX)
        self.assertEqual(self.owner.policy_snapshot(), source)
        self.assertEqual(self.owner.allowance(), before)
        migrated = self.owner.migrate_policy("good-hook", source, target, contract_for(target), digest(evaluation),
            transition_state=no_auxiliary_state, transition_state_digest=NO_AUX)
        self.assertEqual(migrated["accepted"]["policy_epoch"], source["policy_epoch"] + 1)
        self.assertEqual(self.owner.allowance(), before)
        self.assertEqual(self.owner.run_trial(*args, lambda _: self.fail("old exact replay")), receipt)
        alias = arguments(self.root, name="new-epoch-retry", source=self.owner.policy_snapshot())
        with self.assertRaises(RequestConflict):
            self.run_admitted(alias, lambda _: self.fail("epoch reset the search history"))
        replacement = json.loads((self.root / "TRIAL_ENVELOPE.json").read_text())
        replacement["meters"]["native5"]["total_calls"] += 1
        with self.assertRaisesRegex(CellError, "replenished"):
            TrialCellOwner(self.root / "owner.sqlite", trial_envelope=replacement, admitted_components=components(self.root))

    def test_two_processes_reserve_same_semantic_work_once(self):
        self.close()
        children, streams = [], []
        try:
            for mode in ("race-a", "race-b"):
                out, err = (self.root / (mode + ".stdout")).open("x"), (self.root / (mode + ".stderr")).open("x")
                streams.extend((out, err))
                children.append(subprocess.Popen([sys.executable, "-B", str(HERE / "fault_worker.py"), str(self.root), mode], stdout=out, stderr=err))
            deadline = time.monotonic() + 10
            while not all((self.root / (mode + ".ready.json")).exists() for mode in ("race-a", "race-b")):
                if time.monotonic() > deadline:
                    self.fail("race workers did not reach their barrier")
                time.sleep(0.01)
            (self.root / "GO").write_text("release\n")
            for process in children:
                self.assertEqual(process.wait(timeout=30), 0)
        finally:
            for stream in streams:
                stream.close()
        results = [json.loads((self.root / (mode + ".result.json")).read_text()) for mode in ("race-a", "race-b")]
        self.assertEqual(sorted(item["native_calls"] for item in results), [0, 1])
        self.assertEqual(sorted(item["status"] for item in results), ["RequestConflict", "completed"])
        self.owner = TrialCellOwner(self.root / "owner.sqlite")
        self.assertEqual(self.owner.db.execute("SELECT count(*) FROM learning_trials_v1").fetchone()[0], 1)
        self.assertEqual(self.owner.allowance()["meters"]["native5"]["charged"], 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
