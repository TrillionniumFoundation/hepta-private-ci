"""Prospective same-likelihood CUDA comparison; only synthetic public inputs."""

import time
ENTRY_TIME = time.perf_counter()
import hashlib
import json
import platform
from pathlib import Path

import numpy as np
import scipy
import torch

import reset_mixture as rm
IMPORT_SECONDS = time.perf_counter()-ENTRY_TIME

TOL = 1e-8
SEEDS = [65101, 65107, 65111]
COUNTS = [2048, 8192]
SUPPORT = np.array([0.25, 0.65, 1.3])
TRUTH = np.array([0.25, 0.5, 0.25])
METHODS = ['analytic_newton', 'mixture_em', 'autograd_lbfgs', 'autograd_adam']


def evaluate(a, w, hessian=False):
    p = a @ w
    if not bool(torch.isfinite(p).all()) or bool((p <= 0).any()):
        raise FloatingPointError('invalid probability for a recorded interval')
    ratios = a / p[:, None]
    grad = -ratios.mean(0)
    loss = -torch.log(p).mean()
    gap = torch.dot(grad, w) - torch.min(grad)
    hess = ratios.T @ ratios / a.shape[0] if hessian else None
    return loss, grad, hess, gap


def analytic_step(a, w):
    loss, g, h, _ = evaluate(a, w, True)
    k = len(w)
    free = torch.where((w > 1e-13) | (g < torch.dot(g, w)-TOL/10))[0]
    d = torch.zeros_like(w)
    for _ in range(k):
        hf = h[free[:, None], free[None, :]]
        one = torch.ones(len(free), dtype=w.dtype, device=w.device)
        try:
            inv = torch.linalg.solve(hf, torch.stack((g[free], one), 1))
            df = -inv[:, 0] + inv[:, 1]*inv[:, 0].sum()/inv[:, 1].sum()
        except RuntimeError:
            df = torch.full_like(one, float('nan'))
        bad = (w[free] <= 1e-13) & (df < 0)
        if not bool(bad.any()):
            d[free] = df
            break
        free = free[~bad]
    gd = torch.dot(g, d)
    if not bool(torch.isfinite(d).all()) or float(gd) >= -1e-16 or len(free) < 2:
        d = -w.clone()
        d[torch.argmin(g)] += 1
        gd = torch.dot(g, d)
    negative = d < 0
    step = min(1., float(torch.min(-w[negative]/d[negative])))
    for _ in range(60):
        candidate = w + step*d
        if float(candidate.min()) >= -1e-13:
            candidate = candidate.clamp(min=0)
            candidate = candidate/candidate.sum()
            try:
                candidate_loss = float(evaluate(a, candidate)[0])
            except FloatingPointError:
                candidate_loss = float('inf')
            if candidate_loss <= float(loss+1e-4*step*gd)+2e-15:
                return candidate
        step *= .5
    raise ArithmeticError('unresolved feasible descent')


def fit(a, method, max_updates=None):
    torch.cuda.synchronize()
    start = time.perf_counter()
    k = a.shape[1]
    w = torch.full((k,), 1/k, dtype=a.dtype, device=a.device)
    z = torch.zeros(k, dtype=a.dtype, device=a.device, requires_grad=True)
    optimizer = None
    if method == 'autograd_adam':
        optimizer = torch.optim.Adam([z], lr=.03)
    if method == 'autograd_lbfgs':
        optimizer = torch.optim.LBFGS([z], lr=1., max_iter=1, max_eval=20,
            tolerance_grad=0., tolerance_change=0., history_size=10,
            line_search_fn='strong_wolfe')
    limit = {'analytic_newton': 200, 'mixture_em': 10000,
             'autograd_lbfgs': 300, 'autograd_adam': 4000}[method]
    if max_updates is not None:
        limit = min(limit, max_updates)
    history, threshold_times = [], {}
    calls = 0
    for iteration in range(limit+1):
        if optimizer is not None:
            w = torch.softmax(z.detach(), 0)
        loss, g, _, gap = evaluate(a, w)
        gap_value = float(gap)
        elapsed = time.perf_counter()-start
        for threshold in [1e-4, 1e-6, TOL]:
            if gap_value <= threshold and str(threshold) not in threshold_times:
                threshold_times[str(threshold)] = elapsed
        if iteration % 5 == 0 or gap_value <= TOL or iteration == limit:
            history.append([iteration, float(loss), gap_value, elapsed])
        if gap_value <= TOL or iteration == limit:
            break
        if method == 'analytic_newton':
            w = analytic_step(a, w)
        elif method == 'mixture_em':
            w = w*(-g); w = w/w.sum()
        elif method == 'autograd_adam':
            optimizer.zero_grad(set_to_none=True)
            value = -torch.log(a @ torch.softmax(z, 0)).mean()
            value.backward(); calls += 1
            optimizer.step()
        else:
            def closure():
                nonlocal calls
                optimizer.zero_grad(set_to_none=True)
                value = -torch.log(a @ torch.softmax(z, 0)).mean()
                value.backward(); calls += 1
                return value
            optimizer.step(closure)
    torch.cuda.synchronize()
    elapsed = time.perf_counter()-start
    export_start = time.perf_counter()
    final = w.detach().cpu().numpy()
    export_seconds = time.perf_counter()-export_start
    return {'method': method, 'weights': final.tolist(), 'steps': iteration,
            'objective_scaled': float(loss), 'gap': gap_value,
            'quality_pass': gap_value <= TOL, 'fit_wall_seconds': elapsed,
            'weight_export_seconds': export_seconds,
            'gradient_backward_calls': calls, 'threshold_seconds': threshold_times,
            'trace': history, 'cap': limit}


