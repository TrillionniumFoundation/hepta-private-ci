import unittest
from unittest.mock import patch

import recursive_value as rv
import torch
from generator import Generator
from nine_data import normal
from outcome import evaluate, utility
from test_generator import fixture

import decompose as dc


class Attribution(unittest.TestCase):
    def test_interaction(self):
        v = [2 * (m & 1) + 4 * int((m & 6) == 6) + 8 * int(m == 15) for m in range(16)]
        self.assertEqual(dc.shapley(v), dict(zip(dc.HEADS, [4, 4, 4, 2], strict=True)))

    def test_no_resolve_on_test(self):
        torch.set_num_threads(1)
        raw, data, law = fixture(32)
        model = Generator("hepta", 17)
        soft = dc.proxy(data, model)
        real = evaluate(raw, model, normal(raw))
        first = rv.solve(rv.estimate(law, dc.actions(torch.from_numpy(soft)).numpy()))[
            1
        ]
        target = rv.solve(rv.estimate(law, utility(real)))[1]
        result = dc.evaluate(law, soft, real, first, target, True)
        with patch.object(rv, "solve", side_effect=AssertionError("look ahead")):
            hold = dc.evaluate(law, soft, real, first, target, False)
        self.assertNotIn("resolved", hold["values"])
        score = rv.trace(law, utility(real), target)[0]["J"]
        self.assertAlmostEqual(score, hold["values"]["trained_media"][-1])
        tables = {dc.key(*m): {"train": result, "final": hold} for m in dc.models()}
        for field in dc.reconcile(tables, "hepta")["mean"].values():
            self.assertEqual(field, 0)


if __name__ == "__main__":
    unittest.main()
