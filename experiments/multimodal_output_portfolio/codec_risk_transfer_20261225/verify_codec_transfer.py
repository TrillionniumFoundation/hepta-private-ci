"""Exact scalar codec extrema, recursive CE stability and original QVI examples."""
import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import sys
import time
import traceback
import zipfile
import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent/'continuous_allocation_20261225'))
import allocation_study as study
import evaluate_allocation as evaluation


def rational(value):
    return {'exact': str(value), 'approximate': float(value)}


def exact_cells():
    delta, epsilon = F(1, 510), F(1, 1020)
    rows = []
    for k in range(256):
        q = F(k, 255)
        lo, hi = max(F(0), q-delta), min(F(1), q+delta)
        for y in (F(0), F(1)):
            critical = max(lo, min(hi, y))
            for tag, x in (('left', lo), ('right', hi), ('critical', critical)):
                error = (q-y)**2-(x-y)**2
                assert abs(error) <= 2*delta-delta**2
                rows.append({'cell': k, 'target': int(y), 'point': tag,
                             'input': str(x), 'error': str(error)})
        assert max((q-lo)**2, (q-hi)**2) <= delta**2
    errors = [F(row['error']) for row in rows]
    assert max(errors) == 2*delta-delta**2
    assert min(errors) == -2*delta+3*delta**2
    assert (32*(2*delta-delta**2)+32*delta**2)/64/2 == epsilon
    y, a, b = F(9, 10)*delta, F(1, 2)*delta, F(101, 100)*delta
    assert a < delta < b < 3*delta
    continuous_gain = ((a-y)**2-(b-y)**2)/4
    physical_gain = ((0-y)**2-(2*delta-y)**2)/4
    assert 0 < continuous_gain < 2*epsilon and physical_gain < 0
    return {'cell_count': 256, 'extremal_checks': len(rows), 'pixel_delta': rational(delta),
            'maximum_squared_error_change': rational(max(errors)),
            'minimum_squared_error_change': rational(min(errors)),
            'terminal_reward_bound': rational(epsilon),
            'two_model_sufficient_threshold': rational(2*epsilon),
            'ranking_counterexample': {'continuous_gain': rational(continuous_gain),
                                       'physical_gain': rational(physical_gain)},
            'fraction_extrema': rows}


def ce(probabilities, values, kappa):
    terms = np.log(probabilities)-kappa*np.asarray(values)
    maximum = np.max(terms)
    return float(-(maximum+np.log(np.exp(terms-maximum).sum()))/kappa)


def recursive_examples():
    rng = np.random.default_rng(202612290)
    leaves = {name: rng.uniform(.1, .9, 10) for name in ('', 'A', 'B', 'AA', 'AB', 'BA', 'BB')}
    token_p = {name: rng.dirichlet(np.arange(1, 11)) for name in leaves}
    action_p = {name: rng.dirichlet([2., 3., 4.]) for name in ('', 'A', 'B')}
    def value(rewards):
        values = {}
        for name in sorted(rewards, key=len, reverse=True):
            emit = ce(token_p[name], rewards[name], 4.)-.0005*3
            if len(name) == 2:
                values[name] = ce(np.ones(1), np.array([emit]), 1.)
            else:
                q = [emit, values[name+'A']-.0005*17, values[name+'B']-.0005*17]
                values[name] = ce(action_p[name], q, (4., 2.)[len(name)])
        return values['']-.0005, values
    epsilon = 1/1020
    reference, before = value(leaves)
    perturbation = {name: rng.uniform(-epsilon, epsilon, 10) for name in leaves}
    changed, after = value({name: leaves[name]+perturbation[name] for name in leaves})
    shifted, shifted_nodes = value({name: values+epsilon for name, values in leaves.items()})
    assert abs(changed-reference) <= epsilon+5e-14
    assert max(abs(after[name]-before[name]) for name in before) <= epsilon+5e-14
    assert max(abs(shifted_nodes[name]-before[name]-epsilon) for name in before) < 5e-14
    return {'before': reference, 'bounded_perturbation_after': changed,
            'common_terminal_shift_after': shifted, 'bound': epsilon,
            'nodes_before': before, 'nodes_after': after,
            'terminal_rewards': {k: v.tolist() for k, v in leaves.items()},
            'terminal_perturbations': {k: v.tolist() for k, v in perturbation.items()},
            'token_probabilities': {k: v.tolist() for k, v in token_p.items()},
            'action_probabilities': {k: v.tolist() for k, v in action_p.items()}}


