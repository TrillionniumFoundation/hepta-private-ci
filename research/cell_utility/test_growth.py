import unittest
import growth
from test_transfer import fixtures


class Growth(unittest.TestCase):
    def test_nested_exposures_and_input_permutation(self):
        ids = [str(i) for i in range(76)]
        order = list(growth.prefixes(ids, 5))
        self.assertEqual([len(p) for p in order], [8, 16, 32, 64, 76])
        self.assertEqual(order, list(growth.prefixes(ids[::-1], 5)))
        self.assertNotEqual(order[0], list(growth.prefixes(ids, 6))[0])
        self.assertTrue(all(a < b for a, b in zip(order, order[1:])))
        with self.assertRaises(ValueError):
            list(growth.prefixes(ids*2, 5))

    def test_low_support_keeps_pooled_head(self):
        models = growth.models("airline", fixtures()[:2])
        self.assertEqual(models["pooled"], models["discovered"])
        self.assertEqual(len(models["manual"]["weights"]), 2)

    def test_drops_are_paired(self):
        def point(n, v, k):
            return dict(tasks=n, score=dict.fromkeys(growth.ARMS, v), leaves=k)
        records = [[point(8, .5, 1), point(16, 1, 2)], [point(8, 1, 3), point(16, .5, 2)]]
        first, second = growth.summarize(records)
        self.assertEqual(first["score"]["manual"]["mean"], second["score"]["manual"]["mean"])
        self.assertEqual(second["shrank"], 1)
        self.assertEqual(second["score"]["manual"]["drops"], 1)
