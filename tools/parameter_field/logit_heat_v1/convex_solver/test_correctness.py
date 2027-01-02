"""Tiny independent mathematics/wire tests; zero digits or sklearn fits."""
import math
import struct
import unittest
import numpy as np
from core import Data, fit, parameter, probabilities_and_logs, raw_statistics, regularized
from independent import evaluate
from wire import Oracle, binding, frame, read_statistics, unframe

SETTINGS = {"max_updates": 40, "gradient_frobenius_tolerance": 1e-9,
            "max_line_search_trials": 31, "backtrack_factor": 0.5, "armijo": 1e-4}


class Tests(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(20270102)
        x = rng.integers(1, 9, size=(17, 3)).astype(float); x /= x.sum(axis=1, keepdims=True)
        self.data = Data.build(x, rng.integers(0, 3, 17), rng.integers(1, 5, 17), np.arange(101, 118), 3)
        self.b = rng.normal(size=(3, 3)); self.b -= self.b.mean(axis=1, keepdims=True)
        self.d = np.sin(np.arange(1, 10)).reshape(3, 3)

    def test_dense_independent_statistics(self):
        a = regularized(raw_statistics(self.data, self.b, "hessian"), self.b, 1)
        z = evaluate(self.data, self.b)
        self.assertAlmostEqual(a["objective"], z["objective"], places=13)
        for key in ("gradient", "hessian"):
            np.testing.assert_allclose(a[key], z[key], atol=2e-15, rtol=0)

    def test_gradient_by_independent_loss(self):
        expected = regularized(raw_statistics(self.data, self.b, "hessian"), self.b, 1)["gradient"]
        actual = np.zeros_like(expected); eps = 1e-5
        for j in range(expected.size):
            delta = np.zeros_like(self.b); delta.flat[j] = eps
            actual.flat[j] = (evaluate(self.data, self.b+delta)["objective"]-evaluate(self.data, self.b-delta)["objective"])/(2*eps)
        np.testing.assert_allclose(expected, actual, atol=3e-10, rtol=0)

    def test_hvp_dense_and_gradient_difference(self):
        h = regularized(raw_statistics(self.data, self.b, "hessian"), self.b, 1)["hessian"]
        actual = regularized(raw_statistics(self.data, self.b, "hvp", self.d), self.b, 1, self.d)["hvp"]
        np.testing.assert_allclose(actual.ravel(), h @ self.d.ravel(), atol=2e-15, rtol=0)
        eps = 1e-5
        fd = (evaluate(self.data, self.b+eps*self.d)["gradient"]-evaluate(self.data, self.b-eps*self.d)["gradient"])/(2*eps)
        np.testing.assert_allclose(actual, fd, atol=3e-10, rtol=0)

    def test_unequal_raw_shards(self):
        oracle = Oracle(self.data, [np.arange(4), np.arange(4, 17)], "tiny", True)
        for mode in ("loss", "hessian", "hvp"):
            d = self.d if mode == "hvp" else None
            actual, expected = oracle.query(self.b, mode, d), raw_statistics(self.data, self.b, mode, d)
            for key in expected: np.testing.assert_allclose(actual[key], expected[key], atol=3e-13, rtol=0)
        local = [raw_statistics(w.data, self.b, "loss") for w in oracle.workers]
        wrong = sum(a["loss"]/a["weight"] for a in local)/2
        self.assertGreater(abs(wrong-sum(a["loss"] for a in local)/self.data.weight), 1e-4)

    def test_l2_gauge_and_curvature(self):
        shift = np.array([[0.3], [-0.8], [0.7]])
        q, _ = probabilities_and_logs(self.data.x, self.b)
        shifted, _ = probabilities_and_logs(self.data.x, self.b+shift)
        np.testing.assert_allclose(q, shifted, atol=2e-15, rtol=0)
        a = regularized(raw_statistics(self.data, self.b, "hessian"), self.b, 1)
        other = regularized(raw_statistics(self.data, self.b+shift, "loss"), self.b+shift, 1)
        self.assertAlmostEqual(other["objective"]-a["objective"], 3*float(np.sum(shift*shift))/(2*self.data.weight), places=13)
        self.assertGreaterEqual(float(np.linalg.eigvalsh(a["hessian"])[0]), 1/self.data.weight-2e-15)

    def test_scalar_optimum_by_bisection(self):
        data = Data.build(np.ones((4, 1)), np.array([0, 0, 0, 1]), np.ones(4, dtype=int), np.arange(4), 2)
        b, result = fit(Oracle(data, [np.arange(4)], "scalar"), SETTINGS)
        self.assertEqual(result["status"], "gradient_tolerance")
        low, high = 0.0, 4.0
        for _ in range(100):
            mid = (low+high)/2
            if 1/(1+math.exp(-mid)) - 0.75 + mid/8 > 0: high = mid
            else: low = mid
        self.assertLess(abs((b[0, 0]-b[0, 1])-(low+high)/2), 1e-8)

    def test_central_and_wire_fit(self):
        b, a = fit(Oracle(self.data, [np.arange(17)], "tiny"), SETTINGS)
        d, c = fit(Oracle(self.data, [np.arange(4), np.arange(4, 17)], "tiny", True), SETTINGS)
        self.assertEqual(a["status"], "gradient_tolerance"); self.assertEqual(c["status"], "gradient_tolerance")
        np.testing.assert_allclose(b, d, atol=1e-12, rtol=0)

    def test_geometric_vs_arithmetic_pool(self):
        rows, x = np.array([[0.8, 0.2], [0.6, 0.4]]), np.array([[0.5, 0.5]])
        q, _ = probabilities_and_logs(x, np.log(rows))
        self.assertGreater(abs(float(q[0, 0])-float((x @ rows)[0, 0])), 0.005)
        target = np.sqrt(rows.prod(axis=0)); target /= target.sum()
        np.testing.assert_allclose(q[0], target, atol=1e-15)

    def test_wrong_request_binding(self):
        worker = Oracle(self.data, [np.arange(4), np.arange(4, 17)], "tiny", True).workers[0]
        expected = binding(self.data.identity, "tiny", 0, worker.data.ids, self.b, "hvp", self.d)
        for key, bad in [("parent", "wrong"), ("dataset", "wrong"), ("protocol", "wrong"), ("direction", "wrong"), ("ids", [101]), ("shard", 1)]:
            changed = dict(expected); changed[key] = bad
            with self.assertRaises(ValueError): worker.handle(frame({"kind": "request", "binding": changed}, np.r_[self.b.ravel(), self.d.ravel()]))

    def test_mass_coverage_and_duplicate_keys(self):
        worker = Oracle(self.data, [np.arange(4), np.arange(4, 17)], "tiny", True).workers[0]
        expected = binding(self.data.identity, "tiny", 0, worker.data.ids, self.b, "loss", None)
        header, values = unframe(worker.handle(frame({"kind": "request", "binding": expected}, self.b)))
        values = values.copy(); values[0] += 1
        with self.assertRaises(ValueError): read_statistics(frame(header, values), expected, self.b.shape, worker.data.weight)
        for groups in [[np.arange(5), np.arange(4, 17)], [np.arange(4), np.arange(5, 17)]]:
            with self.assertRaises(ValueError): Oracle(self.data, groups, "tiny", True)
        metadata = b'{"a":1,"a":2}'
        with self.assertRaises(ValueError): unframe(struct.pack("<I", len(metadata))+metadata)

    def test_nonfinite_and_bad_domain(self):
        bad = self.b.copy(); bad[0, 0] = float("nan")
        with self.assertRaises(ValueError): parameter(self.data, bad)
        with self.assertRaises(ValueError): Data.build(self.data.x, self.data.y, -np.ones(17, dtype=int), self.data.ids, 3)
        with self.assertRaises(ValueError): Oracle(self.data, [np.arange(17)], "tiny").query(self.b, "hvp")


if __name__ == "__main__": unittest.main(verbosity=2)
