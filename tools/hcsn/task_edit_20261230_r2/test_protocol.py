"""Mechanical checks only; no registered training/calibration/held-out seed is run."""
import json
import unittest

import numpy as np

from . import editing, model


class ProtocolChecks(unittest.TestCase):
    core_calls = 0

    @classmethod
    def setUpClass(cls):
        cls.cells = model.CLOCK.load_cells()

    def test_hand_trace_matches_frozen_clock_and_erasure(self):
        symbols = (1., -1., 1., 1., -1., -1., 1., -1.)
        inputs = np.zeros((len(symbols), 32))
        inputs[:, 0] = symbols
        inputs[:, 1:] = np.linspace(-.4, .4, 31)
        bank, clock = model.ObservationBank(self.cells), model.CLOCK.ClockOrgan()
        for row in inputs:
            bank.observe(row)
            clock.predict()
            clock.observe(row)
        actual, reference = bank.terminal(ablate=True), clock.terminal_query()
        type(self).core_calls += actual["core_calls"] + reference["actual_forward_calls"]
        for ours, old in (("hcsn_fast", "hcsn_fast"), ("hcsn_slow", "hcsn_slow"),
                          ("clock_gate", "hcsn_mix"), ("unknown_bayes", "unknown_bayes"),
                          ("ewma_fast", "ewma_fast"), ("ewma_slow", "ewma_slow")):
            self.assertEqual(actual["baselines"][ours], reference["scores"][old])
        self.assertEqual(actual["states"], reference["complete_core_states"])
        self.assertTrue(np.array_equal(actual["ablations"]["erase_both"], np.zeros(24)))
        mirror = model.ObservationBank(self.cells)
        for row in inputs:
            mirrored = row.copy()
            mirrored[0] *= -1
            mirror.observe(mirrored)
        reflected = mirror.terminal(ablate=True)
        type(self).core_calls += reflected["core_calls"]
        np.testing.assert_allclose(reflected["hcsn"], -actual["hcsn"], rtol=0., atol=2e-15)
        self.assertEqual(reflected["states"]["fast"]["cursor"], len(symbols) + 1)
        with self.assertRaises(ValueError):
            bank.observe(inputs[0])

    def test_direct_summary_objective_and_f32_materialization(self):
        u = np.array([[((i * (j + 2)) % 17 - 8) / 10 for j in range(4)] for i in range(36)])
        h = model.features(u)
        labels = np.where(u[:, 0] + .2 * u[:, 2] > 0, 1, -1)
        kinds = np.array(["static"] * 12 + ["markov"] * 12 + ["forced"] * 12)
        prior = np.zeros((2, 24))
        prior[:, 0] = (-.5, .5)
        fields, report = editing.fit_candidates(h, labels, kinds, np.arange(36), prior, "mechanical")
        self.assertEqual(set(fields), {"prior", "p0", "p1", "p16", "p256"})
        for diagnostic in report["candidates"].values():
            self.assertLess(diagnostic["objective_identity_abs_error"], 1e-10)
        rms = np.asarray(report["rms"])
        target = h @ prior.T
        target[:12] = np.column_stack((-.5 * labels[:12], .5 * labels[:12]))
        normalized = h / rms
        lam = .01 * 12
        expected = np.linalg.solve(normalized.T @ normalized + lam * np.eye(24),
                                   normalized.T @ target + lam * (prior * rms).T).T / rms
        np.testing.assert_allclose(fields["p1"], expected.astype(np.float32), rtol=0., atol=2e-6)
        raw = model.dumps_fields(fields, {"mechanical": True})
        recovered = model.loads_fields(raw, {"mechanical": True})
        for name in fields:
            self.assertTrue(np.array_equal(fields[name], recovered[name]))
            self.assertFalse(recovered[name].flags.writeable)
        with self.assertRaises(ValueError):
            model.loads_fields(raw, {"mechanical": False})

    def test_exact_stored_rank_witness(self):
        matrix = np.array([[1., 0., 0.], [.5, 2.**-40, 0.], [0., .125, 2.**20]])
        self.assertTrue(editing.exact_stored_rank_witness(matrix)["full_column_rank_certified_for_stored_rows"])
        matrix[:, -1] = matrix[:, 0]
        self.assertFalse(editing.exact_stored_rank_witness(matrix)["full_column_rank_certified_for_stored_rows"])

    def test_calibration_tie_rule_and_no_eligible_candidate(self):
        h = np.zeros((12, 24))
        h[:, 0] = 1.
        field = np.zeros((2, 24))
        field[:, 0] = (-.5, .5)
        fields = {"prior": -field, "p1": field, "p16": field}
        calibration = dict(design=h, labels=np.ones(12), kinds=np.array(
            ["static"] * 4 + ["markov"] * 4 + ["forced"] * 4))
        prior = np.r_[-np.ones(4), np.ones(8)]
        result = editing.select_candidate(fields, calibration, prior)
        self.assertEqual(result["selected"], "p16")
        rejected = editing.select_candidate(fields, calibration, np.ones(12))
        self.assertEqual(rejected["selected"], "prior")
        self.assertEqual(rejected["status"], "no_candidate_met_calibration_budget")

    def test_complex_and_changed_readout_binding_rejected(self):
        with self.assertRaises(ValueError):
            model.features(np.ones(4, dtype=complex))
        with self.assertRaises(ValueError):
            model.frozen_field(np.ones((2, 24), dtype=complex))
        bank = model.ObservationBank(self.cells)
        with self.assertRaises(ValueError):
            bank.observe(np.ones(32, dtype=complex))
        self.assertEqual(bank.calls, 0)


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(ProtocolChecks)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    print(json.dumps(dict(success=result.wasSuccessful(), tests=result.testsRun,
                          actual_core_calls=ProtocolChecks.core_calls,
                          registered_panel_seeds_executed=0)))
    raise SystemExit(0 if result.wasSuccessful() else 1)