def main():
    torch.set_num_threads(1)
    if not torch.cuda.is_available():
        raise RuntimeError('This registered experiment requires an actual CUDA device')
    torch.manual_seed(65123)
    start = time.perf_counter()
    probe = torch.arange(4096, dtype=torch.float64, device='cuda')
    probe_sum = float((probe*probe).sum())
    torch.cuda.synchronize()
    gpu_init_seconds = time.perf_counter()-start
    if probe_sum != float(sum(i*i for i in range(4096))):
        raise ArithmeticError('CUDA arithmetic probe mismatch')
    # Separate public warmup, without any fit or held-out sample.
    warm = torch.tensor([[.2, .5, 1.], [1., .4, .1], [.4, 1., .7]],
                        dtype=torch.float64, device='cuda')
    warm_start = time.perf_counter()
    warmup = [fit(warm, method, max_updates=12) for method in METHODS]
    torch.cuda.synchronize()
    warmup_seconds = time.perf_counter()-warm_start
    output = {'kind': 'synthetic observed-reset identification; no encoder training',
              'protocol': {'seeds': SEEDS, 'counts': COUNTS, 'gap_tolerance': TOL,
                           'support': SUPPORT.tolist(), 'truth': TRUTH.tolist(),
                           'device_dtype': 'CUDA float64', 'refractory': .12},
              'environment': {'python': platform.python_version(), 'numpy': np.__version__,
                  'scipy': scipy.__version__, 'torch': torch.__version__,
                  'cuda': torch.version.cuda, 'gpu': torch.cuda.get_device_name(0),
                  'device_count': torch.cuda.device_count()},
              'gpu_probe_sum': probe_sum, 'gpu_init_seconds': gpu_init_seconds,
              'import_seconds': IMPORT_SECONDS, 'warmup_results': warmup,
              'warmup_seconds': warmup_seconds, 'runs': [], 'panels': [], 'source_hashes': {}}
    for source in ['reset_mixture.py', 'gpu_experiment.py', 'PROTOCOL.md']:
        output['source_hashes'][source] = hashlib.sha256(Path(source).read_bytes()).hexdigest()
    data_archive = {}
    for count in COUNTS:
        for seed in SEEDS:
            prep = time.perf_counter()
            data = rm.sample_intervals(seed, count, SUPPORT, TRUTH)
            held = rm.sample_intervals(seed+1000, 4096, SUPPORT, TRUTH)
            logk = rm.log_kernel(data['times'], data['events'], data['speeds'], SUPPORT, .6, .12)
            matrix, offsets = rm.normalize_rows(logk)
            held_logk = rm.log_kernel(held['times'], held['events'], held['speeds'], SUPPORT, .6, .12)
            prep_seconds = time.perf_counter()-prep
            for split, values in [('train', data), ('held', held)]:
                for name in ['times', 'events', 'speeds']:
                    data_archive[f'n{count}_s{seed}_{split}_{name}'] = values[name]
            transfer = time.perf_counter()
            a = torch.tensor(matrix, dtype=torch.float64, device='cuda')
            torch.cuda.synchronize()
            transfer_seconds = time.perf_counter()-transfer
            # Check the analytic gradient with an independent autograd graph.
            w0 = torch.tensor([.2, .5, .3], dtype=a.dtype, device=a.device, requires_grad=True)
            autog = torch.autograd.grad(-torch.log(a @ w0).mean(), w0)[0]
            analytic = evaluate(a, w0.detach())[1]
            grad_error = float(torch.max(torch.abs(autog-analytic)))
            if grad_error > 1e-11:
                raise ArithmeticError('analytic/autograd gradient mismatch')
            order = np.random.default_rng(seed+count).permutation(METHODS).tolist()
            candidates = []
            for method in order:
                result = fit(a, method)
                w = np.asarray(result['weights'])
                cpu_loss, _, _, cpu_gap = rm.evaluate(matrix, w, hessian=False)
                result['cuda_quality_pass'] = result['quality_pass']
                result['cpu_quality_pass'] = cpu_gap <= TOL
                parity = (abs(cpu_loss-result['objective_scaled']) <= 1e-10
                          and abs(cpu_gap-result['gap']) <= 1e-10 and cpu_gap >= -1e-11)
                result['cpu_cuda_numerical_parity'] = parity
                result['quality_pass'] = result['quality_pass'] and cpu_gap <= TOL and parity
                result.update({'seed': seed, 'count': count,
                    'held_nll': rm.nll(held_logk, w),
                    'train_nll': rm.nll(logk, w),
                    'cpu_recomputed_gap': cpu_gap,
                    'weight_tv_from_truth': float(np.abs(w-TRUTH).sum()/2)})
                output['runs'].append(result); candidates.append(result)
            cpu_start = time.perf_counter()
            reference, receipt = rm.slsqp_simplex(matrix)
            cpu_seconds = time.perf_counter()-cpu_start
            output['panels'].append({'seed': seed, 'count': count, 'order': order,
                'prep_seconds': prep_seconds, 'host_to_cuda_seconds': transfer_seconds,
                'censor_fraction': float((~data['events']).mean()),
                'analytic_autograd_gradient_max_error': grad_error,
                'cpu_slsqp_weights': reference.tolist(), 'cpu_slsqp_seconds': cpu_seconds,
                'cpu_slsqp_receipt': receipt, 'truth_held_nll': rm.nll(held_logk, TRUTH),
                'uniform_held_nll': rm.nll(held_logk, np.ones(3)/3),
                'candidate_max_pair_nll_difference': max(r['train_nll'] for r in candidates)
                                                  -min(r['train_nll'] for r in candidates)})
            print(json.dumps({'panel_complete': [count, seed],
                              'passes': sum(r['quality_pass'] for r in candidates)}), flush=True)
    # Solver error and model error are measured separately on a wrong support.
    data = rm.sample_intervals(65131, 8192, SUPPORT, TRUTH)
    held = rm.sample_intervals(66131, 8192, SUPPORT, TRUTH)
    checks = []
    for tag, support in [('correct', SUPPORT), ('wrong', np.array([.45, .75, 1.]))]:
        a, _ = rm.normalize_rows(rm.log_kernel(data['times'], data['events'], data['speeds'], support, .6, .12))
        w, trace = rm.newton_simplex(a)
        checks.append({'support_kind': tag, 'support': support.tolist(), 'weights': w.tolist(),
            'gap': rm.evaluate(a, w)[3], 'steps': len(trace)-1,
            'held_nll': rm.nll(rm.log_kernel(held['times'], held['events'], held['speeds'], support, .6, .12), w)})
    output['support_misspecification_control'] = checks
    np.savez_compressed('observations.npz', **data_archive)
    output['observations_sha256'] = hashlib.sha256(Path('observations.npz').read_bytes()).hexdigest()
    output['total_entry_wall_seconds_through_archive'] = time.perf_counter()-ENTRY_TIME
    output['limits'] = ['Only observable post-reset intervals with known drift/noise/support.',
        'No hidden encoder, original He-Xiong parameter, deployment or foundation model is fitted.',
        'CUDA fits share precomputed likelihoods; full platform cost is not solver time.',
        'The convex gap is evaluated in floating point, not an outward arithmetic proof.',
        'CPU SLSQP is a separate practical reference and not a same-device speed comparison.']
    Path('result.json').write_text(json.dumps(output, indent=2, allow_nan=False)+'\n')
    print(json.dumps({'complete': True, 'runs': len(output['runs']),
                      'quality_pass': sum(r['quality_pass'] for r in output['runs'])}), flush=True)


if __name__ == '__main__':
    main()
