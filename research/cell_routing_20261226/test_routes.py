import copy
from fractions import Fraction
import unittest

import numpy as np

from prefix import History, Panel, WIDTH, encode, partition, project
from routes import Q, accuracy, columns, fit, predict, splits, stats


def stream():
    return {"messages": [
        {"role": "assistant"},
        {"role": "user", "content": "Please change my order"},
        {"role": "assistant", "tool_calls": [{"name": "get_order_details"}]},
        {"role": "tool", "requestor": "assistant", "content": "{}"},
        {"role": "assistant"},
        {"role": "user", "content": "yes"},
        {"role": "assistant"},
    ]}


class TestRoutes(unittest.TestCase):
    def test_causality(self):
        record = stream()
        original = list(project(record, "retail"))
        for pos, x, _ in original:
            trial = copy.deepcopy(record)
            trial["messages"][pos:] = [{"role": "assistant", "tool_calls": [{"name": "calculate"}]}]
            trial["reward_info"] = {"reward": 0}
            self.assertEqual(list(project(trial, "retail"))[-1][:2], (pos, x))

    def test_unknown_and_nonassistant_tool(self):
        record = stream()
        record["messages"][3]["requestor"] = "user"
        self.assertEqual([p for p, _, _ in project(record, "retail")], [2, 6])
        record["messages"][2]["tool_calls"][0]["name"] = "unsupported"
        with self.assertRaises(ValueError):
            list(project(record, "retail"))

    def test_return_payload_does_not_enter(self):
        a, b = History(), History()
        for h, text in [(a, "AAA"), (b, "BBB")]:
            h.context({"role": "tool", "requestor": "assistant", "content": text})
        np.testing.assert_array_equal(encode(a.before()), encode(b.before()))

    def test_group_split(self):
        ids = list(map(str, range(50)))
        order = partition("airline", ids)
        self.assertEqual(order, partition("airline", reversed(ids)))
        self.assertEqual(sum(p == "train" for _, p in order.values()), 30)

    def test_balanced(self):
        y = np.array([1, 1, 1, 0])
        a = Panel(np.ones((4, WIDTH)), y, np.array([1, 1, 1, 2]), np.zeros(4, int),
                  np.zeros(4), np.array(["dev"]*4), np.ones(4, bool), 2)
        self.assertEqual(accuracy(a, np.array([1, 0, 0, 0])), Fraction(2, 3))
        with self.assertRaises(ValueError):
            splits(a, 0)

    def test_separation(self):
        g = np.repeat(np.arange(3), 4)
        s = np.tile(np.arange(4), 3)
        a = Panel(np.zeros((12, WIDTH)), g, g, s, g,
                  np.repeat(["train", "dev", "score"], 4), np.ones(12, bool), 3)
        train, dev = splits(a, 2)
        np.testing.assert_array_equal(train.source, [0, 1, 3])
        np.testing.assert_array_equal(dev.group, [1, 1, 1])

    def test_exact_merge_and_solver(self):
        x = np.stack([encode(c) for _, c, _ in project(stream(), "retail")])
        y = np.array([1, 0, 0])
        g, b = stats(x, y, 2)
        a, d = stats(x[:2], y[:2], 2), stats(x[2:], y[2:], 2)
        np.testing.assert_array_equal(g-a[0], d[0])
        np.testing.assert_array_equal(b-a[1], d[1])
        edges = (1, 3)
        z = x[:, columns(edges)].astype(float)
        oracle = z.T @ np.linalg.solve(z @ z.T + 4*np.eye(3), np.eye(2)[y])
        w = fit((g, b), edges)
        np.testing.assert_allclose(w/Q, oracle, rtol=0, atol=0.501/Q)
        np.testing.assert_array_equal(predict(x, edges, w), (z @ w).argmax(axis=1))

    def test_refusals_and_ties(self):
        with self.assertRaises(ValueError):
            columns((1, 1))
        x = np.zeros((2, WIDTH), np.uint8)
        x[:, 0] = 1
        w = np.zeros((len(columns(())), 2), dtype="<i8")
        np.testing.assert_array_equal(predict(x, (), w), [0, 0])
        w[0, 0] = 8*Q + 1
        with self.assertRaises(ValueError):
            predict(x, (), w)
        with self.assertRaises(ValueError):
            stats(x, np.array([-1, 0]), 2)


if __name__ == "__main__":
    unittest.main()
