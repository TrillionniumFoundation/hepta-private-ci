"""Same-objective CUDA timing of two-head censored first-passage fitting.

Standalone, no network or private datasets. Both methods use the same CPU
L-BFGS-B and include each host/device transfer. Analytical derivatives replace
automatic differentiation of the finite-dimensional head, not its encoder.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import time

STARTED = time.perf_counter()
import numpy as np
import scipy
from scipy.optimize import minimize
from scipy.special import log_ndtr, logsumexp
import torch

IMPORT_SECONDS = time.perf_counter() - STARTED
LOG2PI = math.log(2 * math.pi)
SEEDS = (61001, 61027, 61043)
CASES = ((8192, 13), (65536, 13), (65536, 65))
RIDGE = 0.0001


def simplex(z):
    v = np.column_stack((np.zeros(len(z)), z, -z))
    return np.exp(v - logsumexp(v, axis=1)[:, None])


def data(n, width, seed):
    """Each unique input yields one actual event time or administrative censor."""
    rng = np.random.default_rng(seed)
    x = simplex(rng.normal(size=(n, (width - 1) // 2)))
    xv = simplex(rng.normal(size=(8192, (width - 1) // 2)))
    truth = np.r_[rng.uniform(.45, 1.55, width), rng.uniform(-1.2, .8, width)]
    u, w = x @ truth[:width], x @ truth[width:]
    speed = np.abs(w)
    # The Levy limit handles vanishing drift without an infinite Wald mean.
    t = np.empty(n)
    nonzero = speed > 1e-8
    t[nonzero] = rng.wald(u[nonzero] / speed[nonzero], u[nonzero] ** 2)
    t[~nonzero] = (u[~nonzero] / rng.normal(size=(~nonzero).sum())) ** 2
    defective = (w > 0) & (rng.random(n) > np.exp(-2 * u * np.maximum(w, 0)))
    t[defective] = np.inf
    censor = rng.uniform(.6, 2., n)
    event = t <= censor
    t = np.minimum(t, censor)
    assert np.all(t > 0) and np.all(np.isfinite(t))
    sha = hashlib.sha256()
    for a in (x, t, event, xv, truth):
        sha.update(np.ascontiguousarray(a).tobytes())
    return x, t, event, xv, truth, sha.hexdigest()


def probability(x, theta):
    width = x.shape[1]
    u, w = x @ theta[:width], x @ theta[width:]
    a, b = u + w, -u + w
    q, h = log_ndtr(a), -2 * u * w + log_ndtr(b)
    log_s = q + np.log(-np.expm1(h - q))
    return -np.expm1(log_s)


def cpu_reference(x, t, event, theta):
    d = x.shape[1]
    u, w = x @ theta[:d], x @ theta[d:]
    cost, du, dw = np.empty(len(x)), np.empty(len(x)), np.empty(len(x))
    v, uu, ww = t[event], u[event], w[event]
    g = uu + ww * v
    cost[event] = .5 * (LOG2PI + 3 * np.log(v) + g * g / v) - np.log(uu)
    du[event], dw[event] = g / v - 1 / uu, g
    v, uu, ww = t[~event], u[~event], w[~event]
    a, b = (uu + ww * v) / np.sqrt(v), (-uu + ww * v) / np.sqrt(v)
    q, h = log_ndtr(a), -2 * uu * ww + log_ndtr(b)
    log_s = q + np.log(-np.expm1(h - q))
    ratio = np.exp(h - log_s)
    cost[~event] = -log_s
    du[~event] = -2 * np.exp(-.5 * (a * a + LOG2PI) - log_s) / np.sqrt(v) - 2 * ww * ratio
    dw[~event] = -2 * uu * ratio
    anchor = np.r_[np.ones(d), np.zeros(d)]
    dev = theta - anchor
    return cost.mean() + .5 * RIDGE * dev @ dev, np.r_[x.T @ du, x.T @ dw] / len(x) + RIDGE * dev


class Objective:
    def __init__(self, x, t, event, device, method):
        self.d = x.shape[1]
        self.n = len(x)
        self.device, self.method = device, method
        self.hit_x, self.censor_x, self.hit_t, self.censor_t = [
            torch.as_tensor(np.ascontiguousarray(a), dtype=torch.float64, device=device)
            for a in (x[event], x[~event], t[event], t[~event])]
        self.anchor = torch.cat((torch.ones(self.d, dtype=torch.float64, device=device),
                                 torch.zeros(self.d, dtype=torch.float64, device=device)))
        self.calls = 0

    def tensor(self, theta, derivatives):
        uh, wh = self.hit_x @ theta[:self.d], self.hit_x @ theta[self.d:]
        uc, wc = self.censor_x @ theta[:self.d], self.censor_x @ theta[self.d:]
        t = self.hit_t
        g = uh + wh * t
        hit_cost = .5 * (LOG2PI + 3 * t.log() + g.square() / t) - uh.log()
        t = self.censor_t
        sqrt_t = t.sqrt()
        a, b = (uc + wc * t) / sqrt_t, (-uc + wc * t) / sqrt_t
        q = torch.special.log_ndtr(a)
        h = -2 * uc * wc + torch.special.log_ndtr(b)
        log_s = q + torch.log(-torch.expm1(h - q))
        dev = theta - self.anchor
        loss = (hit_cost.sum() - log_s.sum()) / self.n + .5 * RIDGE * dev.square().sum()
        if not derivatives:
            return loss
        ratio = torch.exp(h - log_s)
        du = -2 * torch.exp(-.5 * (a.square() + LOG2PI) - log_s) / sqrt_t - 2 * wc * ratio
        dw = -2 * uc * ratio
        ga = self.hit_x.T @ (g / self.hit_t - 1 / uh) + self.censor_x.T @ du
        gb = self.hit_x.T @ g + self.censor_x.T @ dw
        gradient = torch.cat((ga, gb)) / self.n + RIDGE * dev
        return loss, gradient

    def __call__(self, raw):
        self.calls += 1
        param = torch.tensor(raw, dtype=torch.float64, device=self.device,
                             requires_grad=self.method == 'autograd')
        if self.method == 'analytic':
            with torch.no_grad():
                val, grad = self.tensor(param, True)
        else:
            val = self.tensor(param, False)
            grad, = torch.autograd.grad(val, param)
        # One synchronized device-to-host copy, identical for both methods.
        result = torch.cat((val.detach().reshape(1), grad.detach())).cpu().numpy()
        if not np.isfinite(result).all():
            raise ArithmeticError('nonfinite objective or derivative')
        return float(result[0]), result[1:]


def synchronize(device):
    if device == 'cuda':
        torch.cuda.synchronize()


def fit(x, t, event, method, device):
    synchronize(device)
    start = time.perf_counter()
    objective = Objective(x, t, event, device, method)
    synchronize(device)
    preparation = time.perf_counter() - start
    d = x.shape[1]
    initial = np.r_[np.ones(d), np.zeros(d)]
    bounds = [(.05, 9.)] * d + [(-10., 10.)] * d
    if device == 'cuda':
        torch.cuda.reset_peak_memory_stats()
    fitted = minimize(objective, initial, jac=True, method='L-BFGS-B', bounds=bounds,
                      options=dict(ftol=2e-14, gtol=5e-9, maxiter=1400))
    synchronize(device)
    elapsed = time.perf_counter() - start
    lo, hi = np.array(bounds).T
    projected = fitted.x - np.clip(fitted.x - fitted.jac, lo, hi)
    residual = float(np.abs(projected).max())
    return fitted.x, dict(method=method, device=device, preparation_seconds=preparation,
                         fit_total_seconds=elapsed, iterations=fitted.nit,
                         objective_calls=objective.calls, objective=float(fitted.fun),
                         projected_gradient=residual, scipy_success=bool(fitted.success),
                         scipy_message=str(fitted.message), converged=residual <= 1e-5,
                         peak_allocated_bytes=torch.cuda.max_memory_allocated() if device == 'cuda' else None)


def checks(device):
    x, t, event, _, _, digest = data(257, 13, 77111)
    theta = np.r_[np.linspace(.4, 1.6, 13), np.linspace(-1.3, .7, 13)]
    ref_value, ref_grad = cpu_reference(x, t, event, theta)
    records = {}
    for method in ('analytic', 'autograd'):
        value, grad = Objective(x, t, event, device, method)(theta)
        records[method] = dict(loss_abs_error=float(abs(value - ref_value)),
                               gradient_max_error=float(np.abs(grad - ref_grad).max()))
        assert records[method]['loss_abs_error'] < 1e-9
        assert records[method]['gradient_max_error'] < 1e-8
    v = np.random.default_rng(80071).normal(size=theta.size)
    v /= np.linalg.norm(v)
    eps = 1e-5
    finite = (cpu_reference(x, t, event, theta + eps * v)[0] -
              cpu_reference(x, t, event, theta - eps * v)[0]) / (2 * eps)
    records['independent_directional_error'] = float(abs(finite - ref_grad @ v))
    records['data_sha256'] = digest
    assert records['independent_directional_error'] < 1e-7
    return records


def main(device='cuda', output='result.json', smoke=False):
    torch.set_num_threads(1)
    if device == 'cuda' and not torch.cuda.is_available():
        raise RuntimeError('requested CUDA device is unavailable')
    # Actual device arithmetic; eligibility and imported CUDA libraries are insufficient.
    start = time.perf_counter()
    a = torch.arange(1024, dtype=torch.float64, device=device).reshape(32, 32)
    device_value = float((a @ a.T)[0, 0].cpu())
    assert device_value == 10416
    synchronize(device)
    result = dict(schema=1, source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  base_commit='bba0205d677fb42bbecf570df7d08dc55883b30b',
                  device=device, accelerator=torch.cuda.get_device_name(0) if device == 'cuda' else platform.processor(),
                  torch=str(torch.__version__), scipy=scipy.__version__, numpy=np.__version__,
                  python=platform.python_version(), dtype='float64', device_result=device_value,
                  import_seconds=IMPORT_SECONDS, device_initialization_seconds=time.perf_counter()-start,
                  data_are_synthetic=True, encoder_is_frozen=True, includes_label_acquisition_time=False,
                  timing_includes_host_device_parameter_transfers=True, checks=checks(device), rows=[])
    specs = [(n, d, seed) for n, d in (((512, 13),) if smoke else CASES)
             for seed in (SEEDS[:1] if smoke else SEEDS)]
    for index, (n, d, seed) in enumerate(specs):
        stamp = time.perf_counter()
        x, t, event, xv, truth, sha = data(n, d, seed)
        prep = time.perf_counter() - stamp
        fits = {}
        modes = ('analytic', 'autograd') if index % 2 == 0 else ('autograd', 'analytic')
        for mode in modes:
            theta, stats = fit(x, t, event, mode, device)
            independent_value, independent_grad = cpu_reference(x, t, event, theta)
            stats.update(weights=theta.tolist(), held_probability_mae=float(
                np.abs(probability(xv, theta)-probability(xv, truth)).mean()),
                cpu_objective_abs_error=float(abs(independent_value-stats['objective'])),
                cpu_gradient_max=float(np.abs(independent_grad).max()))
            fits[mode] = stats
        delta = np.abs(np.array(fits['analytic']['weights'])-fits['autograd']['weights']).max()
        objective_delta = abs(fits['analytic']['objective']-fits['autograd']['objective'])
        prediction_delta = np.abs(probability(xv, np.array(fits['analytic']['weights']))-
                                  probability(xv, np.array(fits['autograd']['weights']))).max()
        passed = all(f['converged'] and f['cpu_objective_abs_error'] < 1e-8 for f in fits.values())
        passed = bool(passed and objective_delta < 1e-8 and prediction_delta < 1e-5)
        result['rows'].append(dict(n=n, width=d, seed=seed, events=int(event.sum()),
                                  data_sha256=sha, data_generation_seconds=prep, run_order=modes, fits=fits,
                                  weight_max_gap=float(delta), objective_gap=objective_delta,
                                  held_prediction_max_gap=float(prediction_delta), quality_pass=passed,
                                  analytic_over_autograd_speedup=fits['autograd']['fit_total_seconds']/fits['analytic']['fit_total_seconds']))
        result['elapsed_seconds'] = time.perf_counter()-STARTED
        Path(output).write_text(json.dumps(result, indent=2, allow_nan=False)+'\n')
        print(json.dumps({k:result['rows'][-1][k] for k in ('n','width','seed','quality_pass','analytic_over_autograd_speedup')}), flush=True)
    result['all_quality_pass'] = all(r['quality_pass'] for r in result['rows'])
    result['elapsed_seconds'] = time.perf_counter()-STARTED
    Path(output).write_text(json.dumps(result, indent=2, allow_nan=False)+'\n')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--device', choices=('cuda', 'cpu'), default='cuda')
    parser.add_argument('--output', default='result.json')
    parser.add_argument('--smoke', action='store_true')
    args = parser.parse_args()
    main(args.device, args.output, args.smoke)
