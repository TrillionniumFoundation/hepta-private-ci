"""Predeclared attribution and clock tests with sealed complete candidates."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import time
import numpy as np
import scipy
from operators import ARMS, ORIGINAL_ARMS, OLD, PhysicalNetwork, Network32, initialize
from experiment import data, sources as parent_sources
from standardized_fp32_readout.run import fit_grid, normalize, predict

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SEEDS = (860201, 860203, 860209, 860213, 860221, 860239)
POPULATIONS = (860501, 860503)
CONDITIONS = ('id', 'amplitude', 'timing', 'distractor', 'half_step', 'quarter_step')
KEYS = ('input', 'bias', 'recurrent')

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def write(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False)+'\n')

def source_hashes():
    pins = parent_sources()
    for path in (HERE/'operators.py', HERE/'run_attribution.py', HERE/'PROTOCOL.md',
                 OLD/'standardized_fp32_readout/run.py', OLD/'generic_readout_controls/run.py',
                 OLD/'deployment_precision/backend.py'):
        pins[str(path.relative_to(ROOT))] = digest(path)
    return pins

def parameters(seed, dtype=np.float32):
    p = {k: v.astype(dtype) for k, v in initialize(seed).items()}
    p['readout'][:] = 0
    p['offset'][:] = 0
    return p

def versions():
    return {'python': platform.python_version(), 'numpy': np.__version__, 'scipy': scipy.__version__}

def threads():
    values = {k: os.environ.get(k) for k in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS',
                                           'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS')}
    if set(values.values()) != {'1'}:
        raise RuntimeError('all four numerical thread limits must be 1')
    return values

def qualify():
    x = np.random.default_rng(860099).uniform(-1, 1, (2, 12, 5)).astype(np.float32)
    p = parameters(860097)
    inherited, dense = [], []
    for arm, old in ORIGINAL_ARMS.items():
        actual = PhysicalNetwork(arm).forward(p, x)
        expected = Network32(old).forward(p, x)
        error = float(np.max(abs(actual['final_state']-expected['final_state'])))
        inherited.append({'arm': arm, 'max_state_error': error,
                          'bitwise_equal': bool(np.array_equal(actual['final_state'], expected['final_state']))})
        if error > 5e-6:
            raise ArithmeticError('parent backend mismatch')
    for arm in ARMS[:-1]:
        for dtype in (np.float32, np.float64):
            model = PhysicalNetwork(arm, dtype=dtype)
            actual = model.forward(parameters(860097, dtype), x.astype(dtype))
            expected = model.forward(parameters(860097, dtype), x.astype(dtype), dense=True)
            error = float(np.max(abs(actual['final_state']-expected['final_state'])))
            if error > (5e-6 if dtype == np.float32 else 1e-12):
                raise ArithmeticError('dense solver final-state mismatch')
            dense.append({'arm': arm, 'dtype': str(np.dtype(dtype)), 'max_state_error': error})
    finance, generic = PhysicalNetwork('hcsn'), PhysicalNetwork('generic_financial')
    if not np.array_equal(generic.features, finance.features) or not np.array_equal(generic.geo['force'], generic.geo['x']):
        raise AssertionError('missing factorial arm incorrectly constructed')
    return {'passed': True, 'inherited_backends': inherited, 'dense_final_states': dense,
            'qualification_uses_task_labels': False, 'dense_reference_shares_rates_and_feedback': True}

def fit(output):
    started, config = time.perf_counter(), threads()
    output.mkdir(parents=True, exist_ok=False)
    write(output/'SOURCE_SEAL.json', {'sha256': source_hashes(), 'threads': config,
          'versions': versions(), 'device': 'current_executor_cpu',
          'parent_commit': '951e6f06b6b5a0595a3714df7767426f8e71c546',
          'created_at_utc': datetime.now(timezone.utc).isoformat()})
    write(output/'QUALIFICATION.json', qualify())
    x, y = data(860301, 128)
    xv, yv = data(860401, 64)
    np.savez_compressed(output/'training_data.npz', x=x, y=y, xv=xv, yv=yv)
    x, xv = x.astype(np.float32), xv.astype(np.float32)
    candidates, diagnostics, rows, tables = {}, {}, [], {}
    for index, seed in enumerate(SEEDS):
        params = parameters(seed)
        for name in KEYS:
            candidates[f'{seed}__hidden__{name}'] = params[name]
        for arm in ARMS[index:]+ARMS[:index]:
            rowstart = time.perf_counter()
            t = time.perf_counter()
            model = PhysicalNetwork(arm)
            setup = time.perf_counter()-t
            for dt in (.025, .0125, .00625):
                tables[f'{arm}:{dt}'] = PhysicalNetwork(arm, dt).table_digest()
            t = time.perf_counter()
            train = model.forward(params, x)
            train_seconds = time.perf_counter()-t
            t = time.perf_counter()
            valid = model.forward(params, xv)
            validation_seconds = time.perf_counter()-t
            t = time.perf_counter()
            weights, center, scale, selection, arrays = fit_grid(train['features'], y, valid['features'], yv)
            fit_seconds = time.perf_counter()-t
            if weights is None:
                raise ArithmeticError('no finite predeclared head')
            key = f'{seed}_{arm}'
            for name, value in (('weights', weights), ('center', center), ('scale', scale)):
                candidates[f'{key}__{name}'] = value
            for name, value in arrays.items():
                diagnostics[f'{key}__{name}'] = value
            rows.append({'seed': seed, 'arm': arm, 'key': key, 'selection': selection,
                'fixed_force_parameters': model.fixed_force_parameters, 'hidden_optimizer_steps': 0,
                'hidden_scalars': 240, 'head_scalars': 25, 'normalization_scalars': 48,
                'stored_state_scalars': model.state_size*8, 'head_l2': float(np.linalg.norm(weights.astype(float))),
                'train_diagnostics': {k: v for k, v in train.items() if k not in ('features', 'final_state')},
                'setup_seconds': setup, 'train_feature_seconds': train_seconds,
                'validation_feature_seconds': validation_seconds, 'head_grid_seconds': fit_seconds,
                'whole_candidate_seconds': time.perf_counter()-rowstart})
            print(json.dumps({'phase': 'fit', 'seed': seed, 'arm': arm,
                              'val_mse': selection['actual_fp32_validation_mse']}), flush=True)
    np.savez_compressed(output/'candidates.npz', **candidates)
    np.savez_compressed(output/'fit_arrays.npz', **diagnostics)
    write(output/'FIT.json', {'rows': rows, 'wall_seconds_after_imports': time.perf_counter()-started,
                              'model_seeds': SEEDS, 'training_seed': 860301, 'validation_seed': 860401})
    names = ('candidates.npz', 'fit_arrays.npz', 'FIT.json', 'SOURCE_SEAL.json', 'training_data.npz', 'QUALIFICATION.json')
    write(output/'CANDIDATES_SEAL.json', {'sha256': {n: digest(output/n) for n in names},
          'created_at_utc': datetime.now(timezone.utc).isoformat(), 'candidate_count': len(rows),
          'evaluation_generated': False, 'population_seeds': POPULATIONS, 'table_sha256': tables})

def populations(seed):
    original, y = data(seed, 512)
    amplitude = original.copy()
    amplitude[:, :, (0, 2)] *= 1.5
    rng = np.random.default_rng(seed+1000000)
    timing = np.zeros_like(original)
    a = original[:, 0, 0]
    b = original[np.arange(len(y)), np.argmax(original[:, :, 3], axis=1), 2]
    query = original[:, -1, 4]
    first, second, ask = rng.integers(0, 5, len(y)), rng.integers(12, 25, len(y)), rng.integers(29, 36, len(y))
    for i in range(len(y)):
        timing[i, first[i]:first[i]+4, 0] = a[i]
        timing[i, first[i]:first[i]+4, 1] = 1.
        timing[i, second[i]:second[i]+4, 2] = b[i]
        timing[i, second[i]:second[i]+4, 3] = 1.
        timing[i, ask[i]:, 4] = query[i]
    noise = original.copy()
    noise[:, :, (0, 2)] += np.random.default_rng(seed+2000000).normal(0, .03, (len(y), 40, 2))
    return {'id': (original, y, .025), 'amplitude': (amplitude, 1.5*y, .025),
            'timing': (timing, y, .025), 'distractor': (noise, y, .025),
            'half_step': (np.repeat(original, 2, axis=1), y, .0125),
            'quarter_step': (np.repeat(original, 4, axis=1), y, .00625)}

def evaluate(output):
    started, config = time.perf_counter(), threads()
    seal = json.loads((output/'CANDIDATES_SEAL.json').read_text())
    for name, sha in seal['sha256'].items():
        if digest(output/name) != sha:
            raise ValueError('changed candidate evidence: '+name)
    source = json.loads((output/'SOURCE_SEAL.json').read_text())
    if source['sha256'] != source_hashes() or source['threads'] != config or source['versions'] != versions():
        raise ValueError('source, library version or thread contract changed')
    fit_rows = json.loads((output/'FIT.json').read_text())['rows']
    if {(r['seed'], r['arm']) for r in fit_rows} != {(s, a) for s in SEEDS for a in ARMS}:
        raise ValueError('candidate set incomplete')
    with (output/'EVALUATION_STARTED.json').open('x') as f:
        json.dump({'seal_sha256': digest(output/'CANDIDATES_SEAL.json'),
                   'created_at_utc': datetime.now(timezone.utc).isoformat()}, f)
    saved = np.load(output/'candidates.npz', allow_pickle=False)
    rows, artifacts, clock, generation_costs = [], {}, [], {}
    for pop_seed in POPULATIONS:
        t = time.perf_counter()
        datasets = populations(pop_seed)
        generation_costs[str(pop_seed)] = time.perf_counter()-t
        path = output/f'population_{pop_seed}.npz'
        np.savez_compressed(path, **{f'{k}__{n}': v[i] for k, v in datasets.items()
             for i, n in enumerate(('x', 'y')) if k not in ('half_step', 'quarter_step')})
        artifacts[path.name] = digest(path)
        for seed in SEEDS:
            predictions, features = [], []
            params = {k: saved[f'{seed}__hidden__{k}'] for k in KEYS}
            for condition in CONDITIONS:
                x, target, dt = datasets[condition]
                x32, condition_predictions = x.astype(np.float32), []
                for arm in ARMS:
                    key = f'{seed}_{arm}'
                    weights, center, scale = (saved[f'{key}__{n}'] for n in ('weights', 'center', 'scale'))
                    t = time.perf_counter()
                    model = PhysicalNetwork(arm, dt=dt)
                    if model.table_digest() != seal['table_sha256'][f'{arm}:{dt}']:
                        raise ValueError('fixed geometry table changed')
                    setup_seconds = time.perf_counter()-t
                    t = time.perf_counter()
                    result = model.forward(params, x32)
                    forward_seconds = time.perf_counter()-t
                    t = time.perf_counter()
                    prediction = predict(normalize(result['features'], center, scale), weights)
                    head_seconds = time.perf_counter()-t
                    if not np.isfinite(prediction).all():
                        raise ArithmeticError('nonfinite prediction')
                    error = prediction.astype(float)-target
                    rows.append({'seed': seed, 'population_seed': pop_seed, 'arm': arm, 'condition': condition,
                        'mse': float(np.mean(error**2)), 'zero_predictor_mse': float(np.mean(target**2)),
                        'dt': dt, 'episodes': len(target), 'dtype': str(prediction.dtype),
                        **{k: v for k, v in result.items() if k not in ('features', 'final_state')},
                        'setup_seconds': setup_seconds, 'forward_seconds': forward_seconds, 'head_seconds': head_seconds})
                    condition_predictions.append(prediction)
                    if condition == 'id':
                        features.append(result['features'])
                predictions.append(condition_predictions)
            predictions = np.asarray(predictions)
            for i, arm in enumerate(ARMS):
                d1 = float(np.sqrt(np.mean((predictions[4, i].astype(float)-predictions[0, i])**2)))
                d2 = float(np.sqrt(np.mean((predictions[5, i].astype(float)-predictions[4, i])**2)))
                clock.append({'seed': seed, 'population_seed': pop_seed, 'arm': arm,
                              'rms_coarse_half': d1, 'rms_half_quarter': d2, 'ratio': None if d1 == 0 else d2/d1})
            path = output/f'predictions_{pop_seed}_{seed}.npz'
            np.savez_compressed(path, predictions=predictions, id_features=np.asarray(features),
                                targets=np.asarray([datasets[c][1] for c in CONDITIONS]))
            artifacts[path.name] = digest(path)
            write(output/'PROGRESS.json', {'completed_rows': len(rows), 'last_population': pop_seed, 'last_seed': seed})
            print(json.dumps({'phase': 'evaluation', 'population': pop_seed, 'seed': seed, 'completed_rows': len(rows)}), flush=True)
    summary = [{'condition': c, 'arm': a, 'mean_mse': float(np.mean([r['mse'] for r in rows if r['condition'] == c and r['arm'] == a]))}
               for c in CONDITIONS for a in ARMS]
    write(output/'EVALUATION.json', {'rows': rows, 'summary': summary, 'clock_refinement': clock,
          'artifacts': artifacts, 'generation_seconds': generation_costs,
          'candidate_seal_sha256': digest(output/'CANDIDATES_SEAL.json'),
          'wall_seconds_after_imports': time.perf_counter()-started,
          'evaluation_used_for_selection': False, 'inference_count': len(rows)})

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('phase', choices=('fit', 'evaluate'))
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    try:
        (fit if args.phase == 'fit' else evaluate)(args.output)
    except Exception as error:
        if args.output.exists():
            write(args.output/f'FAILURE_{time.time_ns()}.json',
                  {'phase': args.phase, 'error': type(error).__name__, 'message': str(error)})
        raise

if __name__ == '__main__':
    main()
