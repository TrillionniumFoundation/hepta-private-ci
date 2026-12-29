#!/usr/bin/env python3
"""Typed affine Cell composition from generated observable call trajectories."""
import argparse
import csv
from dataclasses import dataclass
import hashlib
import itertools
import json
import math
from pathlib import Path
import platform
import time

import numpy as np

COMPONENTS, INPUT, LATENT, OUTPUT, CONTEXT = 4, 4, 4, 2, 8
RIDGE, COST_RATE, TOTAL_ALPHA = 0.001, 0.0005, 0.05
STAKES = (0.25, 0.5, 0.9)
OBSERVED = tuple((i, j) for i in range(4) for j in (i, (i + 1) % 4))
UNSEEN = tuple(p for p in itertools.product(range(4), repeat=2) if p not in OBSERVED)
CONTROLS = ('observed_route', 'best_fixed', 'pooled_head', 'dense_compatible')


def augment(x):
    return np.column_stack((x, np.ones(len(x))))


def ridge(x, y, strength=RIDGE):
    z = augment(x)
    return np.linalg.solve(z.T @ z / len(x) + strength * np.eye(z.shape[1]),
                           z.T @ y / len(x))


def mse(pred, target):
    return float(np.mean((pred - target) ** 2))


def probability(score, temperature):
    z = score / temperature
    z -= z.max(axis=1, keepdims=True)
    e = np.exp(z)
    return e / e.sum(axis=1, keepdims=True)


@dataclass(frozen=True)
class Cell:
    identity: str
    input_type: str
    output_type: str
    weights: np.ndarray


def world(rng):
    first = rng.uniform(-1, 1, (4, INPUT, LATENT))
    second = rng.uniform(-1, 1, (4, LATENT, OUTPUT))
    first *= 0.8 / np.sum(np.abs(first), axis=1, keepdims=True)
    second *= 0.8 / np.sum(np.abs(second), axis=1, keepdims=True)
    return dict(first=first, second=second,
                first_bias=rng.uniform(-0.1, 0.1, (4, LATENT)),
                second_bias=rng.uniform(-0.1, 0.1, (4, OUTPUT)),
                rotation=np.linalg.qr(rng.normal(size=(CONTEXT, CONTEXT)))[0],
                opaque=rng.normal(size=(4, 4, CONTEXT)))


def sample(rng, environment, n, pairs, context_kind, noisy_calls=False):
    pair = np.asarray(pairs)[rng.integers(len(pairs), size=n)]
    left, right = pair[:, 0], pair[:, 1]
    x = rng.uniform(-1, 1, (n, INPUT))
    mid = np.einsum('ni,nij->nj', x, environment['first'][left])
    mid += environment['first_bias'][left]
    target = np.einsum('ni,nij->nj', mid, environment['second'][right])
    target += environment['second_bias'][right]
    if context_kind == 'factor_cues':
        cue = np.column_stack((np.eye(4)[left], np.eye(4)[right]))
        cue += rng.normal(scale=0.15, size=cue.shape)
        cue = cue @ environment['rotation']
    elif context_kind == 'opaque_pair_cues':
        cue = environment['opaque'][left, right] + rng.normal(scale=0.15, size=(n, CONTEXT))
    else:
        raise ValueError('unknown context kind')
    observed_mid = mid.copy()
    if noisy_calls:
        observed_mid += rng.uniform(-0.01, 0.01, mid.shape)
    observed_out = np.einsum('ni,nij->nj', observed_mid, environment['second'][right])
    observed_out += environment['second_bias'][right]
    if noisy_calls:
        observed_out += rng.uniform(-0.01, 0.01, observed_out.shape)
    return dict(x=x, context=cue, left=left, right=right, mid=observed_mid,
                output=observed_out, target=target)


def discover(train):
    """Fit observed calls and enumerate typed paths, without world parameters."""
    cells = {}
    for index in np.unique(train['left']):
        mask = train['left'] == index
        name = f'first:{index}'
        cells[name] = Cell(name, 'raw.v1', 'latent.v1',
                           ridge(train['x'][mask], train['mid'][mask]))
    for index in np.unique(train['right']):
        mask = train['right'] == index
        name = f'second:{index}'
        cells[name] = Cell(name, 'latent.v1', 'output.v1',
                           ridge(train['mid'][mask], train['output'][mask]))
    observed = sorted({(f'first:{i}', f'second:{j}')
                       for i, j in zip(train['left'], train['right'])})
    paths = sorted((a.identity, b.identity) for a in cells.values() for b in cells.values()
                   if a.input_type == 'raw.v1' and a.output_type == b.input_type
                   and b.output_type == 'output.v1')
    return cells, observed, paths


