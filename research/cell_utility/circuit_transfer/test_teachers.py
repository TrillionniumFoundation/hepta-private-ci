from dataclasses import replace
from fractions import Fraction
from itertools import combinations
import unittest

from teacher_trial import attribution, audit, key, subtract
from teachers import Study, block, combine, matching, mean, metric, prefix, predict, train


def step(n, i, role=0, task="a", y=1):
    return prefix.Step(task, str((n, i)), n, True, (role,) + 63*(0,), y, False)


class TeacherTests(unittest.TestCase):
    def setUp(self):
        self.names = ("gpt", "mini", "o4")
        self.rows = {n: [step(n, i, i%2) for i in range(9+j)]
                     for j, n in enumerate(self.names)}
        self.banks = {n: block(v, 3) for n, v in self.rows.items()}

    def test_weighting(self):
        study = Study("x", (), {"a": 0, "b": 0, "c": 1}, {}, {})
        rows = [step("n", 0), step("n", 1, 1), step("n", 2, task="b"),
                step("n", 3, task="c", y=0)]
        pred = (1, 0, 1, 1)
        total = mean(metric(study, rows, pred))
        self.assertEqual(total, Fraction(3, 8))
        self.assertEqual(mean(metric(study, rows, pred, tools=True)), Fraction(3, 4))
        self.assertEqual(sum(mean(metric(study, rows, pred, role=r)) for r in (0, 1)), total)

    def test_matching(self):
        aligned = matching(self.rows)
        self.assertEqual([len(x) for x in aligned.values()], [6]*4)
        self.assertTrue(all(sum(s.teacher == n for s in aligned["mix"]) == 2
                            for n in self.names))
        self.assertTrue(all(sum(s.x[0] for s in v) == 3 for v in aligned.values()))
        self.assertEqual(aligned, matching({n: rows[::-1] for n, rows in self.rows.items()}))

    def test_merge_withdraw(self):
        self.assertTrue(audit(self.banks, self.names, 3, sum(self.rows.values(), []))["central_rebuild"])
        with self.assertRaisesRegex(ValueError, "missing source"):
            subtract(self.banks["gpt"][1], self.banks["o4"][1])
        x = step("gpt", 0)
        with self.assertRaisesRegex(ValueError, "cross-role"):
            combine({"a": block([x], 3), "b": block([replace(x, x=(1,)+x.x[1:])], 3)},
                    ("a", "b"), 3)

    def test_shape_and_outcome(self):
        s = step("gpt", 1)
        for invalid in (replace(s, x=(2,)+s.x[1:]), replace(s, y=-1), replace(s, success=False),
                        replace(s, x=s.x[:-1]+(2,))):
            with self.assertRaises(ValueError):
                block([invalid], 3)
        with self.assertRaisesRegex(ValueError, "action shape"):
            block([], 3)[0].plus(block([], 4)[0])

    def test_reply_and_order(self):
        rows = self.rows["gpt"]
        self.assertFalse(predict(rows, train(block([], 3)))[0].any())
        self.assertTrue((predict(rows, train(block(rows, 3), separate=True))[0] == 1).all())

    def test_marginals(self):
        v = {key(s): Fraction(3-int("mini" in s)+int("gpt" in s), 4)
             for i in range(4) for s in combinations(self.names, i)}
        check = attribution(v, self.names)
        self.assertEqual(check["marginal_negative_edges"], 4)
        self.assertEqual(check["shapley"], {"gpt": "1/4", "mini": "-1/4", "o4": "0"})


if __name__ == "__main__":
    unittest.main()
