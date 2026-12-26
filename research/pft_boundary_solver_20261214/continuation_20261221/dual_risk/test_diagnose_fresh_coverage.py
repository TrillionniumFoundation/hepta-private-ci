"""Small independent oracles for the read-only diagnosis; no actual data access."""
import hashlib
import json
import math
from pathlib import Path
import unittest

import numpy as np

from diagnose_fresh_coverage import grouped_full_vocabulary, risk, source_geometry


class DiagnosticOracles(unittest.TestCase):
    def test_full_vocabulary_oracle_with_inside_and_outside_labels(self):
        old = np.array([[0., 2., -1., 1., 3.], [4., -2., 0., 1., 2.],
                        [2., -1., 4., 3., 0.], [-1., 0., 1., 2., 4.]], dtype=np.float32)
        writable = np.array([1, 4])
        labels = np.array([0, 1, 3, 4])
        new = old.copy()
        new[:, writable] += np.array([[1., -2.], [2., 1.], [-3., 4.], [1., -1.]], dtype=np.float32)
        frozen = [0, 2, 3]
        parent = dict(writable=writable, fresh64_selected_logits=old[:, writable],
                      fresh64_labels=labels, fresh64_label_logits=old[np.arange(4), labels],
                      fresh64_frozen_logmass=np.array([math.log(sum(math.exp(float(x)) for x in row[frozen])) for row in old]),
                      fresh64_log_partition=np.array([math.log(sum(math.exp(float(x)) for x in row)) for row in old]))
        result = grouped_full_vocabulary(parent, new[:, writable])
        old_nll, new_nll, divergence = [], [], []
        for a, b, y in zip(old, new, labels):
            p = [math.exp(float(x))/sum(math.exp(float(v)) for v in a) for x in a]
            q = [math.exp(float(x))/sum(math.exp(float(v)) for v in b) for x in b]
            old_nll.append(-math.log(p[y])); new_nll.append(-math.log(q[y]))
            divergence.append(sum(x*math.log(x/y) for x, y in zip(p, q)))
        np.testing.assert_allclose(result['parent_nll'], old_nll, rtol=0, atol=2e-14)
        np.testing.assert_allclose(result['candidate_nll'], new_nll, rtol=0, atol=2e-14)
        np.testing.assert_allclose(result['forward_kl'], divergence, rtol=0, atol=2e-14)
        self.assertEqual(result['labels_outside_writable'], 2)
        expected = np.asarray(new_nll)-old_nll
        self.assertAlmostEqual(result['mean_absolute_nll_change'], float(np.abs(expected).mean()), places=13)
        self.assertLessEqual(result['mean_absolute_nll_change'], 2*math.sqrt(risk(new[:, writable]-old[:, writable])))

    def test_known_null_spectrum_and_energy_interval(self):
        p = np.array([[1., 0., 0., 0.]], dtype=np.float32)
        r = np.array([[0., 1., 0., 0.]], dtype=np.float32)
        s = np.array([[0., 0., 2., 0.], [0., 0., 0., 3.]], dtype=np.float32)
        null, record, arrays = source_geometry(p, r, s)
        self.assertEqual(record['numerical_source_rank'], 2)
        self.assertEqual(record['null_width'], 2)
        np.testing.assert_allclose(record['eigenvalues'], [2., 4.5], rtol=0, atol=2e-14)
        np.testing.assert_allclose(np.vstack((p, r))@null, 0, rtol=0, atol=2e-14)
        update = np.array([[0.], [0.], [3.], [4.]])
        energy = float(np.sum(update**2)/2)
        observed = risk(s@update)
        self.assertEqual(observed, 45.)
        self.assertLessEqual(energy*record['lambda_min'], observed)
        self.assertLessEqual(observed, energy*record['lambda_max'])
        np.testing.assert_allclose(arrays['restricted_covariance'], arrays['fresh_on_source_null'].T@arrays['fresh_on_source_null']/2)


if __name__ == '__main__':
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(DiagnosticOracles)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    here = Path(__file__).resolve().parent
    receipt = dict(tests_run=result.testsRun, successful=result.wasSuccessful(),
        failures=len(result.failures), errors=len(result.errors),
        source_sha256=hashlib.sha256((here/'diagnose_fresh_coverage.py').read_bytes()).hexdigest(),
        tests_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        independent_oracles=['explicit full-vocabulary scalar probabilities with frozen true labels',
                             'coordinate nullspace with known diagonal covariance'],
        actual_data_read=False, model_calls=0, candidate_fits=0)
    (here/'FRESH_COVERAGE_TEST_RECEIPT.json').write_text(json.dumps(receipt, indent=2)+'\n')
    raise SystemExit(0 if result.wasSuccessful() else 1)
