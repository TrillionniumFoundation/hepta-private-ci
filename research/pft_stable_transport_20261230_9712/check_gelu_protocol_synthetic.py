"""Synthetic-only qualification of the frozen runner's gates and serialization."""
import argparse
import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
import numpy as np
from scipy.special import ndtr
import run_gelu_protocol as runner


HERE = Path(__file__).resolve().parent
PUBLIC = {}
FROZEN_PROTOCOL = None
INPUT_GROUPS = None


def fixture():
    rng = np.random.default_rng(202612301301)
    f32 = lambda a: np.asarray(a, dtype=np.float32).astype(np.float64)
    g, k, d = 6, 7, 16
    data = {'h1': f32(rng.normal(size=(g, k, d)) * .4), 'marker_m': f32(rng.normal(size=(g, k, d))),
        'base_ln_weight': np.ones(d), 'base_ln_bias': np.zeros(d),
        'base_w1': f32(rng.normal(size=(d, d)) * .2), 'base_b1': f32(rng.normal(size=d) * .1),
        'base_w3': f32(rng.normal(size=d) * .2), 'base_b3': f32([.07]),
        'a1': f32(rng.normal(size=(2, d)) * .08), 'b1': f32(rng.normal(size=(4, 2)) * .2),
        'a3': f32(rng.normal(size=(1, d)) * .08), 'b3': f32([[.37]])}
    data['bias'] = np.array(data['base_b3'][0])
    z = data['h1'] @ data['base_w1'].T + data['base_b1']
    z[:, :, :4] += data['h1'] @ data['a1'].T @ data['b1'].T
    data['z4'], data['h3'] = z[:, :, :4].copy(), z * ndtr(z)
    data['head'] = data['base_w3'] + (data['b3'] @ data['a3'])[0]
    data['body_scale'] = np.array(np.linalg.norm(data['base_w1'][:4] + data['b1'] @ data['a1']))
    data['head_scale'] = np.array(np.linalg.norm(data['head']))
    data['target_slots'] = np.array([3, 2, 3, 2, 1, 0], dtype=np.int64)
    targets = np.full((g, k), .1 / 6); targets[np.arange(g), data['target_slots']] = .9
    data['targets'] = np.log(targets)
    data['captured_h3'], data['native_z'] = f32(data['h3']), f32(z)
    data['captured_logits'] = f32(data['h3'] @ data['head'] + data['bias'])
    protocol = copy.deepcopy(FROZEN_PROTOCOL)
    protocol.update(body_scale=float(data['body_scale']), head_scale=float(data['head_scale']))
    return data, protocol


