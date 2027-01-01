"""Exact finite likelihood oracle and real persisted multi-cell transitions."""
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction as F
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

from ..numeric_belief_20261231.compiler import compile_bank, replace_component
from ..regime_belief_20261231.model import RegimeBelief
from ..persistent_belief_cell_20261231.test_owner import calibration_evaluator
from .owner import OrganOwner, canonical, sha

CHANNELS = ((F(3, 4), F(1, 8)), (F(5, 8), F(1, 4)))


def path_oracle(observations, reliability, hazard):
    """Sum every hidden trajectory using rational arithmetic."""
    if not observations:
        return F(1), F(1, 2)
    total, plus = F(0), F(0)
    for hidden in product((-1, 1), repeat=len(observations)):
        mass = F(1, 2)
        for i, (y, x) in enumerate(zip(observations, hidden)):
            mass *= reliability if y == x else 1-reliability
            if i:
                mass *= 1-hazard if x == hidden[i-1] else hazard
        total += mass
        if hidden[-1] == 1:
            plus += mass
    return total, plus


class OrganTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.path = Path(self.directory.name)/"organ.sqlite3"
        self.owner = OrganOwner(self.path)
        self.models = [compile_bank((float(p),), (float(h),))[0] for p, h in CHANNELS]
        self.members = list(zip(("stable-memory", "rapid-tracking"), self.models))
        self.owner.create("organ", self.members, np.array([.5, .5], dtype="<f4"))

    def tearDown(self):
        self.owner.close()
        self.directory.cleanup()

    def test_exhaustive_rational_mixture_likelihood_and_latent_posterior(self):
        for index, observations in enumerate(product((-1, 1), repeat=4)):
            organ = "oracle-"+str(index)
            self.owner.create(organ, self.members, np.array([.5, .5], dtype="<f4"))
            previous_mass = F(1)
            for cursor, y in enumerate(observations):
                prefix = observations[:cursor+1]
                pairs = [path_oracle(prefix, *channel) for channel in CHANNELS]
                mass, plus = [sum(pair[k] for pair in pairs)/2 for k in (0, 1)]
                forecast = self.owner.forecast_organ(organ)
                self.assertAlmostEqual(forecast if y == 1 else 1-forecast,
                                       float(mass/previous_mass), places=13)
                result = self.owner.observe(organ, cursor, y)
                self.assertAlmostEqual(result["evidence"], float(mass/previous_mass), places=13)
                self.assertAlmostEqual(result["values"][0], float(plus/mass), places=13)
                self.assertAlmostEqual(result["cumulative_log_evidence"], np.log(float(mass)), places=13)
                for component, (component_mass, _) in enumerate(pairs):
                    self.assertAlmostEqual(result["model_weights"][component],
                                           float(component_mass/(2*mass)), places=13)
                    self.assertLessEqual(-result["cumulative_log_evidence"],
                                         -np.log(float(component_mass))+np.log(2)+1e-12)
                previous_mass = mass

    def test_second_child_failure_rolls_back_first_child_and_global_mass(self):
        before = self.owner.snapshot_organ("organ")
        self.owner.db.execute("""CREATE TRIGGER reject_child BEFORE UPDATE OF state ON sessions
            WHEN NEW.id='organ/lease/1' BEGIN SELECT RAISE(ABORT,'child-fault'); END""")
        with self.assertRaises(sqlite3.IntegrityError):
            self.owner.observe("organ", 0, 1)
        self.owner.db.execute("DROP TRIGGER reject_child")
        self.assertEqual(self.owner.snapshot_organ("organ"), before)
        self.assertEqual(self.owner.db.execute("SELECT COUNT(*) FROM events").fetchone()[0], 0)
        self.assertEqual(self.owner.db.execute("SELECT COUNT(*) FROM belief_organ_events").fetchone()[0], 0)
        self.owner.observe("organ", 0, 1)

    def test_real_process_exit_after_all_child_updates_rolls_back_whole_organ(self):
        self.owner.observe("organ", 0, -1)
        before = self.owner.snapshot_organ("organ")
        self.owner.db.execute("""CREATE TRIGGER fatal_organ BEFORE UPDATE OF state ON belief_organs
            BEGIN SELECT fatal_exit(); END""")
        code = """import os,sys
from tools.hcsn.belief_organ_20261231.owner import OrganOwner
owner=OrganOwner(sys.argv[1])
owner.db.create_function('fatal_exit',0,lambda:os._exit(43))
owner.observe('organ',1,1)
"""
        process = subprocess.run([sys.executable, "-c", code, str(self.path)],
            cwd=Path(__file__).resolve().parents[3], text=True, capture_output=True)
        self.assertEqual(process.returncode, 43, process.stderr)
        self.owner.db.execute("DROP TRIGGER fatal_organ")
        self.assertEqual(self.owner.snapshot_organ("organ"), before)
        self.assertEqual(self.owner.db.execute("SELECT COUNT(*) FROM events").fetchone()[0], 2)
        self.assertEqual(self.owner.db.execute("SELECT COUNT(*) FROM belief_organ_events").fetchone()[0], 1)
        self.owner.observe("organ", 1, 1)

    def test_cold_process_exact_continuation_and_idempotent_historical_retry(self):
        first = self.owner.observe("organ", 0, 1)
        self.owner.observe("organ", 1, -1)
        before = self.owner.snapshot_organ("organ")
        self.assertEqual(self.owner.observe("organ", 0, 1), first)
        self.assertEqual(self.owner.snapshot_organ("organ"), before)
        with self.assertRaisesRegex(ValueError, "different observation"):
            self.owner.observe("organ", 0, -1)
        with self.assertRaisesRegex(ValueError, "out-of-order"):
            self.owner.observe("organ", 4, 1)
        code = """import json,sys
from tools.hcsn.belief_organ_20261231.owner import OrganOwner
owner=OrganOwner(sys.argv[1])
print(json.dumps(owner.observe('organ',2,1),sort_keys=True))
owner.close()
"""
        process = subprocess.run([sys.executable, "-c", code, str(self.path)],
            cwd=Path(__file__).resolve().parents[3], text=True, capture_output=True, check=True)
        cold = json.loads(process.stdout)
        self.assertEqual(cold, self.owner.observe("organ", 2, 1))
        pairs = [path_oracle((1, -1, 1), *channel) for channel in CHANNELS]
        mass = sum(item[0] for item in pairs)/2
        plus = sum(item[1] for item in pairs)/2
        self.assertAlmostEqual(cold["values"][0], float(plus/mass), places=13)

    def test_external_child_advance_and_historical_input_corruption_rejected(self):
        self.owner.observe("organ", 0, 1)
        self.owner.observe("organ", 1, -1)
        self.owner.db.execute("UPDATE belief_organ_events SET observation=-1 WHERE seq=0")
        with self.assertRaisesRegex(ValueError, "identity mismatch"):
            self.owner.observe("organ", 0, 1)
        self.owner.db.execute("UPDATE belief_organ_events SET observation=1 WHERE seq=0")
        self.owner.step("organ/lease/0", 2, 1)
        with self.assertRaisesRegex(ValueError, "frontier changed"):
            self.owner.observe("organ", 2, 1)

    def test_active_child_adoption_keeps_organ_lease_pinned(self):
        self.owner.observe("organ", 0, 1)
        before = self.owner.snapshot_organ("organ")
        old = self.models[1]
        candidate, _ = replace_component(old, 0, reliability=.75, hazard=.125)
        score = calibration_evaluator(old, candidate)
        self.assertLess(score.new_loss, score.old_loss)
        self.owner.adopt("organ/cell/1", candidate, 0, calibration_evaluator)
        self.assertEqual(self.owner.snapshot_organ("organ"), before)
        self.owner.observe("organ", 1, -1)
        pinned = self.owner.snapshot("organ/lease/1")[0]
        self.assertEqual((pinned["model"], pinned["epoch"]), (old.identity, 0))
        self.owner.begin("organ/cell/1", "new-task")
        self.assertEqual(self.owner.step("new-task", 0, 1)["model"], candidate.identity)

    def test_rehashed_historical_receipts_cannot_change_semantics(self):
        for index, change in enumerate(("observation", "values", "previous", "schema", "weights")):
            with self.subTest(change=change):
                organ = "history-regression-"+str(index)
                self.owner.create(organ, self.members, np.array([.5, .5], dtype="<f4"))
                for sequence, observation in enumerate((1, -1, 1)):
                    self.owner.observe(organ, sequence, observation)
                raw = self.owner.db.execute(
                    "SELECT result FROM belief_organ_events WHERE organ=? AND seq=0", (organ,)).fetchone()[0]
                result = json.loads(raw)
                result.pop("commit")
                request = 1
                if change == "observation":
                    request = -1
                    result["observation"] = request
                    result["input_sha"] = sha(canonical(request))
                elif change == "values":
                    result["values"] = [-.25, 1.25]
                elif change == "weights":
                    result["model_weights"] = [.25, .75]
                elif change == "previous":
                    result["previous"] = "0"*64
                else:
                    result["schema"] = "unrelated.schema.v1"
                result["commit"] = sha(canonical(result))
                raw = canonical(result)
                self.owner.db.execute("UPDATE belief_organ_events SET observation=?,result=?,result_sha=? "
                    "WHERE organ=? AND seq=0", (request, raw, sha(raw), organ))
                with self.assertRaises(ValueError):
                    self.owner.observe(organ, 0, request)

    def test_competing_whole_organ_writes_have_one_winner(self):
        barrier = Barrier(2)

        def worker(observation):
            owner = OrganOwner(self.path)
            try:
                barrier.wait(timeout=10)
                try:
                    owner.observe("organ", 0, observation)
                    return "accepted"
                except ValueError as error:
                    self.assertIn("different observation", str(error))
                    return "rejected"
            finally:
                owner.close()

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(worker, (-1, 1)))
        self.assertEqual(sorted(results), ["accepted", "rejected"])
        self.assertEqual(self.owner.snapshot_organ("organ")["state"]["cursor"], 1)
        self.assertEqual(self.owner.db.execute("SELECT COUNT(*) FROM events").fetchone()[0], 2)

    def test_mixed_numeric_regime_codecs_and_invalid_prior_rollback(self):
        bank, _ = compile_bank((.625, .875), (.125,))
        regime = RegimeBelief(bank.prior, bank.transition, bank.emission, bank.readout,
                             np.ones(2), np.array([1/128]), parent=bank.identity)
        members = [("fixed", bank), ("regime", regime)]
        with self.assertRaisesRegex(ValueError, "F32 prior"):
            self.owner.create("bad", members, np.array([.5, .5], dtype="<f8"))
        with self.assertRaisesRegex(ValueError, "F32 prior"):
            self.owner.create("bad", members, np.array([.5, .25], dtype="<f4"))
        self.assertIsNone(self.owner.db.execute("SELECT id FROM cells WHERE id='bad/cell/0'").fetchone())
        self.owner.create("mixed", members, np.array([.5, .5], dtype="<f4"))
        for cursor, y in enumerate((1, 1, -1, -1, 1)):
            result = self.owner.observe("mixed", cursor, y)
            self.assertAlmostEqual(sum(result["values"]), 1., places=13)
            self.assertAlmostEqual(sum(result["model_weights"]), 1., places=13)
        for i, model in enumerate((bank, regime)):
            metadata, _ = self.owner.snapshot("mixed/lease/"+str(i))
            self.assertEqual(metadata["model"], model.identity)


if __name__ == "__main__":
    unittest.main()
