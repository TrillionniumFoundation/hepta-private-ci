"""Synthetic arithmetic and local owner subprocess tests; no real arrays or hosts."""
import ast
import copy
import json
import math
from pathlib import Path
import subprocess
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch
import numpy as np
from threadpoolctl import threadpool_limits
import coordinator as c
import owner_worker as w

HERE = Path(__file__).resolve().parent


class PhysicalFloorSyntheticChecks(unittest.TestCase):
    def invoke(self, directory, phase):
        return subprocess.run(['/usr/bin/python3', '-I', '-S', '-B', str(c.WORKER),
                               '--input', str(directory/'INPUT.json'),
                               '--request', str(directory/f'phase_{phase}_request.json'),
                               '--state', str(directory), '--phase', str(phase)],
                              capture_output=True, text=True, timeout=60)

    def test_two_local_owners_floor_and_original_coordinates(self):
        rng = np.random.default_rng(20261220)
        h, p = rng.normal(size=(33, 128)), rng.normal(size=(16, 128))
        targets = np.arange(33, dtype=np.int64) % 28
        writable = np.arange(28, dtype=np.int64)
        z = np.zeros((33, 50304))
        z[:, 50303] = 5.0
        parent = rng.normal(scale=.01, size=(28, 128)).astype(np.float32)
        with tempfile.TemporaryDirectory(prefix='pft-physical-floor-synthetic-') as temporary, threadpool_limits(limits=1):
            directory = Path(temporary)/'packets'
            c.prepare_owner_files(directory, h, p, 'synthetic_local_only', '0'*40, '1'*64)
            owners = [directory/'owner_0', directory/'owner_1']
            receipts = []
            for owner in owners:
                result = self.invoke(owner, 1)
                self.assertEqual(result.returncode, 0, result.stderr)
            first = [c.read_bound_result(owner, 1) for owner in owners]
            receipts.extend(first)
            projection, phase1 = c.projection_from_phase1(first)
            np.testing.assert_allclose(phase1['PP'], p@p.T, rtol=1e-12, atol=1e-12)
            np.testing.assert_allclose(phase1['HP'], h@p.T, rtol=1e-12, atol=1e-12)
            for owner in owners:
                c.write_request(owner, 2, projection)
                result = self.invoke(owner, 2)
                self.assertEqual(result.returncode, 0, result.stderr)
            second = [c.read_bound_result(owner, 2) for owner in owners]
            receipts.extend(second)
            core, solution = c.pullback_from_phase2(second, phase1, z, targets, writable)
            self.assertTrue(solution['accepted'], solution['solver'].get('status'))
            self.assertIsNotNone(core)
            for owner in owners:
                c.write_request(owner, 3, core)
                result = self.invoke(owner, 3)
                self.assertEqual(result.returncode, 0, result.stderr)
            third = [c.read_bound_result(owner, 3) for owner in owners]
            receipts.extend(third)
            reference, reference_result = c.load_floor().solve_probability_floor(
                h, z, targets, writable, protection=p, metric=None, rho=c.RHO, **c.SOLVER_OPTIONS)
            self.assertTrue(reference_result['accepted'], reference_result)
            update, installed, report = c.verify_phase3(third, solution, h, p, z, targets, writable,
                                                        parent, reference, phase1)
            self.assertTrue(report['accepted'], report)
            self.assertTrue(all(report['gates'].values()), report)
            self.assertEqual(update.shape, (128, 28))
            self.assertEqual(installed.dtype, np.float32)
            self.assertGreaterEqual(report['original_floor']['path_probability_F64'], .95)
            self.assertEqual(solution['reduced_variables'], 924)
            self.assertEqual(solution['coordinator_solver_calls'], 1)
            self.assertIsNone(report['full_training_speedup'])
            _, _, wrong_reference = c.verify_phase3(third, solution, h, p, z, targets, writable,
                                                     parent, reference+1., phase1)
            self.assertTrue(wrong_reference['original_coordinate_checks_passed'])
            self.assertFalse(wrong_reference['offline_agreement_passed'])
            self.assertFalse(wrong_reference['accepted'])
            corrupted = copy.deepcopy(third)
            bad_update = np.asarray(w.decode(corrupted[0]['outputs']['U'], (64, 28)))
            bad_update[0, 0] += .01
            corrupted[0]['outputs']['U'] = w.encode(bad_update.tolist())
            _, _, rejected = c.verify_phase3(corrupted, solution, h, p, z, targets, writable,
                                             parent, reference, phase1)
            self.assertFalse(rejected['accepted'])
            self.assertFalse(rejected['gates']['owner_HU_statistics'])
            before = w.digest(owners[0]/'phase_1_result.json')
            replay = self.invoke(owners[0], 1)
            self.assertNotEqual(replay.returncode, 0)
            self.assertEqual(w.digest(owners[0]/'phase_1_result.json'), before)
            wrong_phase = copy.deepcopy(second)
            for item in wrong_phase:
                item['problem_identity_sha256'] = '2'*64
            with self.assertRaisesRegex(ValueError, 'phase 1 problem identity'):
                c.pullback_from_phase2(wrong_phase, phase1, z, targets, writable)
            details = {'synthetic_only': True, 'local_worker_processes': 6,
                       'physical_remote_jobs': 0, 'new_model_forwards': 0,
                       'max_worker_wall_seconds': max(x['wall_seconds'] for x in receipts),
                       'max_worker_peak_rss_KiB': max(x['peak_rss_KiB_linux'] for x in receipts),
                       'proposal_difference_from_original_coordinate_floor': report['offline_proposal_difference'],
                       'original_protection_max': report['original_protection_max'],
                       'original_duality_gap': report['original_floor']['ordinary_F64_original_duality_gap'],
                       'original_stationarity': report['original_floor']['original_stationarity_norm'],
                       'energy_identity_error': report['energy_identity_error'],
                       'strict_full_path_probability': report['original_floor']['path_probability_F64']}
            (HERE/'SYNTHETIC_ARITHMETIC_DETAILS.json').write_text(json.dumps(details, indent=2)+'\n')
            print(json.dumps(details), flush=True)

    def test_small_gram_isometry_and_global_projection(self):
        rng = np.random.default_rng(731)
        h, p = rng.normal(size=(3, 8)), rng.normal(size=(2, 8))
        phase1 = [w.phase_statistics(1, h[:, j:j+4].tolist(), p[:, j:j+4].tolist())[0]
                  for j in (0, 4)]
        pp = sum(np.asarray(w.decode(x['PP'], (2, 2))) for x in phase1)
        hp = sum(np.asarray(w.decode(x['HP'], (3, 2))) for x in phase1)
        b = hp@np.linalg.inv(pp)
        phase2 = [w.phase_statistics(2, h[:, j:j+4].tolist(), p[:, j:j+4].tolist(), b.tolist())
                  for j in (0, 4)]
        k = sum(np.asarray(w.decode(x[0]['K'], (3, 3))) for x in phase2)
        lam, v, _ = c.require_full_rank_psd(k, 'synthetic K')
        a = h-b@p
        f = a.T@(v/np.sqrt(lam))
        np.testing.assert_allclose(f.T@f, np.eye(3), atol=2e-14)
        np.testing.assert_allclose(p@f, np.zeros((2, 3)), atol=2e-14)
        np.testing.assert_allclose(h@f, v*np.sqrt(lam), atol=2e-14)
        t = rng.normal(size=(3, 2))
        np.testing.assert_allclose(np.sum((f@t)**2), np.sum(t*t), atol=3e-13)
        # Local projections each delete their one-dimensional feature, whereas
        # the globally protected feasible direction (1,-1) remains available.
        scalar_p, scalar_h = np.array([[1., 1.]]), np.array([[1., 0.]])
        global_residual = scalar_h-(scalar_h@scalar_p.T/2)@scalar_p
        self.assertEqual(float(global_residual@global_residual.T), .5)
        local = [scalar_h[:, j:j+1]-(scalar_h[:, j:j+1]@scalar_p[:, j:j+1].T)
                 @scalar_p[:, j:j+1] for j in (0, 1)]
        self.assertEqual(sum(float(x@x.T) for x in local), 0.)

    def test_empty_protection_and_dual_equality_term(self):
        floor = c.load_floor()
        h = np.eye(2)
        z = np.zeros((2, 3))
        targets, writable = np.array([0, 1]), np.array([0, 1])
        with threadpool_limits(limits=1):
            u, report = floor.solve_probability_floor(h, z, targets, writable,
                protection=np.empty((0, 2)), metric=None, rho=.95, **c.SOLVER_OPTIONS)
        self.assertTrue(report['accepted'], report)
        self.assertEqual(u.shape, (2, 2))
        self.assertEqual(report['reduction']['protection_spectrum']['rank'], 0)
        diagnostic = c.original_floor_diagnostic(
            np.zeros((1, 1)), np.ones((1, 1)), np.array([[10., 0.]]),
            np.array([0]), np.array([0]), np.ones((1, 1)), 0.,
            np.ones((1, 1)), np.zeros((1, 1)), np.ones((1, 1)))
        self.assertEqual(diagnostic['equality_linear_term_retained'], -1.)
        self.assertEqual(diagnostic['original_stationarity_norm'], 0.)
        self.assertEqual(diagnostic['original_dual_lower_diagnostic'], -.5)
        self.assertAlmostEqual(diagnostic['protection_tolerance_adjusted_lower_diagnostic'], -.50000001)
        self.assertFalse(diagnostic['gates']['original_duality_gap'])

    def test_returned_input_coordinates_not_internal_svd_coordinates(self):
        binding = {'run_id': 'synthetic', 'source_commit': 'a'*40, 'problem_identity_sha256': 'b'*64}
        values = np.arange(1., 34.)
        results = [{**binding, 'owner_id': 'owner_'+str(i), 'phase': 2, 'complete': True,
                    'integrity_errors': [], 'outputs': {
                        'K': w.encode((np.diag(values)/2).tolist()),
                        'P_cross': w.encode(np.zeros((16, 33)).tolist())}} for i in (0, 1)]
        t = np.arange(33*28, dtype=float).reshape(33, 28)/1000
        report = {'accepted': True, 'reduction': {'target_rank': 33, 'variables': 924,
                  'protection_spectrum': {'rank': 0}},
                  'terminal_candidate_audit': {'reduced_coordinates': (t+100).tolist()}}
        calls = []
        def fake(h, z, y, s, **options):
            calls.append((h.copy(), options))
            return t.copy(), copy.deepcopy(report)
        phase1 = {'binding': binding, 'HP': np.zeros((33, 16))}
        with patch.object(c, 'load_floor', return_value=SimpleNamespace(solve_probability_floor=fake)):
            core, solved = c.pullback_from_phase2(results, phase1, np.zeros((33, 50304)),
                                                   np.arange(33)%28, np.arange(28))
        np.testing.assert_allclose(core, t/np.sqrt(values)[:, None])
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0][1]['protection'].shape, (0, 33))
        self.assertEqual(calls[0][1]['rho'], .95)
        self.assertFalse(calls[0][1]['retain_candidate'])
        rejection = {'accepted': False, 'status': 'synthetic rejection', 'trace': [1, 2, 3]}
        with patch.object(c, 'load_floor', return_value=SimpleNamespace(
                solve_probability_floor=lambda *a, **k: (None, rejection))):
            core, solved = c.pullback_from_phase2(results, phase1, np.zeros((33, 50304)),
                                                   np.arange(33)%28, np.arange(28))
        self.assertIsNone(core)
        self.assertFalse(solved['accepted'])
        self.assertEqual(solved['solver'], rejection)
        crossed = copy.deepcopy(results)
        crossed[0]['outputs']['P_cross'] = w.encode(np.ones((16, 33)).tolist())
        with self.assertRaisesRegex(ValueError, 'orthogonal'):
            c.pullback_from_phase2(crossed, phase1, np.zeros((33, 50304)), np.arange(33)%28, np.arange(28))

    def test_full_rank_rejection_and_bound_input_failure(self):
        for value in (np.diag([1.]*15+[1e-20]), np.diag([1.]*15+[-1.])):
            with self.assertRaisesRegex(ValueError, 'full retained rank'):
                c.require_full_rank_psd(value, 'synthetic')
        asymmetric = np.eye(3); asymmetric[0, 1] = 1e-5
        with self.assertRaisesRegex(ValueError, 'asymmetric'):
            c.require_full_rank_psd(asymmetric, 'synthetic')
        with tempfile.TemporaryDirectory(prefix='pft-physical-floor-reject-') as temporary:
            directory = Path(temporary)/'packets'
            c.prepare_owner_files(directory, np.ones((33, 128)), np.ones((16, 128)),
                                  'synthetic_rejection_only', '0'*40, '2'*64)
            owner = directory/'owner_0'
            with (owner/'INPUT.json').open('a') as stream:
                stream.write('\n')
            result = self.invoke(owner, 1)
            self.assertNotEqual(result.returncode, 0)
            report, _ = w.load_json(owner/'phase_1_result.json')
            self.assertFalse(report['complete'])
            self.assertIn('source/input/request identity mismatch', report['error'])
            self.assertNotIn('outputs', report)
            with self.assertRaisesRegex(ValueError, 'receipt identity'):
                c.read_bound_result(owner, 1)

    def test_original_owner_arithmetic_and_limits_unchanged(self):
        old = (HERE/'LEGACY_OWNER_REFERENCE.py').read_text()
        current = (HERE/'owner_worker.py').read_text()
        expected = old.replace('pft.physical-target-gram.stdlib.v1', 'pft.physical-path-floor.stdlib.v1')
        expected = expected.replace('parent_candidate_sha256', 'problem_identity_sha256')
        self.assertEqual(current, expected)
        trees = [ast.parse(s) for s in (old, current)]
        for name in ('phase_statistics', 'multiply', 'apply_resource_limits', 'decode', 'encode'):
            functions = [next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == name)
                         for tree in trees]
            self.assertEqual(ast.dump(functions[0], include_attributes=False),
                             ast.dump(functions[1], include_attributes=False))


if __name__ == '__main__':
    unittest.main()
