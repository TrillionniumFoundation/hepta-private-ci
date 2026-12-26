import copy
import json
import os
from pathlib import Path
import unittest

import numpy as np

from ...switch import route
from .sensitivity import count
from ..run import invoke
from .run import (METHODS, PRIOR, address, controls, expected, rows_and_costs, summary,
                  synthetic, validate)


class ExactGroups(unittest.TestCase):
    def test_label_collapse_changes_route(self):
        p, _, _ = synthetic([0, 0, 0], [0, 1, 1])
        t = p["tasks"][0]
        for heads in t["exact"]:
            heads[1] = [0, 1 << 24]
        _, _, wrong, info = rows_and_costs([t], [0])
        self.assertEqual(info["conflicting_groups"], 1)
        self.assertEqual(wrong, [[0, 3, 0, 0, 0, 0]])
        self.assertEqual(route(np.array([[2, 1, 2, 2, 2, 2], [0]*6])/3)[1].argmax(), 1)
        self.assertEqual(route(np.array(wrong + [[0]*6])/3)[1].argmax(), 0)

    def test_trace_resets(self):
        p, _, errors = synthetic([42], [0], ties=True)
        t = p["tasks"][0]
        a, b = expected([t, dict(t, reset=False), t], errors*3)
        np.testing.assert_array_equal(a[0], a[2])
        np.testing.assert_array_equal(b[0], a[1])
        self.assertFalse(np.allclose(a[0], a[1]))

    def test_reset_frequency_discards_previous_entries(self):
        p, _, _ = synthetic([5, 5, 5], [0, 1, 0])
        t = p["tasks"][0]
        seq = [t, dict(t, reset=False), dict(t, reset=False), t]
        self.assertEqual(count(seq, 12, 1)["calls"], 12+5*4)
        self.assertEqual(count(seq, 12, 2)["calls"], 12+5*3)
        self.assertEqual(count(seq, 12, 10)["calls"], 12+5*2)
        with self.assertRaises(ValueError):
            count(seq, 12, 0)

    def test_fixed_workload(self):
        prior = json.loads(PRIOR.read_bytes())
        r = json.loads(Path(__file__).with_name("results.json").read_bytes())
        self.assertEqual(r["receipt"]["packet_sha256"], prior["receipt"]["packet_sha256"])
        self.assertEqual(r["audit"]["feedback"], prior["reference"])
        self.assertEqual(r["audit"]["active"], prior["paths"]["Serve"]["visits"])
        self.assertEqual(r["audit"]["probability_pairs"], 588*6*2)
        self.assertLessEqual(r["audit"]["probability_max_abs"], 1e-12)
        self.assertEqual(r["audit"]["groups"], 12180)
        self.assertEqual(r["audit"]["conflicting_groups"], 742)
        self.assertEqual(len(summary(r)["rates"]), 10)
        curve = json.loads(Path(__file__).with_name("sensitivity.json").read_bytes())
        self.assertEqual(curve["4096"]["294"]["calls"], sum(r["work"]["Fresh/Memo"]["evaluations"]))
        self.assertTrue(all(row["1"]["calls"] == 90723 for row in curve.values()))
        self.assertEqual(sum(r["work"]["Fresh/Group"]["evaluations"]), 29823 + 5*12180)
        self.assertEqual(r["work"]["Fresh/Memo"]["cache_bytes"], r["layout"]["slot"]*4096)
        self.assertEqual(r["controls"]["no_repeat"], dict.fromkeys(METHODS, 384))


BINARY = Path(os.getenv("CELL_BIN", ".")) / "feedback"


@unittest.skipUnless(BINARY.is_file(), "build feedback and provide CELL_BIN")
class NativeFeedback(unittest.TestCase):
    def test_complete_ties_and_label_counts(self):
        p, picks, errors = synthetic([42]*3 + [1, 1], [1, 0, 1, 1, 0], ties=True)
        self.assertEqual(errors, [[3, 5, 3, 3, 3, 3]])
        got, _ = invoke(p, BINARY)
        info = validate(p, picks, errors, got)
        self.assertEqual(info["conflicting_groups"], 2)
        self.assertEqual(info["bad_first_label"]["changed_errors"], 1)
        self.assertEqual(got["work"]["Fresh/Group"]["recomputed"], 2)

    def test_collision_is_not_equality(self):
        self.assertEqual(address(4181), address(0))
        p, _, _ = synthetic([4181, 0], [0, 0])
        t = p["tasks"][0]
        # The odd key has a different role and this weight flips policy 1.
        p["weights"][1][1][0] = 2 << 24
        t["exact"][0][1][1] = 2 << 24
        p["tasks"].extend([dict(t, reset=False), dict(t, reset=False)])
        got, _ = invoke(p, BINARY)
        validate(p, [0]*3, [[0, 1, 0, 0, 0, 0]]*3, got)
        self.assertEqual(got["work"]["Fresh/Memo"]["collisions"], 5)
        self.assertEqual(got["work"]["Fresh/Memo"]["hits"], 0)

    def test_mutated_trace_fails(self):
        p, picks, errors = synthetic([42], [0])
        got, _ = invoke(p, BINARY)
        for k in ("before", "after", "errors"):
            broken = copy.deepcopy(got)
            broken[k][0][3] += 1
            with self.assertRaises(ValueError):
                validate(p, picks, errors, broken)
        got["heads"][0] = 1
        with self.assertRaises(ValueError):
            validate(p, picks, errors, got)

    def test_fresh_scopes(self):
        report = controls(BINARY)
        self.assertEqual(len(report["scope"]["refusals"]), 12)
        self.assertEqual(report["no_repeat"], dict.fromkeys(METHODS, 384))