def execute(cells, paths, selected, x):
    result = np.empty((len(x), OUTPUT))
    calls = 0
    for index in np.unique(selected):
        take = selected == index
        a, b = paths[int(index)]
        result[take] = augment(augment(x[take]) @ cells[a].weights) @ cells[b].weights
        calls += 2 * int(take.sum())
    if calls != 2 * len(x):
        raise AssertionError('selected execution count mismatch')
    return np.clip(result, -1, 1)


def dense_paths(cells, paths, x):
    cache = {name: augment(x) @ c.weights for name, c in cells.items()
             if c.input_type == 'raw.v1'}
    return np.stack([np.clip(augment(cache[a]) @ cells[b].weights, -1, 1)
                     for a, b in paths], axis=1)


def features(data, name):
    if name == 'linear':
        return data['x']
    if name == 'context':
        return np.column_stack((data['x'], data['context']))
    if name == 'interaction':
        cross = (data['x'][:, :, None] * data['context'][:, None, :]).reshape(len(data['x']), -1)
        return np.column_stack((data['x'], data['context'], cross))
    raise ValueError(name)


def train_models(train, selection):
    cells, observed, paths = discover(train)
    if len(cells) != 8 or len(paths) != 16 or len(observed) != 8:
        raise ValueError('protocol requires all eight components and observed edges')
    left_router = ridge(train['context'], np.eye(4)[train['left']])
    right_router = ridge(train['context'], np.eye(4)[train['right']])
    labels = np.array([observed.index((f'first:{a}', f'second:{b}'))
                       for a, b in zip(train['left'], train['right'])])
    observed_router = ridge(train['context'], np.eye(len(observed))[labels])
    dense = dense_paths(cells, paths, selection['x'])
    ls = augment(selection['context']) @ left_router
    rs = augment(selection['context']) @ right_router
    temperatures = []
    for temperature in (0.1, 0.25, 0.5, 1.0, 2.0):
        weights = probability(ls, temperature)[:, :, None] * probability(rs, temperature)[:, None, :]
        pred = np.einsum('np,npy->ny', weights.reshape(len(ls), -1), dense)
        temperatures.append((mse(pred, selection['target']), temperature))
    temperature = min(temperatures)[1]
    fixed = min(paths, key=lambda pair: mse(dense[:, paths.index(pair)], selection['target']))
    pooled = []
    for family in ('linear', 'context', 'interaction'):
        for strength in (0.0001, 0.001, 0.01, 0.1):
            w = ridge(features(train, family), train['output'], strength)
            pred = np.clip(augment(features(selection, family)) @ w, -1, 1)
            pooled.append((mse(pred, selection['target']), family, strength, w))
    selected_pooled = min(pooled, key=lambda value: value[0])
    return dict(cells=cells, observed=observed, paths=paths, left_router=left_router,
                right_router=right_router, observed_router=observed_router,
                temperature=temperature, fixed=fixed, pooled=selected_pooled)


def predict(model, data):
    cells, paths, observed = model['cells'], model['paths'], model['observed']
    n = len(data['x'])
    left = augment(data['context']) @ model['left_router']
    right = augment(data['context']) @ model['right_router']
    pairs = [(f'first:{a}', f'second:{b}') for a, b in zip(left.argmax(axis=1), right.argmax(axis=1))]
    selected = np.array([paths.index(pair) for pair in pairs])
    result = {'composed_sparse': execute(cells, paths, selected, data['x'])}
    old_index = (augment(data['context']) @ model['observed_router']).argmax(axis=1)
    result['observed_route'] = execute(cells, observed, old_index, data['x'])
    result['best_fixed'] = execute(cells, [model['fixed']], np.zeros(n, dtype=int), data['x'])
    _, family, _, weight = model['pooled']
    result['pooled_head'] = np.clip(augment(features(data, family)) @ weight, -1, 1)
    dense = dense_paths(cells, paths, data['x'])
    prob = probability(left, model['temperature'])[:, :, None] * probability(right, model['temperature'])[:, None, :]
    result['dense_compatible'] = np.einsum('np,npy->ny', prob.reshape(n, -1), dense)
    actual = np.array([paths.index((f'first:{a}', f'second:{b}')) for a, b in zip(data['left'], data['right'])])
    result['actual_factor_oracle'] = execute(cells, paths, actual, data['x'])
    correct = np.array([pair == (f'first:{a}', f'second:{b}')
                        for pair, a, b in zip(pairs, data['left'], data['right'])])
    return result, float(correct.mean())


