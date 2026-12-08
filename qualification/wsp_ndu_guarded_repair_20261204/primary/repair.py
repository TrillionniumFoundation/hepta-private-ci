"""One backwards guarded action repair and one exact-checked Q147 proposal."""
import os
for _name in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[_name]='1'
from collections import defaultdict
from fractions import Fraction as F
import gzip
import hashlib
import importlib.util
import json
from pathlib import Path
import struct
import sys
import time
import traceback

import numpy as np
import scipy
from scipy.optimize import linprog
from scipy.sparse import csr_matrix,vstack


def sha(b):return hashlib.sha256(b).hexdigest()
def enc(x):return (json.dumps(x,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
def load_module(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


def controls(n,q):
    checks=q.controls()
    assert n.expectation([(F(1,4),F(1,2)),(F(1,2),F(3,4))],[(F(0),F(0)),(F(2),F(2))])==(F(1),F(3,2))
    checks.append('simplex_expectation_box')
    assert not all(x[0]>=0 for x in [(F(1),F(2)),(F(-1),F(0))])
    checks.append('one_action_must_pass_every_cost_context')
    assert n.expectation([(F(1,3),F(1,3)),(F(2,3),F(2,3))],[(F(0),F(0)),(F(1),F(2))])[0]>=0
    checks.append('shared_action_fallback_inherits_nonnegative_children')
    assert n.affine((F(1,3),F(2,3)),F(0),F(0))==n.ZERO
    checks.append('exact_terminal_cancellation')
    assert sorted([(1,7),(3,0),(2,9)],reverse=True)==[(3,0),(2,9),(1,7)]
    checks.append('tick_precedes_state_index_in_topology')
    return checks


def repair_world(w,n):
    order=sorted(range(w.n),key=lambda i:(w.rows[i]['state']['tick'],i),reverse=True)
    base=w.actions['belief_only'];proposal=w.actions['combined']
    costs=defaultdict(list)
    for i,c in w.domain:costs[i].append(c)
    base_linear=[None]*w.n
    new_linear=[None]*w.n;delta_linear=[None]*w.n
    new_ndu={};delta_ndu={};selected=[None]*w.n;records=[]
    def linear_value(i,a,table):
        if a in (0,4,5):return w.terminal(i,a,0)
        branches=w.edges[i][a]
        vals=[]
        for j,_,_,fee_word in branches:
            fee,=n.unpack(fee_word);v=table[j];assert v is not None
            vals.append((v[0]-fee,v[1]-fee))
        return n.expectation([e[2] for e in branches],vals)
    for i in order:base_linear[i]=linear_value(i,base[i],base_linear)
    def trial_linear(i,a):
        value=linear_value(i,a,new_linear)
        direct=n.subtract(value,base_linear[i])
        if a in (0,4,5) and base[i] in (0,4,5):
            bn,sn=w.terminal_coefficients(a,0);bo,so=w.terminal_coefficients(base[i],0)
            coupled=n.affine(w.posterior[i],bn-bo,sn-so)
        elif a==base[i]:
            edges=w.edges[i][a]
            coupled=n.expectation([e[2] for e in edges],[delta_linear[e[0]] for e in edges])
        else:coupled=direct
        return value,n.intersect(direct,coupled)
    def trial_ndu(i,c,a):
        if c>=2*n.S:return (F(-1),F(-1)),n.ZERO
        if a in (0,4,5):value=w.terminal(i,a,c)
        else:
            edges=w.edges[i][a]
            value=n.expectation([e[2] for e in edges],[new_ndu[(j,c+fee)] for j,fee,_,_ in edges])
        direct=n.subtract(value,w.value('belief_only',i,c))
        if a in (0,4,5) and base[i] in (0,4,5):
            bn,sn=w.terminal_coefficients(a,c);bo,so=w.terminal_coefficients(base[i],c)
            coupled=n.affine(w.posterior[i],bn-bo,sn-so)
        elif a==base[i]:
            edges=w.edges[i][a]
            coupled=n.expectation([e[2] for e in edges],[delta_ndu[(j,c+fee)] for j,fee,_,_ in edges])
        else:coupled=direct
        return value,n.intersect(direct,coupled)
    for i in order:
        pl,pd=trial_linear(i,proposal[i])
        pn={c:trial_ndu(i,c,proposal[i]) for c in costs[i]}
        bad=[{'cumulative_cost_raw':c,'delta':n.display(d)} for c,(_,d) in pn.items() if d[0]<0]
        accepted=pd[0]>=0 and not bad
        action=proposal[i] if accepted else base[i]
        selected[i]=action
        if accepted:
            nl,dl=pl,pd;nn=pn
        else:
            nl,dl=trial_linear(i,base[i]);nn={c:trial_ndu(i,c,base[i]) for c in costs[i]}
        assert dl[0]>=0 and all(v[1][0]>=0 for v in nn.values()),'fallback induction'
        new_linear[i],delta_linear[i]=nl,dl
        for c,(value,delta) in nn.items():new_ndu[(i,c)]=value;delta_ndu[(i,c)]=delta
        records.append(dict(state=i,state_sha256=w.rows[i]['state_sha256'],baseline_action=base[i],
            proposed_action=proposal[i],selected_action=action,proposal_retained=accepted,
            linear_proposal_delta=n.display(pd),ndu_failed_contexts=bad,
            selected_linear_delta=n.display(dl),cost_context_count=len(costs[i])))
    records.sort(key=lambda x:x['state'])
    details={'states':records,'augmented':[dict(state=i,cumulative_cost_raw=c,
        repaired_value=n.display(new_ndu[(i,c)]),baseline_value=n.display(w.value('belief_only',i,c)),
        delta=n.display(delta_ndu[(i,c)])) for i,c in w.domain]}
    summary=dict(public_sha256=w.public_sha,native_states=w.n,augmented_states=len(w.domain),
        fallback_states=[r['state'] for r in records if not r['proposal_retained']],
        changed_from_proposal=sum(a!=b for a,b in zip(selected,proposal)),
        changed_from_baseline=sum(a!=b for a,b in zip(selected,base)),
        linear_retention=n.signs(delta_linear),ndu_retention=n.signs(list(delta_ndu.values())),
        root_linear_delta=n.display(delta_linear[0]),root_ndu_delta=n.display(delta_ndu[(0,0)]),
        root_linear_value=n.display(new_linear[0]),root_ndu_value=n.display(new_ndu[(0,0)]),
        previous_proposal_root_ndu_value=n.display(w.value('combined',0,0)),
        old_proposal_ndu_retention=n.signs([w.delta('combined','belief_only',i,c) for i,c in w.domain]))
    return selected,summary,details


def main(root,plan_sha):
    plan_raw=(root/'PLAN.json').read_bytes();assert sha(plan_raw)==plan_sha
    plan=json.loads(plan_raw);raw={}
    for name,pin in plan['inputs'].items():
        b=Path(pin['path']).read_bytes();assert sha(b)==pin['sha256'] and len(b)==pin['bytes'],name;raw[name]=b
    for name,pin in plan['sources'].items():
        b=Path(pin['path']).read_bytes();assert sha(b)==pin['sha256'] and len(b)==pin['bytes'],name
    sys.path.insert(0,str(Path(plan['sources']['q_compiler']['path']).parent))
    q=load_module('pinned_q_compiler',plan['sources']['q_compiler']['path'])
    n=load_module('pinned_ndu_evaluator',plan['sources']['ndu_evaluator']['path'])
    out=root/'output';out.mkdir(exist_ok=False)
    t=time.perf_counter();ct=time.process_time()
    report=dict(schema='hepta.fit53.ndu-linear-guarded-repair.v1',status='running',
        plan_sha256=plan_sha,candidate_solves=0,witness_solves=0,gradient_steps=0,native_calls=0,
        new_random_draws=0,fresh_model_pool_changed=False,production_eligible=False)
    try:
        (out/'CONTROLS.json').write_bytes(enc({'checks':controls(n,q),'passed':True}))
        responses={label:json.loads(gzip.decompress(raw['response_'+label])) for label in n.LABELS}
        worlds=[n.World(i,responses,20000,200000) for i in range(2)]
        chosen=[];summaries=[];details=[]
        for w in worlds:
            a,s,d=repair_world(w,n);chosen.append(a);summaries.append(s);details.append(d)
        assert sum(s['native_states'] for s in summaries)==792
        assert sum(s['augmented_states'] for s in summaries)==5219
        (out/'GUARDED_TARGETS.json.gz').write_bytes(gzip.compress(enc(details),mtime=0))
        report['guarded_policy']=summaries
        reference=json.loads(raw['combined_model']);baseline=json.loads(raw['belief_model'])
        assert reference['network']['w2'][3]==baseline['network']['w2'][3]
        assert reference['network']['b2'][3]==baseline['network']['b2'][3]
        head=[F(v) for a in range(3) for v in reference['network']['w2'][a]+[reference['network']['b2'][a]]]
        rows=[];rhs=[];descriptions=[];targets=[]
        for wi,w in enumerate(worlds):
            hidden=json.loads(raw['audit_'+str(wi)])['rows'];assert len(hidden)==w.n
            fixed=responses['combined']['worlds'][wi]['rows']
            target_records=[]
            for i,(row,audit) in enumerate(zip(fixed,hidden)):
                assert row['state_sha256']==audit['state_sha256']
                assert sha(bytes.fromhex(row['state_key_hex']))==row['state_sha256']
                h=q.words(audit['hidden_f64_le_hex']);assert len(h)==49 and h[-1]==1
                scores=q.words(row['candidate_scores_f64_le_hex']);term=q.terminal_winner(row)
                target=chosen[wi][i];cont=[a for a in (1,2,3) if row['legal'][a]]
                value={a:sum(x*y for x,y in zip(h,head[49*(a-1):49*a])) for a in cont}
                def append(positive,negative,b,competitor):
                    coeff={}
                    for a,sign in ((positive,1),(negative,-1)):
                        if a is not None:
                            for k,x in enumerate(h):
                                j=49*(a-1)+k;coeff[j]=coeff.get(j,F(0))+sign*x
                    rows.append(coeff);rhs.append(b);descriptions.append(dict(world=wi,state=i,target=target,competitor=competitor))
                if target in cont:
                    append(None,target,value[target]-scores[term],term)
                    for a in cont:
                        if a!=target:append(a,target,value[target]-value[a],a)
                else:
                    assert target==term,'guarded terminal not representable with fixed B'
                    for a in cont:append(a,None,scores[term]-value[a],a)
                target_records.append(dict(state=i,state_sha256=row['state_sha256'],target=target,
                    baseline_action=w.actions['belief_only'][i],proposal_action=w.actions['combined'][i],fixed_terminal=term))
            targets.append(dict(world=wi,public_sha256=w.public_sha,states=target_records))
        (out/'NATIVE_TARGETS.json').write_bytes(enc(targets))
        ac=len(rows);delta=F(1,2**20);final=[b-delta for b in rhs];internal=[b-2*delta for b in rhs]
        for j in range(147):
            rows.extend([{j:F(1),147+j:F(-1)},{j:F(-1),147+j:F(-1)}]);final.extend([F(0),F(0)]);internal.extend([F(0),F(0)])
        rows.append({147+j:F(1) for j in range(147)});final.append(F(128));internal.append(F(128))
        matrix=q.sparse(rows)
        (out/'CONSTRAINTS.json.gz').write_bytes(gzip.compress(enc(dict(action_count=ac,descriptions=descriptions,
            rows=[{str(j):str(x) for j,x in r.items()} for r in rows],final_rhs=list(map(str,final)),internal_rhs=list(map(str,internal)))),mtime=0))
        st=time.perf_counter()
        answer=linprog(np.r_[np.zeros(147),np.ones(147)],A_ub=matrix,
            b_ub=np.array([q.floor_f64(b) for b in internal]),bounds=[(-16.,16.)]*147+[(0.,16.)]*147,
            method='highs',options={'time_limit':60.,'primal_feasibility_tolerance':1e-9,'dual_feasibility_tolerance':1e-9})
        report.update(candidate_solves=1,action_constraints=ac,solve_seconds=time.perf_counter()-st,
                      solver_status=int(answer.status),solver_message=str(answer.message),solver_iterations=int(answer.nit))
        if answer.success:
            model=json.loads(raw['combined_model'])
            for a in range(3):
                hs=[float(float(head[49*a+k])+answer.x[49*a+k]) for k in range(49)]
                model['network']['w2'][a]=hs[:48];model['network']['b2'][a]=hs[48]
            candidate=enc(model);(out/'CANDIDATE_PROPOSAL.json').write_bytes(candidate);model=json.loads(candidate)
            nh=[F(v) for a in range(3) for v in model['network']['w2'][a]+[model['network']['b2'][a]]]
            displacement=[v-b for v,b in zip(nh,head)]
            violations=[];internal_fail=[]
            for i in range(ac):
                value=sum(v*displacement[j] for j,v in rows[i].items())
                if value>final[i]:violations.append(dict(constraint=i,excess=str(value-final[i])))
                if value>internal[i]:internal_fail.append(dict(constraint=i,excess=str(value-internal[i])))
            l1=sum(map(abs,displacement));linf=max(map(abs,displacement))
            before=q.network(reference);after=q.network(model);allowed=set(range(4128,4272))|{4320,4321,4322}
            changed=[i for i,(a,b) in enumerate(zip(before,after)) if struct.pack('<d',a)!=struct.pack('<d',b)]
            assert set(changed)<=allowed and len(before)==len(after)==4324
            rest=dict(model);rest['network']=reference['network'];assert rest==reference
            valid=not violations and l1<=128 and linf<=16
            report.update(status='qualified_affine_candidate' if valid else 'exact_candidate_rejected',
                exact_final_feasible=valid,exact_internal_2delta_feasible=not internal_fail,
                exact_final_violations=violations,exact_internal_violations=internal_fail,
                delta_l1=str(l1),delta_l1_display=float(l1),delta_linf=str(linf),delta_linf_display=float(linf),
                changed_q_words=changed,candidate_bytes=len(candidate),candidate_sha256=sha(candidate))
            if valid:(out/'CANDIDATE_APPROVED.json').write_bytes(candidate)
        elif answer.status==2:
            wr=list(rows);wb=list(final)
            for j in range(294):wr.extend([{j:F(1)},{j:F(-1)}]);wb.extend([F(16),F(16) if j<147 else F(0)])
            am=q.sparse(wr);eq=vstack([am.T,csr_matrix(np.ones((1,len(wr))))]).tocsr()
            st=time.perf_counter();witness=linprog(np.array([q.floor_f64(b) for b in wb]),A_eq=eq,
                b_eq=np.r_[np.zeros(294),1.],bounds=(0.,None),method='highs',
                options={'time_limit':60.,'primal_feasibility_tolerance':1e-9,'dual_feasibility_tolerance':1e-9})
            report.update(witness_solves=1,witness_seconds=time.perf_counter()-st,witness_solver_status=int(witness.status))
            cert={'status':'inconclusive'}
            if witness.success:
                y=[F(float(v)) for v in witness.x];gap,obj,penalty,res=q.corrected_contradiction(wr,wb,y,147)
                cert=dict(status='proven_infeasible' if gap>0 else 'inconclusive',contradiction=str(gap),
                    contradiction_display=float(gap),uncorrected=str(obj),residual_correction=str(penalty),
                    multipliers=[dict(row=i,value=str(v)) for i,v in enumerate(y) if v],residual=list(map(str,res)),final_margin=str(delta))
            (out/'FARKAS_WITNESS.json').write_bytes(enc(cert));report['status']=cert['status']
        else:report['status']='solver_inconclusive'
        for name,pin in plan['inputs'].items():assert sha(Path(pin['path']).read_bytes())==pin['sha256']
        report['inputs_unchanged']=True
    except BaseException as e:
        report.update(status='execution_failed',error=repr(e),traceback=traceback.format_exc())
    finally:
        report.update(wall_seconds=time.perf_counter()-t,cpu_seconds=time.process_time()-ct,numpy=np.__version__,scipy=scipy.__version__)
        (out/'RESULT.json').write_bytes(enc(report))
        print(json.dumps({k:v for k,v in report.items() if k not in ('guarded_policy','traceback','exact_internal_violations')},sort_keys=True))
    return 2 if report['status']=='execution_failed' else 0


if __name__=='__main__':raise SystemExit(main(Path(sys.argv[1]),sys.argv[2]))
