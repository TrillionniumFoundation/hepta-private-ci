"""One necessary-condition certificate for root-optimal native Q policies."""
from array import array
from collections import deque
from fractions import Fraction as F
import gzip
import hashlib
import json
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

ROOT=Path('/home/qian-qi/.local/state/wsp-train64-forced-root-science-20261204-v2')
PRIMARY=Path('/home/qian-qi/.local/state/wsp-train64-affine-analysis-20261204-v1')
FEATURES=Path('/home/qian-qi/.local/state/wsp-train64-features-20261204-v3')
NATIVE=Path('/home/qian-qi/.local/state/wsp-train64-native-domain-20261204-v1')
sys.path.insert(0,str(PRIMARY));sys.path.insert(0,str(NATIVE))
from analyze_train import exact_action_row,exact_witness
from native_scope import action_certificate,error_bound
import train_algebra as algebra

N=147
DELTA=F(1,2**20)


def sha(b):return hashlib.sha256(b).hexdigest()


def save(p,v):
    b=(json.dumps(v,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
    return {'path':str(p),'bytes':len(b),'sha256':sha(b)}


def main():
    begin,cpu=time.perf_counter(),time.process_time()
    raw=(ROOT/'PLAN.json').read_bytes();plan=json.loads(raw)
    for e in plan['inputs']+plan['sources']:
        b=Path(e['path']).read_bytes();assert len(b)==e['bytes'] and sha(b)==e['sha256']
    out=ROOT/'output';out.mkdir(mode=0o700)
    result={'schema':'hepta.train64.forced-root-certificate.v1','status':'RUNNING','plan_sha256':sha(raw),
            'optimizer_calls':0,'model_calls':0,'owner_calls':0,'new_draws':0,'fresh64_accessed':False}
    try:
        assert np.__version__=='2.3.5' and scipy.__version__=='1.16.3'
        result['numpy']=np.__version__;result['scipy']=scipy.__version__
        data=json.loads((PRIMARY/'output/CONSTRAINT_DESCRIPTIONS.json').read_text())
        descriptions=data['rows'];thresholds=data['terminal_scores']
        hidden=np.load(PRIMARY/'output/HIDDEN.npy',allow_pickle=False)
        model=json.loads((FEATURES/'artifacts/TRAINED_MODEL.json').read_text())
        old_float=np.asarray([model['network']['w2'][a]+[model['network']['b2'][a]] for a in range(3)])
        old_exact=[[F.from_float(float(x)) for x in row] for row in old_float]
        with gzip.open(PRIMARY/'output/TARGETS.jsonl.gz','rt') as f:targets=[json.loads(line) for line in f]
        assert len(targets)==64
        forced={};world_summaries=[];all_ambiguous=set();ordinal=0
        for i in range(0,64,2):
            with gzip.open(FEATURES/f'extraction/{i:02d}.response.json.gz','rt') as f:response=json.load(f)
            for world in response['worlds']:
                native=world['rows'];rows=algebra.parse_rows(native);target=targets[ordinal]
                records=target['states'];assert len(records)==len(rows)
                values=[(F(x['restricted_optimal_value_bounds']['lo']),F(x['restricted_optimal_value_bounds']['hi'])) for x in records]
                ambiguous={x['native_state_index'] for x in target['restricted_ambiguities']}
                all_ambiguous.update(records[s]['global_state_index'] for s in ambiguous)
                queue=deque([0]);path={0:{'parent':None,'probability':F(1),'path':[0]}}
                reached=[];stopped=[];zero_lower_edges=[]
                while queue:
                    s=queue.popleft();record=records[s];sid=record['global_state_index'];action=record['selected_action']
                    if s in ambiguous:
                        stopped.append(s);continue
                    q=algebra.q_values(rows[s],values)
                    q={a:v for a,v in q.items() if a in (1,2,3) or a==rows[s]['terminal']}
                    assert action in q
                    competitors={a:v for a,v in q.items() if a!=action}
                    gap=q[action][0]-max((v[1] for v in competitors.values()),default=q[action][0])
                    if competitors:assert gap>0,(ordinal,s)
                    node={'ordinal':ordinal,'native_state_index':s,'global_state_index':sid,'action':action,
                          'canonical_parent':path[s]['parent'],'canonical_path':path[s]['path'],
                          'canonical_probability_lower':str(path[s]['probability']),
                          'strict_optimal_gap':str(gap) if competitors else None,
                          'strict_optimal_gap_display':float(gap) if competitors else None,
                          'decision_capable':bool(competitors),'q_bands':{str(a):[str(x) for x in v] for a,v in q.items()}}
                    forced[sid]=node;reached.append(s)
                    if action not in (1,2,3):continue
                    for e in sorted(rows[s]['edges'][action],key=lambda e:e['next']):
                        child=e['next'];lo,hi=e['probability']
                        if lo<=0:
                            zero_lower_edges.append([s,child,str(lo),str(hi)]);continue
                        if child not in path:
                            path[child]={'parent':s,'probability':path[s]['probability']*lo,'path':path[s]['path']+[child]}
                            queue.append(child)
                world_summaries.append({'ordinal':ordinal,'world_id':world['world_id'],'states':len(rows),
                                        'forced_unique_states':reached,'ambiguous_frontier':stopped,
                                        'zero_lower_edges_not_forced':zero_lower_edges})
                ordinal+=1
        assert ordinal==64
        kept=[d for d in descriptions if d[0] in forced]
        result['forced_states']=len(forced);result['action_constraints']=len(kept)
        result['worlds']=world_summaries
        result['forced_graph']=save(out/'FORCED_PREFIXES.json',{'states':forced,'descriptions':kept,
            'original_row_indices':[i for i,d in enumerate(descriptions) if d[0] in forced]})
        vals=array('d');cols=array('i');ptr=array('i',[0]);rhs=array('d')
        def append(row,b,slack):
            for j,x in sorted(row.items()):
                if x:cols.append(j);vals.append(float(x))
            if slack:cols.append(2*N);vals.append(-1.)
            ptr.append(len(vals));rhs.append(float(b))
        for d in kept:
            row,b=exact_action_row(d,hidden,thresholds,old_exact);append(row,b,True)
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
        result['minimax']={'status':int(fit.status),'message':str(fit.message),'objective':float(fit.fun) if fit.fun is not None else None,
                           'iterations':int(fit.nit),'wall_seconds':time.perf_counter()-then,'warnings':[str(w.message) for w in caught]}
        if fit.status==0:
            np.savez_compressed(out/'PROPOSAL.npz',x=fit.x,marginals=fit.ineqlin.marginals,residual=fit.ineqlin.residual)
            witness=exact_witness(fit,kept,hidden,thresholds,old_exact)
            result['exact_witness']=save(out/'EXACT_WITNESS.json',witness)
            certificate=action_certificate(witness,kept,hidden,thresholds,old_exact,all_ambiguous,False)
            assert certificate['all_supported_states_unique']
            result['native_certificate']=save(out/'NATIVE_CERTIFICATE.json',certificate)
            result['native_fixed_b_root_optimality_impossible']=certificate['certified_native_q_target_impossible']
            result['native_strict_contradiction_display']=certificate['strict_contradiction_display']
            if certificate['certified_native_q_target_impossible']:
                locations={(v['ordinal'],v['native_state_index']):v for v in forced.values()}
                obligations=[]
                for item in certificate['action_support']:
                    sid=item['description'][0];node=forced[sid]
                    for s in node['canonical_path']:
                        ancestor=locations[(node['ordinal'],s)]
                        if not ancestor['decision_capable']:continue
                        product=F(ancestor['canonical_probability_lower'])*F(ancestor['strict_optimal_gap'])/64
                        assert product>0
                        obligations.append({'supported_global_state':sid,'ancestor_global_state':ancestor['global_state_index'],
                                            'weighted_first_deviation_lower':str(product)})
                assert obligations
                bound=min(F(x['weighted_first_deviation_lower']) for x in obligations)
                result['uniform_root_regret_lower_exact']=str(bound)
                result['uniform_root_regret_lower_display']=float(bound)
                result['regret_obligations']=save(out/'REGRET_OBLIGATIONS.json',{'bound':str(bound),'obligations':obligations})
        else:result['native_fixed_b_root_optimality_impossible']=False
        result['roundoff']=error_bound()
        result['status']='COMPLETED'
        result['candidate_created']=False
        result['inputs_unchanged']=all(sha(Path(e['path']).read_bytes())==e['sha256'] for e in plan['inputs']+plan['sources'])
        assert result['inputs_unchanged']
    except BaseException as error:
        import traceback
        result['status']='FAIL';result['error']=repr(error);result['traceback']=traceback.format_exc()
    result['wall_seconds']=time.perf_counter()-begin;result['cpu_seconds']=time.process_time()-cpu
    result['maximum_rss_kib']=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    receipt=save(out/'RESULT.json',result)
    print(json.dumps({'status':result['status'],'receipt':receipt,'forced_states':result.get('forced_states'),
                     'constraints':result.get('action_constraints'),'root_optimality_impossible':result.get('native_fixed_b_root_optimality_impossible'),
                     'native_contradiction':result.get('native_strict_contradiction_display'),
                     'regret_lower':result.get('uniform_root_regret_lower_display'),'wall_seconds':result['wall_seconds'],
                     'error':result.get('error')},sort_keys=True))
    if result['status']=='FAIL':raise SystemExit(2)


def prepare_first_scientific_execution():
    import datetime
    os.umask(0o077)
    ROOT.mkdir(mode=0o700,exist_ok=False)
    def pin(p):
        b=p.read_bytes();return {'path':str(p),'bytes':len(b),'sha256':sha(b)}
    old=json.loads((NATIVE/'PLAN.json').read_text())
    inputs=old['inputs']+old['sources']
    inputs.extend(pin(NATIVE/x) for x in ['PLAN.json','output/RESULT.json'])
    seen=set();inputs=[x for x in inputs if not (x['path'] in seen or seen.add(x['path']))]
    for e in inputs:assert pin(Path(e['path']))==e
    sources=[pin(Path(__file__)),pin(Path('/home/qian-qi/.local/state/wsp-train64-forced-root-direct-20261204-v2.md'))]
    route={'old_job_id': '1a2436b6115-e37d-c17e', 'old_request_digest': '7c996f6b9eae7889d8e7241b90d49ae72ea2807959bd673fd65cf426dcb23e0e', 'old_archive_sha256': '73235da80c118089ab5b97717413926e4d19609d35c24af14fa344c918312d11', 'old_staging_root': '/home/qian-qi/.local/state/wsp-train64-forced-root-20261204-v1', 'new_science_root': '/home/qian-qi/.local/state/wsp-train64-forced-root-science-20261204-v2', 'historical_launch_unknown_preserved': True, 'scientific_execution_previously_dispatched': False, 'old_staging_script_sha256': '1b1acccae20a9caa1a2fbe894a8b83d06a6b0851bbeb34af01ea23128c4fd6ba', 'old_stage_code_fact': 'Only exclusive old preparation directory creation, two whitelisted source files and an input manifest; no optimizer, model, child program or future dispatch.'}
    assert str(ROOT)==route['new_science_root'] and str(ROOT)!=route['old_staging_root']
    plan={'schema':'hepta.train64.forced-root-direct-plan.v2','created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
          'sources':sources,'inputs':inputs,'route':route,'limits':{'cpu_seconds':90,'wall_seconds':120,'memory_bytes':1073741824,'threads':1,'optimizer_calls':1},
          'model_calls':0,'new_draws':0,'fresh64_accessed':False}
    receipt=save(ROOT/'PLAN.json',plan)
    print(json.dumps({'phase':'FROZEN_BEFORE_FIRST_SCIENTIFIC_EXECUTION','plan':receipt,'original_staging_history':'UNKNOWN_PRESERVED'}),flush=True)


if __name__=='__main__':
    prepare_first_scientific_execution()
    main()

