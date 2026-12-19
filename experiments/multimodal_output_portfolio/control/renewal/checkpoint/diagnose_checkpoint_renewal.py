#!/usr/bin/env python3
"""Observe frozen trained Core states; never feed renewal means into the model."""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import platform
import resource
import sys
import time
import traceback
from pathlib import Path

import numpy as np
import scipy
from scipy.special import expit

MANIFESTS = {
    'original': '520ddcf4982d881eb9daa7b4fe6543830904ceb999d02b050e004acf12536c1d',
    'residual': '9dcc3b00f5b2f62b870779073c4a7a389060e6f57ede680d6d4ed795fc8a8b0a',
}
SOURCES = {
    'frozen_numpy_forward': '8cb91c2bd48b2b90cc5300ec39127af4da1f9f752105da54fe205fa178009e83',
    'checkpoint_numpy': 'b11c5ec8aa07394701d46e9b9c85c5f302f0b70ed5ab5c440fa4276c6f0db5f5',
    'renewal_reference': '662be979fdec1eebaef3817ea63d7ba04452bc678d648f31e0adc9e179f2d7f1',
}
DATA_SHA = 'f30eae742adf3f0ca33277bfee59b1c7e9fe76a251e699667c809d744fcca218'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def bound(path, expected, size=None):
    path = Path(path)
    if sha(path) != expected or (size is not None and path.stat().st_size != size):
        raise ValueError('Input hash/size mismatch: ' + path.name)
    return path


def module(path, name):
    bound(path, SOURCES[name])
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def write_json(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2,
                                    allow_nan=False) + '\n')


def description(values):
    values = np.asarray(values).ravel()
    if not len(values):
        return {'n': 0}
    if not np.isfinite(values).all():
        raise ArithmeticError('Nonfinite reported statistic')
    return dict(n=len(values), mean=float(values.mean()), minimum=float(values.min()),
                median=float(np.quantile(values, .5)), p90=float(np.quantile(values, .9)),
                p99=float(np.quantile(values, .99)), maximum=float(values.max()))


def graph(children, depth):
    if children.shape != (73, 4, 2) or depth.shape != (73,):
        raise ValueError('H2 geometry changed')
    nodes = [None] * 73
    nodes[0] = dict(parent=-1, action=-1, sign=0, depth=0)
    for parent in range(73):
        for action in range(4):
            for bit, sign in enumerate((-1, 1)):
                child = int(children[parent, action, bit])
                if depth[parent] == 2:
                    if child != -1:
                        raise ValueError('Terminal child contract')
                    continue
                if not parent < child < 73 or nodes[child] is not None:
                    raise ValueError('History identity contract')
                if depth[child] != depth[parent] + 1:
                    raise ValueError('Depth contract')
                nodes[child] = dict(parent=parent, action=action, sign=sign,
                                    depth=int(depth[child]))
    if any(row is None for row in nodes):
        raise ValueError('Disconnected history')
    return nodes


def observer_class(base):
    class Observer(base):
        def __init__(self, *args):
            super().__init__(*args)
            self.records = []
            self.diagnostic_macs = 0

        def core(self, x, state):
            c, v, a, e = state
            s = self.s
            centered = x - x.mean(1, keepdims=True)
            signal = centered / np.sqrt((centered**2).mean(1, keepdims=True) + 1e-5)
            signal = signal * s['core.norm.weight'] + s['core.norm.bias']
            def affine(xx, key):
                w = s[key + '.weight']
                self.diagnostic_macs += len(xx) * w.shape[0] * w.shape[1]
                return xx @ w.T + s.get(key + '.bias', 0.)
            recovery, regen = np.split(expit(affine(np.concatenate([signal, c], 1),
                                                   'core.gates')), 2, 1)
            sp = lambda key: np.logaddexp(0., s['core.' + key])
            mu = (s['core.bias'] + np.tanh(affine(signal, 'core.drift'))
                  - sp('recovery') * recovery * v
                  + sp('regeneration') * regen * e - a)
            sigma, barrier = sp('diffusion') + 1e-4, sp('boundary') + 1e-4
            output = super().core(x, state)
            self.records.append(dict(voltage=v.copy(), drift=mu.copy(),
                sigma=np.broadcast_to(sigma, v.shape).copy(),
                barrier=np.broadcast_to(barrier, v.shape).copy(),
                old_voltage=output[1][1].copy(), old_hit=output[1][3].copy()))
            return output
    return Observer


