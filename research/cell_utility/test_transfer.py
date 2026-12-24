import itertools
import json
from pathlib import Path
import unittest

import numpy as np

import discover
import moments
import prefix
import ring_study as ring
from route_study import compile_gates


def fixtures():
    return [prefix.Step(prefix.root(i), prefix.root([i]), "gpt", True,
                        (i % 2, int(i >= 4), *([0]*62)), i % 3, False) for i in range(8)]


class Transfer(unittest.TestCase):
    def test_prediction_has_no_current_label_or_future_outcome(self):
        def observe(name, outcome):
            return list(prefix.project("retail", "gpt", {
                "task_id": "test", "trial": 0, "reward_info": {"reward": outcome},
                "messages": [{"role": "user", "content": "order status"},
                             {"role": "assistant", "tool_calls": [{"name": name}]},
                             {"role": "tool"}, {"role": "assistant"}]}))
        a, b = observe("get_user_details", 1), observe("get_order_details", 0)
        self.assertEqual(a[0].x, b[0].x)
        self.assertNotEqual(a[0].y, b[0].y)
        self.assertNotEqual(a[1].x, b[1].x)

    def test_parallel_reduction_and_missing_tool(self):
        ep = {"task_id": 1, "trial": 3, "reward_info": {"reward": 1},
              "messages": [{"role": "user"}, {"role": "assistant", "tool_calls":
                            [{"name": "calculate"}, {"name": "get_user_details"}]}]}
        [s] = prefix.project("airline", "gpt", ep)
        self.assertTrue(s.parallel)
        self.assertEqual(prefix.ACTIONS["airline"][s.y], "calculate")
        ep["messages"][1]["tool_calls"][0]["name"] = "unmapped"
        with self.assertRaises(ValueError):
            list(prefix.project("airline", "gpt", ep))

    def test_independent_contract_bytes_match_frozen_rust(self):
        freeze = json.loads(Path(__file__).with_name("freeze.json").read_bytes())
        for d in prefix.DOMAINS:
            c = moments.contract(d)
            pin = freeze["audit"][d]["heads"]["parent"]["native_contract"]
            self.assertEqual(moments.contract_id(c), pin)
            self.assertNotEqual(moments.contract_id(dict(c, action_ids=c["action_ids"][::-1])), pin)

    def test_reject_compensating_local_errors(self):
        steps = fixtures()
        x, y = moments.matrix(steps, 15)
        r = dict(profile="hepta.head-learning.moments.q48.v1",
                 contract_digest=moments.contract_id(moments.contract("airline")), sample_count=len(x),
                 gram_q48_decimal=list(map(str, ((x.T @ x)*prefix.Q**2).ravel())),
                 rhs_q48_decimal=list(map(str, ((y.T @ x)*prefix.Q**2).ravel())))
        moments.verify_local(r, "airline", steps)
        for offset in (-1, 1):
            r["gram_q48_decimal"][0] = str((4+offset)*prefix.Q**2)
            with self.assertRaises(ValueError):
                moments.verify_local(r, "airline", steps)

    def test_all_binary_paths_compile_to_unique_unit_margin(self):
        for gates in ([], [[0, 0]], [[0, 0], [0, 1]], [[0, 0], [1, 1], [0, 2]],
                      [[0, 2], [1, 2], [1, 2]]):
            x = np.array([list(x) + [0]*61 + [1] for x in itertools.product((0, 1), repeat=3)])
            z = x @ np.array(compile_gates(gates)).T
            expected = discover.dispatch(gates, x)[0]
            np.testing.assert_array_equal(z.argmax(1), expected)
            np.testing.assert_array_equal(z.max(1), np.zeros(len(x)))
            self.assertTrue(np.all((z == 0).sum(1) == 1))
            self.assertTrue(np.all(z[z < 0] <= -prefix.Q))

    def test_bad_gate_and_round(self):
        for gates in ([[1, 0]], [[0, -1]], [[0, True]], [[0, 64]], [[0, 0]]*4):
            with self.assertRaises(ValueError):
                compile_gates(gates)
        tag = b"a"*32
        wire = ring.HEADER.pack(tag, 1, 0, 0, 1) + bytes(4)
        np.testing.assert_array_equal(ring.decode(wire, tag, 1, 0, 0, 1, 2), [0, 0])
        for bad in (wire[:-1], wire + b"x", b"b" + wire[1:]):
            with self.assertRaises(ValueError):
                ring.decode(bad, tag, 1, 0, 0, 1, 2)
        with self.assertRaises(ValueError):
            ring.decode(wire, tag, 1, 0, 1, 1, 2)

    def test_duplicate_shard_and_bad_statistics(self):
        with self.assertRaises(ValueError):
            ring.run_ring("airline", [fixtures(), fixtures()])
        for value in (1, 32768, -1):
            v = ring.blocks(fixtures(), 15)
            v[0] = value
            with self.assertRaises(ValueError):
                ring.heads(v, 15)

    def test_two_process_reduction_and_credit(self):
        steps = fixtures()
        parts = [steps[::2], steps[1::2]]
        reduction = ring.run_ring("airline", parts)
        self.assertEqual(reduction["model"], prefix.root(ring.heads(ring.blocks(steps, 15), 15)))
        a = ring.allocation("airline", parts, steps)
        self.assertAlmostEqual(sum(a["shapley"]), a["full"] - a["empty"])
