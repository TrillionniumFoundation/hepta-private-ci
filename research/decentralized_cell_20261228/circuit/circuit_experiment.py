#!/usr/bin/env python3
"""Synthetic typed Cell circuits. NumPy only; no network, downloads, or model API."""
import argparse
import csv
import hashlib
import json
import math
import platform
from pathlib import Path
import time

import numpy as np

DOMAINS, DX, DQ, DM, DY = 4, 4, 6, 4, 2
RIDGE = 0.01
SUCCESS_RMSE = 0.25
HEADER_BYTES, FLOAT_BYTES = 64, 4
TEMPERATURES = (0.125, 0.25, 0.5, 1.0, 2.0)


def affine(x):
    return np.column_stack((x, np.ones(len(x))))


def fit(x, y, ridge):
    """Mean-loss ridge: exact duplicate data do not change the objective."""
    z = affine(x)
    s = z.T @ z / len(z) + ridge * np.eye(z.shape[1])
    t = z.T @ y / len(z)
    return np.linalg.solve(s, t)


def mse(pred, target):
    return float(np.mean((pred - target) ** 2))


def softmax(scores, temperature):
    z = scores / temperature
    z -= z.max(axis=1, keepdims=True)
    e = np.exp(z)
    return e / e.sum(axis=1, keepdims=True)


def make_world(rng):
    a = rng.normal(size=(DOMAINS, DX, DM)) / np.sqrt(DX)
    b = rng.normal(size=(DOMAINS, DM, DY)) / np.sqrt(DM)
    c = rng.normal(scale=0.4, size=(DOMAINS, DM))
    d = rng.normal(scale=0.4, size=(DOMAINS, DY))
    return a, b, c, d


def sample(rng, world, n):
    domain = rng.integers(DOMAINS, size=n)
    x = rng.normal(size=(n, DX))
    cue = rng.normal(scale=1.25, size=(n, DQ))
    cue[np.arange(n), domain] += 2.5
    a, b, c, d = world
    clean_mid = np.einsum('ni,nij->nj', x, a[domain]) + c[domain]
    target = np.einsum('ni,nij->nj', clean_mid, b[domain]) + d[domain]
    # Training traces contain intermediate execution variation and observation noise.
    trace_mid = clean_mid + rng.normal(scale=0.05, size=clean_mid.shape)
    trace_out = (np.einsum('ni,nij->nj', trace_mid, b[domain]) + d[domain]
                 + rng.normal(scale=0.05, size=target.shape))
    return dict(domain=domain, x=x, cue=cue, mid=trace_mid,
                observed=trace_out, target=target)


def train_cells(data):
    cells = []
    for domain in range(DOMAINS):
        take = data['domain'] == domain
        cells.append((fit(data['x'][take], data['mid'][take], RIDGE),
                      fit(data['mid'][take], data['observed'][take], RIDGE)))
    return cells


def execute_paths(cells, x, routes):
    """Only the selected typed stage-1 -> stage-2 path executes per example."""
    result = np.empty((len(x), DY))
    calls = 0
    for domain in range(DOMAINS):
        take = routes == domain
        if np.any(take):
            first, second = cells[domain]
            mid = affine(x[take]) @ first
            result[take] = affine(mid) @ second
            calls += 2 * int(take.sum())
    assert calls == 2 * len(x)
    return result, calls


def execute_dense(cells, x):
    results = []
    calls = 0
    for domain in range(DOMAINS):
        pred, count = execute_paths(cells, x, np.full(len(x), domain))
        results.append(pred)
        calls += count
    return np.stack(results, axis=1), calls


def single_features(data, family):
    x, cue = data['x'], data['cue']
    if family == 'linear':
        return x
    if family == 'context':
        return np.column_stack((x, cue))
    if family == 'interaction':
        cross = (x[:, :, None] * cue[:, None, :]).reshape(len(x), -1)
        return np.column_stack((x, cue, cross))
    raise ValueError(family)


def train_best_single(train, validation):
    candidates = []
    for family in ('linear', 'context', 'interaction'):
        for ridge in (0.001, 0.01, 0.1, 1.0):
            w = fit(single_features(train, family), train['observed'], ridge)
            val = affine(single_features(validation, family)) @ w
            candidates.append((mse(val, validation['target']), family, ridge, w))
    for domain in range(DOMAINS):
        take = train['domain'] == domain
        w = fit(train['x'][take], train['observed'][take], RIDGE)
        val = affine(validation['x']) @ w
        candidates.append((mse(val, validation['target']),
                           f'domain_{domain}', RIDGE, w))
    return min(candidates, key=lambda entry: entry[0])