def selected_stats(arrays, selection):
    ok = arrays['eligible'] & selection[:, None, None]
    selected = int(np.broadcast_to(selection[:, None, None], arrays['eligible'].shape).sum())
    output = dict(scalar_states=selected, eligible_states=int(ok.sum()),
                  outside_domain=selected-int(ok.sum()))
    keys = ('voltage', 'drift', 'sigma', 'barrier', 'old_voltage', 'old_hit',
            'renewal_voltage', 'count_mean', 'count_tail', 'at_least_two', 'terms')
    for key in keys:
        output[key] = description(arrays[key][ok])
    delta = arrays['renewal_voltage'][ok] - arrays['old_voltage'][ok]
    output['renewal_minus_old'] = description(delta)
    output['absolute_difference'] = description(np.abs(delta))
    output['difference_over_barrier'] = description(delta / arrays['barrier'][ok])
    output['absolute_difference_over_barrier'] = description(np.abs(delta) / arrays['barrier'][ok])
    output['expected_count_beyond_first'] = description(arrays['count_mean'][ok]-arrays['old_hit'][ok])
    output['negative_drift_states'] = int((arrays['drift'][ok] < 0).sum())
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--control-root', type=Path, required=True)
    parser.add_argument('--support', type=Path, required=True)
    parser.add_argument('--data', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--protocol', type=Path, required=True)
    parser.add_argument('--protocol-sha256', required=True)
    parser.add_argument('--runner-sha256', required=True)
    args = parser.parse_args()
    bound(__file__, args.runner_sha256)
    bound(args.protocol, args.protocol_sha256)
    args.output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    cpu_started = time.process_time()
    report = dict(schema='frozen-checkpoint-renewal-diagnosis-v1', complete=False,
        source_sha256=args.runner_sha256, protocol_sha256=args.protocol_sha256,
        dependency_sha256=SOURCES, data_sha256=DATA_SHA, models=[],
        training_steps=0, optimizer_steps=0, semantic_quality_evaluations=0,
        model_parameters_changed=False, elapsed_seconds=None,
        environment=dict(python=platform.python_version(), numpy=np.__version__,
                         scipy=scipy.__version__, platform=platform.platform()),
        scope='Local frozen-coefficient law comparison on opened full H2 histories; no changed forward or quality claim.')
    def guard():
        if time.perf_counter() - started > 300:
            raise TimeoutError('Declared 300-second scientific bound exhausted')
    try:
        root = args.control_root
        reader = module(root/'neural/v2/checkpoint_numpy.py', 'checkpoint_numpy')
        forward = module(args.support/'frozen_numpy_forward.py', 'frozen_numpy_forward')
        renewal = module(root/'renewal/renewal_reference.py', 'renewal_reference')
        Observer = observer_class(forward.FrozenForward)
        manifests = {}
        for family, expected in MANIFESTS.items():
            path = root/'neural/results'/family/'artifact-manifest.json'
            manifests[family] = json.loads(bound(path, expected).read_text())
        def load(family, name):
            entry = next(x for x in manifests[family]['files'] if x['path'] == name)
            path = root/'neural/results'/family/name
            bound(path, entry['sha256'], entry['bytes'])
            return reader.load_checkpoint(path), path, entry
        with np.load(bound(args.data, DATA_SHA, 66080), allow_pickle=False) as archive:
            data = {key: archive[key] for key in archive.files}
        nodes = graph(data['children'], data['node_depth'])
        observations = [data[f'observation_{m}'] for m in range(4)]
        if any(len(x) != 32 for x in observations) or data['directions'].shape != (4, 12):
            raise ValueError('Request/width geometry changed')
        report['input_checkpoint_files'] = []
        for seed in (11, 23, 37):
            checkpoint, cp_path, cp_entry = load('original', f'checkpoint_{seed}_hepta.pt')
            if checkpoint['mode'] != 'hepta' or checkpoint['width'] != 12:
                raise ValueError('Original model identity mismatch')
            state = checkpoint['generator']
            report['input_checkpoint_files'].append(cp_entry)
            for arm in ('latest', 'initial_only'):
                guard()
                adapter, ad_path, ad_entry = load('residual', f'residual_{seed}_hepta_{arm}.pt')
                if adapter['mode'] != 'hepta' or adapter['arm'] != arm or adapter['seed'] != seed:
                    raise ValueError('Residual model identity mismatch')
                report['input_checkpoint_files'].append(ad_entry)
                joined = dict(state)
                for name in ('drive', 'delta'):
                    joined.update({name+'.'+k: v for k, v in adapter[name].items()})
                before_hash = reader.state_hash(joined)
                plain = forward.FrozenForward(state, adapter, 'hepta', arm)
                observed = Observer(state, adapter, 'hepta', arm)
                def forward_hash(model):
                    table = dict(model.s)
                    for group in ('drive', 'delta'):
                        table.update({group+'.'+k: v for k, v in getattr(model, group).items()})
                    return reader.state_hash(table)
                frozen_hashes = (forward_hash(plain), forward_hash(observed))
                reference_z, reference_core = plain.tree(observations, data['directions'], nodes)
                actual_z, actual_core = observed.tree(observations, data['directions'], nodes)
                same = lambda x, y: x.dtype == y.dtype and x.shape == y.shape and x.tobytes() == y.tobytes()
                if not same(reference_z, actual_z) or not same(reference_core, actual_core):
                    raise AssertionError('Observation changed the forward output')
                if frozen_hashes != (forward_hash(plain), forward_hash(observed)):
                    raise AssertionError('Forward parameter state changed')
                if len(observed.records) != 73 or observed.records[0]['voltage'].shape != (32, 12):
                    raise AssertionError('Core execution schedule changed')
                arrays = {key: np.stack([row[key] for row in observed.records])
                          for key in observed.records[0]}
                eligible = ((arrays['voltage'] < arrays['barrier'])
                            & (arrays['barrier'] > 0) & (arrays['sigma'] > 0))
                arrays['eligible'] = eligible
                for key in ('renewal_voltage', 'count_mean', 'count_tail', 'at_least_two', 'terms'):
                    arrays[key] = np.full(eligible.shape, np.nan)
                old_error = 0.
                hit_error = 0.
                for index, location in enumerate(np.argwhere(eligible)):
                    if index % 64 == 0:
                        guard()
                    k = tuple(location)
                    v, mu, sigma, barrier = (float(arrays[key][k]) for key in
                                             ('voltage', 'drift', 'sigma', 'barrier'))
                    result = renewal.renewal_mean(v, mu, sigma, barrier, .5,
                                                 tail_tolerance=1e-12, max_terms=100000)
                    arrays['renewal_voltage'][k] = result.terminal_mean_partial
                    arrays['count_mean'][k] = result.count_mean_partial
                    arrays['count_tail'][k] = result.count_tail_bound
                    arrays['terms'][k] = result.terms
                    arrays['at_least_two'][k] = renewal.first_passage(2*barrier-v, mu, sigma, .5)[0]
                    old_error = max(old_error, abs(result.interval_end_reset_mean-arrays['old_voltage'][k]))
                    hit_error = max(hit_error, abs(result.hit_probability-arrays['old_hit'][k]))
                if old_error > 2e-12 or hit_error > 2e-12:
                    raise AssertionError('Original scalar algebra check failed')
                if reader.state_hash(joined) != before_hash:
                    raise AssertionError('Parameter state changed')
                bound(cp_path, cp_entry['sha256'], cp_entry['bytes'])
                bound(ad_path, ad_entry['sha256'], ad_entry['bytes'])
                arrays['node_depth'] = data['node_depth']
                file_name = f'diagnosis_{seed}_hepta_{arm}.npz'
                np.savez_compressed(args.output/file_name, **arrays)
                item = dict(seed=seed, mode='hepta', arm=arm, complete=True,
                    parameter_state_sha256=before_hash, parameter_state_unchanged=True,
                    reference_latent_sha256=hashlib.sha256(reference_z.tobytes()).hexdigest(),
                    reference_core_sha256=hashlib.sha256(reference_core.tobytes()).hexdigest(),
                    observation_latent_bit_identical=True, observation_core_bit_identical=True,
                    maximum_old_voltage_error=old_error, maximum_old_hit_error=hit_error,
                    forward_linear_macs_plain=plain.linear_macs,
                    forward_linear_macs_observed=observed.linear_macs,
                    diagnostic_linear_macs=observed.diagnostic_macs,
                    all_depths=selected_stats(arrays, np.ones(73, dtype=bool)),
                    by_depth={str(d): selected_stats(arrays, data['node_depth']==d) for d in (0, 1, 2)},
                    arrays=dict(path=file_name, bytes=(args.output/file_name).stat().st_size,
                                sha256=sha(args.output/file_name)))
                report['models'].append(item)
                write_json(args.output/'partial.json', report)
        if len(report['models']) != 6:
            raise AssertionError('Missing frozen model')
        report['complete'] = True
    except Exception as exc:
        report['error'] = type(exc).__name__ + ': ' + str(exc)
        report['traceback'] = traceback.format_exc()
    report['elapsed_seconds'] = time.perf_counter()-started
    report['process_cpu_seconds'] = time.process_time()-cpu_started
    report['max_rss_bytes'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
    write_json(args.output/'analysis.json', report)
    compact = dict(schema=report['schema'], complete=report['complete'],
        source_sha256=report['source_sha256'], protocol_sha256=report['protocol_sha256'],
        elapsed_seconds=report['elapsed_seconds'], process_cpu_seconds=report['process_cpu_seconds'],
        max_rss_bytes=report['max_rss_bytes'], models=[dict(seed=x['seed'], arm=x['arm'],
            **{key: x[key] for key in ('observation_latent_bit_identical', 'observation_core_bit_identical',
                'maximum_old_voltage_error', 'maximum_old_hit_error', 'forward_linear_macs_plain',
                'forward_linear_macs_observed', 'diagnostic_linear_macs', 'all_depths', 'arrays')})
            for x in report['models']], scope=report['scope'])
    if 'error' in report:
        compact['error'] = report['error']
    write_json(args.output/'summary.json', compact)
    files = [dict(path=p.name, bytes=p.stat().st_size, sha256=sha(p))
             for p in sorted(args.output.iterdir()) if p.is_file()]
    write_json(args.output/'artifact-manifest.json', dict(schema='hepta-artifact-manifest-v1',
        request_id='ndu-frozen-checkpoint-renewal-20261214-v1', files=files))
    print(json.dumps(dict(complete=report['complete'], models=len(report['models']),
        elapsed_seconds=report['elapsed_seconds'], error=report.get('error'))))
    return 0 if report['complete'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
