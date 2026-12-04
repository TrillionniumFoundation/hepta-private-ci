"""Read-only arithmetic audit of serialized rank-constrained head candidates."""
import os
for _variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_variable] = "1"
import hashlib
import io
import json
from pathlib import Path
import sys
import time
import numpy as np
from scipy.special import logsumexp

START, CPU_START = time.perf_counter(), time.process_time()
ROOT, PLAN_SHA = Path(sys.argv[1]), sys.argv[2]
FILES, MAXIMA = {}, {}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def read(pin):
    raw = Path(pin['path']).read_bytes()
    assert digest(raw) == pin['sha256'], pin['path']
    assert 'bytes' not in pin or len(raw) == pin['bytes']
    FILES[pin['path']] = {'bytes': len(raw), 'sha256': digest(raw)}
    return raw


def js(pin):
    return json.loads(read(pin))


def array(pin):
    result = np.load(io.BytesIO(read(pin)), allow_pickle=False)
    payload = pin['payload']
    assert list(result.shape) == payload['shape'] and result.dtype.str == payload['dtype_str']
    assert result.nbytes == payload['bytes'] and digest(result.tobytes(order='C')) == payload['sha256']
    assert np.isfinite(result).all()
    return result


def archive(pin):
    return np.load(io.BytesIO(read(pin)), allow_pickle=False)


def error(name, actual, expected, tolerance=1e-8):
    a, b = np.asarray(actual), np.asarray(expected)
    assert a.shape == b.shape and np.isfinite(a).all() and np.isfinite(b).all(), name
    value = float(np.max(np.abs(a - b)) / max(1., float(np.max(np.abs(a))), float(np.max(np.abs(b)))))
    MAXIMA[name] = max(MAXIMA.get(name, 0.), value)
    assert value <= tolerance, (name, value, tolerance)
    return value


def score(X, W, b):
    return np.einsum('nd,dk->nk', X, W, optimize=False) + b


def metrics_check(scores, y, reported):
    pred = np.argmax(scores, axis=1)
    confusion = np.zeros((12, 12), dtype=np.int64)
    np.add.at(confusion, (y, pred), 1)
    row, col = confusion.sum(1), confusion.sum(0)
    f1 = np.zeros(12)
    for k in range(12):
        if row[k] + col[k]:
            f1[k] = 2 * confusion[k, k] / (row[k] + col[k])
    logp = scores - logsumexp(scores, axis=1)[:, None]
    p = np.exp(logp)
    target = np.zeros_like(p)
    target[np.arange(len(y)), y] = 1
    values = {'accuracy': float(np.trace(confusion) / len(y)), 'macro_f1': float(f1.mean()),
        'nll': float(-logp[np.arange(len(y)), y].mean()), 'brier': float(np.mean(np.sum((p-target)**2, axis=1)))}
    assert reported['count'] == len(y) and reported['correct'] == int(np.trace(confusion))
    assert reported['confusion'] == confusion.tolist()
    error('metric_class_f1', f1, reported['class_f1'], 1e-10)
    for name, value in values.items():
        error('metric_' + name, value, reported[name], 1e-10)
    return pred, values


def objective(X, R, D, db, penalty):
    residual = score(X, D, db) - R
    half_mse = float(np.einsum('ij,ij->', residual, residual) / (2*len(X)))
    reg = float(penalty * np.einsum('ij,ij->', D, D) / 2)
    return {'squared_error_half_mean': half_mse, 'penalty': reg, 'objective': half_mse + reg}


plan = js({'path': str(ROOT/'PLAN.json'), 'sha256': PLAN_SHA})
assert digest((ROOT/'audit_rank_compiler.py').read_bytes()) == plan['audit_source_sha256']
assert digest((ROOT/'PLAN.md').read_bytes()) == plan['narrative_sha256']
producer_plan, fit, seal, test = (js(plan['inputs'][name]) for name in ('producer_plan','fit','seal','test'))
assert seal['plan_sha256'] == fit['plan_sha256'] == test['plan_sha256'] == plan['inputs']['producer_plan']['sha256']
assert test['candidate_seal_sha256'] == plan['inputs']['seal']['sha256']
assert all(seal['fit_report'][key] == value for key, value in plan['inputs']['fit'].items())
read(seal['fit_report'])
assert seal['test_arrays_read_before_seal'] == fit['test_arrays_read'] == 0
assert producer_plan['ranks'] == [1,2,4,8,11] and producer_plan['families'] == ['replacement','edit_original']
for name, sha in producer_plan['source_sha256'].items():
    read({'path': str(Path(producer_plan['remote_root'])/name), 'sha256': sha})
