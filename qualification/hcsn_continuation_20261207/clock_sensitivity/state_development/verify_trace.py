"""Independent central differences and frozen-map replay before state learning."""
import argparse
import inspect
import json
from pathlib import Path
import time

import numpy as np

from recurrent_trace import forward
from positive_half_euler import native_forward
from probe_mesh import promoted_model
from study_v2 import ARMS, HERE, KEYS, PRIOR, one_thread, sha, write
from robust_head import views


def assets(seed):
    original = np.load(PRIOR/'robustness_results/candidates.npz', allow_pickle=False)
    params = {k: original[f'{seed}__hidden__{k}'].astype(float) for k in KEYS}
    tables = np.load(HERE.parent/'frozen_tables.npz', allow_pickle=False)
    manifest = json.loads((HERE.parent/'TABLES.json').read_text())
    return params, tables, manifest


def run(output):
    one_thread()
    output.mkdir(parents=True, exist_ok=False)
    began = time.perf_counter()
    params, tables, manifest = assets(860201)
    # Generate the original exposed population at its original count, then slice.
    dataset = views(880001, 256)
    rows = []
    for arm in ARMS:
        for condition in ('id', 'quarter_step'):
            signal, _, dt = dataset[condition]
            signal = signal[:3].astype(float)
            model = promoted_model(arm, dt, tables, manifest)
            traced = forward(model, params, signal)
            frozen = native_forward(model, params, signal)
            replay = float(abs(traced['features']-frozen['features']).max())
            if replay > 2e-14:
                raise AssertionError('eligibility implementation changed the frozen state map')
            differences = []
            for epsilon in (1e-3, 1e-4, 1e-5):
                plus = native_forward(model, {**params, 'recurrent':(1+epsilon)*params['recurrent']}, signal)
                minus = native_forward(model, {**params, 'recurrent':(1-epsilon)*params['recurrent']}, signal)
                numeric = (plus['features']-minus['features'])/(2*epsilon)
                error = float(abs(numeric-traced['feature_tangent']).max())
                relative = error/max(float(abs(traced['feature_tangent']).max()), 1e-12)
                differences.append({'epsilon':epsilon, 'absolute_error':error, 'relative_error':relative})
            if min(d['relative_error'] for d in differences) > 2e-6:
                raise AssertionError('recurrent eligibility failed independent finite differences')
            # State-to-state tangent is separate from the R-parameter direction.
            rng = np.random.default_rng(880411)
            state = model.initial(3)
            if arm != 'tanh':
                state = .8*state + .2/state.shape[-1]
            tangent = rng.normal(size=state.shape)
            if arm != 'tanh':
                tangent -= tangent.mean(axis=-1, keepdims=True)
            tangent /= np.abs(tangent).sum(axis=(1,2), keepdims=True)
            short = signal[:,:5]
            projected = forward(model, params, short, state=state, eligibility=tangent, dtheta=0.)
            epsilon = 1e-5
            plus = forward(model, params, short, state=state+epsilon*tangent, dtheta=0.)
            minus = forward(model, params, short, state=state-epsilon*tangent, dtheta=0.)
            numeric = (plus['state']-minus['state'])/(2*epsilon)
            state_error = float(abs(numeric-projected['eligibility']).max())
            if state_error > 2e-8:
                raise AssertionError('state-direction tangent failed independent finite differences')
            rows.append({'arm':arm, 'condition':condition, 'frozen_feature_replay_max_abs':replay,
                'recurrent_differences':differences, 'state_direction_max_abs_error':state_error,
                'mass_error':traced['mass_error'], 'tangent_mass_error':traced['tangent_mass_error']})
    allowed = set(inspect.signature(forward).parameters)
    if allowed & {'target', 'loss', 'reward', 'credit'}:
        raise AssertionError('target or credit entered the eligibility API')
    result = {'scope':'development mechanism validation, not fresh confirmation',
        'source_sha256':{p.name:sha(p) for p in (Path(__file__), Path(__file__).with_name('recurrent_trace.py'))},
        'original_v2_protocol_sha256':sha(HERE/'fresh_v2/PROTOCOL.json'),
        'model_seed':860201, 'population':880001, 'original_count':256, 'indices':[0,1,2],
        'confirmation_accessed':False, 'rows':rows, 'passed':True,
        'seconds':time.perf_counter()-began, 'target_free_api_arguments':sorted(allowed)}
    write(output/'VERIFICATION.json', result)
    print(json.dumps({'passed':True, 'arms':len(ARMS), 'cases':len(rows), 'seconds':result['seconds'],
        'maximum_replay_error':max(x['frozen_feature_replay_max_abs'] for x in rows),
        'maximum_best_recurrent_relative_error':max(min(z['relative_error'] for z in x['recurrent_differences']) for x in rows),
        'maximum_state_direction_error':max(x['state_direction_max_abs_error'] for x in rows)}), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', required=True, type=Path)
    run(parser.parse_args().output)
