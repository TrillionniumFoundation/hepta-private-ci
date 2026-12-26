import copy
import unittest

import assessment as ev
import numpy as np
from outcome import utility
from recursive_value import trace
from test_generator import fixture

import freeze_public as fp
import product as pr
import score_public as sp


class Scores(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        raw, _, law = fixture(40)
        cls.law = law
        cls.groups = pr.observed(raw, pr.threshold(raw))
        cls.grades = np.random.default_rng(912).uniform(0.01, 0.99, (len(law.b), 5, 4))
        cls.grades[:, :, 0] = np.rint(cls.grades[:, :, 0])
        cls.u = utility(cls.grades)
        cls.plans = ev.fit(law, cls.grades)
        cls.rules = fp.fit(law, cls.u, cls.groups, cls.plans)

    def test_fallback(self):
        ref = ev.plan_for(self.plans, "flex")
        _, j, bits = trace(self.law, self.u, ref)
        empty = copy.deepcopy(self.rules)
        for plan in empty.values():
            for root in plan["roots"]:
                root["deploy_plan"] = {}
        assignments = sp.dispatch(self.law, self.groups, self.plans, empty)
        for key in ("old-flex", "count-flex-deploy", "loud-flex-deploy"):
            np.testing.assert_array_equal(assignments[key], np.stack([j, bits]))

    def test_eval(self):
        n = len(np.unique(self.law.actor))
        weights = ev.draws(n)[:128]
        choices = sp.dispatch(self.law, self.groups, self.plans, self.rules)
        stats, vectors = sp.aggregate(self.law, self.grades, weights, choices)
        ref = ev.plan_for(self.plans, "flex")
        original = ev.summary(self.law, self.u, self.grades, ref)
        for k, v in stats["old-flex"].items():
            np.testing.assert_allclose(v, original[k], rtol=0, atol=2e-14)
        pre = ev.by_actor(self.law, self.grades, ref)
        np.testing.assert_allclose(
            vectors["old-flex"], ev.nonlinear(pre, weights), rtol=0, atol=1e-14
        )
        for name, vec in vectors.items():
            j, bits = choices[name]
            v = self.u[np.arange(len(j)), j]
            parts = []
            for person in np.unique(self.law.actor):
                mask = self.law.actor == person
                signals = 4 * self.law.b[mask] + self.law.z[mask]
                parts.append(
                    [
                        np.bincount(signals, weights=s[mask], minlength=16) / mask.sum()
                        for s in (np.ones(len(j)), v, bits)
                    ]
                )
            np.testing.assert_allclose(
                vec,
                ev.nonlinear(np.array(parts).transpose(1, 0, 2), weights),
                rtol=0,
                atol=1e-14,
            )
        means, contrasts = sp.summary(
            {k: stats for k in fp.models()}, {k: vectors for k in fp.models()}, n
        )
        for k in means:
            self.assertAlmostEqual(
                contrasts[k]["all"]["gain"],
                contrasts[k]["count"]["gain"] + contrasts[k]["audio"]["gain"],
            )


if __name__ == "__main__":
    unittest.main()
