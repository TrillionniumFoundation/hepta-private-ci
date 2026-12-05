"""Extend a retained certificate; one separate tie-aware necessary-condition LP."""
from array import array
from fractions import Fraction as F
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import sys
import time
import warnings

import numpy as np
import scipy
from scipy.optimize import linprog
from scipy.sparse import csr_matrix

PRIMARY = Path('/home/qian-qi/.local/state/wsp-train64-affine-analysis-20261204-v1')
FEATURES = Path('/home/qian-qi/.local/state/wsp-train64-features-20261204-v3')
sys.path.insert(0,str(PRIMARY))
from analyze_train import exact_action_row, exact_witness

ROOT = Path(__file__).resolve().parent
N = 147
DELTA = F(1,2**20)
M = F(1000000)
E_Q = F(1,2**18)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def save(path,value):
    raw=(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    with path.open('xb') as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
    return {'path':str(path),'bytes':len(raw),'sha256':sha(raw)}


def error_bound():
    u=F(1,2**52);eta=(M+1)*F(1,2**1022);total=F(0);error=F(0)
    for _ in range(48):
        product_error=u*M+eta
        error=error+product_error+u*(total+M+error+product_error)+eta
        total+=M
    error=error+u*(total+M+error)+eta
    assert error<=E_Q and total+M+error < 50000001
    return {'operation_recurrence_bound':str(error),'operation_recurrence_bound_display':float(error),
            'simple_score_bound':str(E_Q),'simple_score_bound_display':float(E_Q),
            'u':str(u),'eta':str(eta),'products':48,'running_sum_additions':48,'bias_additions':1,
            'absolute_weight_limit':str(M),'hidden_absolute_limit':1,'overflow_excluded':True}


def action_certificate(witness,descriptions,hidden,thresholds,original,ambiguous,mask_ambiguous):
    stationarity=[F(0)]*N;objective=F(0);allowance=F(0);weight=F(0);support=[];ignored_aux=0
    for item in witness['support']:
        index=item['row']
        if index>=len(descriptions):
            ignored_aux+=1;continue
        description=descriptions[index]
        if mask_ambiguous and description[0] in ambiguous:
            continue
        y=F.from_float(item['multiplier_f64']);assert y>=0 and str(y)==item['multiplier_exact']
        row,b=exact_action_row(description,hidden,thresholds,original)
        objective-=y*b;weight+=y
        for j,x in row.items():stationarity[j]+=y*x
        n_q=int(description[1] in (1,2,3))+int(description[2] in (1,2,3))
        assert n_q in (1,2)
        allowance+=y*(DELTA+n_q*E_Q)
        support.append({'row':index,'description':description,'y':str(y),'ambiguous':description[0] in ambiguous,'native_score_error_terms':n_q})
    theta=[x for row in original for x in row]
    absolute_shift=sum(s*t for s,t in zip(stationarity,theta))
    residual_l1=sum(abs(s) for s in stationarity)
    K=objective-absolute_shift-M*residual_l1
    return {'action_support':support,'ignored_auxiliary_multipliers':ignored_aux,'action_multiplier_sum':str(weight),
        'objective':str(objective),'stationarity':[str(x) for x in stationarity],
        'stationarity_l1':str(residual_l1),'absolute_coordinate_shift':str(absolute_shift),
        'K_absolute_domain':str(K),'K_absolute_domain_display':float(K),
        'weighted_native_roundoff_and_margin_allowance':str(allowance),'allowance_display':float(allowance),
        'strict_contradiction':str(K-allowance),'strict_contradiction_display':float(K-allowance),
        'certified_native_q_target_impossible':bool(weight>0 and K>allowance),
        'all_supported_states_unique':all(not x['ambiguous'] for x in support),
        'absolute_q_box':[-1000000,1000000],'l1_edit_budget_required':False,
        'fixed_encoder_and_belief_required':True,'no_mean_return_improvement_claimed':True}


def main():
    started,cpu=time.perf_counter(),time.process_time()
    raw=(ROOT/'PLAN.json').read_bytes();plan=json.loads(raw)
    for p in plan['inputs']+plan['sources']:
        b=Path(p['path']).read_bytes();assert len(b)==p['bytes'] and sha(b)==p['sha256'],p['path']
    out=ROOT/'output';out.mkdir(mode=0o700)
    result={'schema':'hepta.train64.native-q-domain-proof.v1','status':'RUNNING','plan_sha256':sha(raw),'model_calls':0,'new_random_draws':0,'optimizer_calls':0}
    try:
        assert np.__version__=='2.3.5' and scipy.__version__=='1.16.3'
        data=json.loads((PRIMARY/'output/CONSTRAINT_DESCRIPTIONS.json').read_text())
        descriptions=data['rows'];thresholds=data['terminal_scores']
        hidden=np.load(PRIMARY/'output/HIDDEN.npy',allow_pickle=False)
        assert hidden.shape==(29215,49) and np.isfinite(hidden).all() and np.max(np.abs(hidden))<=1 and np.all(hidden[:,-1]==1)
        model=json.loads((FEATURES/'artifacts/TRAINED_MODEL.json').read_text())
        old_float=np.asarray([model['network']['w2'][a]+[model['network']['b2'][a]] for a in range(3)])
        old_exact=[[F.from_float(float(x)) for x in row] for row in old_float]
        ambiguous=set();selected={};worlds=0
        with gzip.open(PRIMARY/'output/TARGETS.jsonl.gz','rt') as stream:
            for line in stream:
                world=json.loads(line);worlds+=1
                native_ambiguous={x['native_state_index'] for x in world['restricted_ambiguities']}
                for state in world['states']:
                    sid=state['global_state_index'];selected[sid]=state['selected_action']
                    if state['native_state_index'] in native_ambiguous:ambiguous.add(sid)
        assert worlds==64 and len(selected)==29215 and len(ambiguous)==566
        assert all(selected[sid]==target for sid,target,opponent in descriptions)
        witness=json.loads((PRIMARY/'output/EXACT_WITNESS.json').read_text())
        result['roundoff']=error_bound()
        full=action_certificate(witness,descriptions,hidden,thresholds,old_exact,ambiguous,False)
        masked=action_certificate(witness,descriptions,hidden,thresholds,old_exact,ambiguous,True)
        result['original_map_native_certificate']=save(out/'ORIGINAL_MAP_NATIVE_CERTIFICATE.json',full)
        result['masked_existing_witness']=save(out/'MASKED_EXISTING_WITNESS.json',masked)
        result['original_map_native_impossible']=full['certified_native_q_target_impossible']
        result['original_support_ambiguous_states']=sum(x['ambiguous'] for x in full['action_support'])
        result['masked_existing_witness_sufficient']=masked['certified_native_q_target_impossible']
        # A distinct, explicitly predeclared witness proposal uses only unique
        # interval-certified target states, not an arbitrary choice among ties.
        unique=[d for d in descriptions if d[0] not in ambiguous]
        result['unique_constraints']=len(unique);result['discarded_ambiguous_constraints']=len(descriptions)-len(unique)
        save(out/'UNIQUE_ROW_MAP.json',{'original_row_indices':[i for i,d in enumerate(descriptions) if d[0] not in ambiguous],
                                    'strictly_unique_state_ids':sorted(set(sid for sid,target,opponent in unique))})
        vals=array('d');cols=array('i');ptr=array('i',[0]);rhs=array('d')
        def append(row,b,slack):
            for j,x in sorted(row.items()):
                if x:cols.append(j);vals.append(float(x))
            if slack:cols.append(2*N);vals.append(-1.)
            ptr.append(len(vals));rhs.append(float(b))
        for sid,target,opponent in unique:
            h=hidden[sid];old=old_float@h;row={}
            if target in (1,2,3):
                row.update({(target-1)*49+j:-x for j,x in enumerate(h)})
                if opponent in (1,2,3):
                    row.update({(opponent-1)*49+j:x for j,x in enumerate(h)});b=old[target-1]-old[opponent-1]-float(DELTA)
                else:b=old[target-1]-thresholds[sid]-float(DELTA)
            else:
                row.update({(opponent-1)*49+j:x for j,x in enumerate(h)});b=thresholds[sid]-old[opponent-1]-float(DELTA)
            append(row,b,True)
        for j in range(N):append({j:1.,N+j:-1.},0.,False);append({j:-1.,N+j:-1.},0.,False)
        append({N+j:1. for j in range(N)},128.,False)
        matrix=csr_matrix((np.frombuffer(vals,dtype=np.float64),np.frombuffer(cols,dtype=np.int32),np.frombuffer(ptr,dtype=np.int32)),shape=(len(rhs),2*N+1))
        cost=np.zeros(2*N+1);cost[-1]=1.
        then=time.perf_counter()
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter('always')
            fit=linprog(cost,A_ub=matrix,b_ub=np.frombuffer(rhs,dtype=np.float64),bounds=[(-16.,16.)]*N+[(0.,16.)]*N+[(0.,None)],method='highs',
                options={'time_limit':60.,'dual_feasibility_tolerance':1e-9,'primal_feasibility_tolerance':1e-9,'threads':1,'presolve':True})
        result['optimizer_calls']=1
        result['unique_minimax']={'status':int(fit.status),'message':str(fit.message),'objective':float(fit.fun) if fit.fun is not None else None,
                                 'iterations':int(fit.nit),'wall_seconds':time.perf_counter()-then,'warnings':[str(w.message) for w in caught]}
        if fit.status==0:
            np.savez_compressed(out/'UNIQUE_MINIMAX_PROPOSAL.npz',x=fit.x,marginals=fit.ineqlin.marginals,residual=fit.ineqlin.residual)
            new=exact_witness(fit,unique,hidden,thresholds,old_exact)
            result['unique_exact_witness']=save(out/'UNIQUE_EXACT_WITNESS.json',new)
            absolute=action_certificate(new,unique,hidden,thresholds,old_exact,ambiguous,False)
            assert absolute['all_supported_states_unique']
            result['unique_native_certificate']=save(out/'UNIQUE_NATIVE_CERTIFICATE.json',absolute)
            result['unique_target_native_impossible']=absolute['certified_native_q_target_impossible']
            result['unique_strict_contradiction_display']=absolute['strict_contradiction_display']
        else:result['unique_target_native_impossible']=False
        result['candidate_created']=False
        result['all_state_optimality_scope']='fixed encoder and Belief; supplied reference law; interval-certified unique decisions only; root-optimality not claimed'
        result['status']='COMPLETED'
        result['inputs_unchanged']=all(sha(Path(p['path']).read_bytes())==p['sha256'] for p in plan['inputs']+plan['sources'])
        assert result['inputs_unchanged']
    except BaseException as error:
        import traceback
        result['status']='FAIL';result['error']=repr(error);result['traceback']=traceback.format_exc()
    result['wall_seconds']=time.perf_counter()-started;result['cpu_seconds']=time.process_time()-cpu
    result['maximum_rss_kib']=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    receipt=save(out/'RESULT.json',result)
    print(json.dumps({'receipt':receipt,'status':result['status'],'original_map_native_impossible':result.get('original_map_native_impossible'),
        'unique_target_native_impossible':result.get('unique_target_native_impossible'),'unique_strict_contradiction_display':result.get('unique_strict_contradiction_display'),
        'optimizer_calls':result['optimizer_calls'],'wall_seconds':result['wall_seconds'],'error':result.get('error')},sort_keys=True))
    if result['status']=='FAIL':raise SystemExit(2)


if __name__=='__main__':main()
