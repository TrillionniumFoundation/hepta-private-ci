"""Reproduce the explicit fixed-H stability bounds; this performs no fitting."""
import os
for _name in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[_name] = '1'
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import sys
import time
import numpy as np
import scipy
from scipy.linalg import solve_banded
import mpmath as mp

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
sys.path.insert(0, str(BASE/'fixed_upper_closed_loop_20261222'))
sys.path.insert(0, str(BASE/'fixed_upper_pilot_20261222'))
from closed_loop import ClosedLoop
from prepare import protocol, PROTOCOL_SHA


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def identities(*extra):
    names = ['fixed_upper_cost_20261222/fixed_upper.py', 'fixed_upper_cost_20261222/coupled.py',
             'fixed_upper_temporal_20261222/temporal.py', 'fixed_upper_closed_loop_20261222/closed_loop.py',
             'fixed_upper_closed_loop_20261222/STABILITY.md', 'fixed_upper_pilot_20261222/prepare.py',
             'fixed_upper_pilot_20261222/PROTOCOL.json', 'fixed_upper_stability_20261222/stability_bounds.py']
    return {name: digest((BASE/name).read_bytes()) for name in [*names, *extra]}


def environment():
    head = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=BASE, check=True,
                          capture_output=True, text=True).stdout.strip()
    return dict(utc_started=datetime.now(timezone.utc).isoformat(), git_head_at_start=head,
                python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__,
                mpmath=mp.__version__, platform=platform.platform(),
                threads={k: os.environ.get(k) for k in
                         ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS')})


def make_network():
    cfg = protocol()['network']
    return ClosedLoop(bins=cfg['bins'], delay_bins=cfg['delay_bins'],
                      input_size=cfg['input_size'], relaxation=cfg['relaxation'])


def conditional_kernel(cell, boundary):
    """Full active/FIFO column kernel at target=actual boundary, hence v=0."""
    bands, absorption = cell.generator(boundary, 0.0)
    matrix = -cell.dt*bands[0]
    matrix[1] += 1
    resolvent = solve_banded((1, 1), matrix, np.eye(cell.bins))
    deposit, _ = cell.reset_deposit(boundary)
    total = cell.bins+cell.ages
    kernel = np.zeros((total, total))
    kernel[:cell.bins, :cell.bins] = resolvent
    kernel[:cell.bins, cell.bins] = deposit
    for age in range(1, cell.ages):
        kernel[cell.bins+age-1, cell.bins+age] = 1
    kernel[-1, :cell.bins] = cell.dt*absorption[0]*resolvent[0]
    return kernel


def execute(digits=1100):
    if digits < 1000:
        raise ValueError('at least 1000 decimal digits are needed for the declared tiny margins')
    start, cpu = time.perf_counter(), time.process_time()
    source_ids, env = identities(), environment()
    network = make_network()
    layer = network.controller
    _, actual = network.parameters(network.default_parameters())
    endpoints = [(layer.inverse(m, hi).boundary, layer.inverse(m, lo).boundary)
                 for m, lo, hi in zip(layer.models, layer.lower, layer.upper)]
    with mp.workdps(digits):
        # mp.mpf(float) imports the precise retained binary64 value. The
        # following arithmetic is high precision; endpoint/bound inputs are
        # not outward intervals and this is not a computer-assisted proof.
        real = lambda value: mp.mpf(float(value))
        text = lambda value: mp.nstr(value, digits)
        bernoulli = lambda z: z/mp.expm1(z) if z else mp.mpf(1)
        block = 1+max(cell.ages for cell in network.cells)
        cell_bounds = []
        for cell, (lo, hi) in zip(network.cells, endpoints):
            model = cell.model
            dt, gamma, h = real(cell.dt), real(cell.relaxation), mp.mpf(1)/cell.bins
            q, alpha = mp.exp(-gamma*dt), -mp.expm1(-gamma*dt)
            lmin, lmax = real(model.upper)-real(hi), real(model.upper)-real(lo)
            vmax = alpha*(real(hi)-real(lo))/dt
            dmin, dmax = real(model.diffusion)/lmax**2, real(model.diffusion)/lmin**2
            z = h*lmax*(abs(real(model.mu))+vmax)/real(model.diffusion)
            rmin, rmax = dmin/h**2*bernoulli(z), dmax/h**2*bernoulli(-z)
            cmax = 2*dmax/h**2*bernoulli(-z/2)
            qmax = max(2*rmax, rmax+cmax)
            eta = dt*rmin/(1+dt*qmax)
            beta = eta**(cell.bins-1)/(1+dt*qmax)
            epsilon = cell.bins*beta**block
            rb = dmax/(h**2*lmin)*(2*bernoulli(-z)+z)
            cb = 2*dmax/(h**2*lmin)*(2*bernoulli(-z/2)+z/2)
            qb, qv = max(4*rb, 2*rb+cb), 4/(h*lmin)
            dr = 3*(real(model.upper)-real(model.reset))/(2*h*lmin**2)
            hb, ht = max(2*dt*qb+2*alpha*qv, q*dr), max(2*alpha*qv, alpha*dr)
            cell_bounds.append(dict(lmin=lmin, lmax=lmax, vmax=vmax, z=z, rmin=rmin,
                qmax=qmax, beta=beta, log10_beta=mp.log10(beta), epsilon=epsilon,
                log10_epsilon=mp.log10(epsilon), hb=hb, ht=ht, q=q, alpha=alpha))
        if any(row['q'] != cell_bounds[0]['q'] for row in cell_bounds):
            raise ValueError('this common-q calculation requires one relaxation clock')
        hb, ht = max(row['hb'] for row in cell_bounds), max(row['ht'] for row in cell_bounds)
        epsilon = min(row['epsilon'] for row in cell_bounds)
        q, alpha = cell_bounds[0]['q'], cell_bounds[0]['alpha']
        n = network.n
        gbar, hbar = mp.zeros(n), mp.zeros(n)
        for i in range(n):
            for j in range(n):
                gbar[i, j] = real(layer.span[i])/4*sum(
                    abs(real(actual['W'][a, i, j]))*real(layer.L[a, j]) for a in range(3))
                hbar[i, j] = real(layer.span[i])/4*(abs(real(actual['V'][i, j]))+sum(
                    abs(real(actual['W'][a, i, j]))*real(layer.M[a, j]) for a in range(3))
                    *(real(layer.H[j])-real(layer.x_lower[j]))/4)
        tbar = mp.diag([real(v) for v in layer.B])*(mp.eye(n)-gbar)**-1*hbar
        kappa = [(1-mp.mpf(1)/(2*cell.bins))/2 for cell in network.cells]
        gain = max(sum(tbar[i, j]*kappa[j] for j in range(n)) for i in range(n))
        def condition(g):
            matrix = mp.matrix([[q, alpha*g], [hb, 1+ht*g]])**block
            matrix[1, 1] -= epsilon
            margins = [1-matrix[0, 0], 1-matrix[1, 1],
                       (1-matrix[0, 0])*(1-matrix[1, 1])-matrix[0, 1]*matrix[1, 0]]
            return dict(matrix=[[text(matrix[i, j]) for j in range(2)] for i in range(2)],
                        inequality_margins=[text(v) for v in margins], passed=all(v > 0 for v in margins))
        geometric_sum = (1-q**block)/(1-q)
        weight = epsilon/(2*hb*geometric_sum)
        margin = min(1-q**block, epsilon/2)
        perturbation = max(alpha/weight, ht)
        norm0 = 1+weight*hb
        safe = min(1/perturbation, margin/(2*block*perturbation*(norm0+1)**(block-1)))
        high_precision = dict(decimal_digits=digits, input_semantics='exact retained binary64 seeds; no interval enclosures',
            block_steps=block, per_cell=[{k: text(v) for k, v in row.items()} for row in cell_bounds],
            epsilon=text(epsilon), log10_epsilon=text(mp.log10(epsilon)), hb=text(hb), ht=text(ht),
            default_gain=text(gain), default_condition=condition(gain), safe_gain=text(safe),
            log10_safe_gain=text(mp.log10(safe)), safe_weight=text(weight), safe_condition=condition(safe),
            gbar=[[text(gbar[i, j]) for j in range(n)] for i in range(n)],
            target_summary_bound=[[text(tbar[i, j]) for j in range(n)] for i in range(n)])
    cell = network.cells[0]
    midpoint = layer.inverse(cell.model, (layer.lower[0]+layer.upper[0])/2).boundary
    kernel = conditional_kernel(cell, midpoint)
    rows = []
    for steps in (5, 20, 50, 100, 200):
        product = np.linalg.matrix_power(kernel, steps)
        overlap = min(float(np.minimum(product[:, i], product[:, j]).sum())
                      for i in range(len(product)) for j in range(i+1, len(product)))
        rows.append(dict(steps=steps, model_time=steps*cell.dt, dobrushin=1-overlap,
                         minimum_entry=float(product.min()),
                         maximum_column_mass_error=float(np.max(np.abs(product.sum(axis=0)-1)))))
    if identities() != source_ids:
        raise RuntimeError('a bound dependency changed during evaluation')
    return dict(schema='hepta.hcsn.fixed-H.stability-bounds.v1', status='completed',
        protocol_sha256=PROTOCOL_SHA, source_sha256=source_ids, environment=env,
        configuration=network.configuration(), boundary_boxes=endpoints, high_precision=high_precision,
        frozen_kernel=dict(boundary=midpoint, velocity=0.0, kernel=kernel.tolist(), diagnostics=rows,
            interpretation='one frozen binary64 kernel; not uniform over boundary paths or feedback'),
        work=dict(controller_scalar_inverse_calls=layer.scalar_solves_total, active_resolvent_solves=1,
                  resolvent_right_hand_sides=cell.bins, matrix_powers=5, fitting_performed=False),
        timing=dict(wall_seconds=time.perf_counter()-start, cpu_seconds=time.process_time()-cpu),
        interpretation=['exact-real sufficient inequalities, numerically evaluated',
                        'default sufficient test fails; this does not prove instability',
                        'positive safe gain is mathematical nonemptiness, not a practical training budget'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--digits', type=int, default=1100)
    args = parser.parse_args()
    if args.out.exists():
        raise FileExistsError('use a fresh results path; retained evidence is not overwritten')
    result = execute(args.digits)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2, allow_nan=False)+'\n')
    hp = result['high_precision']
    print(json.dumps(dict(status=result['status'], output=str(args.out),
        default_sufficient_condition=hp['default_condition']['passed'],
        log10_epsilon=hp['log10_epsilon'][:20], log10_safe_gain=hp['log10_safe_gain'][:20],
        wall_seconds=result['timing']['wall_seconds'])))
