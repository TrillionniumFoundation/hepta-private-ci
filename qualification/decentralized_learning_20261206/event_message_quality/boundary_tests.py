"""Finite codec and causal routing checks, with no fitting or fresh data."""

import importlib.util
from pathlib import Path
import unittest

import numpy as np

import message_policy as M

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / "ingress_edit"
UPSTREAM = HERE.parents[3] / "hcsn-inputs"
PARENT_FIT = HERE.parent / "ingress_edit_results/fit_attempt_01"


class BoundaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location("boundary_parent", SOURCE / "engine.py")
        cls.engine = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.engine)
        _, cls.model, _, _ = cls.engine.load_upstream(UPSTREAM, SOURCE / "UPSTREAM.json")
        with np.load(PARENT_FIT / "65201_frozen.npz", allow_pickle=False) as z:
            cls.params = {k.removeprefix("param_"): z[k] for k in z.files if k.startswith("param_")}

    def test_periodic_and_dense_fp32_are_bitwise_parent_execution(self):
        x = np.zeros((4, 40, 5), dtype=np.float32)
        x[:, 35:39, 0] = np.array([-.8, -.2, .2, .8], dtype=np.float32)[:, None]
        x[:, 35:39, 1] = 1
        x[:, 16:20, 2:4] = np.array([.25, 1.], dtype=np.float32)
        x[:, 30:, 4] = -1
        for policy in M.POLICIES[:2]:
            expected = self.engine.forward32(self.model, self.params, x, stride=policy["stride"])
            actual = M.simulate(self.model, self.params, x, policy, "fp32")
            self.assertEqual(actual["state32"].tobytes(), expected["state"].tobytes())
            self.assertEqual(actual["features32"].tobytes(), expected["features"].tobytes())
        periodic = M.simulate(self.model, self.params, x, M.POLICIES[1], "fp32")
        self.assertEqual(periodic["state32"][:, 7].tobytes(),
                         np.repeat(periodic["state32"][:1, 7], 4, axis=0).tobytes())

    def test_event_gate_reads_only_past_local_marker_and_counts_one_packet(self):
        x = np.zeros((2, 40, 5), dtype=np.float32)
        x[:, 5:8, 1] = 1
        x[:, 35:39, 3] = 1
        x[1, 5:8, 0] = .9
        x[0, 30:, 4], x[1, 30:, 4] = -1, 1
        baseline = np.zeros((40, 2), dtype=bool)
        baseline[::8] = True
        for policy in M.POLICIES[2:]:
            run = M.simulate(self.model, self.params, x, policy, "fp32")
            self.assertEqual(run["sent"][0].tobytes(), run["sent"][1].tobytes())
            expected = baseline.copy()
            if policy["trigger"] == "rise":
                expected[5 + policy["delay"], 0] = True
                expected[35 + policy["delay"], 1] = True
            else:
                expected[9, 0] = True
                # B falling edge occurs at input t39, only observable at t40.
            self.assertEqual(run["sent"][0].tobytes(), expected.tobytes())
            self.assertLessEqual(int(run["packets"].max()), 12)

    def test_signed_q24_rounding_and_refusal_are_explicit(self):
        q = np.float32(1 / M.Q)
        x = np.array([-.5, .5, -1.5, 1.5], dtype=np.float32) * q
        expected = np.array([-1, 1, -2, 2], dtype=np.float32) * q
        self.assertEqual(M.quantize_message(x).tobytes(), expected.tobytes())
        for invalid in (np.array([128.], dtype=np.float32), np.array([np.nan], dtype=np.float32)):
            with self.assertRaises((ArithmeticError, ValueError)):
                M.quantize_message(invalid)


if __name__ == "__main__":
    unittest.main()
