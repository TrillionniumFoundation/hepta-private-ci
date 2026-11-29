"""Presealed exploratory real-label editing, with separately invoked confirmation."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import resource
import tarfile
import time

import numpy as np

import core

HERE = Path(__file__).resolve().parent
SEEDS = (137, 311, 557)
SOURCES = {
    137: Path('/workspace/scratch/cd3dbf666179/research_repro/hepta_nov28_update/original_archives/basis-parent-137.tar'),
    311: Path('/workspace/scratch/cd3dbf666179/research_repro/hepta_multiseed_compiled_readout_v1/original_archives/basis-parent-311.tar'),
    557: Path('/workspace/scratch/cd3dbf666179/research_repro/hepta_multiseed_compiled_readout_v1/original_archives/basis-parent-557.tar'),
}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save(path, obj):
    with Path(path).open('x') as stream:
        json.dump(obj, stream, indent=1, sort_keys=True, allow_nan=False)
        stream.write('\n')


def arrays(seed, member, protocol):
    with tarfile.open(SOURCES[seed], 'r') as archive:
        blob = archive.extractfile(member).read()
    identity = hashlib.sha256(blob).hexdigest()
    if identity != protocol['inputs'][str(seed)][member]:
        raise ValueError(('input changed', seed, member))
    with np.load(io.BytesIO(blob), allow_pickle=False) as container:
        return {key: container[key].copy() for key in container.files}


def pin(protocol):
    for name, identity in protocol['source_sha256'].items():
        if sha(HERE / name) != identity:
            raise ValueError(('source changed', name))


def numerical():
    rng = np.random.default_rng(616991)
    x, t, w0 = rng.normal(size=(55, 9)), rng.normal(size=(72, 9)), rng.normal(size=(9, 12))
    labels = np.arange(55)
    w = w0 + .01 * rng.normal(size=w0.shape)
    reference = core.softmax(core.scores(x, t, w0))
    loss, gradient = core.objective_gradient(x, t, labels, w, w0, reference)
    comparisons = []
    for index in range(4):
        q = rng.normal(size=w.shape)
        q /= np.linalg.norm(q)
        epsilon = 1e-5
        a = core.objective_gradient(x, t, labels, w + epsilon * q, w0, reference)[0]
        b = core.objective_gradient(x, t, labels, w - epsilon * q, w0, reference)[0]
        finite = (a - b) / (2 * epsilon)
        analytic = float(np.sum(gradient * q))
        error = abs(finite - analytic)
        if error > 2e-7:
            raise ValueError(('gradient mismatch', error))
        comparisons.append({'direction': index, 'analytic': analytic, 'finite': finite, 'error': error})
    return {'loss': loss, 'directional_checks': comparisons, 'max_abs_error': max(x['error'] for x in comparisons)}


def fit(protocol, output):
    pin(protocol)
    output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    checks = numerical()
    save(output / 'NUMERICAL.json', checks)
    result, weights = {}, {}
    for seed in SEEDS:
        begin = time.perf_counter()
        with tarfile.open(SOURCES[seed], 'r') as archive:
            checkpoint = archive.extractfile('parent.pt').read()
        if hashlib.sha256(checkpoint).hexdigest() != protocol['inputs'][str(seed)]['parent.pt']:
            raise ValueError('actual parent checkpoint identity')
        del checkpoint
        values = arrays(seed, 'basis.npz', protocol)
        x, text, labels, w0, dev, dy = (values[k] for k in ('train', 'text', 'train_y', 'W0', 'dev', 'dev_y'))
        x, text, w0, dev = [a.astype(np.float64) for a in (x, text, w0, dev)]
        if x.shape != (4984, 96) or dev.shape != (1147, 96) or text.shape != (72, 96) or w0.shape != (96, 256):
            raise ValueError('source dimensions')
        setup = time.perf_counter()
        parent = core.scores(x, text, w0)
        basis, fixed, null, spectral = core.directions(x, text, labels, w0)
        direction_s = time.perf_counter() - setup
        probe_start = time.perf_counter()
        response, eps = core.forward_probe(x, text, w0, basis)
        probe_s = time.perf_counter() - probe_start
        traces = {}
        selected_norm = None
        charged_direct = None
        for arm in ('secant', 'unprotected', 'wrong_target', 'frozen_target', 'random_norm'):
            clock = time.perf_counter()
            if arm == 'frozen_target':
                delta = core.capped(fixed, w0)
            elif arm == 'random_norm':
                random = np.random.default_rng(616991 + seed).normal(size=(null.shape[1], w0.shape[1]))
                delta = null @ random
                delta *= selected_norm / max(np.linalg.norm(delta), 1e-30)
            else:
                delta = core.capped(core.secant_delta(response, parent, labels, basis, arm), w0)
            candidates = [('keep', w0)] + [(f'scale{scale:g}', w0 + scale * delta) for scale in (.25, .5, 1.)]
            selected, record = core.choose(dev, text, dy, w0, candidates)
            arm_s = time.perf_counter() - clock
            record.update({'own_fit_and_selection_s': arm_s, 'charged_basis_s': direction_s,
                           'charged_probe_s': probe_s if arm != 'frozen_target' else 0.,
                           'direct_target_mode': arm, 'changed_f32_elements': int(np.sum(selected != w0.astype(np.float32))),
                           'text_max_abs_delta_after_f32': float(np.max(np.abs(text @ (selected.astype(np.float64) - w0))))})
            if arm == 'secant':
                selected_norm = float(np.linalg.norm(delta))
                charged_direct = direction_s + probe_s + arm_s
            traces[arm] = record
            weights[f'{seed}/{arm}'] = selected
            for name, weight in candidates:
                weights[f'{seed}/candidate/{arm}/{name}'] = weight.astype(np.float32)
        traces['parent'] = {'parent': core.metrics(core.scores(dev, text, w0), dy), 'name': 'keep', 'index': 0}
        weights[f'{seed}/parent'] = w0.astype(np.float32)
        reference = core.softmax(parent)
        for scope, allowed in [('bp_subspace', basis), ('bp_full_head', None)]:
            clock = time.perf_counter()
            candidates, equal, trajectory, count, active = core.adam_candidates(x, text, labels, w0, reference, charged_direct, allowed)
            for suffix, proposals in [('128', candidates), ('equal_clock', equal)]:
                chosen, record = core.choose(dev, text, dy, w0, proposals)
                record.update({'actual_optimizer_updates': 128, 'fitting_wall_s': active,
                               'maximum_equal_fit_prefix_updates': count, 'equal_fit_prefix_s': charged_direct,
                               'quality_selection_excluded_from_prefix_clock': True,
                               'coordinate_dimension': len(basis) if allowed is not None else w0.size,
                               'text_max_abs_delta_after_f32': float(np.max(np.abs(text @ (chosen.astype(np.float64) - w0))))})
                traces[scope + '_' + suffix] = record
                weights[f'{seed}/{scope}_{suffix}'] = chosen
                for name, weight in proposals:
                    weights[f'{seed}/candidate/{scope}_{suffix}/{name}'] = weight.astype(np.float32)
            traces[scope + '_128']['complete_optimizer_and_both_selection_s'] = time.perf_counter() - clock
            save(output / f'BP_TRACE_{seed}_{scope}.json', trajectory)
        result[str(seed)] = {'spectral': spectral, 'probe_epsilon': eps, 'probe_count': 2 * len(basis),
                             'candidate_models': traces, 'wall_s': time.perf_counter() - begin,
                             'train_new': int((labels < 36).sum()), 'train_old': int((labels >= 36).sum()),
                             'source_parent_sha256': protocol['inputs'][str(seed)]['parent.pt']}
        print(json.dumps({'seed_fit_complete': seed, 'wall_s': result[str(seed)]['wall_s'],
                          'dev_choices': {k: v['name'] for k, v in traces.items()}}), flush=True)
    np.savez_compressed(output / 'ALL_HEADS.npz', **weights)
    seal = {'protocol_sha256': sha(HERE / 'PROTOCOL.json'), 'source_sha256': protocol['source_sha256'],
            'heads_sha256': sha(output / 'ALL_HEADS.npz'), 'models': result, 'held_decoded': False,
            'finished_unix_ns': time.time_ns(), 'wall_s': time.perf_counter() - started,
            'numpy': np.__version__, 'python': platform.python_version(), 'pid': os.getpid(),
            'peak_rss_kib': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    save(output / 'SELECTION.json', seal)


def confirm(protocol, output):
    pin(protocol)
    seal = json.loads((output / 'SELECTION.json').read_text())
    if seal['protocol_sha256'] != sha(HERE / 'PROTOCOL.json') or seal['heads_sha256'] != sha(output / 'ALL_HEADS.npz'):
        raise ValueError('selection changed')
    start = time.perf_counter()
    rows, scores, losses, actor = {}, {}, {}, None
    with np.load(output / 'ALL_HEADS.npz', allow_pickle=False) as weights:
        for seed in SEEDS:
            held = arrays(seed, 'held.npz', protocol)
            x, t, y = (held[k] for k in ('held', 'text', 'held_y'))
            x, t = x.astype(np.float64), t.astype(np.float64)
            actors = np.array([v.split('_')[0] for v in held['held_ids']])
            if actor is not None and not np.array_equal(actor, actors):
                raise ValueError('held row identity across parents')
            actor = actors
            parent = core.metrics(core.scores(x, t, weights[f'{seed}/parent'].astype(np.float64)), y)
            for arm, decision in seal['models'][str(seed)]['candidate_models'].items():
                w = weights[f'{seed}/{arm}'].astype(np.float64)
                z = core.scores(x, t, w)
                actual = core.metrics(z, y)
                dev_pass = arm != 'parent' and decision['candidates'][decision['index']]['quality_pass']
                rows[f'{seed}/{arm}'] = {'metrics': actual, 'parent': parent,
                    'held_quality_pass': core.quality_pass(actual, parent), 'dev_quality_pass': dev_pass,
                    'joint_quality_pass': bool(dev_pass and core.quality_pass(actual, parent)),
                    'selection': decision['name']}
                scores[f'{seed}/{arm}'] = z
                losses[seed, arm] = -core.logsoftmax(z)[np.arange(len(y)), y]
    np.savez_compressed(output / 'HELD_SCORES.npz', **scores, ids=held['held_ids'], labels=y)
    arms = tuple(seal['models']['137']['candidate_models'])
    summary = {arm: {'joint_passes': sum(rows[f'{s}/{arm}']['joint_quality_pass'] for s in SEEDS),
                     'mean': {group: {metric: float(np.mean([rows[f'{s}/{arm}']['metrics'][group][metric] for s in SEEDS]))
                                      for metric in ('nll', 'top1')} for group in ('new', 'old', 'all')}} for arm in arms}
    unique = np.unique(actor)
    draws = np.random.default_rng(229711).integers(len(unique), size=(4000, len(unique)))
    contrasts = {}
    for arm in arms:
        if arm == 'secant':
            continue
        delta = np.mean([losses[s, 'secant'] - losses[s, arm] for s in SEEDS], axis=0)
        contrasts[arm] = {}
        for group, mask in {'new': y < 36, 'old': y >= 36, 'all': np.ones(len(y), dtype=bool)}.items():
            n = np.array([np.sum(mask & (actor == a)) for a in unique])
            total = np.array([np.sum(delta[mask & (actor == a)]) for a in unique])
            boot = total[draws].sum(1) / n[draws].sum(1)
            contrasts[arm][group] = {'mean': float(delta[mask].mean()), 'percentile95': np.quantile(boot, [.025, .975]).tolist()}
    result = {'rows': rows, 'summary': summary, 'secant_minus_nll_actor_bootstrap': contrasts,
              'actors': len(unique), 'examples': len(y), 'seed_count': len(SEEDS), 'new_blind_test': False,
              'selection_sha256': sha(output / 'SELECTION.json'), 'scores_sha256': sha(output / 'HELD_SCORES.npz'),
              'confirm_wall_s': time.perf_counter() - start, 'production_changes': 0,
              'secant_joint_quality_gate_all_parents': all(rows[f'{s}/secant']['joint_quality_pass'] for s in SEEDS),
              'equal_quality_speedup_claim': False,
              'compute_comparator_scope': 'An actual 128-step fit and a measured optimization-only prefix, with separate development cost. The prefix is not a new process stopped at an end-to-end deadline.'}
    save(output / 'RESULTS.json', result)
    print(json.dumps(summary, indent=1), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=('numerical', 'fit', 'confirm'))
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    protocol = json.loads((HERE / 'PROTOCOL.json').read_text())
    if args.mode == 'numerical':
        print(json.dumps(numerical(), indent=1))
    elif args.mode == 'fit':
        fit(protocol, args.output)
    else:
        confirm(protocol, args.output)
