"""Explicit deterministic policies with a voluntary stop, no HIA or data files needed."""
from tree_exit import (np, Law, K, require, indices, snell, price, expiry, encode, decode)
from tree_risk import Tree
from tree_policy import GRID
from itertools import product


class Reference:
    @staticmethod
    def select(score, mask):
        x = np.where(mask, score, -np.inf)
        active = np.broadcast_to(mask, score.shape).any(-1)
        return x.argmax(-1), np.where(active, x.max(-1), 0.), active


def policies(joint):
    digits = range(5) if joint else (4,)
    blank = 0 if joint else 4
    for a in digits:
        yield [[a], [blank], [blank, blank]], [[1], [0], [0, 0]]
        for b in digits:
            yield [[a], [b], [blank, blank]], [[0], [1], [0, 0]]
            for c, d in product(digits, repeat=2):
                for first, second in product(range(2), repeat=2):
                    yield [[a], [b], [c, d]], [[0], [0], [first, second]]


def run():
    bits = np.array([[0, 1, 0, 0], [0, 1, 0, 1], [0, 1, 0, 1],
                     [0, 1, 1, 0], [0, 1, 1, 1]], np.float32)
    law = Law(Tree(bits[..., None], bits, "cpu"))
    rng = np.random.default_rng(227)
    y = np.zeros((K, len(bits), 4))
    for t in range(4):
        y[:, :, t] = rng.normal(.3, .02, size=len(bits))
        for j in range(min(t+1, 3)):
            y[:, :, t] += rng.uniform(-.025, .025, size=(5, len(bits)))[GRID[:, j]]
    y[:, bits[:, 2] == 0, 3] -= .5
    y[:, bits[:, 2] == 1, 3] += .5
    y[:, :, :2] -= 1.
    good = np.ones((K, law.tree.width[3], 4), bool)
    good[:, :, 2] &= (GRID[:, 2] <= GRID[:, 0]+1)[:, None]
    for joint in (False, True):
        plan = snell(Reference(), law, good, y, joint)
        results = []
        w = np.full(law.n, 1./law.n)
        for actions, stop in policies(joint):
            s = indices(actions, law)
            if not good[s, np.arange(len(s))].all():
                continue
            r = y[s[law.leaf], np.arange(law.n)]
            results.append(price(law, r, stop, w))
        require(abs(max(results)-plan["value"]) < 2.e-12, "exhaustion")
        q = indices(plan["choices"], law)
        hit = price(law, y[q[law.leaf], np.arange(law.n)], plan["stop"], w)
        require(abs(hit-plan["value"]) < 2.e-12, "replay")
        require(set(expiry(plan, law)) == {2, 3} and encode(decode(encode(plan))) == encode(plan), "different dates")
        print(joint, len(results), plan["value"])


if __name__ == "__main__":
    run()