def model_examples(fixture, projected, output):
    required = {fixture/'parameters.npz': '3a0cc6e3d1760a4780f1b6984f21c41aa97722b792267e6a9f6c1c350f558e6d',
                fixture/'synthetic_inputs.npz': '0ea3904ea695817e20486d360378a9bef31199714ef431f74cfd48254c908e63',
                projected/'synthetic_final.npz': 'a2569f5ffa94bfeed69e48dbb3bcb056411d11e33822d3abd15615c0776754d9',
                projected/'qualification.json': 'c2c4cd8bbd7767ede1ab11a67ca63d497b299c793d7e979a469e3b266fd7d8e0'}
    for path, expected in required.items():
        if study.sha(path) != expected:
            raise ValueError('changed original synthetic evidence: '+str(path))
    qualified = json.loads((projected/'qualification.json').read_text())
    if qualified['status'] != 'passed' or qualified['source_sha256'] != study.source_identity():
        raise ValueError('changed source of the prior projected qualification')
    with np.load(fixture/'synthetic_inputs.npz', allow_pickle=False) as z:
        batch = {k: z[k].copy() for k in ('centered', 'labels', 'targets')}
    observed = np.where(study.a.model.legacy.VISIBLE, study.a.q.sigmoid(batch['centered']), 0.)
    full_targets = observed.copy()
    full_targets[:, study.a.model.legacy.MISSING] = batch['targets']
    physical_batch = {**batch, 'observed': observed, 'full_targets': full_targets}
    rows = []
    with zipfile.ZipFile(output/'physical_outputs.zip', 'x', compression=zipfile.ZIP_DEFLATED) as archive:
        for name, path in (('before', fixture/'parameters.npz'), ('after', projected/'synthetic_final.npz')):
            with np.load(path, allow_pickle=False) as z:
                parameters = {k: z[k].copy() for k in study.a.SHAPES}
            loss, _, _, cache, _ = study.evaluate(parameters, **batch, arm='feedback')
            law, metrics = evaluation.physical_law(cache['outputs'], physical_batch, cache['charged_work'], archive, name)
            probabilities, predictions = study.a.model.legacy.probabilities(cache['outputs'])
            base = .5*(1-np.sum((predictions-batch['targets'])**2, axis=1)/64)-.0005*37
            reward = np.broadcast_to(base[:, None], probabilities.shape).copy()
            reward[np.arange(len(reward)), batch['labels']] += .5
            assert np.array_equal(probabilities, law['probabilities'])
            measured = float(np.max(np.abs(law['reward_atoms']-reward)))
            assert measured <= 1/1020+1e-12
            assert abs(metrics['root_ce_eta4']+loss) <= 1/1020+1e-12
            assert abs(evaluation.root_ce(probabilities, reward)+loss) < 1e-12
            np.savez(output/(name+'.npz'), continuous_rewards=reward, outputs=cache['outputs'], **law)
            rows.append({'model': name, 'parameter_file_sha256': study.sha(path),
                         'continuous_root_ce': -loss, 'physical_root_ce': metrics['root_ce_eta4'],
                         'maximum_atom_difference': measured, 'actual_work': cache['charged_work'],
                         'qvi_tick_examples': cache['qvi_tick_examples'], 'actual_pngs': len(probabilities)})
    continuous_gain = rows[1]['continuous_root_ce']-rows[0]['continuous_root_ce']
    physical_gain = rows[1]['physical_root_ce']-rows[0]['physical_root_ce']
    assert physical_gain >= continuous_gain-1/510-1e-12
    return {'models': rows, 'continuous_gain': continuous_gain, 'physical_gain': physical_gain,
            'guaranteed_lower_bound_in_real_profile': continuous_gain-1/510,
            'synthetic_only': True, 'new_parameter_updates': 0, 'physical_pngs': 6}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--fixture', type=Path, required=True)
    parser.add_argument('--projected-results', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    sources = {name: hashlib.sha256((ROOT/name).read_bytes()).hexdigest()
               for name in ('verify_codec_transfer.py', 'PROTOCOL.json', 'THEORY_ZH.md')}
    try:
        exact = exact_cells()
        (args.output/'exact_extrema.json').write_text(json.dumps(exact.pop('fraction_extrema'), indent=2)+'\n')
        recursive = recursive_examples()
        (args.output/'recursive_example.json').write_text(json.dumps(recursive, indent=2)+'\n')
        models = model_examples(args.fixture, args.projected_results, args.output)
        result = {'schema': 'hepta.codec-risk-transfer.qualification.v1', 'status': 'passed',
                  'exact_scalar': exact, 'recursive_root_difference': recursive['bounded_perturbation_after']-recursive['before'],
                  'original_synthetic_models': models, 'benchmark_rows_read': 0,
                  'source_sha256': sources, 'model_source_sha256': study.source_identity(),
                  'wall_seconds': time.perf_counter()-started,
                  'full_ieee_proof_claim': False, 'benchmark_performance_claim': False}
    except Exception as error:
        result = {'schema': 'hepta.codec-risk-transfer.qualification.v1', 'status': 'failed',
                  'error': repr(error), 'traceback': traceback.format_exc(),
                  'source_sha256': sources, 'wall_seconds': time.perf_counter()-started}
        (args.output/'qualification.json').write_text(json.dumps(result, indent=2)+'\n')
        raise
    (args.output/'qualification.json').write_text(json.dumps(result, indent=2, allow_nan=False)+'\n')
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
