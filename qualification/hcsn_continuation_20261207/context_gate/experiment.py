"""Predeclared fit then fresh evaluation of observable-context readout heads."""
import argparse
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import platform
import sys
import time

import numpy as np
from head import (COEFFICIENT_BUDGET, RAW_BUDGET, check_budget, exact_squared_norm,
                  expand, predict, qualify)

HERE = Path(__file__).resolve().parent
NEW, ROOT = HERE.parent, HERE.parents[2]
PRIOR = ROOT/'qualification/hcsn_rollover_audit_20261206'
INPUT = PRIOR/'robustness_results'
sys.path.insert(0, str(NEW/'raw_norm_repair'))
from fit_raw_norm import decomposition, serialize, solve_budget
sys.path.insert(0, str(NEW))
import evaluate_raw_norm as frozen

POPULATIONS = (890701, 890703)
VARIANTS = ('linear_cap_1000', 'context_gate')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False)+'\n')


def source_pins():
    previous = json.loads((INPUT/'SOURCE_SEAL.json').read_text())['sha256']
    for name, sha in previous.items():
        if digest(ROOT/name) != sha:
            raise ArithmeticError('changed inherited execution source: '+name)
    paths = [HERE/n for n in ('head.py', 'experiment.py', 'verify.py', 'PROTOCOL.md')]
    paths += [NEW/'evaluate_raw_norm.py', NEW/'raw_norm_repair/fit_raw_norm.py']
    return {**previous, **{str(p.relative_to(ROOT)):digest(p) for p in paths}}


def input_pins():
    paths = [INPUT/n for n in ('fit_arrays.npz', 'candidates.npz', 'FIT.json',
                              'training_data.npz', 'validation_data.npz')]
    paths += [NEW/'raw_norm_repair/artifacts/candidates_cap_1000.npz',
              NEW/'raw_norm_repair/artifacts/CANDIDATES_SEAL.json',
              NEW/'frozen_tables.npz', NEW/'TABLES.json']
    return {str(p.relative_to(ROOT)):digest(p) for p in paths}


def environment():
    keys = ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS')
    values = {k:os.environ.get(k) for k in keys}
    if set(values.values()) != {'1'}:
        raise RuntimeError('set all four numerical thread limits to 1')
    return {'python':platform.python_version(), 'numpy':np.__version__, 'threads':values,
            'arithmetic':'FP32 frozen encoder and prediction; FP64 constrained head solve; NumPy CPU'}


def queries(archive):
    result = []
    for condition in frozen.EVAL_CONDITIONS[:6]:
        key = condition if condition not in ('half_step', 'quarter_step') else 'id'
        q = archive[key+'__x'][:, -1, 4].astype(np.float32)
        if not np.all(abs(q)==1):
            raise ArithmeticError('archived observed query is not a sign')
        result.append(q)
    return np.array(result)