prior_seal = js(producer_plan['prior_seal'])
prior_fit = js(prior_seal['fit_report'])
assert fit['source_inputs']['fit_inputs'] == prior_seal['fit_inputs']
assert fit['source_inputs']['test_inputs'] == seal['test_inputs'] == prior_seal['test_inputs']
train = js(fit['source_inputs']['fit_inputs'])
test_inputs = js(seal['test_inputs'])
native = {r['key']:r for r in train['rows'] if r['mode']=='native'}
fitted = {r['key']:r for r in fit['rows']}
tested = {r['key']:r for r in test['rows']}
assert len(native)==len(fit['rows'])==len(fitted)==len(test['rows'])==len(tested)==36
assert set(native)==set(fitted)==set(tested)
prior_fitted = {r['key']:r for r in prior_fit['rows']}
prior_selected = {r['key']:r for r in prior_seal['selected'] if r['method']=='ridge'}
test_descriptions = {r['key']:r for r in test_inputs['rows']}
Vy, Ty = array(train['validation_labels']), array(test_inputs['test_labels'])
Vi, Ti = array(train['validation_ids']), array(test_inputs['test_ids'])
assert len(Vy)==275 and len(Ty)==550 and len(set(Vi.tolist()))==275 and len(set(Ti.tolist()))==550
assert not set(Vi.tolist()) & set(Ti.tolist())
pairs_reported = {(r['key'],r['family'],r['rank']):r for r in test['classification_pairs']}
assert len(pairs_reported)==len(test['classification_pairs'])==360
rows_out, computed_summaries = [], {}
candidate_count=reference_count=metric_rows=classification_pairs=0
for index, (key, description) in enumerate(native.items()):
    assert time.perf_counter()-START < plan['wall_cap_seconds']
    row, testrow = fitted[key], tested[key]
    X, y, ids = array(description['fit_features']), array(description['fit_labels']), array(description['fit_ids'])
    V, T = array(description['validation_features']), array(test_descriptions[key]['test_features'])
    assert X.shape==(1845,description['dimension']) and y.shape==(1845,) and len(set(ids.tolist()))==1845
    assert not set(ids.tolist()) & (set(Vi.tolist())|set(Ti.tolist()))
    assert np.all((y>=0)&(y<12)) and np.all((Vy>=0)&(Vy<12)) and np.all((Ty>=0)&(Ty<12))
    n,d=X.shape
    Wold,bold=array(description['original_head']['coefficient']),array(description['original_head']['head_bias'])
    error('original_transposed_parameter_binding', Wold.T,array(description['original_head']['head_weight']),0.)
    selection=prior_selected[key]
    assert row['prior_selected_id']==selection['candidate_id']==prior_fitted[key]['selected']['ridge']
    oldcandidate=next(c for c in prior_fitted[key]['candidates'] if c['id']==selection['candidate_id'])
    lam=oldcandidate['parameter']
    assert lam==row['penalty']==testrow['penalty'] and lam>0
    assert selection['candidate_arrays']==prior_fitted[key]['candidate_arrays']
    with archive(selection['candidate_arrays']) as a:
        priorW,priorb=a[selection['candidate_id']+'_W'],a[selection['candidate_id']+'_b']
    with archive(row['candidate_arrays']) as a:
        saved={name:a[name] for name in a.files}
    with archive(testrow['score_arrays']) as a:
        scored={name:a[name] for name in a.files}
    error('original_W_binding',saved['original_W'],Wold,0.)
    error('original_b_binding',saved['original_b'],bold,0.)
    error('selected_ridge_W_binding',saved['replacement_full_W'],priorW)
    error('selected_ridge_b_binding',saved['replacement_full_b'],priorb)
    Y=np.eye(12)[y]
    mean=X.mean(0); Xc=X-mean
    A=np.einsum('ni,nj->ij',Xc,Xc,optimize=False)/n+lam*np.eye(d)
    family_state={}
    references={item['id']:item for item in row['references']}
    candidates={item['id']:item for item in row['candidates']}
    evaluated={item['id']:item for item in testrow['evaluated']}
    expected={'original'}|{f+'_full' for f in ('replacement','edit_original')}|{
        f'{f}_{m}_r{r}' for f in ('replacement','edit_original') for m in ('data_metric','weight_svd') for r in (1,2,4,8,11)}
    assert len(candidates)==20 and len(references)==3 and set(evaluated)==set(references)|set(candidates)==expected
    for family in ('replacement','edit_original'):
        baseW,baseb=(np.zeros_like(Wold),np.zeros_like(bold)) if family=='replacement' else (Wold,bold)
        R=Y-score(X,baseW,baseb); rmean=R.mean(0)
        B=np.einsum('ni,nj->ij',Xc,R-rmean,optimize=False)/n
        D0=np.linalg.solve(A,B)
        error('independent_full_normal_equation',A@D0,B)
        gram=B.T@D0
        ev,Q=np.linalg.eigh((gram+gram.T)/2)
        ev,Q=ev[::-1],Q[:,::-1]
        error('right_gram_eigen_residual',((gram+gram.T)/2)@Q,Q*ev)
        sv=np.linalg.svd(D0,compute_uv=False)
        fullW,fullb=saved[family+'_full_W'],saved[family+'_full_b']
        actualD=fullW-baseW; actualdb=fullb-baseb
        error('serialized_full_normal_equation',A@actualD,B)
        error('serialized_full_bias_centering',actualdb,rmean-mean@actualD)
        fullobj=objective(X,R,actualD,actualdb,lam)
        ref=references[family+'_full']
        for name,value in fullobj.items():error('full_'+name,value,ref[name])
        error('singular_spectrum_square',ev,np.square(ref['whitened_singular_values']))
        family_state[family]=(baseW,baseb,R,rmean,B,D0,ev,Q,sv,fullobj['objective'])
    objectives={}
    for name,item in {**references,**candidates}.items():
        W,b=saved[name+'_W'],saved[name+'_b']
        training_scores,validation_scores,test_scores=score(X,W,b),score(V,W,b),score(T,W,b)
        metrics_check(training_scores,y,item['training']);metrics_check(validation_scores,Vy,item['validation'])
        pred,values=metrics_check(test_scores,Ty,evaluated[name]['test']);metric_rows+=3
        error('serialized_test_score_replay',test_scores,scored[name+'_scores'],1e-10)
        assert np.array_equal(pred,scored[name+'_predictions'])
        assert np.array_equal(scored[name+'_scores'].argmax(1),pred)
        computed_summaries.setdefault((row['arm'],name),[]).append(values)
        if name in references:
            reference_count+=1;continue
        candidate_count+=1
        family,rank,method=item['family'],item['rank'],item['method']
        baseW,baseb,R,rmean,B,D0,ev,Q,sv,fullvalue=family_state[family]
        D,db=W-baseW,b-baseb
        left,right=saved[name+'_left'],saved[name+'_right']
        assert left.shape==(d,rank) and right.shape==(rank,12)
        error('factorized_actual_W_binding',baseW+left@right,W,1e-10)
        error('candidate_bias_centering',db,rmean-mean@D)
        tail=np.linalg.svd(D,compute_uv=False)[rank:]
        error('rank_tail_relative',np.linalg.norm(tail)/max(1.,np.linalg.norm(D)),0.,1e-10)
        actual=objective(X,R,D,db,lam)
        for field,value in actual.items():error('candidate_'+field,value,item[field])
        excess=actual['objective']-fullvalue
        E=D-D0; square=float(np.einsum('ij,ij->',E,A@E)/2)
        error('completed_square',excess,square)
        error('reported_objective_excess',excess,item['diagnostic']['objective_excess'])
        error('reported_weighted_square',square,item['diagnostic']['weighted_square'])
        optimal_gap=float(ev[rank:].sum()/2)
        error('reported_spectral_gap',optimal_gap,item['diagnostic']['optimal_rank_excess_from_spectrum'])
        if method=='data_metric':
            Dr=D0@Q[:,:rank]@Q[:,:rank].T
            eigenobj=objective(X,R,Dr,rmean-mean@Dr,lam)['objective']
            error('metric_optimal_spectral_gap',excess,optimal_gap)
            error('independent_eigen_objective',actual['objective'],eigenobj)
        else:
            error('weight_svd_frobenius_optimality',np.sum(E*E),np.sum(sv[rank:]**2))
        error('reported_delta_norm',np.linalg.norm(D),item['delta_norm'])
        objectives[family,rank,method]=actual['objective']
        rows_out.append({'key':key,'id':name,'objective':actual['objective'],'objective_excess':excess,
                         'optimal_rank_excess':optimal_gap,'test_correct':int((pred==Ty).sum())})
    for family in ('replacement','edit_original'):
        for rank in (1,2,4,8,11):
            metric_value=objectives[family,rank,'data_metric'];weight_value=objectives[family,rank,'weight_svd']
            error('metric_objective_noninferiority',max(0.,metric_value-weight_value),0.)
            p=scored[f'{family}_data_metric_r{rank}_predictions'];q=scored[f'{family}_weight_svd_r{rank}_predictions']
            pc,qc=p==Ty,q==Ty
            computed={'key':key,'family':family,'rank':rank,'metric_only_correct':int((pc&~qc).sum()),
                'weight_only_correct':int((~pc&qc).sum()),'both_correct':int((pc&qc).sum()),
                'both_wrong':int((~pc&~qc).sum()),'prediction_disagreements':int((p!=q).sum())}
            assert computed==pairs_reported[key,family,rank];classification_pairs+=1
    print(json.dumps({'phase':'independent_audit','representations':index+1,'wall_seconds':time.perf_counter()-START}),flush=True)
