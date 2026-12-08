"""Independently verify frozen attribution evidence without creating task data.

Read-only check: hashes, train-only statistics, ridge selection, FP32 head
replay, all raw prediction metrics, clock ratios and paired initializations.
The hidden encoder is not independently replayed by this artifact verifier.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import time
import numpy as np

ARMS = ('hcsn', 'financial_polynomial', 'generic_financial', 'generic_polynomial',
        'affine_financial', 'affine_polynomial', 'quadratic_financial', 'quadratic_polynomial', 'tanh')
SEEDS = (860201, 860203, 860209, 860213, 860221, 860239)
POPS = (860501, 860503)
CONDS = ('id', 'amplitude', 'timing', 'distractor', 'half_step', 'quarter_step')
LAMBDAS = (0., 1e-12, 1e-10, 1e-8, 1e-6, 1e-4, 1e-2, 1.)

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def read(p):
    return json.loads(p.read_text())

def check(ok, message):
    if not ok:
        raise AssertionError(message)

def close(a, b, message):
    check(np.allclose(a, b, rtol=2e-12, atol=2e-12), message)

def verify(out, root):
    started = time.perf_counter()
    check(all(os.environ.get(n) == '1' for n in ('OPENBLAS_NUM_THREADS',
        'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS')), 'one-thread launch')
    seal, source, fit, result, begin = [read(out/n) for n in
        ('CANDIDATES_SEAL.json', 'SOURCE_SEAL.json', 'FIT.json', 'EVALUATION.json', 'EVALUATION_STARTED.json')]
    for n, h in seal['sha256'].items():
        check(sha(out/n) == h, 'candidate evidence hash: '+n)
    for n, h in source['sha256'].items():
        check(sha(root/n) == h, 'source hash: '+n)
    for n, h in result['artifacts'].items():
        check(sha(out/n) == h, 'evaluation archive hash: '+n)
    check(sha(out/'CANDIDATES_SEAL.json') == result['candidate_seal_sha256'] == begin['seal_sha256'], 'seal linkage')
    check(datetime.fromisoformat(begin['created_at_utc']) >= datetime.fromisoformat(seal['created_at_utc']), 'seal precedes evaluation')
    check(seal['evaluation_generated'] is False and result['evaluation_used_for_selection'] is False, 'selection declarations')
    check(len(fit['rows']) == seal['candidate_count'] == 54, '54 fitted candidates')
    check({(r['seed'],r['arm']) for r in fit['rows']} == {(s,a) for s in SEEDS for a in ARMS}, 'fit coverage')
    check(len(result['rows']) == result['inference_count'] == 648, '648 inference rows')
    records = {(r['population_seed'],r['seed'],r['condition'],r['arm']):r for r in result['rows']}
    check(set(records) == {(p,s,c,a) for p in POPS for s in SEEDS for c in CONDS for a in ARMS}, 'inference coverage')
    candidate = np.load(out/'candidates.npz',allow_pickle=False)
    arrays = np.load(out/'fit_arrays.npz',allow_pickle=False)
    data = np.load(out/'training_data.npz',allow_pickle=False)
    check(len(candidate.files) == 180, 'candidate field count')
    for s in SEEDS:
        hidden = [candidate[f'{s}__hidden__{n}'] for n in ('input','bias','recurrent')]
        check([v.shape for v in hidden] == [(8,5),(8,),(8,24)], '240 hidden scalar layout')
        check(all(v.dtype == np.float32 and np.isfinite(v).all() for v in hidden), 'hidden FP32')
    head_checks=[]
    for r in fit['rows']:
        key=r['key']
        get=lambda n:arrays[f'{key}__{n}']
        ft,fv=get('raw_train_features32'),get('raw_validation_features32')
        check(ft.shape == (128,24) and fv.shape == (64,24) and ft.dtype == fv.dtype == np.float32,'fit feature budget')
        center=ft.astype(np.float64).mean(0).astype(np.float32)
        sd=ft.astype(np.float64).std(0)
        scale=np.where(sd == 0,1.,sd).astype(np.float32)
        check(np.array_equal(candidate[key+'__center'],center),'training center only')
        check(np.array_equal(candidate[key+'__scale'],scale),'training scale only')
        zt,zv=(ft-center)/scale,(fv-center)/scale
        check(np.array_equal(zt,get('normalized_train_features32')),'train normalization')
        check(np.array_equal(zv,get('normalized_validation_features32')),'validation normalization')
        check(np.array_equal(get('lambda_grid'),np.asarray(LAMBDAS)),'ridge grid')
        w32,w64=get('grid_weights32'),get('grid_weights64')
        check(np.array_equal(w64.astype(np.float32),w32),'head FP32 casting')
        design=np.column_stack([zt.astype(np.float64),np.ones(128)])
        penalty=np.diag(np.r_[np.ones(24),0.])
        losses,normal_residuals=[],[]
        for j,lam in enumerate(LAMBDAS):
            pt,pv=zt@w32[j,:-1]+w32[j,-1],zv@w32[j,:-1]+w32[j,-1]
            check(np.array_equal(pt,get('grid_train_prediction32')[j]),'train head replay')
            check(np.array_equal(pv,get('grid_validation_prediction32')[j]),'validation head replay')
            value=float(np.mean((pv.astype(np.float64)-data['yv'])**2))
            close(value,r['selection']['grid'][j]['actual_fp32_validation_mse'],'validation MSE')
            losses.append(value if np.isfinite(value) and np.isfinite(pt).all() and np.isfinite(w32[j]).all() else np.inf)
            residual=design@w64[j]-data['y']
            normal=float(np.max(abs(design.T@residual/128+lam*penalty@w64[j])))
            close(normal,r['selection']['grid'][j]['normal_residual_inf_for_mean_objective'],'normal residual')
            normal_residuals.append(normal)
        index=int(np.argmin(losses))
        check(index == int(get('selected_grid_index')) == r['selection']['selected_grid_index'],'first validation minimum')
        check(np.array_equal(candidate[key+'__weights'],w32[index]),'selected candidate head')
        head_checks.append({'seed':r['seed'],'arm':r['arm'],'lambda':LAMBDAS[index],
            'min_scale':float(scale.min()),'max_abs_weight':float(abs(w32[index]).max()),
            'normal_residual_inf':normal_residuals[index]})
    mse,paired,clock={},[],[]
    clock_lookup={(r['population_seed'],r['seed'],r['arm']):r for r in result['clock_refinement']}
    check(len(clock_lookup) == 108,'clock row count')
    max_head_error=0.
    for p in POPS:
        population=np.load(out/f'population_{p}.npz',allow_pickle=False)
        for s in SEEDS:
            saved=np.load(out/f'predictions_{p}_{s}.npz',allow_pickle=False)
            pred,y,features=saved['predictions'],saved['targets'],saved['id_features']
            check(pred.shape == (6,9,512) and y.shape == (6,512) and features.shape == (9,512,24),'prediction array shapes')
            check(pred.dtype == features.dtype == np.float32 and np.isfinite(pred).all() and np.isfinite(y).all(),'FP32 finite arrays')
            for ci,c in enumerate(CONDS):
                check(np.array_equal(y[ci],population[('id' if c in ('half_step','quarter_step') else c)+'__y']),'raw target identities')
                sq=(pred[ci].astype(np.float64)-y[ci])**2
                for ai,a in enumerate(ARMS):
                    k=p,s,c,a
                    mse[k]=float(np.mean(sq[ai]))
                    close(mse[k],records[k]['mse'],'raw prediction MSE')
                    close(float(np.mean(y[ci]**2)),records[k]['zero_predictor_mse'],'zero predictor')
                    check(records[k]['dtype'] == 'float32','reported FP32')
                    if ai:
                        paired.append({'population_seed':p,'seed':s,'condition':c,'control':a,
                            'hcsn_minus_control_mse':float(np.mean(sq[0]-sq[ai])),
                            'episode_win_fraction':float(np.mean(sq[0] < sq[ai]))})
            for ai,a in enumerate(ARMS):
                key=f'{s}_{a}'
                w,center,scale=[candidate[key+'__'+n] for n in ('weights','center','scale')]
                replay=((features[ai]-center)/scale)@w[:-1]+w[-1]
                max_head_error=max(max_head_error,float(np.max(abs(replay-pred[0,ai]))))
                check(np.array_equal(replay,pred[0,ai]),'ID head replay bitwise equality')
                d1=float(np.sqrt(np.mean((pred[4,ai].astype(np.float64)-pred[0,ai])**2)))
                d2=float(np.sqrt(np.mean((pred[5,ai].astype(np.float64)-pred[4,ai])**2)))
                old=clock_lookup[p,s,a]
                close(d1,old['rms_coarse_half'],'coarse-half RMS')
                close(d2,old['rms_half_quarter'],'half-quarter RMS')
                check((old['ratio'] is None) == (d1 == 0),'clock denominator')
                if d1:
                    close(d2/d1,old['ratio'],'clock ratio')
                clock.append({'population_seed':p,'seed':s,'arm':a,'coarse_half_rms':d1,
                    'half_quarter_rms':d2,'ratio':None if not d1 else d2/d1})
    summary,paired_summary=[],[]
    lookup={(r['condition'],r['arm']):r['mean_mse'] for r in result['summary']}
    for c in CONDS:
        for a in ARMS:
            means=[float(np.mean([mse[p,s,c,a] for p in POPS])) for s in SEEDS]
            close(float(np.mean(means)),lookup[c,a],'summary MSE')
            summary.append({'condition':c,'arm':a,'mean_mse':float(np.mean(means)),
                'min_seed_mean':min(means),'max_seed_mean':max(means)})
        for a in ARMS[1:]:
            gaps=[float(np.mean([mse[p,s,c,'hcsn']-mse[p,s,c,a] for p in POPS])) for s in SEEDS]
            paired_summary.append({'condition':c,'control':a,'hcsn_minus_control_mse':float(np.mean(gaps)),
                'hcsn_winning_initializations_out_of_6':sum(g < 0 for g in gaps),
                'min_seed_mean_gap':min(gaps),'max_seed_mean_gap':max(gaps)})
    return {'passed':True,'created_at_utc':datetime.now(timezone.utc).isoformat(),
        'verifier_sha256':sha(Path(__file__)),'candidate_seal_sha256':sha(out/'CANDIDATES_SEAL.json'),
        'evaluation_sha256':sha(out/'EVALUATION.json'),'candidate_count':54,'inference_rows':648,
        'raw_predictions_and_all_grid_heads_verified':True,'hidden_encoder_replayed':False,
        'max_ID_head_error':max_head_error,'summary':summary,'paired_summary':paired_summary,
        'paired_rows':paired,'clock':clock,'head_checks':head_checks,
        'audit_seconds_after_imports':time.perf_counter()-started,
        'scope':'Six initializations share two populations; 648 rows are not independent replicates.'}

if __name__ == '__main__':
    p=argparse.ArgumentParser()
    p.add_argument('results',type=Path)
    p.add_argument('--root',type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(verify(a.results,a.root),indent=2,allow_nan=False))
