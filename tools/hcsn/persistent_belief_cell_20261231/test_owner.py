"""Lifecycle integration; known-channel calibration is a finite test fixture."""
from concurrent.futures import ThreadPoolExecutor
from itertools import product
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
from threading import Barrier
import unittest

import numpy as np

from ..leased_stem_20261230.owner import Evaluation
from ..numeric_belief_20261231.compiler import compile_bank, replace_component
from ..regime_belief_20261231.model import RegimeBelief
from .owner import BeliefOwner, canonical, sha


def forward(model, observations):
    state = model.initial()
    for observation in observations:
        state, _ = model.step(observation, state)
    return state


def known_channel_loss(model):
    """Exact enumeration: four observations, reliability .75 and hazard .125."""
    loss, norm_error = 0., 0.
    for observations in product((-1, 1), repeat=4):
        output = model.outputs(forward(model, observations))
        norm_error = max(norm_error, abs(float(output.sum())-1.))
        for hidden in product((-1, 1), repeat=4):
            mass = .5
            for i, (observed, latent) in enumerate(zip(observations, hidden)):
                mass *= .75 if observed == latent else .25
                if i:
                    mass *= .875 if latent == hidden[i-1] else .125
            loss += mass*(output[0]-(hidden[-1] == 1))**2
    return float(loss), norm_error


def calibration_evaluator(old, new):
    old_loss, old_norm = known_channel_loss(old)
    new_loss, new_norm = known_channel_loss(new)
    return Evaluation(old_loss, new_loss, max(old_norm, new_norm), 1,
        "one-exact-known-channel-population;normalization-retention-only;"+old.identity+":"+new.identity)


class PersistentBeliefTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.path = Path(self.directory.name)/"belief.sqlite3"
        self.base, _ = compile_bank((.6,), (.125,))
        self.candidate, _ = replace_component(self.base, 0, reliability=.75)
        self.owner = BeliefOwner(self.path)
        self.owner.register("stem", "belief", self.base)
        self.owner.begin("stem", "root")

    def tearDown(self):
        self.owner.close()
        self.directory.cleanup()

    def advance(self, session, observations, start=0):
        return [self.owner.step(session, start+i, x) for i, x in enumerate(observations)]

    def assert_state(self, session, model, observations):
        state = self.owner.snapshot(session)[1]
        expected = forward(model, observations)
        self.assertEqual((state.model_id, state.runtime_id, state.cursor),
                         (expected.model_id, expected.runtime_id, expected.cursor))
        np.testing.assert_array_equal(state.log_joint, expected.log_joint)

    def test_division_exact_lease_and_cold_next_task_consumes_adopted_weights(self):
        prefix = [1, -1, 1, 1]
        self.advance("root", prefix)
        root_meta, _ = self.owner.snapshot("root")
        result = calibration_evaluator(self.base, self.candidate)
        self.assertLess(result.new_loss, result.old_loss)
        self.owner.adopt("stem", self.candidate, 0, calibration_evaluator)
        self.owner.divide("root", "a", "a-old", "memory")
        self.owner.divide("root", "b", "b-old", "prediction")
        for child in ("a", "b"):
            self.assertEqual(self.owner.active(child)["model"], self.base.identity)
        origin = json.loads(self.owner.db.execute(
            "SELECT receipt FROM belief_origins WHERE session='a-old'").fetchone()[0])
        self.assertEqual(origin["parent_commit"], root_meta["commit"])
        self.owner.adopt("a", self.candidate, 0, calibration_evaluator)
        with self.assertRaisesRegex(ValueError, "identity mismatch"):
            self.owner.continue_with_active("a-old", "bad-state-carry")
        self.assertIsNone(self.owner.db.execute(
            "SELECT id FROM sessions WHERE id='bad-state-carry'").fetchone())
        self.owner.replay_with_active("a-old", "a-new")
        self.advance("a-new", [-1, -1], 4)
        self.assert_state("a-new", self.candidate, prefix+[-1, -1])
        for session in ("root", "a-old", "b-old"):
            self.assert_state(session, self.base, prefix)
        code = """import json,sys
from tools.hcsn.persistent_belief_cell_20261231.owner import BeliefOwner
owner=BeliefOwner(sys.argv[1])
owner.begin('a','fresh-after-cold-start')
print(json.dumps(owner.step('fresh-after-cold-start',0,-1),sort_keys=True))
owner.close()
"""
        process = subprocess.run([sys.executable, "-c", code, str(self.path)],
            cwd=Path(__file__).resolve().parents[3], text=True, capture_output=True, check=True)
        cold = json.loads(process.stdout)
        self.assertEqual((cold["model"], cold["epoch"]), (self.candidate.identity, 1))
        np.testing.assert_array_equal(cold["values"], self.candidate.outputs(forward(self.candidate, [-1])))
        self.owner.rollback("a", 1, self.base.identity)
        self.owner.begin("a", "after-rollback")
        self.assertEqual(self.owner.step("after-rollback", 0, 1)["epoch"], 2)
        self.assertEqual(self.owner.snapshot("a-new")[0]["model"], self.candidate.identity)
        self.assertEqual(self.owner.active("b")["model"], self.base.identity)

    def test_nested_replay_uses_exact_ancestry_after_parent_advanced_and_finished(self):
        prefix, child_tail, grand_tail = [1, -1, 1], [-1, -1], [1, 1]
        self.advance("root", prefix)
        self.owner.divide("root", "child", "child-old", "memory")
        self.advance("root", [1, 1, 1], 3)
        self.advance("child-old", child_tail, 3)
        self.owner.divide("child-old", "grand", "grand-old", "control")
        self.advance("child-old", [-1, 1], 5)
        self.advance("grand-old", grand_tail, 5)
        self.owner.finish("root")
        self.owner.finish("child-old")
        self.owner.adopt("grand", self.candidate, 0, calibration_evaluator)
        receipt = self.owner.replay_with_active("grand-old", "replayed")
        self.assertEqual(receipt["replayed_events"], 7)
        self.assert_state("replayed", self.candidate, prefix+child_tail+grand_tail)

    def test_step_retry_corrupt_ancestor_and_stale_adoption_fail_without_mutation(self):
        prefix = [1, -1, 1]
        results = self.advance("root", prefix)
        before = self.owner.snapshot("root")[0]
        self.assertEqual(self.owner.step("root", 2, 1), results[-1])
        with self.assertRaisesRegex(ValueError, "different input"):
            self.owner.step("root", 2, -1)
        with self.assertRaisesRegex(ValueError, "out-of-order"):
            self.owner.step("root", 4, 1)
        self.assertEqual(self.owner.snapshot("root")[0], before)
        self.owner.divide("root", "child", "child-old", "memory")
        self.owner.adopt("child", self.candidate, 0, calibration_evaluator)
        old = self.owner.db.execute("SELECT input FROM events WHERE session='root' AND seq=1").fetchone()[0]
        self.owner.db.execute("UPDATE events SET input=? WHERE session='root' AND seq=1", (b"1",))
        with self.assertRaisesRegex(ValueError, "identity mismatch"):
            self.owner.replay_with_active("child-old", "bad-replay")
        self.assertIsNone(self.owner.db.execute("SELECT id FROM sessions WHERE id='bad-replay'").fetchone())
        self.owner.db.execute("UPDATE events SET input=? WHERE session='root' AND seq=1", (old,))
        self.owner.replay_with_active("child-old", "good-replay")
        with self.assertRaisesRegex(ValueError, "stale candidate"):
            self.owner.adopt("child", self.candidate, 0, calibration_evaluator)
        self.assert_state("good-replay", self.candidate, prefix)

    def test_real_process_exit_after_event_insert_rolls_back_entire_step(self):
        self.advance("root", [1, -1])
        before = self.owner.snapshot("root")[0]
        self.owner.db.execute("""CREATE TRIGGER die_mid_step BEFORE UPDATE OF state ON sessions
            WHEN NEW.id='root' BEGIN SELECT fatal_exit(); END""")
        code = """import os,sys
from tools.hcsn.persistent_belief_cell_20261231.owner import BeliefOwner
owner=BeliefOwner(sys.argv[1])
owner.db.create_function('fatal_exit',0,lambda:os._exit(37))
owner.step('root',2,1)
"""
        process = subprocess.run([sys.executable, "-c", code, str(self.path)],
            cwd=Path(__file__).resolve().parents[3], text=True, capture_output=True)
        self.assertEqual(process.returncode, 37, process.stderr)
        self.owner.db.execute("DROP TRIGGER die_mid_step")
        self.assertEqual(self.owner.snapshot("root")[0], before)
        self.assertEqual(self.owner.db.execute("SELECT COUNT(*) FROM events WHERE session='root'").fetchone()[0], 2)
        self.owner.step("root", 2, 1)
        self.assert_state("root", self.base, [1, -1, 1])

    def test_adoption_transaction_failure_and_competing_writers(self):
        self.owner.db.execute("""CREATE TRIGGER reject_adopt BEFORE INSERT ON lineage
            WHEN NEW.epoch=1 BEGIN SELECT RAISE(ABORT,'fault'); END""")
        with self.assertRaises(sqlite3.IntegrityError):
            self.owner.adopt("stem", self.candidate, 0, calibration_evaluator)
        self.owner.db.execute("DROP TRIGGER reject_adopt")
        self.assertEqual(self.owner.active("stem")["epoch"], 0)
        self.assertIsNone(self.owner.db.execute("SELECT id FROM models WHERE id=?", (self.candidate.identity,)).fetchone())
        other, _ = replace_component(self.base, 0, reliability=.8)
        barrier = Barrier(2)

        def worker(candidate):
            owner = BeliefOwner(self.path)
            try:
                barrier.wait(timeout=10)
                try:
                    owner.adopt("stem", candidate, 0, calibration_evaluator)
                    return ("accepted", candidate.identity)
                except ValueError as error:
                    return ("rejected", str(error))
            finally:
                owner.close()

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(worker, [self.candidate, other]))
        self.assertEqual(sorted(item[0] for item in results), ["accepted", "rejected"])
        self.assertIn("stale candidate", next(item[1] for item in results if item[0] == "rejected"))
        self.assertEqual(self.owner.active("stem")["epoch"], 1)
        self.assert_state("root", self.base, [])

    def test_explicit_regime_codec_replays_without_relabeling_old_state(self):
        candidate = RegimeBelief(self.candidate.prior, self.candidate.transition,
            self.candidate.emission, self.candidate.readout, np.ones(1), np.array([1/128]),
            parent=self.base.identity)
        # With one hypothesis redraw is an identity operation. The improvement
        # comes from the known reliability correction, not from regime discovery.
        self.advance("root", [1, -1, 1])
        old_meta, old_state = self.owner.snapshot("root")
        with self.assertRaisesRegex(ValueError, "identity mismatch"):
            candidate.step(1, old_state)
        self.owner.adopt("stem", candidate, 0, calibration_evaluator)
        self.owner.replay_with_active("root", "regime-replayed")
        self.assert_state("regime-replayed", candidate, [1, -1, 1])
        anchor = json.loads(self.owner.db.execute(
            "SELECT receipt FROM belief_origins WHERE session='regime-replayed'").fetchone()[0])
        self.assertEqual(anchor["replay_source"], dict(session="root", cursor=3, commit=old_meta["commit"]))
        self.owner.close()
        self.owner = BeliefOwner(self.path)
        self.owner.begin("stem", "regime-new-task")
        result = self.owner.step("regime-new-task", 0, -1)
        self.assertEqual(result["model"], candidate.identity)
        self.assertEqual(result["runtime"], candidate.initial().runtime_id)
        self.assertNotEqual(result["runtime"], self.base.initial().runtime_id)
        self.assert_state("root", self.base, [1, -1, 1])

    def test_historical_retry_rejects_other_session_receipt_with_valid_hash(self):
        self.advance("root", [1, -1, 1])
        self.owner.begin("stem", "other")
        self.advance("other", [1, -1, 1])
        before = self.owner.snapshot("root")[0]
        replacement = self.owner.db.execute(
            "SELECT result FROM events WHERE session='other' AND seq=0").fetchone()[0]
        self.owner.db.execute("UPDATE events SET result=? WHERE session='root' AND seq=0", (replacement,))
        with self.assertRaisesRegex(ValueError, "receipt identity mismatch"):
            self.owner.step("root", 0, 1)
        self.assertEqual(self.owner.snapshot("root")[0], before)

    def test_historical_retry_binds_input_bytes_row_hash_and_receipt_hash(self):
        self.advance("root", [1, -1, 1])
        before = self.owner.snapshot("root")[0]
        original = self.owner.db.execute(
            "SELECT input_sha,result FROM events WHERE session='root' AND seq=0").fetchone()
        self.owner.db.execute("UPDATE events SET input_sha=? WHERE session='root' AND seq=0",
                              (sha(canonical(-1)),))
        with self.assertRaisesRegex(ValueError, "input/receipt identity mismatch"):
            self.owner.step("root", 0, -1)
        self.owner.db.execute("UPDATE events SET input_sha=? WHERE session='root' AND seq=0", (original[0],))
        contradictory = json.loads(original[1])
        contradictory.pop("commit")
        contradictory["input_sha"] = sha(canonical(-1))
        contradictory["commit"] = sha(canonical(contradictory))
        self.owner.db.execute("UPDATE events SET result=? WHERE session='root' AND seq=0",
                              (canonical(contradictory).decode(),))
        with self.assertRaisesRegex(ValueError, "input/receipt identity mismatch"):
            self.owner.step("root", 0, 1)
        self.owner.db.execute("UPDATE events SET result=? WHERE session='root' AND seq=0", (original[1],))
        self.assertEqual(self.owner.snapshot("root")[0], before)
        self.assertEqual(self.owner.step("root", 0, 1), json.loads(original[1]))

    def test_warm_and_cold_model_load_reject_changed_valid_payload_under_old_id(self):
        self.owner._model(self.base.identity)
        changed = self.candidate.dumps()
        self.owner.db.execute("UPDATE models SET payload=?,payload_sha=? WHERE id=?",
                              (changed, sha(changed), self.base.identity))
        with self.assertRaisesRegex(ValueError, "model/runtime identity mismatch"):
            self.owner.snapshot("root")
        other = BeliefOwner(self.path)
        try:
            with self.assertRaisesRegex(ValueError, "model/runtime identity mismatch"):
                other.snapshot("root")
        finally:
            other.close()


if __name__ == "__main__":
    unittest.main()
