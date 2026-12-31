"""Frozen label-permutation control for analytic HCSN alternating optimization."""
import argparse
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import signal
import struct
import sys
import time

ROOT = Path(__file__).resolve().parent
ITERATIONS = 128
PERMUTATION_PREFIX = "hcsn-ap-shuffled-r3-20261230:"

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def save(path, value):
    raw = value if isinstance(value, bytes) else (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+'\n').encode()
    with Path(path).open('xb') as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())

def pin(path):
    path=Path(path); raw=path.read_bytes()
    return {'path':str(path.resolve()),'bytes':len(raw),'sha256':sha(raw)}

def checked(record):
    raw=Path(record['path']).read_bytes()
    if len(raw)!=record['bytes'] or sha(raw)!=record['sha256']:
        raise ValueError('frozen input identity changed')
    return raw

def module(name, record):
    checked(record)
    spec=importlib.util.spec_from_file_location(name,record['path'])
    result=importlib.util.module_from_spec(spec);spec.loader.exec_module(result)
    return result

def compact(q):
    return {k:q[k] for k in ['samples','correct','accuracy','macro_recall','mean_CE','mean_Brier','terminal_NDU']}

def load_bank(record, np):
    raw=checked(record)
    with np.load(io.BytesIO(raw),allow_pickle=False) as z:
        return {k:z[k].copy() for k in z.files}

def prepare(reference, r2_reference):
    import numpy as np
    import scipy
    original=reference/'FIT_PROTOCOL.private.json'
    p=json.loads(original.read_bytes())
    n,d,k,it=1000,161,10,ITERATIONS
    charge=n*d*d+3*d**3+4*(d**3+it*(2*n*d*k+2*d*d*k)+n*d*k)
    if charge>2000000000:raise ValueError('declared fit accounting exceeds original cap')
    records={k:pin(path) for k,path in {
        'driver':Path(__file__),'method':ROOT/'METHOD_ZH.md',
        'reference_driver':reference/'analytic_projection.py','reference_protocol':original,
        'reference_selection':reference/'fit_r1/FROZEN_SELECTION.private.json',
        'reference_historical_result':reference/'eval_r1/RESULT.private.json'}.items()}
    records.update({k:pin(r2_reference/v) for k,v in {
        'original_r2_driver':'alternating_projection.py','original_r2_method':'METHOD_ZH.md',
        'original_r2_protocol':'PROTOCOL.private.json',
        'r2_historical_result':'eval_r2/RESULT.private.json',
        'r2_historical_quality':'eval_r2/selected.quality.private.json'}.items()})
    for name in ['parent','old_direct','old_CE','old_NDU','margin_projection','balanced_margin_projection']:
        records['reference_quality_'+name]=pin(reference/('eval_r1/'+name+'.quality.private.json'))
    protocol={'schema':'hepta.wsp.alternating-projection-shuffled.r3','records':records,
        'inputs':p['inputs'],'compiler_root':p['compiler_root'],'split_prefix':p['split_prefix'],
        'lambdas':p['lambdas'],'iterations_per_candidate':ITERATIONS,'candidate_count':4,
        'support':[161,10],'training_rows':1000,'validation_rows':495,
        'initial_theta':'zero','objective':'squared distance to log81 margin set plus original-coordinate ridge',
        'gradient_or_autograd_updates':0,'analytic_block_updates':4*ITERATIONS,
        'family_dense_MAC_charge':charge,'family_dense_MAC_cap':2000000000,
        'accounting_scope':'training linear algebra; projection scalar operations, materialization and complete model evaluation counted separately',
        'stationarity_gradient_use':'final diagnostics only, never an update',
        'selection':p['selection'],'hard_parameter_radius':None,
        'new_encoder_calls':0,'new_gpu_calls':0,'production_adoptions':0,
        'historical_test_exposed':True,'fit_test_reads':0,'test_file':p['test_file'],
        'test_identity':p['old_test'],'fit_wall_seconds_limit':300,
        'historical_reference_hashes_read_in_prepare':True,
        'label_null_control':{'kind':'one deterministic TRAIN label permutation',
            'prefix':PERMUTATION_PREFIX,'algorithm':'sort 0..999 by SHA256(prefix+decimal-index)',
            'original_label_counts_preserved':True,'validation_labels_unchanged':True,
            'historical_labels_unchanged':True,'runs':1,'posthoc_control_for_exposed_R2':True},
        'numpy':np.__version__,'scipy':scipy.__version__}
    save(ROOT/'PROTOCOL.private.json',protocol)
    print(json.dumps({'status':'FROZEN','protocol_sha256':sha((ROOT/'PROTOCOL.private.json').read_bytes()),'dense_MAC_charge':charge}))

