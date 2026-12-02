"""Constraint-matched Hildreth experiment, created after the FISTA observation.

This is not full-network training. Mathematical derivatives are used; no
neural-backbone backpropagation is performed. There is one fixed trajectory,
no warm start, no retuning, and no feasibility tolerance in stored-model gates.
"""
from __future__ import annotations
import copy
from fractions import Fraction as F
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import resource
import struct
import sys
import time
import zipfile

import numpy as np

ROOT=Path(__file__).resolve().parent
CHECKPOINTS=(1,4,16,64,256,1024)

def sha(b):return hashlib.sha256(b).hexdigest()
def pin(p):
    p=Path(p);b=p.read_bytes();return {'path':str(p),'bytes':len(b),'sha256':sha(b)}
def exact(x):
    assert math.isfinite(float(x));return F.from_float(float(x))
def unpack_fraction(x):return F(int(x['numerator_hex'],16),int(x['denominator_hex'],16))
def pack_fraction(x):return {'numerator_hex':format(x.numerator,'x'),'denominator_hex':format(x.denominator,'x')}
def word(x):return struct.unpack('<Q',struct.pack('<d',float(x)))[0]
def typed(x):
    if type(x) is float:return ['f64',f'{word(x):016x}']
    if type(x) is list:return ['list',[typed(v) for v in x]]
    if type(x) is dict:return ['dict',[[k,typed(v)] for k,v in sorted(x.items())]]
    assert x is None or type(x) in (int,str,bool);return [type(x).__name__,x]
def protected(model):
    t=copy.deepcopy(model)
    for i in range(3):t['network']['w2'][i]=None;t['network']['b2'][i]=None
    return typed(t)
def heads(model):
    n=model['network'];assert len(n['w2'])==len(n['b2'])==4
    assert all(len(row)==48 for row in n['w2'])
    return [float(v) for j in range(4) for v in n['w2'][j]+[n['b2'][j]]]