def fit(output):
    began = time.perf_counter()
    output.mkdir(parents=True, exist_ok=False)
    write(output/'SOURCE_SEAL.json', {'sources':source_pins(), 'inputs':input_pins(),
          'environment':environment(), 'fresh_holdout_generated':False,
          'new_populations':POPULATIONS, 'raw_feature_slope_budget':RAW_BUDGET,
          'head_coefficients':50, 'comparator_coefficients':25})
    write(output/'QUALIFICATION.json', qualify())
    data = np.load(INPUT/'fit_arrays.npz', allow_pickle=False)
    train_data = np.load(INPUT/'training_data.npz', allow_pickle=False)
    validation_data = np.load(INPUT/'validation_data.npz', allow_pickle=False)
    tq, vq = queries(train_data), queries(validation_data)
    y, yv = data['train_targets'], data['validation_targets']
    candidates, arrays, rows = {}, {}, []
    for seed in frozen.SEEDS:
        for arm in frozen.ARMS:
            key = f'{seed}_{arm}'
            ft, fv = data[key+'__train_features'], data[key+'__validation_features']
            raw_center = ft.astype(float).reshape(-1, 24).mean(0).astype(np.float32)
            begin = time.perf_counter()
            xt = expand(ft, tq, raw_center).reshape(-1, 49)
            xv = expand(fv, vq, raw_center).reshape(-1, 49)
            parts = decomposition(xt.astype(float), y.reshape(-1).astype(float))
            a, lam, iterations, kkt = solve_budget(parts, COEFFICIENT_BUDGET)
            weights, center, _, shrinks = serialize(parts, a, COEFFICIENT_BUDGET)
            while 2*exact_squared_norm(weights[:-1]) > Fraction(1000000):
                weights[:-1] *= np.float32(1-8*np.finfo(np.float32).eps)
                weights[-1] = np.float32(parts[1]+(center.astype(float)-parts[0])@weights[:-1].astype(float))
                shrinks += 1
            budget = check_budget(weights)
            pt = predict(ft, tq, raw_center, center, weights)
            pv = predict(fv, vq, raw_center, center, weights)
            for name, value in (('weights',weights),('center',center),('raw_center',raw_center)):
                candidates[key+'__'+name] = value
            arrays[key+'__training_predictions'] = pt
            arrays[key+'__validation_predictions'] = pv
            rows.append({'seed':seed,'arm':arm,'lambda':lam,'iterations':iterations,
                         'kkt_relative':kkt,'postcast_shrinks':shrinks,
                         'training_nmse':(np.mean((pt.astype(float)-y)**2,axis=1)/np.mean(y*y,axis=1)).tolist(),
                         'validation_nmse':(np.mean((pv.astype(float)-yv)**2,axis=1)/np.mean(yv*yv,axis=1)).tolist(),
                         'head_fit_and_prediction_seconds':time.perf_counter()-begin,**budget})
    np.savez_compressed(output/'candidates.npz', **candidates)
    np.savez_compressed(output/'fit_predictions.npz', **arrays)
    write(output/'FIT.json', {'rows':rows,'candidate_count':54,'hidden_training_steps':0,
          'fresh_holdout_generated':False,'head_selection_performed':False,
          'seconds_after_imports':time.perf_counter()-began,
          'encoder_feature_cost_is_previously_incurred':True,
          'prior_fit_cost_reference':'qualification/hcsn_rollover_audit_20261206/robustness_results/FIT.json'})
    names = ('candidates.npz','fit_predictions.npz','FIT.json','SOURCE_SEAL.json','QUALIFICATION.json')
    write(output/'CANDIDATES_SEAL.json', {'sha256':{n:digest(output/n) for n in names},
          'test_populations':POPULATIONS,'evaluation_generated':False})
    print(json.dumps({'phase':'fit','heads':54,'seconds':time.perf_counter()-began}),flush=True)


def check(output):
    seal = json.loads((output/'CANDIDATES_SEAL.json').read_text())
    for name, sha in seal['sha256'].items():
        if digest(output/name) != sha:
            raise ArithmeticError('changed fit evidence: '+name)
    source = json.loads((output/'SOURCE_SEAL.json').read_text())
    if source['sources'] != source_pins() or source['inputs'] != input_pins():
        raise ArithmeticError('changed source or input bytes')
    if source['environment'] != environment():
        raise ArithmeticError('changed execution environment')


