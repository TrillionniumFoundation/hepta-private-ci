"""Matched, single-thread float64 readout experiment. No encoder timing."""
from pathlib import Path
from hashlib import sha256
from statistics import median
from random import Random
import json
import lzma
import sys
import time
import numpy as np
from threadpoolctl import threadpool_info, threadpool_limits


def norm2(a):
    return float(np.sum(a*a))


def fit(x, y, reg, method):
    mx = x.mean(axis=0)
    my = y.mean(axis=0)
    u, v = x - mx, y - my
    right = u.T @ v
    scale = max(1e-300, norm2(right))
    # Shared objective 1/2(||U W - V||^2 + lambda ||W||^2).
    # The only nonlinear operation is external to fitting (argmax at evaluation).
    if method == 'dual':
        kernel = u @ u.T
        kernel.flat[::len(x)+1] += reg
        w = u.T @ np.linalg.solve(kernel, v)
        steps = 1
    else:
        w = np.zeros_like(right)
        g = -right
        steps = 0
        old = 0.0
        direction = None
        while steps < 256 and norm2(g) > scale * 1e-16:
            current = norm2(g)
            if method == 'gd' or direction is None:
                direction = -g
            else:
                direction = -g + (current / old) * direction
            # Exact line-search with directional forward response, followed
            # by a fresh residual and a full reverse VJP on the same objective.
            response = u @ direction
            alpha = -float(np.sum(direction * g)) / (norm2(response) + reg * norm2(direction))
            w += alpha * direction
            old = current
            g = u.T @ (u @ w - v) + reg * w
            steps += 1
    b = my - mx @ w
    residual = u.T @ (u @ w - v) + reg * w
    ratio = (norm2(residual) / scale)**0.5
    if not np.isfinite(ratio):
        raise ArithmeticError('nonfinite residual')
    return w, b, ratio, steps


def pinned(f, sha):
    b = f.read_bytes()
    assert sha256(b).hexdigest() == sha
    return b


def experiment(train_x, train_y, test_x, eval_y, lam, seed):
    names = ['dual', 'gd', 'cg']
    times = {name: [] for name in names}
    runs = {}
    rng = Random(seed)
    for index in range(-3, 31):
        order = names.copy()
        rng.shuffle(order)
        for method in order:
            start = time.perf_counter_ns()
            w, b, rel, n = fit(train_x, train_y, lam, method)
            elapsed = time.perf_counter_ns() - start
            if index < 0:
                continue
            times[method].append(elapsed)
            if method in runs:
                prior = runs[method]
                assert np.array_equal(prior[0], w) and np.array_equal(prior[1], b)
                assert (rel, n) == prior[2:]
            else:
                runs[method] = (w, b, rel, n)
    out = {}
    for method, (w, b, ratio, steps) in runs.items():
        pred = (test_x @ w + b).argmax(axis=1)
        obj = (norm2(train_x @ w + b - train_y) + lam * norm2(w)) * 0.5
        out[method] = {'steps': steps, 'residual': ratio, 'qualified': ratio <= 1e-8, 'objective': obj,
            'max_weight_difference_from_dual': float(np.abs(w - runs['dual'][0]).max()),
            'choices': pred.tolist(), 'agreement_with_public_passing_reference': int((pred == eval_y).sum()),
            'median_ns': median(times[method]), 'times_ns': times[method]}
    return out

def main(path):
    root = Path(__file__).resolve().parent.parent
    native = root / 'observed_action_stream'
    old = json.loads(lzma.decompress(pinned(native/'ID_JOIN_RESULT.json.xz',
        'd700443862d06e3f3de537806b428239450bf0f7588b62a5bc71ba0657e9d68e')))
    extended = json.loads(lzma.decompress(pinned(native/'LAST_RESULT.json.xz',
        '7315f1d095fd6005f3532f8d479896a2a679ef6227ab2469e5d28a70b03126d5')))
    dataset = json.loads(pinned(path, 'f2747bda8f716d4ad374aa83b16dbbefb97dfc6efb93cfc391a3faa6399b77c1'))
    parts = dataset['splits']
    inputs = parts['router_fit'] + parts['router_select']
    x = np.asarray([r['features_q24'] for r in inputs], dtype=np.float64) / (1 << 24)
    assert x.shape == (16, 3072)
    first = old['arms']['proposal']['training_rows']
    final = extended['extended']
    assert [r['episode']['episode_id'] for r in inputs[:8]] == [r['task'] for r in first] == [r['task'] for r in final]
    labels = [[r['admitted'] for r in first], [r['observed_positive'] for r in final]]
    y = [np.eye(4)[['ABCD'.index(a) for a in row]] for row in labels]
    ref = np.array(['ABCD'.index(a) for a in extended['decisions']['positive']])
    output = {'schema':'hepta.fixed-ridge-matched.v1','numpy':np.__version__,'python':sys.version,
              'new_model_calls':0, 'new_labels':0, 'conditions':[]}
    with threadpool_limits(limits=1, user_api='blas'):
        output['libraries'] = [{k:v for k,v in item.items() if k!='filepath'} for item in threadpool_info()]
        assert all(item['num_threads']==1 for item in output['libraries'] if item['user_api']=='blas')
        for j, target in enumerate(['proposal', 'observed_positive']):
            for width in [31, 3072]:
                for reg in [0.125, 2., 32.]:
                    features = x[:, :width].copy()
                    seed = 43792000 + len(output['conditions'])
                    runs = experiment(features[:8], y[j], features[8:], ref, reg, seed)
                    output['conditions'].append({'target':target,'width':width,'lambda':reg,
                        'seed':seed,'methods':runs})
    print(json.dumps(output, indent=2))


if __name__ == '__main__':
    main(Path(sys.argv[1]))