def row(seed, method, pred, target, base_mse, calls, n, router_macs=0,
        router_comparisons=0, router_exp=0, cell_macs=0, bytes_per=0,
        active_budget=None, registered_cells=8, feature_multiplies=0,
        router_other_ops=0, random_draws=0, extras=None):
    error = mse(pred, target)
    assert np.isfinite(error)
    entry = dict(seed=seed, method=method, mse=error, rmse=math.sqrt(error),
                 normalized_skill=1 - error / base_mse,
                 success_rate=float(np.mean(np.sqrt(np.mean((pred-target)**2, axis=1))
                                            <= SUCCESS_RMSE)),
                 cell_calls_per_example=calls / n, router_macs_per_example=router_macs,
                 router_comparisons_per_example=router_comparisons,
                 router_exp_per_example=router_exp, cell_macs_per_example=cell_macs,
                 modeled_bytes_per_example=bytes_per, active_cell_budget=active_budget,
                 registered_cells=registered_cells,
                 feature_multiplications_per_example=feature_multiplies,
                 router_other_scalar_ops_per_example=router_other_ops,
                 random_draws_per_example=random_draws)
    if extras:
        entry.update(extras)
    return entry


def run_seed(seed, ntrain, nval, ntest):
    streams = np.random.SeedSequence(seed).spawn(6)
    world = make_world(np.random.default_rng(streams[0]))
    train = sample(np.random.default_rng(streams[1]), world, ntrain)
    val = sample(np.random.default_rng(streams[2]), world, nval)
    test = sample(np.random.default_rng(streams[3]), world, ntest)
    rng = np.random.default_rng(streams[4])
    cells = train_cells(train)
    router = fit(train['cue'], np.eye(DOMAINS)[train['domain']], RIDGE)
    val_scores = affine(val['cue']) @ router
    val_dense, validation_calls = execute_dense(cells, val['x'])
    temps = [(mse(np.einsum('nd,ndy->ny', softmax(val_scores, t), val_dense),
                  val['target']), t) for t in TEMPERATURES]
    temp_loss, temperature = min(temps)
    path_val = [mse(val_dense[:, d], val['target']) for d in range(DOMAINS)]
    best_path = int(np.argmin(path_val))
    single_loss, family, ridge, single = train_best_single(train, val)
    test_scores = affine(test['cue']) @ router
    target, x = test['target'], test['x']
    base_mse = mse(np.broadcast_to(train['observed'].mean(axis=0), target.shape), target)
    route = np.argmax(test_scores, axis=1)
    path_macs = (DX + 1) * DM + (DM + 1) * DY
    path_bytes = 4 * HEADER_BYTES + FLOAT_BYTES * (DX + 2 * DM + DY)
    common = dict(seed=seed, target=target, base_mse=base_mse, n=ntest)
    rows = []
    pred, count = execute_paths(cells, x, route)
    sparse_pred = pred.copy()
    rows.append(row(method='learned_top2_path', pred=pred, calls=count,
                    router_macs=DOMAINS*(DQ+1), router_comparisons=DOMAINS-1,
                    cell_macs=path_macs, bytes_per=path_bytes, active_budget=2, **common))
    random_routes = rng.integers(DOMAINS, size=ntest)
    pred, count = execute_paths(cells, x, random_routes)
    rows.append(row(method='random_top2_path', pred=pred, calls=count, random_draws=1,
                    cell_macs=path_macs, bytes_per=path_bytes, active_budget=2, **common))
    pred, count = execute_paths(cells, x, np.full(ntest, best_path))
    rows.append(row(method='best_fixed_top2_path', pred=pred, calls=count,
                    cell_macs=path_macs, bytes_per=path_bytes, active_budget=2, **common))
    dense, count = execute_dense(cells, x)
    probabilities = softmax(test_scores, temperature)
    pred = np.einsum('nd,ndy->ny', probabilities, dense)
    rows.append(row(method='dense_all8_soft_mixture', pred=pred, calls=count,
                    router_macs=DOMAINS*(DQ+1)+DOMAINS*DY,
                    router_exp=DOMAINS, router_comparisons=DOMAINS-1,
                    router_other_ops=4*DOMAINS-1,
                    cell_macs=DOMAINS*path_macs, bytes_per=DOMAINS*path_bytes,
                    active_budget=8, **common))
    sf = x if family.startswith('domain_') else single_features(test, family)
    pred = affine(sf) @ single
    input_dim = DX if family.startswith('domain_') or family == 'linear' else DX+DQ
    rows.append(row(method='best_single_cell', pred=pred, calls=ntest,
                    cell_macs=single.shape[0]*DY,
                    bytes_per=2*HEADER_BYTES+FLOAT_BYTES*(input_dim+DY),
                    active_budget=1, registered_cells=1,
                    feature_multiplies=DX*DQ if family == 'interaction' else 0, **common))
    # Growing distinct skills: nested random domain subsets, fixed two-call budget.
    growth = []
    order = rng.permutation(DOMAINS)
    for npaths in range(1, DOMAINS+1):
        available = order[:npaths]
        selected = available[np.argmax(test_scores[:, available], axis=1)]
        pred, count = execute_paths(cells, x, selected)
        growth.append(row(method=f'diverse_paths_{npaths}', pred=pred, calls=count,
                          router_macs=npaths*(DQ+1), router_comparisons=npaths-1,
                          cell_macs=path_macs, bytes_per=path_bytes, active_budget=2,
                          registered_cells=2*npaths, **common))
    # More registered replicas do not add capabilities; naive routing costs increase.
    for replicas in (1, 2, 4):
        expanded = affine(test['cue']) @ np.tile(router, (1, replicas))
        selected = np.argmax(expanded, axis=1) % DOMAINS
        pred, count = execute_paths(cells, x, selected)
        assert np.array_equal(pred, sparse_pred)
        growth.append(row(method=f'redundant_cell_copies_{replicas}', pred=pred,
                          calls=count, router_macs=DOMAINS*replicas*(DQ+1),
                          router_comparisons=DOMAINS*replicas-1,
                          cell_macs=path_macs, bytes_per=path_bytes, active_budget=2,
                          registered_cells=2*DOMAINS*replicas, **common))
    duplicate_results = []
    for copies in (1, 2, 4):
        duplicated = {key: np.tile(value, (copies, 1)) if value.ndim == 2
                      else np.tile(value, copies) for key, value in train.items()}
        duplicate_cells = train_cells(duplicated)
        duplicate_router = fit(duplicated['cue'], np.eye(DOMAINS)[duplicated['domain']], RIDGE)
        duplicate_routes = np.argmax(affine(test['cue']) @ duplicate_router, axis=1)
        pred, count = execute_paths(duplicate_cells, x, duplicate_routes)
        max_change = float(np.max(np.abs(pred-sparse_pred)))
        assert max_change < 1e-9
        duplicate_results.append(dict(seed=seed, copies=copies,
            presented_trace_count=ntrain*copies, unique_trace_count=ntrain,
            mse=mse(pred,target), max_prediction_change=max_change,
            training_observation_multiplier=copies))
    metadata = dict(seed=seed, temperature=temperature, validation_dense_mse=temp_loss,
                    best_fixed_path=best_path, best_single_family=family,
                    best_single_ridge=ridge, best_single_validation_mse=single_loss,
                    router_test_accuracy=float(np.mean(route==test['domain'])),
                    validation_cell_calls=validation_calls,
                    single_validation_candidate_predictions=16*nval,
                    cell_parameter_count=sum(a.size+b.size for a,b in cells),
                    router_parameter_count=router.size, single_parameter_count=single.size,
                    skill_growth_domain_order=order.tolist())
    return rows, growth, duplicate_results, metadata


