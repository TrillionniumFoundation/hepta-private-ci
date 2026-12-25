"""Sealed multi-nuisance, multi-mesh recovery with fresh evaluation."""
import argparse
from datetime import datetime, timezone
from pathlib import Path
import time
import json

import numpy as np

import run_attribution as prior
from operators import ARMS, PhysicalNetwork
from robust_head import CONDITIONS, EVAL_CONDITIONS, views, fit_head
from clock_adapter import CanonicalClockNetwork


HERE = Path(__file__).resolve().parent
POPULATIONS = (860701, 860703)
DT = (.025, .0125, .00625, .003125)
OLD_CANDIDATE_HASH = 'e74efef58e73601f8ca6f4b683f33230547539faccff448070cf45a9f371c9ed'


def sources():
    result = prior.source_hashes()
    for name in ('robust_head.py', 'clock_adapter.py', 'run_robustness.py', 'ROBUSTNESS_PROTOCOL.md'):
        path = HERE/name
        result[str(path.relative_to(prior.ROOT))] = prior.digest(path)
    return result


def qualify():
    x = np.random.default_rng(860699).uniform(-1, 1, (3, 5, 5)).astype(np.float32)
    params = prior.parameters(860697)
    rows = []
    for arm in ARMS:
        model = CanonicalClockNetwork(arm)
        inputs = [model.canonicalize(np.repeat(x, n, axis=1), .025/n) for n in (1, 2, 4)]
        if not all(np.array_equal(inputs[0], value) for value in inputs):
            raise AssertionError('packetizations changed the internal input sequence')
        actual = [model.forward(params, np.repeat(x, n, axis=1), .025/n)['features'] for n in (1, 2, 4)]
        if not all(np.array_equal(actual[0], value) for value in actual):
            raise AssertionError('packetizations changed encoded features')
        rejected = []
        for interval in (.01, .003125, 0., float('nan')):
            try:
                model.canonicalize(x, interval)
            except ValueError:
                rejected.append(str(interval))
            else:
                raise AssertionError('unsupported external interval accepted')
        rows.append({'arm': arm, 'input_bitwise_equal': True, 'feature_bitwise_equal': True,
                     'rejected_intervals': rejected})
    sample = views(860695, 7)
    base, y, _ = sample['id']
    shifted, yt, _ = sample['timing']
    indices = np.arange(len(y))
    a = shifted[indices, shifted[:, :, 1].argmax(1), 0]
    b = shifted[indices, shifted[:, :, 3].argmax(1), 2]
    if not np.array_equal(yt, np.where(shifted[:, -1, 4] < 0, a, b)):
        raise AssertionError('timing target mismatch')
    if not np.array_equal(sample['half_step'][0], np.repeat(base, 2, axis=1)):
        raise AssertionError('half-step signal mismatch')
    return {'passed': True, 'uses_fresh_evaluation': False, 'canonical_clock': rows,
            'fixed_internal_model_only': True, 'internal_mesh_invariance_proved': False}


def save_views(output, label, datasets):
    arrays = {f'{c}__{name}': pair[i] for c, pair in datasets.items()
              for i, name in enumerate(('x', 'y')) if c in CONDITIONS[:4]}
    path = output/f'{label}.npz'
    np.savez_compressed(path, **arrays)
    return path.name, prior.digest(path)


