"""Synthetic checks only. Never imports or parses a real held-out dialogue."""
from types import SimpleNamespace
import unittest

import numpy as np

from .links import (PENALTY, coefficients, connect, known_identity, similarities,
                    summaries, top_two, traffic)
from .samples import ROUNDS, SOURCES, parse, partition, source_prefix
from .scoring import comparison, score_heads, turnover


def user(text):
    return dict(speaker="USER", utterance=text, frames=[])


def system(name=None):
    return dict(speaker="SYSTEM", frames=[dict(service="private_a", service_call={"method": name})]
                if name else [])


class TestCohort(unittest.TestCase):
    def test_suffix_causality(self):
        row = dict(turns=[user("start"), system(), user("first"), system("find_train"),
                          system(), user("second"), system(), user("third"), system("get_fare")])
        self.assertEqual(source_prefix(row), ("private_a", 2))
        x, y = parse(row)
        self.assertEqual(y.tolist(), [0, 1])
        row["turns"][3]["frames"][0]["service"] = "private_b"
        row["turns"][6] = system("find_train")
        row["turns"][7] = user("later")
        z, changed = parse(row)
        self.assertTrue(np.array_equal(z[0], x[0]))
        self.assertEqual(changed.tolist(), [1, 1])
        self.assertIsNone(source_prefix(dict(turns=[user("one"), system("go"), system()])))

    def test_partition(self):
        sources = {j: list(range(135*j, 135*(j+1))) for j in range(SOURCES)}
        keys = {i: str(i) for ids in sources.values() for i in ids}
        split = partition(sources, keys)
        self.assertEqual(split.donor.shape, (ROUNDS, 104, 16))
        self.assertEqual(len(np.unique(split.held)), 832)
        self.assertTrue((split.donor // 135 == split.providers[None, :, None]).all())
        self.assertTrue((split.local // 135 == split.targets[:, None]).all())
        self.assertFalse(np.intersect1d(split.held, split.donor).size)

    def test_summary_and_solution(self):
        rng = np.random.default_rng(33)
        rows = {k: (np.c_[rng.normal(size=(k+1, 320)), np.ones(k+1)],
                    rng.integers(0, 2, size=k+1)) for k in range(6)}
        local = summaries(np.array([[0, 1]]), rows)
        donors = summaries(np.array([[2, 3], [4, 5]]), rows)
        x = np.vstack([a for a, b in rows.values()])
        y = np.concatenate([b for a, b in rows.values()])
        w = np.concatenate([np.full(len(b), 1/len(b)) for a, b in rows.values()])
        centered = x[:3, :-1] - np.average(x[:3, :-1], axis=0, weights=w[:3])
        cov = np.average(centered*y[:3, None], axis=0, weights=w[:3])
        np.testing.assert_allclose(cov, local.profile[0, 320:], atol=1e-14)
        target = x.T @ (y*w)
        gram = x.T @ (x*w[:, None]) + PENALTY*np.eye(321)
        for args in (dict(pair=np.array([[0, 1]])), dict(all_peers=True)):
            beta = coefficients(local, donors, 2, **args)[0]
            np.testing.assert_allclose(gram @ beta, target, atol=1e-12)
        dup = coefficients(local, donors, 2, pair=np.array([[0, 0]]))[0]
        np.testing.assert_allclose((local.gram[0] + 2*donors.gram[0] + PENALTY*np.eye(321)) @ dup,
                                   local.rhs[0] + 2*donors.rhs[0], atol=1e-12)

    def test_topology(self):
        rng = np.random.default_rng(639)
        targets, donors = rng.normal(size=(26, 640)), rng.normal(size=(104, 640))
        links = connect(targets, donors, 1)
        degree = lambda k: np.sort(np.bincount(links[k].ravel(), minlength=104))
        np.testing.assert_array_equal(degree("joint"), degree("permuted"))
        np.testing.assert_array_equal(links["copies"] % 26, np.repeat(links["dedup"][:, :1], 2, axis=1))
        np.testing.assert_array_equal(connect(targets, donors[:26], 1)["joint"], links["dedup"])
        shuffle = rng.permutation(104)
        remapped = connect(targets, donors[shuffle], 1)["joint"]
        np.testing.assert_array_equal(links["joint"], shuffle[remapped])
        zeros = np.zeros((26, 640))
        score = similarities(zeros, zeros)["joint"]
        self.assertTrue(np.all(score == 0))
        self.assertTrue((top_two(score) == [0, 1]).all())
        identity = known_identity(np.arange(26), np.tile(np.arange(26), 4), 0)
        self.assertTrue((identity % 26 == np.arange(26)[:, None]).all())
        self.assertEqual(turnover(links["joint"], links["joint"][:, ::-1]), 0.)
        self.assertEqual(turnover(np.array([[0, 1]]), np.array([[0, 2]])), .5)

    def test_weights_and_scoring(self):
        y = {0: np.ones(1), 1: np.zeros(4)}
        data = {i: (np.c_[np.zeros((len(a), 320)), np.ones(len(a))], a) for i, a in y.items()}
        weights = np.zeros((1, 1, 1, 1, 321))
        weights[..., -1] = .5
        brier, hit = score_heads(data, np.array([[0, 1]]), weights)
        self.assertEqual(brier.item(), .25)
        self.assertEqual(hit.item(), .5)
        base = np.zeros((32, 26))
        comparison1 = comparison(base, base+.002, np.ones((10, 26)))
        self.assertEqual(comparison1["wins"], 26)
        self.assertTrue(comparison1["passed"])
        comparison2 = comparison(base, base+.0005, np.ones((10, 26)))
        self.assertFalse(comparison2["passed"])

    def test_wire(self):
        payload = 8*(321*322//2 + 321)
        self.assertEqual(traffic(104, "joint")["delivery_bytes"], (payload+3)*52)
        self.assertEqual(traffic(104, "profile")["profile_bytes"], (320*8+1)*104*26)
        self.assertEqual(traffic(104, "dedup"), traffic(26, "joint"))
        self.assertEqual(traffic(104, "local")["direct"], 0)
        self.assertEqual(traffic(104, "all")["direct"], 104*26*(payload+3))