def summarize(rows):
    result = {}
    metrics = ['mse','rmse','normalized_skill','success_rate','cell_calls_per_example',
               'router_macs_per_example','cell_macs_per_example','modeled_bytes_per_example',
               'feature_multiplications_per_example','router_other_scalar_ops_per_example']
    for method in sorted({r['method'] for r in rows}):
        group = [r for r in rows if r['method'] == method]
        result[method] = {}
        for metric in metrics:
            x = np.array([r[metric] for r in group])
            # Default experiment has 10 seeds; normal CI otherwise, explicitly tagged.
            quantile = 2.262157 if len(x)==10 else 1.96
            radius = quantile * x.std(ddof=1) / math.sqrt(len(x)) if len(x)>1 else 0
            result[method][metric] = dict(mean=float(x.mean()),
                ci95_low=float(x.mean()-radius), ci95_high=float(x.mean()+radius))
    return result


def paired_differences(rows):
    groups = {(r['seed'], r['method']): r for r in rows}
    comparisons = {}
    seeds = sorted({r['seed'] for r in rows})
    for control in ('random_top2_path','best_fixed_top2_path','best_single_cell',
                    'dense_all8_soft_mixture'):
        delta = np.array([groups[(seed,'learned_top2_path')]['mse'] -
                          groups[(seed,control)]['mse'] for seed in seeds])
        quantile = 2.262157 if len(seeds)==10 else 1.96
        radius = quantile * delta.std(ddof=1) / math.sqrt(len(seeds))
        comparisons['learned_top2_path_minus_'+control] = dict(
            mean=float(delta.mean()), ci95_low=float(delta.mean()-radius),
            ci95_high=float(delta.mean()+radius),
            seeds_learned_lower_mse=int((delta<0).sum()), total_seeds=len(seeds))
    return comparisons


