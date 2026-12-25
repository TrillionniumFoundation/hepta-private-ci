"""Local synthetic subprocess checks only; no real candidates or remote hosts."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
import numpy as np
from threadpoolctl import threadpool_limits
import coordinator as c
import owner_worker as w


class PhysicalOwnerSyntheticChecks(unittest.TestCase):
    def invoke(self, directory, phase, state=None):
        return subprocess.run(['/usr/bin/python3', '-I', '-S', '-B', str(c.WORKER),
                               '--input', str(directory/'INPUT.json'),
                               '--request', str(directory/f'phase_{phase}_request.json'),
                               '--state', str(state or directory), '--phase', str(phase)],
                              capture_output=True, text=True, timeout=60)

    def test_two_local_owners_three_phases_and_original_coordinates(self):
        rng = np.random.default_rng(20261220)
        h, p = rng.normal(size=(33, 128)), rng.normal(size=(16, 128))
        targets = np.arange(33, dtype=np.int64) % 28
        writable = np.arange(28, dtype=np.int64)
        z = np.zeros((33, 50304))
        z[:, 50303] = 5.0  # All competitors, including the last word, must count.
        parent = rng.normal(scale=.01, size=(28, 128)).astype(np.float32)
        with tempfile.TemporaryDirectory(prefix='pft-physical-synthetic-') as temporary, threadpool_limits(limits=1):
            directory = Path(temporary)/'packets'
            c.prepare_owner_files(directory, h, p, 'synthetic_local_only', '0'*40, '1'*64)
            owners = [directory/'owner_0', directory/'owner_1']
            all_receipts = []
            for owner in owners:
                completed = self.invoke(owner, 1)
                self.assertEqual(completed.returncode, 0, completed.stderr)
            first = [c.read_bound_result(owner, 1) for owner in owners]
            all_receipts.extend(first)
            projection, info = c.projection_from_phase1(first)
            np.testing.assert_allclose(info['PP'], p@p.T, rtol=1e-12, atol=1e-12)
            np.testing.assert_allclose(info['HP'], h@p.T, rtol=1e-12, atol=1e-12)
            for owner in owners:
                c.write_request(owner, 2, projection)
                completed = self.invoke(owner, 2)
                self.assertEqual(completed.returncode, 0, completed.stderr)
            second = [c.read_bound_result(owner, 2) for owner in owners]
            all_receipts.extend(second)
            core, solution = c.pullback_from_phase2(second, info, z, targets, writable)
            for owner in owners:
                c.write_request(owner, 3, core)
                completed = self.invoke(owner, 3)
                self.assertEqual(completed.returncode, 0, completed.stderr)
            third = [c.read_bound_result(owner, 3) for owner in owners]
            all_receipts.extend(third)
            reference, reference_result = c.solve_margin(c.make_problem(h, z, targets, writable, p),
                                                        max_iter=100000, tolerance=1e-9)
            self.assertTrue(reference_result['accepted'])
            update, installed, report = c.verify_phase3(third, solution, h, p, z, targets, writable,
                                                       parent, reference)
            self.assertTrue(report['accepted'], report)
            self.assertTrue(report['offline_agreement_passed'], report)
            self.assertEqual(update.shape, (128, 28))
            self.assertEqual(installed.dtype, np.float32)
            self.assertGreaterEqual(min(report['original_full_vocabulary_margins']), 1.-1e-7)
            self.assertEqual(solution['reduced_variables'], 924)
            self.assertEqual(solution['coordinator_solver_calls'], 1)
            _, _, wrong_reference = c.verify_phase3(third, solution, h, p, z, targets, writable,
                                                    parent, reference+1.)
            self.assertTrue(wrong_reference['original_coordinate_checks_passed'])
            self.assertFalse(wrong_reference['offline_agreement_passed'])
            self.assertFalse(wrong_reference['accepted'])
            before = w.digest(owners[0]/'phase_1_result.json')
            replay = self.invoke(owners[0], 1)
            self.assertNotEqual(replay.returncode, 0)
            self.assertEqual(w.digest(owners[0]/'phase_1_result.json'), before)
            print(json.dumps({'synthetic_only': True, 'local_worker_processes': 6,
                              'physical_remote_jobs': 0, 'new_model_forwards': 0,
                              'max_worker_wall_seconds': max(x['wall_seconds'] for x in all_receipts),
                              'max_worker_peak_rss_KiB': max(x['peak_rss_KiB_linux'] for x in all_receipts),
                              'proposal_difference_from_original_coordinate_QP': report['offline_proposal_difference'],
                              'original_protection_max': report['original_protection_max'],
                              'energy_identity_error': report['energy_identity_error'],
                              'minimum_full_vocabulary_margin': min(report['original_full_vocabulary_margins'])}), flush=True)

    def test_full_rank_rejection_and_bound_input_failure_receipt(self):
        with self.assertRaisesRegex(ValueError, 'full retained rank'):
            c.require_full_rank_psd(np.diag([1.0]*15+[1e-20]), 'toy')
        with tempfile.TemporaryDirectory(prefix='pft-physical-reject-') as temporary:
            directory = Path(temporary)/'packets'
            c.prepare_owner_files(directory, np.ones((33, 128)), np.ones((16, 128)),
                                  'synthetic_rejection_only', '0'*40, '2'*64)
            owner = directory/'owner_0'
            with (owner/'INPUT.json').open('a') as stream:
                stream.write('\n')
            completed = self.invoke(owner, 1)
            self.assertNotEqual(completed.returncode, 0)
            report, _ = w.load_json(owner/'phase_1_result.json')
            self.assertFalse(report['complete'])
            self.assertIn('source/input/request identity mismatch', report['error'])
            self.assertNotIn('outputs', report)
            with self.assertRaisesRegex(ValueError, 'receipt identity'):
                c.read_bound_result(owner, 1)


if __name__ == '__main__':
    unittest.main()
