import unittest

import numpy as np
from blend_rule import SEEDS

import assessment as ev
import recursive_value as rv
from outcome import utility
from test_tree import sandbox
from train_nine import key


class Assessment(unittest.TestCase):
    def test_explicit_copies(self):
        law, _ = sandbox()
        rng = np.random.default_rng(404)
        grades = rng.uniform(0.1, 0.93, (len(law.actor), 5, 4))
        grades[:, :, 0] = np.floor(2 * grades[:, :, 0])
        ids = np.unique(law.actor)
        u = utility(grades)
        plan = ev.plan_for(ev.fit(law, grades), "flex")
        blocks = ev.by_actor(law, grades, plan)
        for n in (1, 2, 4, 8, len(ids), 3 * len(ids)):
            samples = rng.integers(0, len(ids), n)
            counts = np.bincount(samples, minlength=len(ids)) / n
            fast = ev.nonlinear(blocks, counts[None])[0]
            rows = [np.where(law.actor == ids[j])[0] for j in samples]
            group = np.concatenate([np.full(len(r), k) for k, r in enumerate(rows)])
            selected = np.concatenate(rows)
            expanded = rv.Law(group, law.b[selected], law.z[selected])
            moves = rv.routing(plan)
            acted = moves[0][expanded.b, expanded.z]
            paid = moves[1][expanded.b, expanded.z]
            p = np.array([1 / n / len(rows[i]) for i in group])
            total = 0.0
            for b in range(4):
                amount = p[expanded.b == b].sum()
                if amount == 0:
                    continue
                accum = 0.0
                for z in range(4):
                    take = (expanded.b == b) & (expanded.z == z)
                    if not take.any():
                        continue
                    q = np.average(u[selected[take], acted[take]], weights=p[take])
                    term = q - q**2 - np.average(paid[take], weights=p[take]) / 16384
                    accum += term * p[take].sum() / amount
                total += amount * (accum - accum**2)
            self.assertAlmostEqual(fast, total, 14)
            self.assertAlmostEqual(
                fast, rv.trace(expanded, u[selected], plan)[0]["J"], 14
            )

    def test_equal_arms(self):
        law, _ = sandbox()
        grades = np.random.default_rng(2).uniform(0.3, 0.9, (len(law.actor), 5, 4))
        grades[:, :, 0] = 1
        rules = ev.fit(law, grades)
        score = ev.split_summary(law, grades, rules)
        keys = {
            key(k, s, a)
            for pair in ev.TESTS.values()
            for k, a, m in pair
            for s in SEEDS
        }
        out = ev.comparisons(
            law,
            dict.fromkeys(keys, grades),
            {k: {"plans": rules} for k in keys},
            dict.fromkeys(keys, score),
        )
        for test in ("training", "dynamics"):
            self.assertEqual(out[test]["paired_interval"], [0.0, 0.0])
            self.assertFalse(out[test]["support"])
        self.assertEqual(ev.draws(4).shape, (32773, 4))

    def test_schedule(self):
        from train_nine import BATCH, WARM, schedule

        n = 1481
        indices = list(schedule(n, 17))
        self.assertEqual(len(indices), WARM)
        all_rows = np.stack(indices)
        self.assertEqual(all_rows.shape, (WARM, 2 * BATCH))
        np.testing.assert_array_equal(all_rows[:, :BATCH] + n, all_rows[:, BATCH:])
        for i in range(WARM * BATCH // n):
            piece = all_rows[:, :BATCH].ravel()[i * n : (i + 1) * n]
            np.testing.assert_array_equal(np.sort(piece), np.arange(n))


if __name__ == "__main__":
    unittest.main()
