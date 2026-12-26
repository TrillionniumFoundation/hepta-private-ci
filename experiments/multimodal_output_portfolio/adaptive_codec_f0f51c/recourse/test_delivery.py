import unittest

import numpy as np
import torch
from media import scores, subset

import nine_data as nd
import recursive_value as rv
from generator import Generator
from live_request import Initial, request, serve
from outcome import SENTENCES, actual, decode, encode, evaluate, utility
from policy_tree import FEE, MENU, Tree
from test_generator import fixture


class DeliveryTest(unittest.TestCase):
    def test_every_action(self):
        sample, _, _ = fixture()
        stats = nd.normal(sample)
        cut = rv.thresholds(sample)
        model = Generator("hepta", 17)
        grades = evaluate(sample, model, stats, 7)
        value = utility(grades)
        for j, option in enumerate(MENU):
            rule = Tree(j)
            for g in reversed(option.path):
                rule = Tree(g, False, (rule,))
            rule.validate()
            i = j % len(sample["actor"])
            exposed = bool(j % 2)
            r = i + int(exposed) * len(sample["actor"])
            init, account = request(sample, i, exposed)
            selected, bits, payload = serve(
                model, stats, cut, (rule,) * 4, init, account.purchase
            )
            self.assertEqual((selected, bits), (j, 0))
            account.settle(selected)
            self.assertEqual(account.spent, option.cost)
            out = decode(payload)
            q = scores(out, subset(sample, slice(i, i + 1)))[0]
            np.testing.assert_allclose(
                q, actual(grades[r : r + 1], np.array([j]))[0], rtol=0, atol=1e-14
            )
            net = q.sum() / 8 + q.min() / 2 - FEE[j]
            self.assertAlmostEqual(-np.expm1(-4 * net) / 4, value[r, j], 14)
            with self.assertRaises(ValueError):
                account.purchase(2)

    def test_restricted_api(self):
        raw, _, law = fixture()
        model = Generator("direct", 71)
        cuts = rv.thresholds(raw)
        stats = nd.normal(raw)
        grades = evaluate(raw, model, stats)
        _, plan = rv.solve(rv.estimate(law, utility(grades)))
        _, actions, bits = rv.trace(law, utility(grades), plan)
        for j in range(len(actions)):
            init, acc = request(raw, j % 12, j >= 12)
            a, b, payload = serve(model, stats, cuts, plan, init, acc.purchase)
            acc.settle(a)
            self.assertEqual((a, b), (actions[j], bits[j]))
            if init.letter >= 0:
                self.assertEqual(chr(payload[0][0]), nd.ALPHA[init.letter])
        bad = Initial(raw["wav"][0, :13], raw["frames"][0, :12], 0)
        with self.assertRaises(ValueError):
            bad.open()

    def test_nine_packets(self):
        raw, _, _ = fixture()
        stats = nd.normal(raw)
        cuts = rv.thresholds(raw)
        init, acc = request(raw, 0, False)
        _, _, payload = serve(
            Generator("direct", 17), stats, cuts, (Tree(0),) * 4, init, acc.purchase
        )
        out = decode(payload)
        for i, text in enumerate(SENTENCES):
            out.script[0] = i
            data = encode(out)
            self.assertEqual(data[0], text)
            back = decode(data)
            for k in ("script", "image", "audio", "video"):
                np.testing.assert_array_equal(getattr(back, k), getattr(out, k))
        with self.assertRaises(ValueError):
            decode((b"", *payload[1:]))
        with self.assertRaises(ValueError):
            acc.settle(1)

    def test_rendered_bytes_different_histories(self):
        raw, _, _ = fixture()
        stats = nd.normal(raw)
        h = Generator("hepta", 131)
        with torch.no_grad():
            grades = evaluate(raw, h, stats)
        self.assertGreater(np.max(abs(grades[:, 3] - grades[:, 4])), 1e-7)


if __name__ == "__main__":
    unittest.main()