def costs(model):
    """Itemized numeric inference model; excludes Python lookup and allocation."""
    local = (INPUT + 1) * LATENT + (LATENT + 1) * OUTPUT
    router = 2 * (CONTEXT + 1) * COMPONENTS
    family, weight = model['pooled'][1], model['pooled'][3]
    products = INPUT * CONTEXT if family == 'interaction' else 0
    clipping = 2 * OUTPUT
    rows = {
        'composed_sparse': (2, local + router, 2 * (COMPONENTS - 1) + clipping, 0),
        'observed_route': (2, local + (CONTEXT + 1) * len(model['observed']),
                           len(model['observed']) - 1 + clipping, 0),
        'best_fixed': (2, local, clipping, 0),
        'pooled_head': (1, int(weight.size), products + clipping, 0),
        'dense_compatible': (4 + len(model['paths']),
                             4 * (INPUT + 1) * LATENT
                             + len(model['paths']) * (LATENT + 1) * OUTPUT
                             + router + len(model['paths']) * OUTPUT,
                             36 + len(model['paths']) + clipping * len(model['paths']),
                             2 * COMPONENTS),
        'actual_factor_oracle': (2, local, clipping, 0),
    }
    return {name: dict(cell_calls=call, affine_macs=macs, other_scalar_units=other,
                      scalar_units=macs + other, exp_count=exp,
                      declared_cost=COST_RATE * (call + (macs + other + exp) / 100))
            for name, (call, macs, other, exp) in rows.items()}


def qualify(predictions, target, cost, alpha):
    candidate = np.mean((predictions['composed_sparse'] - target) ** 2, axis=1) / 4
    bound = 1 + max(v['declared_cost'] for v in cost.values())
    evidence, gains, logweights = {}, {}, {}
    for control in CONTROLS:
        loss = np.mean((predictions[control] - target) ** 2, axis=1) / 4
        gain = (loss - candidate + cost[control]['declared_cost']
                - cost['composed_sparse']['declared_cost']) / bound
        if np.any(np.abs(gain) > 1 + 1e-14):
            raise AssertionError('gain outside predeclared bound')
        logs = np.cumsum(np.log1p(gain[:, None] * np.asarray(STAKES)[None, :]), axis=0)
        maxlog = logs.max(axis=1)
        mixed = maxlog + np.log(np.exp(logs - maxlog[:, None]).mean(axis=1))
        evidence[control] = mixed
        gains[control] = float(gain.mean())
        logweights[control] = float(mixed[-1])
    passed = np.logical_and.reduce([evidence[c] >= math.log(1 / alpha) for c in CONTROLS])
    hits = np.flatnonzero(passed)
    return dict(accepted=bool(len(hits)), first_all_crossing=int(hits[0] + 1) if len(hits) else None,
                samples=len(target), alpha=alpha, final_log_evidence=logweights,
                mean_normalized_gains=gains, bound=bound)


def combine(a, b):
    return {key: np.concatenate((a[key], b[key]), axis=0) for key in a}


