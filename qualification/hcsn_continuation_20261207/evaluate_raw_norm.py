"""Fresh, sealed all-cap evaluation; no fitting or post-test selection."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import sys
import time

import numpy as np
import scipy

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PRIOR = ROOT / 'qualification/hcsn_rollover_audit_20261206'
sys.path.insert(0, str(PRIOR))
from operators import ARMS, PhysicalNetwork
from robust_head import EVAL_CONDITIONS, views
from run_attribution import SEEDS, KEYS, predict, normalize

POPS = (870701, 870703)
LABELS = ('10', '100', '1000', '10000', 'unconstrained', 'prior_ridge')
DT = (.025, .0125, .00625, .003125)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + '\n')


def freeze_tables():
    arrays, digests = {}, {}
    expected = json.loads((PRIOR / 'robustness_results/CANDIDATES_SEAL.json').read_text())['table_sha256']
    for arm in ARMS:
        for dt in DT:
            model = PhysicalNetwork(arm, dt)
            key = f'{arm}:{dt}'
            digests[key] = model.table_digest()
            if digests[key] != expected[key]:
                raise AssertionError('source geometry changed: ' + key)
            for name, value in model.geo.items():
                arrays[key + '__geo__' + name] = value
            for name in ('features', 'alpha', 'threshold', 'gain'):
                if hasattr(model, name):
                    arrays[key + '__attr__' + name] = getattr(model, name)
    path = HERE / 'frozen_tables.npz'
    np.savez_compressed(path, **arrays)
    write(HERE / 'TABLES.json', {'sha256': sha(path), 'tables': digests})


def model_for(arm, dt, archive, manifest):
    model = PhysicalNetwork(arm, dt)
    prefix = f'{arm}:{dt}__'
    for key in archive.files:
        if not key.startswith(prefix):
            continue
        group, name = key[len(prefix):].split('__', 1)
        if group == 'geo':
            model.geo[name] = archive[key].copy()
        else:
            setattr(model, name, archive[key].copy())
    if model.table_digest() != manifest['tables'][f'{arm}:{dt}']:
        raise AssertionError('loaded geometry mismatch')
    return model


def evaluate(out):
    began = time.perf_counter()
    for name in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
        if os.environ.get(name) != '1':
            raise RuntimeError('launch with one numerical thread')
    artifacts = HERE / 'raw_norm_repair/artifacts'
    seal = json.loads((artifacts / 'CANDIDATES_SEAL.json').read_text())
    for name, expected in seal['sha256'].items():
        if sha(artifacts / name) != expected:
            raise AssertionError('changed frozen candidate evidence: ' + name)
    # The fitting source is pinned independently of the result-bundle hash map.
    protocol = json.loads((artifacts / 'PROTOCOL.json').read_text())
    if sha(HERE / 'raw_norm_repair/fit_raw_norm.py') != protocol['source_sha256']['fit_raw_norm.py']:
        raise AssertionError('changed fitting source')
    manifest = json.loads((HERE / 'TABLES.json').read_text())
    if sha(HERE / 'frozen_tables.npz') != manifest['sha256']:
        raise AssertionError('changed frozen geometry')
    tables = np.load(HERE / 'frozen_tables.npz', allow_pickle=False)
    paths = {label: artifacts / f'candidates_cap_{label}.npz' for label in LABELS[:-1]}
    paths['prior_ridge'] = PRIOR / 'robustness_results/candidates.npz'
    if sha(paths['prior_ridge']) != seal['parent_input_sha256']['candidates.npz']:
        raise AssertionError('changed prior-ridge comparator')
    bundles = {label: np.load(path, allow_pickle=False) for label, path in paths.items()}
    selected = json.loads((artifacts / 'SELECTION.json').read_text())
    if selected['selected_cap'] != 1000.:
        raise AssertionError('predeclared cap changed')
    out.mkdir(parents=True, exist_ok=False)
    write(out / 'START.json', {'population_seeds': POPS, 'selected_cap': 1000,
          'candidate_sha256': {k: sha(p) for k, p in paths.items()},
          'source_sha256': sha(Path(__file__)), 'protocol_sha256': sha(HERE / 'EVALUATION_PROTOCOL.md'),
          'tables_sha256': manifest['sha256'], 'candidate_seal_sha256': sha(artifacts / 'CANDIDATES_SEAL.json'),
          'versions': {'python': platform.python_version(), 'numpy': np.__version__, 'scipy': scipy.__version__},
          'device': 'CPU NumPy', 'new_fit_or_selection': False})
    rows, hashes = [], {}
    for pop in POPS:
        datasets = views(pop, 512, include_eighth=True)
        raw = {f'{c}__{k}': datasets[c][j] for c in EVAL_CONDITIONS[:4]
               for j, k in enumerate(('x', 'y'))}
        p = out / f'population_{pop}.npz'
        np.savez_compressed(p, **raw)
        hashes[p.name] = sha(p)
        for seed in SEEDS:
            params = {k: bundles['1000'][f'{seed}__hidden__{k}'] for k in KEYS}
            for bundle in bundles.values():
                if not all(np.array_equal(params[k], bundle[f'{seed}__hidden__{k}']) for k in KEYS):
                    raise AssertionError('unequal hidden parameters')
            all_features, all_predictions = [], []
            for condition in EVAL_CONDITIONS:
                x, target, dt = datasets[condition]
                per_features, per_predictions = [], []
                for arm in ARMS:
                    t = time.perf_counter()
                    model = model_for(arm, dt, tables, manifest)
                    setup = time.perf_counter() - t
                    t = time.perf_counter()
                    run = model.forward(params, x.astype(np.float32))
                    forward = time.perf_counter() - t
                    feature = run.pop('features')
                    run.pop('final_state')
                    per_features.append(feature)
                    predictions = []
                    for label, bundle in bundles.items():
                        key = f'{seed}_{arm}'
                        w, center, scale = (bundle[key + '__' + n] for n in ('weights', 'center', 'scale'))
                        t = time.perf_counter()
                        pred = predict(normalize(feature, center, scale), w)
                        head_seconds = time.perf_counter() - t
                        if not np.isfinite(pred).all():
                            raise ArithmeticError('nonfinite output')
                        norm = float(np.linalg.norm(w[:-1].astype(float) / scale))
                        if label not in ('unconstrained', 'prior_ridge') and norm > float(label):
                            raise AssertionError('serialized sensitivity exceeds cap')
                        mse = float(np.mean((pred.astype(float) - target) ** 2))
                        zero = float(np.mean(target ** 2))
                        rows.append({'population': pop, 'seed': seed, 'condition': condition, 'arm': arm,
                                     'cap': label, 'mse': mse, 'zero_mse': zero, 'nmse': mse / zero,
                                     'raw_norm': norm, 'head_seconds': head_seconds,
                                     'encoder_seconds': forward if label == '10' else 0.,
                                     'setup_seconds': setup if label == '10' else 0., **run})
                        predictions.append(pred)
                    per_predictions.append(predictions)
                all_features.append(per_features)
                all_predictions.append(per_predictions)
            p = out / f'predictions_{pop}_{seed}.npz'
            np.savez_compressed(p, features=np.asarray(all_features), predictions=np.asarray(all_predictions),
                                targets=np.asarray([datasets[c][1] for c in EVAL_CONDITIONS]))
            hashes[p.name] = sha(p)
            print(json.dumps({'population': pop, 'seed': seed, 'completed_rows': len(rows)}), flush=True)
    summary = []
    for condition in EVAL_CONDITIONS:
        for arm in ARMS:
            for label in LABELS:
                group = [r for r in rows if (r['condition'], r['arm'], r['cap']) == (condition, arm, label)]
                summary.append({'condition': condition, 'arm': arm, 'cap': label,
                                'mse': float(np.mean([r['mse'] for r in group])),
                                'nmse': float(np.mean([r['nmse'] for r in group]))})
    result = {'rows': rows, 'summary': summary, 'artifacts': hashes, 'selected_cap': 1000,
              'hidden_calls': 756, 'head_rows': len(rows), 'fit_performed': False,
              'evaluation_used_for_selection': False, 'seconds_after_imports': time.perf_counter() - began}
    write(out / 'EVALUATION.json', result)
    write(out / 'SUMMARY.json', {k: v for k, v in result.items() if k not in ('rows', 'artifacts')})


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('phase', choices=('freeze', 'evaluate'))
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    if args.phase == 'freeze':
        freeze_tables()
    elif args.output is None:
        parser.error('--output required')
    else:
        evaluate(args.output)
