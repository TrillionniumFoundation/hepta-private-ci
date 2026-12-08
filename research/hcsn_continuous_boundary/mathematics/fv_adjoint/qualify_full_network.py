"""Qualify the exact full-network reverse recurrence on fixed physical time."""
import hashlib
import importlib.util
import json
from pathlib import Path
import resource
import time

import numpy as np

from full_network_adjoint import (Grid, evaluate, fixture, flatten_hidden,
                                  unflatten_hidden, deposition)


def serial(value):
    if isinstance(value,np.ndarray): return value.tolist()
    if isinstance(value,np.generic): return value.item()
    if isinstance(value,dict): return {k:serial(v) for k,v in value.items()}
    if isinstance(value,(tuple,list)): return [serial(v) for v in value]
    return value


def main():
    started = time.perf_counter()
    root = Path(__file__).resolve().parent
    p,x,duration = fixture()
    np.savez(root/'FULL_NETWORK_FIXTURE.npz', **p, zoh_amplitudes=x,zoh_durations=duration)
    base = evaluate(p,x,duration)
    upstream = root/'source_matched_numpy_oracle.py'
    spec = importlib.util.spec_from_file_location('source_matched_numpy_oracle',upstream)
    module = importlib.util.module_from_spec(spec)
    import sys
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    sequence = np.repeat(x,np.rint(duration/Grid().dt).astype(int),axis=0)[None]
    oracle = module.forward(p,sequence,diagnostics=True)
    oracle_errors = {key:float(np.max(abs(base[key]-oracle[key][0])))
                     for key in ['features','logits','boundary','event_count','escape']}
    assert max(oracle_errors.values()) < 2e-12
    hidden = flatten_hidden(p)
    eps = 1e-5
    fd = np.zeros_like(hidden)
    for index in range(len(hidden)):
        vp,vm = hidden.copy(),hidden.copy()
        vp[index] += eps
        vm[index] -= eps
        fd[index] = (evaluate(unflatten_hidden(vp,p),x,duration,gradient=False)['loss']
                    -evaluate(unflatten_hidden(vm,p),x,duration,gradient=False)['loss'])/(2*eps)
    fdx = np.zeros_like(x)
    for index in np.ndindex(x.shape):
        xp,xm = x.copy(),x.copy()
        xp[index] += eps
        xm[index] -= eps
        fdx[index] = (evaluate(p,xp,duration,gradient=False)['loss']
                     -evaluate(p,xm,duration,gradient=False)['loss'])/(2*eps)
    hidden_error = float(np.max(abs(fd-base['hidden_gradient'])))
    input_error = float(np.max(abs(fdx-base['zoh_amplitude_gradient'])))
    assert hidden_error < 2e-8 and input_error < 2e-8
    print(json.dumps(dict(stage='independent_full_age_and_raw_fd',oracle=oracle_errors,
                          hidden76_max_error=hidden_error,zoh15_max_error=input_error)),flush=True)
    rows = []
    negative = []
    for level in range(5):
        tic = time.perf_counter()
        grid = Grid(level)
        result = base if level == 0 else evaluate(p,x,duration,grid)
        initial = -.45+.4*module._sigmoid(p['initial_boundary'])
        _,wp = deposition(initial,grid)
        row = {key:result[key] for key in ['loss','features','logits','boundary','event_count',
            'released_mass_by_cell','escape','maximum_mass_error','minimum_mass','total_release_mass',
            'hidden_gradient','zoh_amplitude_gradient','stored_active_bytes']}
        row.update(level=level,h=grid.h,dt=grid.dt,physical_horizon=float(duration.sum()),
                   steps=round(duration.sum()/grid.dt),max_initial_b3_derivative_l1=float(abs(wp).sum(1).max()),
                   runtime_seconds=time.perf_counter()-tic)
        rows.append(row)
        print(json.dumps(dict(stage='refinement',level=level,loss=result['loss'],
            runtime_seconds=row['runtime_seconds'],maximum_mass_error=result['maximum_mass_error'],
            minimum_release_count=float(result['released_mass_by_cell'].min()))),flush=True)
        if level in [0,2]:
            for key in ['omit_reset_geometry','omit_release_mass','omit_initial_geometry']:
                wrong = evaluate(p,x,duration,grid,**{key:True})
                negative.append(dict(level=level,omission=key,unchanged_forward_loss_error=abs(wrong['loss']-result['loss']),
                    maximum_hidden_gradient_error=float(np.max(abs(wrong['hidden_gradient']-result['hidden_gradient']))),
                    hidden_gradient_error_norm=float(np.linalg.norm(wrong['hidden_gradient']-result['hidden_gradient'])),
                    maximum_initial8_gradient_error=float(np.max(abs(wrong['hidden_gradient'][68:]-result['hidden_gradient'][68:])))))
    fine = rows[-1]
    for row in rows:
        row['difference_vs_finest'] = dict(
            loss=abs(row['loss']-fine['loss']),
            hidden76=float(np.max(abs(row['hidden_gradient']-fine['hidden_gradient']))),
            feedback68=float(np.max(abs(row['hidden_gradient'][:68]-fine['hidden_gradient'][:68]))),
            initial8=float(np.max(abs(row['hidden_gradient'][68:]-fine['hidden_gradient'][68:]))),
            zoh15=float(np.max(abs(row['zoh_amplitude_gradient']-fine['zoh_amplitude_gradient']))))
    out = dict(schema='hcsn.actual-full-network-fv-adjoint.v1',
        scope='Exact NumPy reverse recurrence for the actual FV/B3/exact-FIFO qvi arm. Age observations use an algebraically equivalent mass/exponential statistic, checked against independent full-age dense oracle. No training or task-advantage claim.',
        interpretation='Mesh differences are relative to the finest finite grid, not certified continuum errors. Full-horizon convergence is a separate analytical theorem in FULL_FEEDBACK_ADJOINT.md.',
        seed=48176,hidden_parameter_count=76,direct_readout_parameter_count=90,
        zoh_amplitude_count=x.size,zoh_physical_durations=duration,zoh_amplitudes=x,
        oracle_forward_errors=oracle_errors,
        coarse_raw_fd=dict(epsilon=eps,hidden76_maximum_error=hidden_error,zoh15_maximum_error=input_error,
            hidden_fd=fd,hidden_adjoint=base['hidden_gradient'],zoh_fd=fdx,zoh_adjoint=base['zoh_amplitude_gradient']),
        refinement=rows,negative_controls=negative,
        runtime_seconds=time.perf_counter()-started,
        maximum_resident_set_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        source_sha256={f.name:hashlib.sha256(f.read_bytes()).hexdigest()
            for f in [Path(__file__),root/'full_network_adjoint.py',root/'discounted_fv.py',upstream]})
    target=root/'FULL_NETWORK_RESULTS.json'
    target.write_text(json.dumps(serial(out),indent=2)+'\n')
    print(json.dumps(serial(dict(stage='complete',runtime_seconds=out['runtime_seconds'],
        maximum_resident_set_kib=out['maximum_resident_set_kib'],
        differences=[row['difference_vs_finest'] for row in rows],negative_controls=negative)),indent=2),flush=True)


if __name__=='__main__': main()