def run_seed(seed, context_kind, args, alpha):
    streams = np.random.SeedSequence(seed).spawn(7)
    rng = [np.random.default_rng(s) for s in streams]
    environment = world(rng[0])
    train = sample(rng[1], environment, args.train, OBSERVED, context_kind, noisy_calls=True)
    selection = sample(rng[2], environment, args.selection, OBSERVED, context_kind)
    model = train_models(train, selection)
    cost = costs(model)
    qualification = sample(rng[3], environment, args.qualification,
                           OBSERVED + UNSEEN, context_kind)
    predictions, _ = predict(model, qualification)
    decision = qualify(predictions, qualification['target'], cost, alpha)
    rows = []
    for label, pairs, stream in [('seen', OBSERVED, rng[4]), ('unseen', UNSEEN, rng[5])]:
        data = sample(stream, environment, args.test, pairs, context_kind)
        predictions, route_accuracy = predict(model, data)
        for method, values in predictions.items():
            error = mse(values, data['target'])
            rows.append(dict(seed=seed, context=context_kind, split=label, method=method,
                             mse=error, net_loss=error / 4 + cost[method]['declared_cost'],
                             route_accuracy=route_accuracy if method == 'composed_sparse' else None,
                             **cost[method]))
    detail = dict(seed=seed, context=context_kind, observed_nodes=len(model['cells']),
                  observed_edges=len(model['observed']), compatible_paths=len(model['paths']),
                  new_paths=[list(p) for p in model['paths'] if p not in model['observed']],
                  fixed_path=list(model['fixed']), pooled_family=model['pooled'][1],
                  pooled_ridge=model['pooled'][2], dense_temperature=model['temperature'],
                  cell_parameters=sum(c.weights.size for c in model['cells'].values()),
                  factor_router_parameters=int(model['left_router'].size + model['right_router'].size),
                  observed_router_parameters=int(model['observed_router'].size),
                  pooled_parameters=int(model['pooled'][3].size), decision=decision)
    detail['qualification_seen_count'] = sum((int(a), int(b)) in OBSERVED
        for a, b in zip(qualification['left'], qualification['right']))
    return rows, detail


def run(args):
    started = time.perf_counter()
    contexts = ('factor_cues', 'opaque_pair_cues')
    alpha = TOTAL_ALPHA / (len(contexts) * args.seeds)
    rows, details = [], []
    for context in contexts:
        for seed in range(args.seeds):
            values, detail = run_seed(29122026 + seed, context, args, alpha)
            rows.extend(values)
            details.append(detail)
    summary = []
    for key in sorted({(r['context'], r['split'], r['method']) for r in rows}):
        group = [r for r in rows if (r['context'], r['split'], r['method']) == key]
        vals = np.array([r['mse'] for r in group])
        summary.append(dict(context=key[0], split=key[1], method=key[2], seeds=len(group),
                            mean_mse=float(vals.mean()), std_mse=float(vals.std(ddof=1)) if len(vals)>1 else 0,
                            mean_net_loss=float(np.mean([r['net_loss'] for r in group])),
                            mean_calls=float(np.mean([r['cell_calls'] for r in group]))))
    return dict(schema='hepta.typed-composition-study.v1', arguments=vars(args),
                source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                python=platform.python_version(), numpy=np.__version__,
                elapsed_seconds=time.perf_counter()-started, rows=rows, details=details,
                summary=summary, synthetic_only=True, new_external_teacher_requests=0,
                claimed_independent_users=0, topology_scope='typed two-hop compatibility closure',
                training_algorithm='fixed-feature mean-loss ridge', bp_steps=0,
                campaign_alpha=TOTAL_ALPHA, adopted_in_production=False,
                cost_scope='declared numeric inference model, not lifecycle profit',
                unmodeled_costs=['Python lookup/allocation', 'training amortization',
                                'teacher collection', 'evaluation', 'network', 'energy'])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seeds', type=int, default=24)
    parser.add_argument('--train', type=int, default=2048)
    parser.add_argument('--selection', type=int, default=512)
    parser.add_argument('--qualification', type=int, default=8192)
    parser.add_argument('--test', type=int, default=2048)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    if not 1 <= args.seeds <= 128 or not 32 <= args.train <= 65536 \
            or not 32 <= args.selection <= 16384 or not 32 <= args.test <= 16384 \
            or not 64 <= args.qualification <= 65536:
        parser.error('invalid bounded study sizes')
    output = Path(args.output)
    if output.exists():
        parser.error('refusing to overwrite an existing run')
    result = run(args)
    output.mkdir(parents=True)
    (output/'results.json').write_text(json.dumps(result, indent=2, allow_nan=False)+'\n')
    with (output/'metrics.csv').open('w', newline='') as file:
        writer = csv.DictWriter(file, fieldnames=list(result['rows'][0]))
        writer.writeheader()
        writer.writerows(result['rows'])
    print(json.dumps(dict(output=str(output), elapsed=result['elapsed_seconds'],
                         accepted=sum(d['decision']['accepted'] for d in result['details']),
                         candidates=len(result['details']), summary=result['summary']),indent=2))


if __name__ == '__main__':
    main()
