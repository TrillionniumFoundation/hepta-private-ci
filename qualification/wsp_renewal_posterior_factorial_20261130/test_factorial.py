"""New caller integration through pinned score/evaluator/structural sources."""
import hashlib
import gzip
from pathlib import Path
import sys
import tempfile
import unittest
import numpy as np
import run

sys.path.insert(0, str(Path(__file__).parent / "reference"))
import data_contract as dc
import value_graph as vg
import score_decomposition as core
import exact_dag_certificate as exact


class NewCaller(unittest.TestCase):
    def test_one_new_head_four_new_policy_pairs_and_full_raw_prefix(self):
        for key in vg.WORK: vg.WORK[key] = 0
        terminal = [[0., 0., 0., 0., 1 - 2 * p, 2 * p - 1] for p in (.8, .9)]
        graph = dict(schema="hepta-own-law-full-task-v1", public=dict(deadline=6),
            states=[dict(tick=0), dict(tick=1)], order=[0, 1], initial=0,
            masks=[[True, True, False, False, True, True], [True, False, False, False, True, True]],
            edges=[[[[1., 1, .1]], [], []], [[], [], []]], terminal=terminal,
            qstar=[[0., terminal[1][5] - .1, 0., 0., terminal[0][4], terminal[0][5]], terminal[1]],
            optimal_values=[terminal[1][5] - .1, terminal[1][5]], posterior=[.8, .9])
        h = np.zeros((2, 49)); h[:, 48] = 1
        head = np.zeros((4, 49)); head[:, 48] = [.5, 0., 0., -1.]
        work = dict(cached_head_calls_attempted=0, cached_head_calls_completed=0,
            baseline_policy_pairs_attempted=0, baseline_policy_pairs_completed=0)
        prefix = {}; result = run.world(graph, h, head, (np, vg, dc, exact, core), work, prefix, lambda: None)
        self.assertEqual(vg.WORK["readout_forward_calls"], 1)
        self.assertEqual(vg.WORK["complete_policy_DPs"], 4)
        self.assertEqual(vg.WORK["hidden_forward_calls"], 0)
        self.assertTrue(result["actual_policy_class_occupancy_fee_equal"])
        self.assertFalse(result["historical_score_replay"])
        with tempfile.TemporaryDirectory() as t:
            run.persist(Path(t), prefix, result, np)
            with np.load(Path(t) / "ARRAYS.npz", allow_pickle=False) as z:
                self.assertEqual(len(z.files), 23)
                for a in run.ARMS:
                    np.testing.assert_array_equal(z[a + "/scores"], prefix[a]["detail"]["scores"])

    def test_corrupt_input_fails_without_readout(self):
        before = dict(vg.WORK)
        with tempfile.TemporaryDirectory() as t:
            path = Path(t) / "input"; path.write_bytes(b"bad")
            with self.assertRaises(ValueError):
                run.checked(t, dict(path="input", bytes=3, sha256=hashlib.sha256(b"old").hexdigest()))
        self.assertEqual(run.decode(gzip.compress(b'{"x":1}'), dc), {"x": 1})
        for raw in (b'{"x":NaN}', b'{"x":1,"x":2}'):
            with self.assertRaises(ValueError): run.decode(gzip.compress(raw), dc)
        self.assertEqual(vg.WORK, before)


if __name__ == "__main__": unittest.main()
