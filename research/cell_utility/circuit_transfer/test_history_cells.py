from itertools import product
import unittest

from history_cells import (F, ceiling, heads, index, moments_of, np, prefix,
                           selected, state, weights)


def sample(history, task="a", previous="user", y=1):
    encoder = prefix.Prefix()
    for x in history:
        encoder.observe_action(x, False)
    return prefix.Step(task, "", "gpt", True, encoder.before(previous), y, False)


class HistoryTests(unittest.TestCase):
    def test_no_labels(self):
        for history in [(), (1,), (0, 2, 2), (1,)*20]:
            x = state(sample(history), history)
            self.assertTrue(np.array_equal(x, state(sample(history, y=8), history)))
            self.assertEqual(sum(x[65:129]), min(max(len(history)-1, 0), 4))
            self.assertEqual(sum(x[129:193]), 4)
            self.assertEqual(sum(x[193:]), int(bool(history)))

    def test_runs(self):
        h = (1, 2, 0, 1, 3, 3)
        x = state(sample(h, previous="tool"), h)
        self.assertTrue((np.flatnonzero(x[65:129]) == [3, 17, 32, 50]).all())
        self.assertTrue((np.flatnonzero(x[129:193]) == [6, 21, 35, 50]).all())
        self.assertEqual(np.flatnonzero(x[193:]).item(), 51)

    def test_choice(self):
        cal = {m: F(1, 2) for m in range(8)}
        cal[4] += F(1, 500)
        self.assertEqual(selected(cal), 0)
        cal[2] = cal[4] = F(51, 100)
        self.assertEqual(selected(cal), 2)

    def test_maximum(self):
        rows = [sample((), task=k) for k in "aaabcc"]
        mass = weights(rows, {"a": 3, "b": 3, "c": 9})
        keys = [0, 1, 0, 1, 0, 2]
        labels = [0, 0, 1, 1, 1, 1]
        answer = ceiling(keys, labels, mass)
        brute = max(sum(m for k, y, m in zip(keys, labels, mass) if switch[k] == y)
                    for switch in product(range(2), repeat=3))
        self.assertEqual(F(answer["best"]), brute)
        self.assertEqual(answer["conflicting"], 2)

    def test_joint(self):
        rng = np.random.default_rng(27)
        z = rng.integers(2, size=(32, 257), dtype=np.uint8)
        y = np.eye(6)[rng.integers(6, size=32)]
        stats = moments_of(z, y)
        self.assertTrue(np.array_equal(stats, moments_of(z[:7], y[:7])+moments_of(z[7:], y[7:])))
        bank = heads(stats)
        for m in range(8):
            a = z[:, index(m)].astype(float)
            predicted = bank[m][index(m)]/prefix.Q
            reference = a.T@np.linalg.solve(a@a.T+4*np.eye(len(z)), y)
            self.assertLessEqual(np.max(abs(predicted-reference)), 0.50001/prefix.Q)
            self.assertEqual(a.shape[1], 65+64*m.bit_count())


if __name__ == "__main__":
    unittest.main()