def fit(expected):
    import numpy as np
    from scipy.linalg import solve_triangular
    raw=(ROOT/'PROTOCOL.private.json').read_bytes()
    if sha(raw)!=expected:raise ValueError('fit protocol differs')
    p=json.loads(raw);refs=p['records'];inputs=p['inputs']
    fit_refs={k:v for k,v in refs.items() if not k.startswith('reference_quality_') and k not in ['reference_historical_result','r2_historical_result','r2_historical_quality']}
    for r in list(fit_refs.values())+list(inputs.values()):checked(r)
    ref=module('alt_projection_reference',refs['reference_driver']);ref.environment()
    core=module('alt_projection_core',inputs['core']);pen=module('alt_projection_pen',inputs['pen'])
    sys.path.insert(0,str(Path(inputs['wrapper']['path']).parent))
    from native_chunks import NativeF64Chunks
    out=ROOT/'fit_r3';out.mkdir(exist_ok=False)
    result={'schema':'hepta.wsp.alternating-fit-shuffled.r3','status':'FAILED_OR_PARTIAL',
        'protocol_sha256':expected,'rows':[],'analytic_block_updates':0,'native_calls':0,
        'new_encoder_calls':0,'new_gpu_calls':0,'gradient_updates':0,'test_reads':0,
        'full_forward_batches':0,'projection_calls':0,'stationarity_evaluations':0}
    started,cpu=time.monotonic(),time.process_time();native=None
    def timeout(signum, frame):
        raise TimeoutError('fixed 300-second fit limit exceeded')
    signal.signal(signal.SIGALRM,timeout);signal.alarm(p['fit_wall_seconds_limit'])
    try:
        parent=load_bank(inputs['parent'],np);parent_ids=core.bank_identity(parent)
        raw=checked(inputs['development'])
        if struct.unpack('>8sIII',raw[:20])!=(b'HCSNI01\0',1495,8,10) or len(raw)!=240715:
            raise ValueError('development input contract differs')
        xy=np.frombuffer(raw,dtype='<f4',offset=20,count=1495*40).reshape(1495,8,5)[:,:,:2].astype(np.float64)
        labels=np.frombuffer(raw,dtype=np.uint8,offset=20+1495*160).astype(np.int64)
        order=sorted(range(1495),key=lambda i:sha((p['split_prefix']+str(i)).encode()))
        train,val=np.asarray(order[:1000]),np.asarray(order[1000:])
        features=pen.features(xy)['mixed'];baseline=pen.logits(parent,'mixed',features)
        result['full_forward_batches']+=1
        x,mean,scale=core.design(features[train]);xall=core.design(features,mean,scale)[0]
        old=json.loads(checked(inputs['old_fit']))['preparation']
        for value,key in [(features,'features'),(x,'training_design'),(mean,'normalizer_mean'),
                          (scale,'normalizer_scale'),(train,'train_row_identity'),(val,'validation_row_identity')]:
            if core.identity(value)!=old[key]:raise ValueError('original data/feature identity differs')
        s0,y_true=baseline[train],labels[train];n=len(x)
        permutation=np.asarray(sorted(range(n),key=lambda i:sha((PERMUTATION_PREFIX+str(i)).encode())),dtype=np.int64)
        y=y_true[permutation].copy()
        if not np.array_equal(np.bincount(y,minlength=10),np.bincount(y_true,minlength=10)):
            raise ValueError('permutation changed label counts')
        save(out/'train_permutation.private.i64le',permutation.astype('<i8').tobytes())
        result['label_null_control']={**p['label_null_control'],'permutation_sha256':sha(permutation.astype('<i8').tobytes()),
            'changed_labels':int(np.sum(y!=y_true)),'row_count':n}
        gram=x.T@x/n;largest=float(np.linalg.eigvalsh(gram)[-1])
        baseline_val=core.quality(baseline[val],labels[val])
        result['baseline']={'train_fit_labels':compact(core.quality(s0,y)),
            'train_original_labels':compact(core.quality(s0,y_true)),'validation':compact(baseline_val)}
        with NativeF64Chunks(compiler_root=p['compiler_root']) as native:
            result['runtime_identity']=native.runtime_identity
            for index,lam in enumerate(p['lambdas']):
                a=gram+lam*np.eye(161);lower=np.linalg.cholesky(a)
                theta=np.zeros((161,10));scores=s0.copy()
                residual,kkt=ref.project_targets(scores,y,np);result['projection_calls']+=1
                objective=float(np.sum(residual*residual)/(2*n));trace=[objective]
                maximum_kkt=max(kkt['maximum_dual_stationarity_error'],kkt['maximum_complementarity_error'],kkt['maximum_row_sum'])
                for step in range(ITERATIONS):
                    rhs=x.T@(scores+residual-s0)/n
                    next_theta=solve_triangular(lower.T,solve_triangular(lower,rhs,lower=True),lower=False)
                    scores=s0+x@next_theta
                    residual,kkt=ref.project_targets(scores,y,np);result['projection_calls']+=1
                    next_objective=float(np.sum(residual*residual)/(2*n)+lam*np.sum(next_theta*next_theta)/2)
                    if not np.isfinite(next_objective) or next_objective>objective+1e-10*max(1,abs(objective)):
                        raise ValueError('analytic alternating objective increased')
                    maximum_kkt=max(maximum_kkt,kkt['maximum_dual_stationarity_error'],kkt['maximum_complementarity_error'],kkt['maximum_row_sum'])
                    step_norm=float(np.sqrt(np.sum((next_theta-theta)*(a@(next_theta-theta)))))
                    theta=next_theta;objective=next_objective;trace.append(objective)
                    result['analytic_block_updates']+=1
                stationarity=-x.T@residual/n+lam*theta;result['stationarity_evaluations']+=1
                planned=core.absorb(parent,theta,mean,scale);actual={k:v.copy() for k,v in parent.items()}
                first_calls=len(native.receipts)
                for key in ['mixed_W','mixed_b']:
                    old_bytes=parent[key].tobytes()
                    written=native.replace_tensor(old_bytes,old_bytes,planned[key].tobytes())
                    actual[key]=np.frombuffer(written,dtype='<f8').reshape(parent[key].shape).copy()
                if len(native.receipts)-first_calls!=10:raise ValueError('native call count differs')
                path=out/('lambda_'+str(index)+'.candidate.private.npz')
                with path.open('xb') as stream:
                    np.savez_compressed(stream,**actual);stream.flush();os.fsync(stream.fileno())
                candidate=pin(path);reloaded=load_bank(candidate,np)
                if core.bank_identity(reloaded)!=core.bank_identity(planned):raise ValueError('whole candidate differs')
                if any(core.identity(reloaded[k])!=v for k,v in parent_ids.items() if k not in ['mixed_W','mixed_b']):
                    raise ValueError('unselected tensor changed')
                actual_scores=pen.logits(reloaded,'mixed',features);result['full_forward_batches']+=1
                parity=float(np.max(np.abs(actual_scores-(baseline+xall@theta))))
                if parity>1e-10:raise ValueError('full model/affine output mismatch')
                row={'lambda':lam,'index':index,'iterations':ITERATIONS,'objective_sequence':trace,
                    'contraction_bound_real_arithmetic':largest/(largest+lam),
                    'final_step_A_norm':step_norm,'stationarity_F':float(np.linalg.norm(stationarity)),
                    'numerical_strong_convexity_gap':float(np.sum(stationarity*stationarity)/(2*lam)),
                    'max_projection_KKT_error':maximum_kkt,'theta_norm_F':float(np.linalg.norm(theta)),
                    'train_fit_labels':compact(core.quality(actual_scores[train],y)),
                    'train_original_labels':compact(core.quality(actual_scores[train],y_true)),
                    'validation':compact(core.quality(actual_scores[val],labels[val])),
                    'candidate':candidate,'native_calls':10,'other_11_tensors_unchanged':True,
                    'materialization_max_abs_logit_error':parity}
                result['rows'].append(row)
                save(out/('lambda_'+str(index)+'.theta.private.f64le'),theta.astype('<f8').tobytes())
                save(out/('lambda_'+str(index)+'.result.private.json'),row)
            result['native_receipts']=native.receipts;result['native_calls']=len(native.receipts)
        chosen=core.choose_validation(result['rows'],baseline_val)
        selection={'schema':'hepta.wsp.alternating-selection-shuffled.r3','protocol_sha256':expected,
            'fallback_to_parent':chosen is None,'lambda':None if chosen is None else chosen['lambda'],
            'candidate':inputs['parent'] if chosen is None else chosen['candidate'],
            'test_reads':0,'historical_test_exposed':True,'test_may_not_reselect':True,'production_adoption':False}
        for record in list(fit_refs.values())+list(inputs.values()):checked(record)
        if (result['analytic_block_updates'],result['native_calls'],result['full_forward_batches'])!=(512,40,5):
            raise ValueError('fixed operation counts differ')
        save(out/'FROZEN_SELECTION.private.json',selection)
        result.update(status='COMPLETED_FROZEN_TRAIN_VAL_SELECTION',selection=selection,
            selection_sha256=sha((out/'FROZEN_SELECTION.private.json').read_bytes()),
            family_dense_MAC_charge=p['family_dense_MAC_charge'],inputs_unchanged=True)
    except BaseException as error:
        result['error']={'type':type(error).__name__,'message':str(error)}
        if native is not None:result['native_receipts']=native.receipts;result['native_calls']=len(native.receipts)
        raise
    finally:
        signal.alarm(0)
        result.update(wall_seconds=time.monotonic()-started,cpu_seconds=time.process_time()-cpu)
        save(out/'RESULT.private.json',result)
        print(json.dumps({k:v for k,v in result.items() if k not in ['runtime_identity','native_receipts','rows']}))