class ProtocolChecks(unittest.TestCase):
    def setUp(self):
        self.data, self.protocol = fixture()
        self.model, self.scales, self.mass, self.ridge_scale, self.baseline = runner.prepare(self.data, self.protocol)

    def test_head_only_matches_independent_centered_ridge_oracle(self):
        model, scale, p = self.model, self.scales, self.protocol
        nbody = int(np.prod(model.body_shape)); ridge = .8
        j = model.evaluate(model.pack(), jacobian=True).jacobian * scale
        design = runner.center(j.reshape(6, 7, -1))[:, :, nbody:].reshape(42, -1)
        target = runner.center(self.data['targets'] - self.baseline).ravel()
        q = np.repeat(self.mass / 7, 7)
        expected = np.linalg.solve(design.T @ (q[:, None] * design) + ridge * np.eye(design.shape[1]),
                                   design.T @ (q * target))
        actual, trace, _ = runner.optimize_candidate(model, scale, self.data['targets'], self.mass, 'head_only', 10., ridge, p)
        np.testing.assert_allclose(actual[nbody:], expected, atol=2e-11, rtol=2e-11)
        np.testing.assert_array_equal(actual[:nbody], np.zeros(nbody))
        self.assertEqual(sum(x['accepted'] for x in trace), 1)
        PUBLIC['head_only_oracle_max_abs_error'] = float(np.max(np.abs(actual[nbody:]-expected)))

    def test_global_ridge_linearization_keeps_origin_cross_term(self):
        rng = np.random.default_rng(71301)
        u, step = [rng.normal(size=self.model.parameter_count) * .1 for _ in range(2)]
        state = self.model.evaluate(self.scales*u, jacobian=True)
        f = state.logits.reshape(6, 7); j = (state.jacobian*self.scales).reshape(6, 7, -1)
        residual = runner.center(self.data['targets']-f)
        jd = runner.center(np.einsum('gkp,p->gk', j, step)); ridge = .37
        before = runner.objective(f, self.data['targets'], u, ridge, self.mass)
        linear = f + np.einsum('gkp,p->gk', j, step)
        actual = before-runner.objective(linear, self.data['targets'], u+step, ridge, self.mass)
        expected = np.sum(self.mass[:, None]*residual*jd)/7 - ridge*(u@step) - .5*(runner.weighted_squared(jd, self.mass)+ridge*(step@step))
        self.assertAlmostEqual(actual, expected, places=13)
        self.assertGreater(abs(ridge*(u@step)), 1e-5)
        PUBLIC['omitted_global_ridge_cross_term_negative_control'] = float(ridge*(u@step))

    def test_zero_and_inactive_layers_preserve_bytes_and_wrong_budget_fails(self):
        count = int(np.prod(self.model.body_shape))
        points = [np.zeros(self.model.parameter_count)]
        body, head = np.zeros(self.model.parameter_count), np.zeros(self.model.parameter_count)
        body[:count], head[count:] = .01, .01
        points.extend([body, head])
        for u in points:
            a1, a3, report = runner.export_parameters(self.model, self.scales, u, self.data, .1, self.protocol)
            if not np.any(u[:count]):
                np.testing.assert_array_equal(a1.view(np.uint32), self.data['a1'].astype(np.float32).view(np.uint32))
            if not np.any(u[count:]):
                np.testing.assert_array_equal(a3.view(np.uint32), self.data['a3'].astype(np.float32).view(np.uint32))
            dw = self.data['b1']@(a1.astype(np.float64)-self.data['a1'])
            dh = self.data['b3']@(a3.astype(np.float64)-self.data['a3'])
            expected = np.hypot(np.linalg.norm(dw)/self.protocol['body_scale'], np.linalg.norm(dh)/self.protocol['head_scale'])
            self.assertAlmostEqual(report['stored_normalized_physical_norm'], expected, places=14)
        _, _, failed = runner.export_parameters(self.model, self.scales, body, self.data, 1e-9, self.protocol)
        self.assertFalse(failed['stored_budget_passed'])
        with self.assertRaisesRegex(ValueError, 'nonfinite logits'):
            runner.metrics(np.full((6, 7), np.nan), self.data['targets'], self.data['target_slots'], self.mass)
        PUBLIC['stored_budget_and_zero_layer_controls'] = 'passed'
        PUBLIC['nonfinite_metrics_fail_before_json_serialization'] = True

    def test_sealed_cli_retains_all_twelve_candidates_and_rejections(self):
        with tempfile.TemporaryDirectory(prefix='synthetic_gelu_', dir=HERE) as directory:
            folder = Path(directory); protocol = copy.deepcopy(self.protocol)
            inputs = folder/'inputs.npz'; np.savez_compressed(inputs, **self.data)
            manifest = {'groups': copy.deepcopy(INPUT_GROUPS), 'unique_historical_samples': 3,
                'arrays': {key: {'shape': list(value.shape), 'dtype': str(value.dtype), 'sha256': runner.array_sha(value)}
                           for key, value in self.data.items()}}
            input_manifest = folder/'INPUT_MANIFEST.json'; runner.write_json(input_manifest, manifest)
            protocol.update(input_sha256=runner.sha(inputs), input_manifest_sha256=runner.sha(input_manifest),
                            population='Synthetic oracle only; no real model inputs read.')
            proto = folder/'PROTOCOL.json'; runner.write_json(proto, protocol)
            names = ['run_gelu_protocol.py', 'replay_gelu_candidates.py'] + [
                'tools/parameter_field/'+name+'.py' for name in ['__init__', 'gelu_scorer', 'shared_scorer', 'stable_transport']]
            sources = folder/'SOURCES.json'
            runner.write_json(sources, {'files': [{'path': name, 'sha256': runner.sha(HERE/name)} for name in names]})
            output = folder/'results'
            args = ['--inputs', str(inputs), '--input-manifest', str(input_manifest), '--protocol', str(proto),
                '--protocol-sha256', runner.sha(proto), '--source-manifest', str(sources),
                '--source-manifest-sha256', runner.sha(sources), '--source-root', str(HERE), '--out', str(output)]
            env = dict(os.environ, OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1')
            process = subprocess.run([sys.executable, str(HERE/'run_gelu_protocol.py'), *args],
                cwd=HERE, env=env, text=True, capture_output=True, timeout=60)
            self.assertEqual(process.returncode, 0, process.stderr)
            result = json.loads((output/'GELU_F64_RESULTS.json').read_text())
            seal = json.loads((output/'GELU_FIT_SEAL.json').read_text())
            self.assertEqual(seal['results_sha256'], runner.sha(output/'GELU_F64_RESULTS.json'))
            self.assertEqual(seal['candidate_archive_sha256'], runner.sha(output/'GELU_CANDIDATES.private.npz'))
            self.assertEqual(len(result['records']), 12)
            accepted, rejected = 0, 0
            for row in result['records']:
                self.assertEqual(row['status'], 'exported', row)
                self.assertTrue(row['storage']['stored_budget_passed'])
                self.assertAlmostEqual(row['ridge'], row['eta']*result['initial_joint_ridge_scale'], places=15)
                for iteration in row['trace']:
                    for trial in iteration['line_search']:
                        self.assertLessEqual(trial['cumulative_u_norm'], row['radius']*protocol['optimization_radius_fraction']+2e-10)
                        if trial['accepted']:
                            accepted += 1
                            self.assertGreater(trial['actual_decrease'], 0)
                            self.assertGreater(trial['analytic_decrease_lower_bound'], trial['threshold'])
                            self.assertGreaterEqual(trial['actual_decrease']+2e-12, trial['analytic_decrease_lower_bound'])
                        else:
                            rejected += 1
            PUBLIC['synthetic_cli'] = {'planned': 12, 'exported': result['exported_candidates'],
                'failed': result['failed_candidates'], 'accepted_steps': accepted, 'rejected_line_trials': rejected,
                'seals_verified': True, 'cost': result['cost']}
            inputs.write_bytes(inputs.read_bytes()+b'changed')
            with self.assertRaisesRegex(ValueError, 'input identity changed'):
                runner.load_verified(runner.parser().parse_args(args))
            PUBLIC['changed_input_bytes_rejected_before_optimization'] = True


def main():
    global FROZEN_PROTOCOL, INPUT_GROUPS
    parser = argparse.ArgumentParser()
    parser.add_argument('--protocol', type=Path, required=True)
    parser.add_argument('--input-manifest', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args(); started = time.perf_counter()
    FROZEN_PROTOCOL = json.loads(args.protocol.read_text())
    INPUT_GROUPS = json.loads(args.input_manifest.read_text())['groups']
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(ProtocolChecks))
    summary = {'schema': 'hepta.gelu.protocol_synthetic_qualification.v1', 'passed': result.wasSuccessful(),
        'tests_run': result.testsRun, 'failures': len(result.failures), 'errors': len(result.errors),
        'synthetic_seed': 202612301301, 'real_private_input_bytes_read': False,
        'real_candidate_optimization_performed': False, 'source_protocol_sha256': runner.sha(args.protocol),
        'source_sha256': {name: runner.sha(HERE/name) for name in ['run_gelu_protocol.py', 'replay_gelu_candidates.py', 'check_gelu_protocol_synthetic.py']},
        'results': PUBLIC, 'cost': runner.cost(started)}
    runner.write_json(args.out, summary)
    print(json.dumps({'passed': summary['passed'], 'tests_run': result.testsRun, 'output_sha256': runner.sha(args.out)}))
    if not result.wasSuccessful():
        raise SystemExit(1)


if __name__ == '__main__':
    main()
