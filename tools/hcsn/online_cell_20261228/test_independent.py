import copy
import unittest

import numpy as np

from .audit_online import (REPOS, REQUIRED, analytic_heads, online, score, selection,
                           validate, verify_gate)
from .controller import propose


class AuditTests(unittest.TestCase):
    def test_reselect_and_reject_bad_inputs(self):
        records = {repo: [] for repo in REPOS}
        events = [[i, 21, i, "failure"] for i in range(50)]
        # The duplicate must keep its first outcome. Discard both members of each tie.
        records[REPOS[0]] = [events + [[1, 21, 1, "success"], [50, 21, 8, "failure"],
                                      [51, 21, 9, "success"]]]
        keep = [i for i in range(50) if i not in (8, 9)]
        panel = [dict(repo=REPOS[0], workflow=21, t=keep, run_ids=keep, y=[0]*48)]
        validate(panel)
        stats = selection(records, panel)[REPOS[0]]
        self.assertEqual((stats["duplicate_ids"], stats["excluded_tied"]), (1, 4))
        bad = copy.deepcopy(panel)
        bad[0]["y"][1] = 1
        with self.assertRaises(ValueError):
            selection(records, bad)
        for key, value in (("y", 2), ("run_ids", 0), ("t", 0)):
            altered = copy.deepcopy(panel)
            altered[0][key][1] = value
            with self.assertRaises(ValueError):
                validate(altered)

    def test_independent_scalar_trajectory(self):
        mem, learn, _ = analytic_heads(1024)
        rng = np.random.default_rng(38471)
        hidden = (rng.standard_normal((127, 1024))*.2).astype("<f4")
        basis = np.stack(((mem[1]+learn[1])/2, mem[1]/2))
        traces = hidden @ basis.T + np.float32(.5)
        for y in (np.zeros(127, int), np.ones(127, int), np.arange(127) % 2,
                  rng.integers(2, size=127)):
            reference, weights, offsets, posterior = propose(y, hidden, mem[1], learn[1])
            sequence = list(online(y.tolist(), traces))
            for key in sequence[0][0]:
                np.testing.assert_allclose(reference[key], [s[0][key] for s in sequence],
                                           rtol=0, atol=1.e-10)
            mass = np.asarray([s[1] for s in sequence])
            np.testing.assert_allclose(mass, posterior, rtol=0, atol=1.e-10)
            np.testing.assert_array_equal((mass @ basis).astype("<f4"), weights)
            np.testing.assert_array_equal(np.asarray([s[2] for s in sequence], "<f4"), offsets)

    def test_strict_gate(self):
        streams = [dict(repo=repo, y=[0]*9) for repo in REPOS[:6]]
        forecasts = {key: [.5]*6 for key in REQUIRED}
        result = score(streams, dict(forecasts, inside=[.4]*6), "inside")
        self.assertTrue(result["meets_numeric_gate"])
        # Three wins in six, despite lower average and every omission still negative.
        result = score(streams, dict(forecasts, inside=[.4]*3+[.5]*3), "inside")
        self.assertFalse(result["meets_numeric_gate"])
        self.assertEqual(result["methods"]["ema"]["inside_wins"], 3)
        result = score(streams, dict(forecasts, inside=[.5-1.e-11]*6), "inside")
        self.assertEqual(result["methods"]["ema"]["inside_wins"], 0)
        self.assertFalse(result["meets_numeric_gate"])
        # Strict majority, lower mean, but a positive leave-one-out loss.
        result = score(streams, dict(forecasts, inside=[0., .49, .49, .49, .56, .56]), "inside")
        self.assertFalse(result["checks"]["ema"]["negative_loo"])
        self.assertFalse(result["meets_numeric_gate"])

    def test_invalid_gate_metadata(self):
        scores = {"repository_losses": {}, "meets_numeric_gate": False}
        result = dict(size="0.1B", scores=scores)
        with self.assertRaises(ValueError):
            verify_gate(dict(replicates={"0.1B": {}}, panel="bad"), result, [], "expected")