def fit(output, original):
    start, config = time.perf_counter(), prior.threads()
    if prior.digest(original/'candidates.npz') != OLD_CANDIDATE_HASH:
        raise ValueError('original frozen hidden candidate hash mismatch')
    output.mkdir(parents=True, exist_ok=False)
    prior.write(output/'SOURCE_SEAL.json', {'sha256': sources(), 'threads': config,
                'versions': prior.versions(), 'created_at_utc': datetime.now(timezone.utc).isoformat(),
                'parent_candidate_sha256': OLD_CANDIDATE_HASH, 'device': 'current_executor_cpu'})
    prior.write(output/'QUALIFICATION.json', qualify())
    t = time.perf_counter()
    train, valid = views(860601, 256), views(860603, 128)
    generation = time.perf_counter()-t
    save_views(output, 'training_data', train)
    save_views(output, 'validation_data', valid)
    yt = np.asarray([train[c][1] for c in CONDITIONS])
    yv = np.asarray([valid[c][1] for c in CONDITIONS])
    old = np.load(original/'candidates.npz', allow_pickle=False)
    candidates, arrays, rows, tables = {}, {}, [], {}
    for index, seed in enumerate(prior.SEEDS):
        params = {k: old[f'{seed}__hidden__{k}'] for k in prior.KEYS}
        for k, value in params.items():
            candidates[f'{seed}__hidden__{k}'] = value
        for arm in ARMS[index:]+ARMS[:index]:
            row_start = time.perf_counter()
            ft, fv, costs, diagnostic = [], [], [], []
            for dt in DT:
                tables[f'{arm}:{dt}'] = PhysicalNetwork(arm, dt).table_digest()
            for condition in CONDITIONS:
                dt = train[condition][2]
                t = time.perf_counter()
                model = PhysicalNetwork(arm, dt)
                setup_seconds = time.perf_counter()-t
                t = time.perf_counter()
                tr = model.forward(params, train[condition][0].astype(np.float32))
                train_seconds = time.perf_counter()-t
                t = time.perf_counter()
                va = model.forward(params, valid[condition][0].astype(np.float32))
                validation_seconds = time.perf_counter()-t
                ft.append(tr['features'])
                fv.append(va['features'])
                costs.append({'condition': condition, 'setup_seconds': setup_seconds,
                              'train_seconds': train_seconds, 'validation_seconds': validation_seconds})
                diagnostic.append({'condition': condition, **{k: v for k, v in tr.items()
                                   if k not in ('features', 'final_state')}})
            t = time.perf_counter()
            ft, fv = np.asarray(ft), np.asarray(fv)
            head = fit_head(ft, yt, fv, yv)
            head_seconds = time.perf_counter()-t
            key = f'{seed}_{arm}'
            for name in ('weights', 'center', 'scale'):
                candidates[f'{key}__{name}'] = head.pop(name)
            arrays[f'{key}__train_features'], arrays[f'{key}__validation_features'] = ft, fv
            for name in ('grid_weights', 'grid_validation_predictions'):
                arrays[f'{key}__{name}'] = head.pop(name)
            rows.append({'seed': seed, 'arm': arm, **head, 'feature_costs': costs,
                         'training_diagnostics': diagnostic, 'head_seconds': head_seconds,
                         'whole_candidate_seconds': time.perf_counter()-row_start,
                         'hidden_optimizer_steps': 0, 'hidden_scalars': 240, 'head_scalars': 25,
                         'normalization_scalars': 48})
            print(json.dumps({'phase': 'fit', 'seed': seed, 'arm': arm,
                              'worst_validation_nmse': head['grid'][head['selected_index']]['worst_validation_nmse']}), flush=True)
    np.savez_compressed(output/'candidates.npz', **candidates)
    np.savez_compressed(output/'fit_arrays.npz', **arrays, train_targets=yt, validation_targets=yv)
    prior.write(output/'FIT.json', {'rows': rows, 'generation_seconds': generation,
                'wall_seconds_after_imports': time.perf_counter()-start, 'latent_train_count': 256,
                'latent_validation_count': 128, 'training_trajectories': 1536,
                'validation_trajectories': 768, 'label_views_independent': False})
    names = ('SOURCE_SEAL.json', 'QUALIFICATION.json', 'training_data.npz', 'validation_data.npz',
             'candidates.npz', 'fit_arrays.npz', 'FIT.json')
    prior.write(output/'CANDIDATES_SEAL.json', {'sha256': {n: prior.digest(output/n) for n in names},
                'table_sha256': tables, 'candidate_count': len(rows), 'population_seeds': POPULATIONS,
                'created_at_utc': datetime.now(timezone.utc).isoformat(), 'evaluation_generated': False})


