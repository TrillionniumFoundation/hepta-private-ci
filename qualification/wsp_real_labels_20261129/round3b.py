"""Sealed exploratory direction repairs; prior BP weights are reused, not fit."""
import argparse
import hashlib
import json
from pathlib import Path
import tarfile
import time
import numpy as np
import core
import radius_exact
import round3_methods as methods
import round3_exact
import run_study
from run_study import arrays, save, sha, SEEDS

HERE = Path(__file__).resolve().parent


def validate(protocol):
    for name, identity in protocol['source_sha256'].items():
        if sha(HERE/name) != identity:
            raise ValueError(('source identity', name))


def fit(protocol, out, baselines):
    validate(protocol); out.mkdir(exist_ok=False)
    for name, identity in protocol['baseline_sha256'].items():
        if sha(baselines/name) != identity:
            raise ValueError(('baseline identity', name))
    save(out/'NUMERICAL.json', methods.numerical())
    prior = json.loads((baselines/'SELECTION.json').read_text())
    rows, heads, raw = {}, {}, {}; began = time.perf_counter()
    with np.load(baselines/'SELECTED_HEADS.npz', allow_pickle=False) as previous:
        for seed in SEEDS:
            with tarfile.open(run_study.SOURCES[seed], 'r') as archive:
                checkpoint = archive.extractfile('parent.pt').read()
            if hashlib.sha256(checkpoint).hexdigest() != protocol['inputs'][str(seed)]['parent.pt']:
                raise ValueError('actual parent checkpoint identity')
            data = arrays(seed, 'basis.npz', protocol)
            x, t, w, dev = (data[k].astype('float64') for k in ('train', 'text', 'W0', 'dev'))
            y, dy = data['train_y'], data['dev_y']
            z = core.scores(x, t, w); probabilities = core.softmax(z)
            records = {}
            for arm in ('shared_lda_secant', 'one_gradient_exact_fisher'):
                start = time.perf_counter()
                if arm == 'shared_lda_secant':
                    q, info = methods.shared_lda_basis(x, t, y, w)
                    gradient = None
                else:
                    q, gradient, info = methods.gradient_basis(x, t, y, w, probabilities)
                    info['method_class'] = 'one analytic gradient and exact two-sided JVP/Fisher; not gradient-free'
                basis_s = time.perf_counter()-start
                probe = time.perf_counter(); j, eps = core.forward_probe(x, t, w, q)
                probe_s = time.perf_counter()-probe
                solve = time.perf_counter()
                if arm == 'shared_lda_secant':
                    delta = core.secant_delta(j, z, y, q, 'secant')
                    delta *= .20*np.linalg.norm(w)/max(np.linalg.norm(delta), 1e-30)
                    solver_info = {'local_task_derivatives': False}
                else:
                    delta, solver_info = round3_exact.compile_exact(x, t, w, y, q, j, z, gradient, eps)
                solve_s = time.perf_counter()-solve
                selection = time.perf_counter()
                candidates = [('keep', w.astype('float32'))]; admission = []
                for scale in (.25, .5, 1.):
                    candidate, check = radius_exact.represented_candidate(w, delta, scale)
                    check['represented_norm_ratio_f64'] = float(np.linalg.norm(candidate.astype('float64')-w)/np.linalg.norm(w))
                    check['f32_head_sha256'] = hashlib.sha256(candidate.astype('<f4').tobytes()).hexdigest()
                    candidates.append((f'scale{scale:g}', candidate)); admission.append(check)
                selected, decision = core.choose(dev, t, dy, w, candidates)
                if not radius_exact.admitted(selected, w):
                    raise ValueError('final selected F32 radius')
                decision.update({'basis': info, 'solver': solver_info, 'admission': admission,
                                 'basis_s': basis_s, 'probe_s': probe_s, 'solve_s': solve_s,
                                 'selection_including_exact_admission_s': time.perf_counter()-selection,
                                 'probe_epsilon': eps, 'full_training_probes': 32,
                                 'actual_optimizer_steps': 0, 'total_method_s': time.perf_counter()-start})
                records[arm] = decision
                heads[f'{seed}/{arm}'] = selected; raw[f'{seed}/{arm}'] = delta
            for arm in ('full_radius', 'bp_full_function', 'bp_full_joint_labels'):
                name = 'prior_'+arm
                heads[f'{seed}/{name}'] = previous[f'{seed}/{arm}'].copy()
                records[name] = {'copied_prior_selection': prior['parents'][str(seed)]['methods'][arm],
                                 'new_fitting_steps': 0,
                                 'exact_radius_pass': radius_exact.admitted(heads[f'{seed}/{name}'], w)}
            heads[f'{seed}/parent'] = w.astype('float32'); records['parent'] = {'name': 'keep'}
            rows[str(seed)] = records
            print(json.dumps({'seed': seed, 'choices': {a:r.get('name', 'copied') for a,r in records.items()},
                              'new_methods_s': {a:records[a]['total_method_s'] for a in ('shared_lda_secant','one_gradient_exact_fisher')}}), flush=True)
    np.savez_compressed(out/'SELECTED_HEADS.npz', **heads)
    np.savez_compressed(out/'RAW_DELTAS.npz', **raw)
    save(out/'SELECTION.json', {'protocol_sha256': sha(HERE/'ROUND3B_PROTOCOL.json'),
                               'heads_sha256': sha(out/'SELECTED_HEADS.npz'),
                               'deltas_sha256': sha(out/'RAW_DELTAS.npz'), 'parents': rows,
                               'held_decoded_this_round': False, 'historical_held_known': True,
                               'total_fit_s': time.perf_counter()-began, 'finished_unix_ns': time.time_ns()})