def evaluate(expected):
    import numpy as np
    raw=(ROOT/'fit_r3/FROZEN_SELECTION.private.json').read_bytes()
    if sha(raw)!=expected:raise ValueError('frozen selection differs')
    selection=json.loads(raw);protocol_raw=(ROOT/'PROTOCOL.private.json').read_bytes()
    if sha(protocol_raw)!=selection['protocol_sha256']:raise ValueError('protocol differs')
    p=json.loads(protocol_raw);refs=p['records'];inputs=p['inputs']
    for record in list(refs.values())+list(inputs.values()):checked(record)
    ref=module('alt_reference_eval',refs['reference_driver']);ref.environment()
    core=module('alt_core_eval',inputs['core']);pen=module('alt_pen_eval',inputs['pen'])
    out=ROOT/'eval_r3';out.mkdir(exist_ok=False)
    started,cpu=time.monotonic(),time.process_time()
    raw=Path(p['test_file']).read_bytes()
    if sha(raw)!=p['test_identity']['sha256'] or len(raw)!=p['test_identity']['bytes']:
        raise ValueError('historical test identity differs')
    data=np.loadtxt(io.BytesIO(raw),delimiter=',',dtype=np.int64)
    features=pen.features(data[:,:16].reshape(3498,8,2).astype(np.float64))['mixed']
    bank=load_bank(selection['candidate'],np);scores=pen.logits(bank,'mixed',features)
    q=core.quality(scores,data[:,16]);predictions=np.asarray(q['predictions'])
    save(out/'selected.logits.private.f64le',scores.astype('<f8').tobytes())
    save(out/'selected.quality.private.json',q)
    result={'schema':'hepta.wsp.alternating-historical-eval-shuffled.r3','selection_sha256':expected,
        'candidate_sha256':selection['candidate']['sha256'],'selected_lambda':selection['lambda'],
        'historical_test_exposed':True,'post_test_selection':False,'new_fit_calls':0,
        'new_full_forward_batches':1,'feature_passes':1,'selected':compact(q),'comparators':{},'paired':{}}
    reference_result=json.loads(checked(refs['reference_historical_result']))
    for name in ['parent','old_direct','old_CE','old_NDU','margin_projection','balanced_margin_projection']:
        old=json.loads(checked(refs['reference_quality_'+name]))
        if compact(old)!=reference_result['models'][name]:raise ValueError('reference metrics differ')
        before=np.asarray(old['predictions'])==data[:,16];after=predictions==data[:,16]
        result['comparators'][name]=compact(old)
        result['paired'][name]={'fixed':int((~before&after).sum()),'regressed':int((before&~after).sum())}
    r2q=json.loads(checked(refs['r2_historical_quality']));r2result=json.loads(checked(refs['r2_historical_result']))
    if compact(r2q)!=r2result['selected']:raise ValueError('frozen true-label R2 metrics differ')
    before=np.asarray(r2q['predictions'])==data[:,16];after=predictions==data[:,16]
    result['comparators']['true_label_R2']=compact(r2q)
    result['paired']['true_label_R2']={'fixed':int((~before&after).sum()),'regressed':int((before&~after).sum())}
    result['label_null_control']=p['label_null_control']
    if pin(selection['candidate']['path'])!=selection['candidate']:raise ValueError('selected artifact changed')
    result.update(status='COMPLETED_HISTORICAL_REPLAY_NO_RESELECTION',
        wall_seconds=time.monotonic()-started,cpu_seconds=time.process_time()-cpu,
        new_encoder_calls=0,new_gpu_calls=0,production_adoptions=0)
    save(out/'RESULT.private.json',result);print(json.dumps(result,sort_keys=True))

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('action',choices=['prepare','fit','evaluate'])
    parser.add_argument('--reference',type=Path);parser.add_argument('--r2-reference',type=Path);parser.add_argument('--sha256')
    args=parser.parse_args()
    if args.action=='prepare':prepare(args.reference.resolve(),args.r2_reference.resolve())
    elif args.action=='fit':fit(args.sha256)
    else:evaluate(args.sha256)