def evaluate(output):
    start, config = time.perf_counter(), prior.threads()
    seal = json.loads((output/'CANDIDATES_SEAL.json').read_text())
    for name, sha in seal['sha256'].items():
        if prior.digest(output/name) != sha:
            raise ValueError('changed frozen candidate evidence: '+name)
    source = json.loads((output/'SOURCE_SEAL.json').read_text())
    if source['sha256'] != sources() or source['versions'] != prior.versions() or source['threads'] != config:
        raise ValueError('source, version or thread contract changed')
    fitted = json.loads((output/'FIT.json').read_text())['rows']
    if len(fitted) != 54 or {(r['seed'], r['arm']) for r in fitted} != {
            (seed, arm) for seed in prior.SEEDS for arm in ARMS}:
        raise ValueError('frozen candidate coverage mismatch')
    with (output/'EVALUATION_STARTED.json').open('x') as stream:
        json.dump({'created_at_utc': datetime.now(timezone.utc).isoformat(),
                   'candidate_seal_sha256': prior.digest(output/'CANDIDATES_SEAL.json')}, stream)
    candidates = np.load(output/'candidates.npz', allow_pickle=False)
    rows, clocks, artifacts, generation = [], [], {}, {}
    for pop_seed in POPULATIONS:
        t = time.perf_counter()
        datasets = views(pop_seed, 512, include_eighth=True)
        generation[str(pop_seed)] = time.perf_counter()-t
        name, sha = save_views(output, f'population_{pop_seed}', datasets)
        artifacts[name] = sha
        for seed in prior.SEEDS:
            params = {k: candidates[f'{seed}__hidden__{k}'] for k in prior.KEYS}
            predictions, id_features = [], []
            for condition in EVAL_CONDITIONS:
                x, target, dt = datasets[condition]
                x = x.astype(np.float32)
                condition_predictions = []
                for arm in ARMS:
                    t = time.perf_counter()
                    model = PhysicalNetwork(arm, dt)
                    if model.table_digest() != seal['table_sha256'][f'{arm}:{dt}']:
                        raise ValueError('changed fixed geometry')
                    setup_seconds = time.perf_counter()-t
                    t = time.perf_counter()
                    result = model.forward(params, x)
                    forward_seconds = time.perf_counter()-t
                    key = f'{seed}_{arm}'
                    w, center, scale = (candidates[f'{key}__{n}'] for n in ('weights', 'center', 'scale'))
                    t = time.perf_counter()
                    predicted = prior.predict(prior.normalize(result['features'], center, scale), w)
                    head_seconds = time.perf_counter()-t
                    if not np.isfinite(predicted).all():
                        raise ArithmeticError('nonfinite FP32 prediction')
                    mse = float(np.mean((predicted.astype(float)-target)**2))
                    zero_mse = float(np.mean(target**2))
                    rows.append({'seed': seed, 'population_seed': pop_seed, 'arm': arm,
                                 'condition': condition, 'dt': dt, 'episodes': 512, 'mse': mse,
                                 'zero_predictor_mse': zero_mse, 'nmse': mse/zero_mse,
                                 'setup_seconds': setup_seconds, 'forward_seconds': forward_seconds,
                                 'head_seconds': head_seconds, **{k: v for k, v in result.items()
                                 if k not in ('features', 'final_state')}})
                    condition_predictions.append(predicted)
                    if condition == 'id':
                        id_features.append(result['features'])
                predictions.append(condition_predictions)
            predictions = np.asarray(predictions)
            for i, arm in enumerate(ARMS):
                for left, right in ((0, 4), (4, 5), (5, 6)):
                    clocks.append({'seed': seed, 'population_seed': pop_seed, 'arm': arm,
                                   'from': EVAL_CONDITIONS[left], 'to': EVAL_CONDITIONS[right],
                                   'output_rms_difference': float(np.sqrt(np.mean(
                                       (predictions[left, i].astype(float)-predictions[right, i])**2)))})
            path = output/f'predictions_{pop_seed}_{seed}.npz'
            np.savez_compressed(path, predictions=predictions, id_features=np.asarray(id_features),
                                targets=np.asarray([datasets[c][1] for c in EVAL_CONDITIONS]))
            artifacts[path.name] = prior.digest(path)
            prior.write(output/'PROGRESS.json', {'completed_rows': len(rows), 'last_seed': seed,
                                                'last_population': pop_seed})
            print(json.dumps({'phase': 'evaluation', 'population': pop_seed, 'seed': seed,
                              'completed_rows': len(rows)}), flush=True)
    summary = [{'condition': c, 'arm': a, 'mean_mse': float(np.mean([r['mse'] for r in rows
                if r['condition'] == c and r['arm'] == a])), 'mean_nmse': float(np.mean([r['nmse'] for r in rows
                if r['condition'] == c and r['arm'] == a]))} for c in EVAL_CONDITIONS for a in ARMS]
    prior.write(output/'EVALUATION.json', {'rows': rows, 'summary': summary, 'clock_refinement': clocks,
                'artifacts': artifacts, 'generation_seconds': generation,
                'wall_seconds_after_imports': time.perf_counter()-start,
                'candidate_seal_sha256': prior.digest(output/'CANDIDATES_SEAL.json'),
                'evaluation_used_for_selection': False, 'inference_count': len(rows)})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('phase', choices=('fit', 'evaluate'))
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--original', type=Path)
    args = parser.parse_args()
    try:
        if args.phase == 'fit':
            if args.original is None:
                raise ValueError('--original sealed attribution results required')
            fit(args.output, args.original)
        else:
            evaluate(args.output)
    except Exception as error:
        if args.output.exists():
            prior.write(args.output/f'FAILURE_{time.time_ns()}.json',
                        {'phase': args.phase, 'error': type(error).__name__, 'message': str(error)})
        raise


if __name__ == '__main__':
    main()