for summary in test['summary']:
    values=computed_summaries[summary['arm'],summary['id']]
    assert len(values)==3
    for field in ('accuracy','macro_f1','nll','brier'):
        error('summary_'+field,sum(v[field] for v in values)/3,summary['test_'+field+'_mean'],1e-10)
assert len(test['summary'])==len(computed_summaries)==276
assert candidate_count==720 and reference_count==108 and metric_rows==2484 and classification_pairs==360
assert time.perf_counter()-START<plan['wall_cap_seconds']
output={'schema':'rank_compiler_independent_arithmetic_audit_v1','passed':True,'plan_sha256':PLAN_SHA,
    'inputs':plan['inputs'],'source_sha256':plan['audit_source_sha256'],'representations':36,
    'original_heads_bound':36,'prior_selected_ridge_heads_bound':36,'objectives_verified':720,
    'unconstrained_family_checks':72,'metrics_verified':{'training':828,'validation':828,'test':828},
    'paired_classification_tables_verified':360,'three_seed_summary_rows_verified':276,
    'maximum_normalized_errors':MAXIMA,'candidate_scalar_witnesses':rows_out,'files_verified':FILES,
    'class_count_or_prediction_mismatches':0,'encoder_calls':0,'new_candidate_models':0,
    'optimizer_calls':0,'fresh_blind_claimed':False,'outward_interval_certificate':False,
    'wall_seconds':time.perf_counter()-START,'cpu_seconds':time.process_time()-CPU_START}
raw=(json.dumps(output,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
target=ROOT/'INDEPENDENT_AUDIT.json'
with os.fdopen(os.open(target,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),'wb') as f:
    f.write(raw);f.flush();os.fsync(f.fileno())
print(json.dumps({'status':'succeeded','audit':{'path':str(target),'bytes':len(raw),'sha256':digest(raw)},
    'wall_seconds':time.perf_counter()-START,'maxima':MAXIMA}),flush=True)