def evaluate(output):
    began = time.perf_counter()
    check(output)
    marker = output/'EVALUATION_STARTED.json'
    if marker.exists():
        raise FileExistsError('evaluation has already been attempted')
    write(marker, {'candidate_seal_sha256':digest(output/'CANDIDATES_SEAL.json'),
                   'new_populations':POPULATIONS,'refit_or_reselection':False})
    gate = np.load(output/'candidates.npz', allow_pickle=False)
    linear = np.load(NEW/'raw_norm_repair/artifacts/candidates_cap_1000.npz', allow_pickle=False)
    tables = np.load(NEW/'frozen_tables.npz', allow_pickle=False)
    manifest = json.loads((NEW/'TABLES.json').read_text())
    rows, files = [], {}
    for population in POPULATIONS:
        views = frozen.views(population,512,include_eighth=True)
        raw = {f'{c}__{k}':views[c][j] for c in frozen.EVAL_CONDITIONS[:4]
               for j,k in enumerate(('x','y'))}
        path = output/f'population_{population}.npz'
        np.savez_compressed(path,**raw)
        files[path.name] = digest(path)
        for seed in frozen.SEEDS:
            params = {k:linear[f'{seed}__hidden__{k}'] for k in frozen.KEYS}
            all_features, all_predictions, all_queries = [], [], []
            for condition in frozen.EVAL_CONDITIONS:
                x,y,dt = views[condition]
                query = x[:,-1,4].astype(np.float32)
                features, predictions = [], []
                for arm in frozen.ARMS:
                    start = time.perf_counter()
                    model = frozen.model_for(arm,dt,tables,manifest)
                    setup = time.perf_counter()-start
                    start = time.perf_counter()
                    run = model.forward(params,x.astype(np.float32))
                    forward = time.perf_counter()-start
                    feature = run.pop('features')
                    run.pop('final_state')
                    features.append(feature)
                    key = f'{seed}_{arm}'
                    start = time.perf_counter()
                    lp = frozen.predict(frozen.normalize(feature,linear[key+'__center'],linear[key+'__scale']),linear[key+'__weights'])
                    linear_seconds = time.perf_counter()-start
                    start = time.perf_counter()
                    gp = predict(feature,query,gate[key+'__raw_center'],gate[key+'__center'],gate[key+'__weights'])
                    gate_seconds = time.perf_counter()-start
                    budget = check_budget(gate[key+'__weights'])
                    predictions.append([lp,gp])
                    for variant,pred,seconds in zip(VARIANTS,(lp,gp),(linear_seconds,gate_seconds)):
                        if not np.isfinite(pred).all():
                            raise ArithmeticError('nonfinite output')
                        mse = float(np.mean((pred.astype(float)-y)**2))
                        zero = float(np.mean(y*y))
                        rows.append({'population':population,'seed':seed,'condition':condition,
                                     'arm':arm,'variant':variant,'mse':mse,'zero_mse':zero,'nmse':mse/zero,
                                     'encoder_seconds':forward if variant==VARIANTS[0] else 0.,
                                     'setup_seconds':setup if variant==VARIANTS[0] else 0.,
                                     'head_seconds':seconds,**run,**(budget if variant==VARIANTS[1] else {})})
                all_features.append(features)
                all_predictions.append(predictions)
                all_queries.append(query)
            path = output/f'predictions_{population}_{seed}.npz'
            np.savez_compressed(path,features=np.array(all_features),predictions=np.array(all_predictions),
                                queries=np.array(all_queries),targets=np.array([views[c][1] for c in frozen.EVAL_CONDITIONS]))
            files[path.name] = digest(path)
            print(json.dumps({'population':population,'seed':seed,'rows':len(rows)}),flush=True)
    summary = []
    for c in frozen.EVAL_CONDITIONS:
        for arm in frozen.ARMS:
            for variant in VARIANTS:
                group = [r for r in rows if (r['condition'],r['arm'],r['variant'])==(c,arm,variant)]
                summary.append({'condition':c,'arm':arm,'variant':variant,
                                'mse':float(np.mean([r['mse'] for r in group])),
                                'nmse':float(np.mean([r['nmse'] for r in group]))})
    write(output/'EVALUATION.json',{'rows':rows,'summary':summary,'artifact_sha256':files,
          'encoder_calls':756,'head_rows':len(rows),'seconds':time.perf_counter()-began,
          'refit_or_reselection':False,'actual_device':'NumPy CPU'})
    write(output/'SUMMARY.json',{'summary':summary,'seconds':time.perf_counter()-began})


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('phase', choices=('fit','evaluate'))
    parser.add_argument('--output',type=Path,required=True)
    args = parser.parse_args()
    (fit if args.phase=='fit' else evaluate)(args.output)
