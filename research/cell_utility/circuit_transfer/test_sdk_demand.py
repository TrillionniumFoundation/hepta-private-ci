import json
from importlib.util import find_spec
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

if find_spec("agents") is None:
    raise unittest.SkipTest("see sdk_requirements.txt")

from sdk_demand import bag_system, check_system, choose, fit, singleton
from sdk_fixture import TOOLS, Request, local, problems
from sdk_student import play, synthetic_fit, teach
from sdk_trial import readd


class Demand(unittest.IsolatedAsyncioTestCase):
    def test_moments_and_prediction_invariant(self):
        pairs = [item for item in problems("fit") if len(item.plan) == 2][:8]
        fixed = list(zip(pairs, [False]*8))
        base = bag_system(readd(fixed), TOOLS)
        for ordering in product((False, True), repeat=len(pairs)):
            gram, cross = bag_system(readd(list(zip(pairs, ordering))), TOOLS)
            np.testing.assert_array_equal(gram, base[0])
            np.testing.assert_array_equal(cross, base[1])

    def test_cross_check_catches_wrong_gram(self):
        r = Request(("order", "name"), "help")
        total = readd([(r, False)])
        total[0, 40, 40] += 1
        with self.assertRaises(ValueError):
            check_system(total, TOOLS, [(r.cues, r.plan)])

    def test_unknown_and_repeated(self):
        model = fit(readd([]), TOOLS, {})
        self.assertIsNone(choose(model, "bag", ["order"], []))
        with self.assertRaises(ValueError):
            choose(model, "first", ["order"], [TOOLS[0]]*2)
        with self.assertRaises(ValueError):
            singleton([(["order"], [TOOLS[0]]), (["order"], [TOOLS[1]])])

    async def test_sparse_failure(self):
        with TemporaryDirectory() as d, local(d) as host:
            a = await teach(host, "weak", True, TOOLS[:1])
            model = synthetic_fit(host, [a], allow_fixture=True)
            r = Request(("order",), "status")
            self.assertEqual(model.counts[0, 6], round(17*(1<<24)/37))
            self.assertFalse((await play(model, "bag", r, 0))["correct"])
            self.assertTrue((await play(model, "union", r, 0))["correct"])

    async def test_withdrawal_requires_refit(self):
        with TemporaryDirectory() as d, local(d) as host:
            a = await teach(host, "test", True, TOOLS[:2])
            with self.assertRaises(ValueError):
                synthetic_fit(host, [a])
            model = synthetic_fit(host, [a], allow_fixture=True)
            r = Request(("order",), "status")
            self.assertTrue((await play(model, "bag", r, 0))["correct"])
            del model
            host.withdraw(a.key[0])
            with self.assertRaises(ValueError):
                synthetic_fit(host, [a], allow_fixture=True)
            model = synthetic_fit(host, [], allow_fixture=True)
            self.assertTrue((await play(model, "bag", r, 0))["refused"])

    def test_receipt(self):
        trial = json.loads(Path(__file__).with_name("sdk_student.json").read_bytes())
        states = {s["name"]: s for s in trial["states"]}
        self.assertEqual((trial["sdk_runs"], trial["lessons"]), (600, 184))
        self.assertEqual(states["opposite"]["counts"], states["same"]["counts"])
        self.assertEqual(states["forward"]["counts"], states["reverse"]["counts"])
        for name, state in states.items():
            for results in state["results"].values():
                for panel, result in results.items():
                    self.assertEqual(result["calls"], sum(map(len, result["paths"])))
                    self.assertEqual(result["count"], len(result["paths"]))
                    if panel == "compose":
                        self.assertLessEqual(result["correct"]+result["changed"], result["count"])
            expected = 0 if name == "empty" else 3 if name in ("left", "right") else 15
            for method in ("bag", "union"):
                self.assertEqual(sum(m["correct"] for m in state["results"][method].values()), expected)
