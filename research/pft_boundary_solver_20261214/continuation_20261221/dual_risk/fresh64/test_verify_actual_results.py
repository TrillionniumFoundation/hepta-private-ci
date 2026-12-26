"""Full-vocabulary synthetic oracles; does not read any study output."""
import hashlib
import json
from pathlib import Path
import sys
import unittest
import numpy as np
from verify_actual_results import (compact_metrics, compressed_top1, install_once,
                                   strict_path, teacher_implied_greedy)


def statistics(full, labels, writable):
    frozen = np.setdiff1d(np.arange(full.shape[1]), writable)
    # Independent complete-vocabulary reduction, not the verifier's LSE routine.
    return dict(selected_logits=full[:, writable].copy(),
        frozen_logmass=np.logaddexp.reduce(full[:, frozen].astype(float), axis=1),
        log_partition=np.logaddexp.reduce(full.astype(float), axis=1),
        label_logits=full[np.arange(len(full)), labels].copy(), labels=labels.copy(),
        frozen_top1_token=frozen[full[:, frozen].argmax(axis=1)],
        frozen_max_logit=full[:, frozen].max(axis=1))


class VerifierTests(unittest.TestCase):
    def test_full_vocabulary_metrics_outside_labels_and_ties(self):
        rng = np.random.default_rng(51601)
        old = rng.normal(size=(9, 11)).astype(np.float32)
        writable = np.array([5, 2, 7], dtype=np.int64)  # Deliberately not sorted.
        labels = np.array([0, 2, 8, 5, 7, 10, 1, 6, 3], dtype=np.int64)
        old[0, [1, 2, 5]] = 4
        old[1, [5, 6]] = 5
        new = old.copy()
        new[:, writable] += rng.normal(size=(9, 3)).astype(np.float32)
        new[0, [1, 2, 5]] = 4
        new[1, [5, 6]] = 5
        new[2, [2, 7]] = 6
        stats = statistics(old, labels, writable)
        got, geometry = compact_metrics(stats, new[:, writable], writable)
        pz = np.logaddexp.reduce(old.astype(float), axis=1)
        qz = np.logaddexp.reduce(new.astype(float), axis=1)
        lp, lq = old.astype(float)-pz[:, None], new.astype(float)-qz[:, None]
        pnll, qnll = -lp[np.arange(9), labels], -lq[np.arange(9), labels]
        full_kl = np.sum(np.exp(lp)*(lp-lq), axis=1)
        np.testing.assert_allclose(got["parent_nll"], pnll, atol=3e-14, rtol=0)
        np.testing.assert_allclose(got["candidate_nll"], qnll, atol=3e-14, rtol=0)
        np.testing.assert_allclose(got["forward_kl"], full_kl, atol=3e-14, rtol=0)
        np.testing.assert_array_equal(got["parent_top1"], old.argmax(axis=1))
        np.testing.assert_array_equal(got["candidate_top1"], new.argmax(axis=1))
        self.assertEqual(got["candidate_top1"][:3], [1, 5, 2])
        np.testing.assert_array_equal(got["row_max_logit_drift"], np.abs(new.astype(float)-old).max(axis=1))
        outside = ~np.isin(labels, writable)
        np.testing.assert_allclose(np.array(got["nll_changes"])[outside], (qz-pz)[outside], atol=3e-14, rtol=0)
        np.testing.assert_allclose(geometry["new_partition"], qz, atol=3e-14, rtol=0)

    def test_large_offset_and_zero_update(self):
        old = np.array([[1000, 1001, 999, 998], [-999, -997, -998, -1000]], dtype=np.float32)
        writable, labels = np.array([3, 1]), np.array([0, 1])
        stats = statistics(old, labels, writable)
        got, _ = compact_metrics(stats, old[:, writable], writable)
        np.testing.assert_array_equal(got["forward_kl"], [0, 0])
        np.testing.assert_array_equal(got["nll_changes"], [0, 0])

    def test_installation_one_rounding_is_material(self):
        parent = np.array([[1]], dtype=np.float32)
        ideal = np.array([[2.0**-24+2.0**-50]], dtype=np.float64)
        installed, effective = install_once(parent, ideal)
        wrong = parent+ideal.T.astype(np.float32)
        self.assertNotEqual(installed.item(), wrong.item())
        self.assertEqual(installed.item(), 1+2.0**-23)
        self.assertEqual(effective.item(), 2.0**-23)

    def test_strict_probability_has_no_acceptance_slack(self):
        rho = .95
        low = strict_path({"candidate_nll": [-math_log(rho)+1e-10], "candidate_top1": [0]}, rho)
        high = strict_path({"candidate_nll": [-math_log(rho)-1e-10], "candidate_top1": [0]}, rho)
        self.assertFalse(low["strict_path_floor_passed"])
        self.assertTrue(high["strict_path_floor_passed"])

    def test_greedy_prefix_and_eos(self):
        old = np.array([[1, 0, 4, -1], [5, 0, 1, -2]], dtype=np.float32)
        writable, targets = np.array([2, 0]), np.array([2, 0])
        stats = statistics(old, targets, writable)
        result = teacher_implied_greedy(stats, old[:, writable], writable, targets)
        self.assertEqual(result["generated_tokens"], [2, 0])
        self.assertEqual(result["target_margins"], [3., 4.])
        self.assertTrue(result["exact_sequence_including_eos"])

    def test_no_execution_helpers_imported(self):
        self.assertFalse(set(sys.modules) & {"evidence", "runtime", "admission", "torch", "transformers"})


def math_log(value):
    import math
    return math.log(value)


if __name__ == "__main__":
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(VerifierTests))
    root = Path(__file__).resolve().parent
    receipt = dict(tests_run=result.testsRun, failures=len(result.failures), errors=len(result.errors),
        successful=result.wasSuccessful(), actual_fresh64_read=False, model_calls=0,
        source_sha256=hashlib.sha256((root/"verify_actual_results.py").read_bytes()).hexdigest(),
        test_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    (root/"VERIFIER_SYNTHETIC_TEST_RECEIPT.json").write_text(json.dumps(receipt, indent=2)+"\n")
    raise SystemExit(0 if result.wasSuccessful() else 1)
