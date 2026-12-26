import unittest

import numpy as np

from dispatch_eval import assess, outcomes
from dispatch_fit import branch, learn
from head_profile import Q
from prefix import Panel


def fixture():
    n = 60
    t = np.arange(n)
    x = np.zeros((n, 65), dtype=np.uint8)
    x[:, -1] = 1
    x[:, 0] = t % 2
    return Panel(x, t % 2, t // 3, t % 3, t*0, np.repeat("train", n),
                 np.ones(n, dtype=bool), 2), x


class Dispatch(unittest.TestCase):
    def test_known_split(self):
        p, x = fixture()
        w, hits = learn(p, x)
        self.assertEqual(hits, [60]*4)
        scores = {k: np.column_stack([x @ v.T, np.zeros((len(x), 2), dtype=int)])
                  for k, v in w.items()}
        result = assess(p, scores, "pool")
        for k in ("role", "source"):
            self.assertEqual(result[k]["correct"], 60)
            self.assertEqual(result[k]["routing_loss"], 0)
            self.assertFalse(result[k]["pass"])
        self.assertEqual(result["source"]["branch_sizes"], [60, 0, 0, 0])
        self.assertEqual(result["role"]["branch_sizes"], [30, 30])

    def test_wrong_kind_and_trial(self):
        p, _ = fixture()
        pred = p.y.copy()
        pred[0:3] = [1, 0, 0]
        pred[3] = 2
        p.actions = 3
        r = outcomes(p, pred, p.y)
        self.assertEqual([r[k] for k in ("false_call", "missed", "wrong_tool")], [1, 1, 1])
        self.assertEqual(r["exact"], 57)
        self.assertEqual(r["correct"], r["rows"]+r["gained"]-r["lost"])

    def test_held_task_or_teacher(self):
        p, x = fixture()
        p.phase[0] = "score"
        with self.assertRaises(ValueError):
            learn(p, x)
        p.phase[0] = "train"
        p.source[1] = 3
        with self.assertRaises(ValueError):
            learn(p, x)

    def test_model_roles_are_distinct(self):
        m = np.zeros((4, 65), dtype=np.int64)
        m[0, -1] = Q
        self.assertNotEqual(branch("one", "ab"*32, m).key, branch("two", "ab"*32, m).key)
        with self.assertRaises(ValueError):
            branch("one", "ab"*32, m[:, :64])


if __name__ == "__main__":
    unittest.main()