def confirm(protocol, out):
    validate(protocol); seal = json.loads((out/'SELECTION.json').read_text())
    if seal['protocol_sha256'] != sha(HERE/'ROUND3B_PROTOCOL.json') or seal['heads_sha256'] != sha(out/'SELECTED_HEADS.npz'):
        raise ValueError('seal mismatch')
    began = time.perf_counter(); rows, scores, losses = {}, {}, {}; actors0 = None
    with np.load(out/'SELECTED_HEADS.npz', allow_pickle=False) as heads:
        for seed in SEEDS:
            data = arrays(seed, 'held.npz', protocol)
            x, t = (data[k].astype('float64') for k in ('held','text')); y = data['held_y']
            actors = np.array([str(v).split('_')[0] for v in data['held_ids']])
            if actors0 is not None and not np.array_equal(actors, actors0):
                raise ValueError('held alignment')
            actors0 = actors; w = heads[f'{seed}/parent'].astype('float64')
            parent = core.metrics(core.scores(x, t, w), y)
            for arm, decision in seal['parents'][str(seed)].items():
                weight = heads[f'{seed}/{arm}']
                admitted = radius_exact.admitted(weight, w)
                if arm.startswith('prior_'):
                    previous = decision['copied_prior_selection']
                    devpass = previous['candidates'][previous['index']]['quality_pass']
                elif arm == 'parent':
                    devpass = False
                else:
                    devpass = decision['candidates'][decision['index']]['quality_pass']
                    if not admitted:
                        raise ValueError('sealed represented radius failed')
                z = core.scores(x,t,weight.astype('float64')); m = core.metrics(z,y)
                rows[f'{seed}/{arm}'] = {'metrics':m, 'parent':parent, 'dev_pass':devpass,
                    'held_quality_pass':core.quality_pass(m,parent), 'admitted':admitted,
                    'joint_pass':bool(admitted and devpass and core.quality_pass(m,parent))}
                scores[f'{seed}/{arm}'] = z
                losses[seed,arm] = -core.logsoftmax(z)[np.arange(len(y)),y]
    arms = tuple(seal['parents']['137']); summary = {}
    for arm in arms:
        summary[arm] = {'joint_passes':sum(rows[f'{s}/{arm}']['joint_pass'] for s in SEEDS),
            'mean':{g:{v:float(np.mean([rows[f'{s}/{arm}']['metrics'][g][v] for s in SEEDS]))
                       for v in ('nll','top1')} for g in ('new','old','all')}}
    unique = np.unique(actors)
    draws = np.random.default_rng(229711).integers(len(unique),size=(4000,len(unique)))
    contrasts = {}
    for method in ('shared_lda_secant','one_gradient_exact_fisher'):
        contrasts[method] = {}
        for reference in ('parent','prior_full_radius','prior_bp_full_function','prior_bp_full_joint_labels'):
            delta = np.mean([losses[s,method]-losses[s,reference] for s in SEEDS],axis=0)
            pair = {}
            for group,mask in {'new':y<36,'old':y>=36,'all':np.ones(len(y),dtype=bool)}.items():
                n = np.array([np.sum(mask&(actors==a)) for a in unique])
                total = np.array([np.sum(delta[mask&(actors==a)]) for a in unique])
                boot = total[draws].sum(1)/n[draws].sum(1)
                pair[group] = {'mean':float(delta[mask].mean()),'percentile95':np.quantile(boot,[.025,.975]).tolist()}
            contrasts[method][reference] = pair
    np.savez_compressed(out/'HELD_SCORES.npz', **scores, labels=y, ids=data['held_ids'])
    result = {'summary':summary,'rows':rows,'nll_contrasts':contrasts,
              'selection_sha256':sha(out/'SELECTION.json'),'scores_sha256':sha(out/'HELD_SCORES.npz'),
              'held_replay_s':time.perf_counter()-began,'new_blind_test':False,'promotion_claim':False,
              'training_scope':'target classes0-35 and retained36-71, all seen by original parent',
              'new_bp_optimizer_steps':0,'analytic_task_gradient_evaluations':3,
              'analytic_jvp_evaluations':48, 'finite_full_train_head_probes':192,'equal_quality_speedup_claim':False}
    save(out/'RESULTS.json',result); print(json.dumps(summary,indent=1),flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=('fit','confirm','numerical'))
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--baselines',type=Path,default=HERE/'results_v2')
    parser.add_argument('--inputs',type=Path)
    args = parser.parse_args()
    if args.mode == 'numerical':
        print(json.dumps(methods.numerical())); raise SystemExit
    if args.inputs:
        run_study.SOURCES = {s:args.inputs/f'basis-parent-{s}.tar' for s in SEEDS}
    protocol = json.loads((HERE/'ROUND3B_PROTOCOL.json').read_text())
    if args.mode == 'fit':
        fit(protocol,args.output,args.baselines)
    else:
        confirm(protocol,args.output)
