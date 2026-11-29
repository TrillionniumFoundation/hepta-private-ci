"""Binding controls for the solver-only V3 adapter, without model inputs."""
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import unittest
import numpy as np
from active_adapter import ActiveCore, array_hash


class FakeGain:
    def __init__(self):
        self.matrix, self.rhs, self.path = np.eye(2), np.ones(2), [0]
    def charge(self, work, name, count=1):
        work[name] = work.get(name, 0) + count
    def select_target(self, worlds, work, budget):
        return dict(world=0, node=1, target=2, path_gain_bound=Fraction(1))
    def constraints(self, worlds, selected, work, budget):
        return self.matrix, self.rhs, [], self.path


def fixture():
    core = FakeGain()
    expected = dict(target=dict(world=0, world_index=7, node=1, target=2,
        path_gain_bound=dict(numerator="1", denominator="1")),
        matrix_sha256=array_hash(core.matrix), rhs_sha256=array_hash(core.rhs),
        path_predecessors=[0])
    return core, ActiveCore(core, expected), [dict(world_index=7)]


class AdapterTests(unittest.TestCase):
    def test_original_binding_and_solver(self):
        _, adapter, worlds = fixture()
        work = {}
        selected = adapter.select_target(worlds, work, lambda: None)
        a, b, _, _ = adapter.constraints(worlds, selected, work, lambda: None)
        x, multipliers, result = adapter.solve_dual(a, b, work, lambda: None)
        np.testing.assert_allclose(x, [1, 1], atol=1e-10)
        self.assertTrue(result["converged"])
        self.assertEqual(work["v2_target_identity_checks"], 1)
        self.assertEqual(work["v2_matrix_rhs_identity_checks"], 2)

    def test_changed_target_and_halfspace_fail_before_solver(self):
        _, adapter, _ = fixture()
        with self.assertRaises(ValueError):
            adapter.select_target([dict(world_index=8)], {}, lambda: None)
        for change in ("matrix", "rhs", "path"):
            core, adapter, worlds = fixture()
            if change == "path":
                core.path = []
            elif change == "matrix":
                core.matrix[0, 0] = np.nextafter(1., 2.)
            else:
                core.rhs[0] = np.nextafter(1., 2.)
            with self.assertRaises(ValueError):
                adapter.constraints(worlds, {}, {}, lambda: None)

    def test_published_source_and_dependency_seals(self):
        root = Path(__file__).resolve().parent
        protocol = json.loads((root / "PROTOCOL_FROZEN.json").read_text())
        for directory, pins in [
            (root, protocol["source_sha256"]),
            (root.parent / "wsp_renewal_safe_q_20261129", protocol["v1_source_sha256"]),
            (root.parent / "wsp_renewal_safe_q_gain_20261129", protocol["v2_source_sha256"])]:
            for name, expected in pins.items():
                self.assertEqual(hashlib.sha256((directory / name).read_bytes()).hexdigest(), expected)


if __name__ == "__main__":
    unittest.main()