def canonical_json(x):return (json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def write(path,x):
    b=canonical_json(x)
    with Path(path).open('xb') as f:f.write(b)
    assert Path(path).read_bytes()==b
    return pin(path)
def clock():return time.process_time(),time.monotonic()
def elapsed(t):return {'cpu_seconds':time.process_time()-t[0],'wall_seconds':time.monotonic()-t[1]}
def dot(a,b):return sum((x*y for x,y in zip(a,b) if x and y),F())


def main():
    began=clock()
    plan=json.loads((ROOT/'PROTOCOL_FROZEN.json').read_text())
    assert pin(__file__)['sha256']==plan['sources']['compare.py']['sha256']
    assert pin(ROOT/'evaluate.py')['sha256']==plan['sources']['evaluate.py']['sha256']
    for name in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
        assert os.environ.get(name)=='1'
    assert np.__version__=='2.3.5'
    if hasattr(os,'sched_setaffinity'):os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    out=ROOT/'actual_v1';out.mkdir(exist_ok=False)
    work={'coordinate_updates_attempted':0,'coordinate_dots':0,'nonzero_axpy_updates':0,
          'canonical_AT_products':0,'complete_sweeps':0,'partial_final_sweep_updates':0,
          'checkpoint_A_products':0,'checkpoint_rhs_dot_products':0,
          'zero_row_skips':0,'gradient_check_AT_products':0,'gradient_check_A_products':0,
          'exact_constraint_rows':0,'stored_candidates':0,'model_forwards':0,
          'neural_backpropagations':0,'optimizer_families':1,'SLSQP_calls':0,
          'raw_graph_opens_before_commit':0,'new_worlds':0}
    phase_costs={};checkpoints={str(s):{'status':'NOT_REACHED'} for s in CHECKPOINTS}
    profile={'python':sys.version,'numpy':np.__version__,'cpu_affinity':sorted(os.sched_getaffinity(0)) if hasattr(os,'sched_getaffinity') else None}
    write(out/'CLAIM.json',{'classification':'NEW_POST_FISTA_ALGORITHM_COMPARISON','sources':plan['sources'],
                          'protocol':pin(ROOT/'PROTOCOL_FROZEN.json'),'profile':profile})
    def whole_guard():
        if time.process_time()-began[0]>=100 or time.monotonic()-began[1]>=150:
            raise TimeoutError('Whole predeclared budget reached; no extension')
    try:
        prep=clock()
        def read_core(name):
            spec=plan['core_inputs'][name];b=Path(spec['path']).read_bytes()
            assert len(b)==spec['bytes'] and sha(b)==spec['sha256'];return b
        A=np.frombuffer(read_core('A'),dtype='<f8').reshape(3099,147).copy()
        b=np.frombuffer(read_core('b_solver'),dtype='<f8').copy()
        assert np.isfinite(A).all() and np.isfinite(b).all()
        cs=json.loads(read_core('constraints'))
        rows=[([unpack_fraction(x) for x in r['a']],unpack_fraction(r['inner'])) for r in cs['rows']]
        assert len(rows)==3099
        assert all(exact(A[i,j])==x for i,(row,_) in enumerate(rows) for j,x in enumerate(row))
        guard=F(1,2**36)
        for i,(_,rhs) in enumerate(rows):
            assert exact(b[i])>=rhs+guard and exact(math.nextafter(float(b[i]),-math.inf))<rhs+guard
        with zipfile.ZipFile(__import__('io').BytesIO(read_core('model_archive'))) as archive:
            model_raw=archive.read('ORIGINAL_KEEP.MODEL.json')
        assert sha(model_raw)=='cce6d9e9a1b9a2f17c2fbe3668fedccdaba6de3499d32bb3bd737c656efd9c1b'
        base=json.loads(model_raw);base_heads=heads(base);q0=base_heads[:147];q0f=list(map(exact,q0))
        radius=dot(q0f,q0f)/4
        assert radius==unpack_fraction(cs['radius_squared'])
        squared=np.einsum('ij,ij->i',A,A)
        zero_rows=np.flatnonzero(np.all(A==0,axis=1)).tolist()
        zero_infeasible=[i for i in zero_rows if b[i]>0]
        underflow_rows=np.flatnonzero((squared==0)&np.any(A!=0,axis=1)).tolist()
        assert np.isfinite(squared).all() and np.all(squared>=0)
        phase_costs['data_and_row_norms']=elapsed(prep)

        # A derivative check is diagnostic only; optimization always restarts atzero.
        gc=clock();probe=1e-6*(1+np.arange(3099)%7)
        probe_delta=A.T@probe;work['gradient_check_AT_products']+=1
        g=A@probe_delta-b;work['gradient_check_A_products']+=1
        checks=[]
        directions=[np.eye(1,3099,k=i).reshape(-1) for i in (0,1033,2066,3098)]
        directions.append(np.where(np.arange(3099)%2,-1.,1.)/math.sqrt(3099))
        def objective(lam):
            v=A.T@lam;work['gradient_check_AT_products']+=1
            return .5*float(v@v)-float(b@lam)
        for v in directions:
            fd=(objective(probe+1e-5*v)-objective(probe-1e-5*v))/(2e-5)
            analytical=float(g@v);error=abs(fd-analytical)
            assert error<=1e-7*max(1.,abs(analytical))
            checks.append({'finite_difference':fd,'analytic':analytical,'absolute_error':error})
        phase_costs['derivative_check']=elapsed(gc)

        lam=np.zeros(3099);delta=np.zeros(147);states={};max_refresh_drift=0.
        reason='MAXIMUM_FIXED_SWEEPS_REACHED';numeric_failure=None
        family=clock()
        if zero_infeasible:
            reason='INFEASIBLE_ZERO_ROW_POSITIVE_RHS'
        elif underflow_rows:
            reason='NUMERIC_ROW_NORM_UNDERFLOW_NO_DIVISION_OR_INFEASIBILITY_CLAIM'
        else:
            stop=False
            for sweep in range(1,1025):
                done=0
                for i in range(3099):
                    if work['coordinate_updates_attempted']%128==0:
                        if time.process_time()-family[0]>=19.5:
                            reason='CPU_GUARD';stop=True;break
                        whole_guard()
                    work['coordinate_updates_attempted']+=1;done+=1
                    if squared[i]==0:
                        assert b[i]<=0 and i in zero_rows
                        work['zero_row_skips']+=1
                        continue
                    value=float(A[i]@delta);work['coordinate_dots']+=1
                    proposal=float(lam[i]+(b[i]-value)/squared[i])
                    if not math.isfinite(proposal):
                        numeric_failure={'sweep':sweep,'row':i,'kind':'nonfinite_coordinate'}
                        reason='NUMERIC_FAILURE';stop=True;break
                    replacement=max(0.,proposal);change=replacement-lam[i]
                    if change!=0.:
                        delta+=change*A[i];work['nonzero_axpy_updates']+=1
                    lam[i]=replacement
                if stop:
                    work['partial_final_sweep_updates']=done
                    break
                canonical_delta=A.T@lam;work['canonical_AT_products']+=1
                if not np.isfinite(canonical_delta).all():
                    numeric_failure={'sweep':sweep,'kind':'nonfinite_canonical_delta'}
                    reason='NUMERIC_FAILURE';break
                max_refresh_drift=max(max_refresh_drift,float(np.max(np.abs(canonical_delta-delta))))
                delta=canonical_delta;work['complete_sweeps']=sweep
                if sweep in CHECKPOINTS:
                    work['checkpoint_A_products']+=1;work['checkpoint_rhs_dot_products']+=1
                    states[sweep]=(lam.copy(),delta.copy())
                    checkpoints[str(sweep)]={'status':'REACHED_PENDING_EXACT_GATE','optimizer_cost':elapsed(family),
                         'numeric_min_solver_slack':float(np.min(A@delta-b)),
                         'numeric_dual_objective':float(b@lam-.5*(delta@delta))}
                    checkpoints[str(sweep)]['optimizer_cost']=elapsed(family)
                if time.process_time()-family[0]>=19.5:
                    reason='CPU_GUARD';break
        phase_costs['optimizer_family']=elapsed(family)
        assert phase_costs['optimizer_family']['cpu_seconds']<20., 'hard family ceiling exceeded'
        work['logical_optimizer_coefficient_visits']=147*(work['coordinate_dots']+work['nonzero_axpy_updates'])+3099*147*(work['canonical_AT_products']+work['checkpoint_A_products'])+3099*work['checkpoint_rhs_dot_products']
        np.savez(out/'OPTIMIZER_STATES_PRIVATE.npz',**{f'{kind}_{s}':v[i] for s,v in states.items() for i,kind in enumerate(('lambda','delta'))})

        certificate_start=clock();admitted=[];models={};exact_norms={}
        for sweep,(saved_lam,saved_delta) in states.items():
            whole_guard();stored=[]
            for old,d in zip(q0,saved_delta):
                new=float(old+float(d));assert math.isfinite(new)
                if new==old:new=old
                elif new==0.:new=0.
                stored.append(new)
            candidate=copy.deepcopy(base)
            for j in range(3):
                candidate['network']['w2'][j]=stored[j*49:j*49+48]
                candidate['network']['b2'][j]=stored[j*49+48]
            candidate_path=out/f'HILDRETH_S{sweep}.MODEL.private.json'
            candidate_pin=write(candidate_path,candidate)
            parsed=json.loads(candidate_path.read_bytes())
            assert [word(x) for x in heads(parsed)[:147]]==[word(x) for x in stored]
            assert protected(parsed)==protected(base)
            assert [word(x) for x in heads(parsed)[147:]]==[word(x) for x in base_heads[147:]]
            d=[exact(x)-y for x,y in zip(stored,q0f)]
            norm=dot(d,d);slacks=[dot(a,d)-rhs for a,rhs in rows]
            negatives=sum(s<0 for s in slacks);within=norm<=radius
            lf=list(map(exact,saved_lam));assert all(x>=0 for x in lf)
            at=[F()]*147;linear=F()
            for (a,rhs),l in zip(rows,lf):
                if l:
                    linear+=rhs*l
                    for j,x in enumerate(a):
                        if x:at[j]+=x*l
            dual=linear-dot(at,at)/2;primal=norm/2
            eligible=within and negatives==0
            if eligible:assert primal>=dual
            report=checkpoints[str(sweep)]
            report.update({'status':'ADMISSIBLE' if eligible else 'REJECTED','candidate':candidate_pin,
                'stored_q_roundtrip':True,'protected_typed_tree':True,'inside_original_R0':within,
                'negative_inner_constraints':negatives,'minimum_inner_slack':pack_fraction(min(slacks)),
                'minimum_inner_slack_f64':float(min(slacks)),'norm_squared':pack_fraction(norm),
                'norm_squared_over_R0_squared':float(norm/radius),'primal':pack_fraction(primal),
                'valid_dual_lower_bound':pack_fraction(dual),'primal_f64':float(primal),'dual_f64':float(dual),
                'optimality_gap':pack_fraction(primal-dual) if eligible else None,
                'changed_q_words':sum(word(x)!=word(y) for x,y in zip(q0,stored))})
            if eligible:admitted.append(sweep);exact_norms[sweep]=norm;models[sweep]=stored
            work['exact_constraint_rows']+=3099;work['stored_candidates']+=1
        phase_costs['stored_serialization_and_exact_certificates']=elapsed(certificate_start)
        selected=min(admitted,key=lambda s:(exact_norms[s],s)) if admitted else None
        selection={'selected_sweep':selected,'fallback':'KEEP' if selected is None else None,
                   'selection_rule':'strict admission then minimum exact stored norm, tie fewer sweeps',
                   'checkpoints':checkpoints,'family_termination':reason,
                   'raw_graph_opens_so_far':0,'zero_rows':zero_rows,'positive_rhs_zero_rows':zero_infeasible,
                   'numeric_underflow_rows':underflow_rows,'numeric_failure':numeric_failure}
        commit=write(out/'TRAIN_ONLY_CANDIDATE_COMMIT.json',selection)
        print(json.dumps({'phase':'COMMITTED_BEFORE_GRAPH_OPEN','selected_sweep':selected,
                          'reached':list(states),'admitted':admitted,'family_cost':phase_costs['optimizer_family'],
                          'commit_sha256':commit['sha256']}),flush=True)

        endpoint_results={};endpoint_work={};endpoint_incomplete=False
        data_started=clock()
        if admitted:
            sp=importlib.util.spec_from_file_location('hildreth_fixed_endpoint',ROOT/'evaluate.py')
            evaluator=importlib.util.module_from_spec(sp);sp.loader.exec_module(evaluator)
            try:
                environment=evaluator.load_environment(plan,whole_guard)
            except TimeoutError as exc:
                environment=None;endpoint_incomplete=True
                for s in admitted:endpoint_results[str(s)]={'status':'NOT_STARTED_DATA_BINDING_BUDGET','reason':str(exc)}
            phase_costs['common_endpoint_data_binding']=elapsed(data_started)
            for j,sweep in enumerate(admitted if environment is not None else []):
                evaluation_started=clock()
                try:
                    whole_guard()
                    answer,proof,w=evaluator.evaluate(environment,models[sweep],whole_guard,out/f'HILDRETH_S{sweep}')
                    write(out/f'HILDRETH_S{sweep}.VALUES.private.json',proof)
                    endpoint_results[str(sweep)]={**answer,'cost':elapsed(evaluation_started)}
                    endpoint_work[str(sweep)]=w
                except TimeoutError as exc:
                    endpoint_incomplete=True
                    endpoint_results[str(sweep)]={'status':'NOT_COMPLETED_BUDGET','reason':str(exc),'cost':elapsed(evaluation_started)}
                    for rest in admitted[j+1:]:endpoint_results[str(rest)]={'status':'NOT_STARTED_BUDGET'}
                    break
        else:
            phase_costs['common_endpoint_data_binding']={'cpu_seconds':0.,'wall_seconds':0.,'scope':'not performed; no admissible candidate'}
        selected_endpoint_ok=selected is not None and endpoint_results.get(str(selected),{}).get('status')=='PASS'
        deploy='SELECTED_STORED_CANDIDATE' if selected_endpoint_ok else 'KEEP'
        result={'schema':'hepta.constraint_matched_hildreth.result.v1','status':'COMPLETED_WITH_EXPLICIT_INCOMPLETE_ENDPOINTS' if endpoint_incomplete else 'COMPLETED',
           'sources':plan['sources'],'protocol':pin(ROOT/'PROTOCOL_FROZEN.json'),'profile':profile,
           'classification':'Second algorithm after FISTA; no retuning of this trajectory',
           'same_A_sha256':sha(A.astype('<f8',copy=False).tobytes()),'same_b_solver_sha256':sha(b.astype('<f8',copy=False).tobytes()),
           'derivative_checks':checks,'zero_rows':zero_rows,'positive_rhs_zero_rows':zero_infeasible,
           'numeric_row_norm_underflow':underflow_rows,'maximum_canonical_refresh_drift':max_refresh_drift,
           'checkpoints':checkpoints,'train_selected_sweep':selected,'deployment_after_validation':deploy,
           'family_termination':reason,'endpoint_results':endpoint_results,'endpoint_work':endpoint_work,
           'phase_costs':phase_costs,'work':work,'whole_internal_cost':elapsed(began),
           'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
           'limits':['Constraint-matched optimizer, not full-model Adam training.','All16 are adapted development data, no fresh128 inputs or outcomes accessed.',
                     'No claim that mathematical gradients are absent.','SLSQP whole-run cost and Hildreth optimization-only cost are distinct scopes.',
                     'Rejected raw proposals are not assigned an unexecuted model-quality score; their safe fallback is KEEP.'],
           'outputs':[pin(p) for p in sorted(out.iterdir()) if p.is_file()]}
        write(out/'RESULT.json',result)
        print(json.dumps({'status':result['status'],'selected_sweep':selected,'deployment':deploy,
                          'cost':result['whole_internal_cost'],'result_sha256':pin(out/'RESULT.json')['sha256']}),flush=True)
    except BaseException as exc:
        write(out/'FAILURE.json',{'type':type(exc).__name__,'message':str(exc),'work':work,
              'checkpoints':checkpoints,'phase_costs':phase_costs,'cost':elapsed(began),
              'status':'FAILED_NO_AUTOMATIC_RETRY_KEEP_FALLBACK'})
        raise


if __name__=='__main__':main()
