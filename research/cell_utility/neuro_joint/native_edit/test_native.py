"""Array limits, rank update invariants and evidence for the joint native solver."""
from contextlib import ExitStack
from hashlib import sha256
import json
import shutil
import unittest

import numpy as np
from threadpoolctl import threadpool_limits

from ..amplitude import optimizer as opt
from . import engine as en, study


class NativeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not shutil.which("g++"):
            raise unittest.SkipTest("native compiler missing")
        stack = ExitStack()
        cls.addClassCleanup(stack.close)
        stack.enter_context(threadpool_limits(limits=1))
        cls.dll, _ = stack.enter_context(en.compile_engine())

    def setUp(self):
        random = np.random.default_rng(173)
        self.x = random.integers(0, 2, (48, 4, 64)).astype(float)
        self.x[:, 2:] = random.integers(0, 8, (48, 2, 64))/8.
        self.x[:, 3, 10] = self.x[:, 0, 10]
        self.y = random.choice((-1., 1.), 48)
        self.batch = opt.Inputs(*(self.x[:, i] for i in range(4)))

    def test_bounds_and_transitions(self):
        with en.Engine(self.dll) as app:
            for x in (self.x[:, :, :-1], self.x[:0]):
                with self.assertRaises(ValueError):
                    app.add(x, self.y)
            invalid = self.x.copy()
            invalid[0, 3, 0] = .3
            with self.assertRaises(ValueError):
                app.add(invalid, self.y)
            with self.assertRaises(ValueError):
                app.start(True)
            app.add(self.x, self.y)
            app.start(True)
            with self.assertRaises(ValueError):
                app.add(self.x, self.y)
            with self.assertRaises(ValueError):
                app.evaluate(np.zeros(320))
            v, _ = app.scan(-1.)
            norms = np.linalg.norm(v[:320].reshape(64, 5), axis=1)
            self.assertTrue((norms > 0).any())
            self.assertTrue(np.all((norms < 1e-10) | (norms >= 2.-1e-12)))
            with self.assertRaises(ValueError):
                app.verify(v[:-1])
            app.verify(v)
            with self.assertRaises(ValueError):
                app.scan(-1.)
        with self.assertRaises(ValueError):
            app.evaluate(np.zeros(320))

    def test_compiled_and_python_reference(self):
        record = study.native_check(self.dll, self.batch, self.x, self.y)
        self.assertLess(record["full_loss_gap"], 1e-7)
        self.assertLess(record["full_gate_gap"], 1e-7)
        self.assertLess(record["full_head_gap"], 1e-7)
        self.assertEqual(record["full"]["work"]["cursor"], 320)

    def test_incremental(self):
        params = np.full(320, .3)
        summary = study.add_source(self.dll, self.x, self.y, params, [2, 7, 30, 9])
        self.assertLess(summary["max_weight_gap"], 1e-8)
        with en.Engine(self.dll) as app:
            app.add(self.x[:5], self.y[:5])
            app.frozen(params)
            app.add(self.x[5:], self.y[5:])
            with self.assertRaises(ValueError):
                app.frozen(params+.1)
            with self.assertRaises(ValueError):
                app.start(True)
            app.frozen(params)

    def test_same_first_target(self):
        initial = opt.origin(self.batch, self.y)[-1]
        for tag in study.GATES:
            final, result = en.fit(self.dll, self.x, self.y, tag, initial-1e-5)
            self.assertTrue(result["reached"])
            self.assertAlmostEqual(result["objective"], opt.objective(
                self.batch, self.y, final[:320].reshape(64, 5), final[320:]), places=7)
            self.assertLess(result["work"]["drift"], 1e-6)

    def test_linear(self):
        for tag in study.LINEAR:
            w, result = en.linear(self.dll, self.x, self.y, tag)
            z = opt.augment(self.batch.previous) if tag == "lag" else self.batch.wide(tag == "expand")
            expected, loss = opt.fixed(z, self.y)
            np.testing.assert_allclose(w, expected, rtol=1e-8, atol=1e-10)
            self.assertAlmostEqual(loss, result["objective"], places=8)


class EvidenceTest(unittest.TestCase):
    def test_recording(self):
        path = study.HERE/"results.json"
        if not path.exists():
            self.skipTest("requires task archive")
        data = json.loads(path.read_bytes())
        for k, digest in data["sources"].items():
            self.assertEqual(sha256((study.HERE/k).read_bytes()).hexdigest(), digest)
        self.assertLess(data["report"]["audit"]["full_loss_gap"], 1e-6)
        self.assertLess(data["report"]["audit"]["full_gate_gap"], 1e-7)
        metrics = data["report"]["measures"]
        for level in ("primary", "strict"):
            for arm in study.GATES:
                record = metrics[level]["methods"][arm]
                self.assertEqual(record["reached"], record["objective"] <= metrics[level]["threshold"])
                self.assertEqual(record["work"]["backward"] == 0, arm == "edit")
                self.assertEqual(record["work"]["groups"], 9000)
            for panel in data["panels"].values():
                self.assertEqual(panel["tasks"], 114)
                self.assertEqual(panel["native"]["changed"], 0)
        self.assertEqual(data["passed"], metrics["primary"]["faster"]["cold"]
                         and all(v["primary"]["quality"] for v in data["panels"].values()))