def complement_counterexample():
    # Uniform, balanced independent bits: neither alone predicts their parity.
    bits = np.array([[0,0],[0,1],[1,0],[1,1]])
    y = np.logical_xor(bits[:,0], bits[:,1]).astype(float)
    outcomes = {}
    for name, columns in [('none',[]),('cell_a',[0]),('cell_b',[1]),('both',[0,1])]:
        prediction = np.empty(4)
        for i in range(4):
            matches = np.all(bits[:,columns]==bits[i,columns],axis=1)
            prediction[i] = y[matches].mean()
        outcomes[name] = dict(expected_mse=mse(prediction,y),
                             utility_over_none=0.25-mse(prediction,y))
    assert outcomes['cell_a']['utility_over_none'] == 0
    assert outcomes['cell_b']['utility_over_none'] == 0
    assert outcomes['both']['utility_over_none'] == 0.25
    return dict(kind='exact four-state synthetic expectation, not empirical generalization',
                distribution='independent balanced binary inputs', outcomes=outcomes,
                conclusion='positive-single-addition greedy selection stalls; a pair adds utility')


def write_csv(path, rows):
    with path.open('w', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', default='results')
    parser.add_argument('--seeds', type=int, default=10)
    parser.add_argument('--train', type=int, default=640)
    parser.add_argument('--validation', type=int, default=320)
    parser.add_argument('--test', type=int, default=2048)
    args = parser.parse_args()
    if args.seeds < 10:
        parser.error('at least 10 seeds required')
    started = time.perf_counter()
    rows, growth, duplicates, metadata = [], [], [], []
    for seed in range(args.seeds):
        a,b,c,d = run_seed(seed, args.train, args.validation, args.test)
        rows.extend(a); growth.extend(b); duplicates.extend(c); metadata.append(d)
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    write_csv(out/'methods.csv', rows)
    write_csv(out/'growth.csv', growth)
    write_csv(out/'duplicate_users.csv', duplicates)
    summary = dict(scope='synthetic typed affine workflow; no real network or foundation model',
        topology='supplied typed paths; operators and routing are learned, topology is not',
        source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        python_version=platform.python_version(),
        config=vars(args), method_summary=summarize(rows), growth_summary=summarize(growth),
        seed_metadata=metadata, complement_counterexample=complement_counterexample(),
        paired_mse_differences=paired_differences(rows),
        cost_model=dict(float_bytes=FLOAT_BYTES,frame_bytes=HEADER_BYTES,
            transport='coordinator mediated request and response per remote cell',
            count_kind='logical per-example calls, not vectorized Python function calls',
            router='local ridge class scores; MACs, comparisons and exponentials counted separately',
            dense='higher-budget reference (8 calls), not a fixed-budget sparse competitor',
            single='validation-selected end-to-end affine/bilinear model (1 call)',
            exclusions=['TLS/TCP overhead','retries','serialization time','device energy','random number generator implementation cost']),
        duplicate_user_max_prediction_change=max(r['max_prediction_change'] for r in duplicates),
        elapsed_seconds=time.perf_counter()-started, numpy_version=np.__version__,
        interval='seed-wise t(9) for 10 seeds; normal approximation for other seed counts')
    (out/'summary.json').write_text(json.dumps(summary,indent=2,sort_keys=True)+'\n')
    print(json.dumps({m:{k:v['mean'] for k,v in values.items()}
                      for m,values in summary['method_summary'].items()},indent=2))
    print('elapsed_seconds',summary['elapsed_seconds'])


if __name__ == '__main__':
    main()
