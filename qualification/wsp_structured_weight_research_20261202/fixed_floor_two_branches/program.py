"""Two separately frozen witness branches on the unchanged original M floor.

The validated M module supplies input admission and final exact RN/DP gates.
This driver never calls its old producer. Each distinct new branch gets at
most one finite QP proposal; the exact gates, not solver success, decide quality.
"""
import argparse
import copy
from fractions import Fraction as F
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import struct
import sys
import time
import types

BRANCHES=('score_safe','bellman_safe')


def need(ok,why):
    if not ok:raise ValueError(why)
def sha(b):return hashlib.sha256(b).hexdigest()
def read(p):
    b=Path(p['path']).read_bytes();need(len(b)==p['bytes'] and sha(b)==p['sha256'],'complete pin: '+p['path']);return b
def canonical(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def load(name,p):
    m=types.ModuleType(name);m.__file__=p['path'];sys.modules[name]=m;exec(compile(read(p),m.__file__,'exec'),m.__dict__);return m


def safe_first_index_argmax(reader,scores6_words,safe):
    """Numerical first-index argmax over a nonempty safe subset; STOP is optional."""
    need(type(scores6_words) in (list,tuple) and len(scores6_words)==6,'complete six stored scores')
    for word in scores6_words:
        need(reader.numeric_compare(word,word)==0,'all six score words finite')
    need(type(safe) in (list,tuple) and len(safe)>0 and
         all(type(a) is int and 0<=a<6 for a in safe) and len(set(safe))==len(safe),
         'nonempty distinct safe action indices')
    actions=sorted(safe);best=actions[0]
    for action in actions[1:]:
        if reader.numeric_compare(scores6_words[action],scores6_words[best])>0:best=action
    return best


def root_trace(p,b,data,work):
    rr=json.loads(read(p['root_only_result']));rp=json.loads(read(p['root_only_validation_protocol']))
    peer=json.loads(read(p['root_only_independent_peer']))
    peer_plan=json.loads(read(p['root_only_independent_peer_protocol']))
    need(peer['protocol_sha256']==p['root_only_independent_peer_protocol']['sha256'] and
         peer_plan['values']==p['root_only_values'] and peer_plan['RN_trace']==p['root_only_RN_trace'] and
         peer_plan['result']==p['root_only_result'] and peer_plan['validation_protocol']==p['root_only_validation_protocol'],
         'whole retained RN vectors bound by independent peer protocol')
    need(rr['status']=='PASS_ALL16_ROOT_U_EXACT_NO_OFFPATH_SAFETY_CLAIM' and
         rr['source']==rp['source'] and rr['protocol_sha256']==p['root_only_validation_protocol']['sha256'],
         'exact original root-only execution')
    read(rp['source'])
    need(peer['candidate']==rr['candidate'] and peer['roots_equal_U']==16 and
         peer['work']['stored_RN_rows_matched']==26064 and rr['work']['candidate_Q_RN']['full_rows_completed']==26064,
         'complete root-only RN/stored-certificate lineage')
    model=json.loads(read(rr['candidate']))
    need(rr['candidate']['sha256']=='7695412562d2eff956ab3460768c5f89f2e2f7402abadfb69a153c6926ada9a2' and
         b.protected(model)==b.protected(data['anchor'])==b.protected(data['current']), 'fixed root-only candidate with same protected model')
    need([b.word(x) for x in b.head(model)[147:]]==[b.word(x) for x in b.head(data['anchor'])[147:]], 'same B49')
    trace=bytearray()
    for w,spec in zip(data['worlds'],p['root_only_values']):
        v=json.loads(gzip.decompress(read(spec)))
        need(len(v['candidate_q_words'])==len(v['candidate_actions'])==w['n'],'whole root-only Q/action rows')
        w['root_scores']=[];w['root_actions']=v['candidate_actions']
        for s in range(w['n']):
            q=[data['reader'].word_from_hex(x) for x in v['candidate_q_words'][s]]
            need(len(q)==3,'root-only three Q words')
            scores=[b.word(x) for x in w['scores'][s]];scores[1:4]=q
            mask=sum(int(x)<<a for a,x in enumerate(w['g']['masks'][s]))
            need(data['reader'].first_index_argmax(scores,mask)==w['root_actions'][s],'root-only stored RN action')
            trace.extend(struct.pack('<4Q',*q,w['root_actions'][s]));w['root_scores'].append(scores)
            work['root_only_argmax_reused_rows']+=1
    need(len(p['root_only_values'])==16 and bytes(trace)==read(p['root_only_RN_trace']), 'all root-only retained RN trace words')


def build(branch,b,data,budget,work):
    rows=[];members=[];seen={};witnesses={};counts={'changed_from_old_M_witness':0,'equal_root_only_action':0,'states':0}
    for w in data['worlds']:
        ws=[]
        for s in range(w['n']):
            if s%128==0:budget.check()
            safe=w['safe'][s];need(safe,'previous exact floor has safe witness')
            if branch=='score_safe':
                a=safe_first_index_argmax(data['reader'],w['root_scores'][s],safe)
            else:
                av={a:b.action_value(w,s,a,w['floor'],work) for a in safe}
                a=min(safe,key=lambda a:(-av[a],a))
            need(a in safe and b.action_value(w,s,a,w['floor'],work)>=w['floor'][s], 'new prescribed witness exactly safe for unchanged L')
            if s in w['M']:need(a==w['best'][s][0], 'M unique oracle witness unchanged')
            ws.append(a);counts['states']+=1
            counts['changed_from_old_M_witness']+=a!=w['witness'][s]
            counts['equal_root_only_action']+=a==w['root_actions'][s]
            am,ae=data['geometry'].form(w,s,a,data['q0'])
            for other in w['covers'][s]:
                if other in safe:continue
                bm,be=data['geometry'].form(w,s,other,data['q0'])
                coef=[F()]*147;h=data['geometry'].h_exact(w,s)
                if a in (1,2,3):coef[(a-1)*49:a*49]=h
                if other in (1,2,3):coef[(other-1)*49:other*49]=[-x for x in h]
                coef,rhs=tuple(coef),bm-am+ae+be+b.MARGIN;key=coef,rhs
                if key not in seen:seen[key]=len(rows);rows.append({'a':coef,'inner':rhs})
                members.append({'world':w['id'],'state':s,'witness':a,'unsafe':other,'row':seen[key],'in_mandatory_region':s in w['M']})
        witnesses[w['id']]=ws
    work['new_branch_builds']+=1
    work['new_branch_comparison_memberships']+=len(members)
    return {'branch':branch,'rows':rows,'memberships':members,'witnesses':witnesses,'choice_counts':counts}


def row_mapping(source,target):
    keys={(r['a'],r['inner']):i for i,r in enumerate(source)}
    if len(keys)!=len(source) or len(source)!=len(target):return None
    result=[]
    for r in target:
        k=(r['a'],r['inner'])
        if k not in keys:return None
        result.append(keys[k])
    return result if len(set(result))==len(source) else None


def recheck_old_exclusion(p,b,selected,mapping,radius,out,work):
    old=json.loads(read(p['old_M_dual_certificate']))
    raw=read(p['old_M_dual_lambda'])
    need(old['lambda_file']==p['old_M_dual_lambda'],'original certificate multiplier bytes')
    lam=[x[0] for x in struct.iter_unpack('<d',raw)]
    need(len(lam)==len(mapping) and all(math.isfinite(x) and x>=0 for x in lam),'complete finite old nonnegative lambda')
    mapped=[lam[i] for i in mapping];beta=F();g=[F()]*147
    for row,v in zip(selected['rows'],mapped):
        l=b.exact(v)
        if not l:continue
        beta+=l*row['inner']
        for j,a in enumerate(row['a']):
            if a:g[j]+=l*a
    g2=sum((x*x for x in g),F())
    need(beta==b.unpacked(old['beta']) and g==list(map(b.unpacked,old['g'])) and
         g2==b.unpacked(old['g_squared']) and radius==b.unpacked(old['R0_squared']) and
         beta>0 and beta*beta>radius*g2,'mapped exact beta/g and original sphere exclusion, not hash-only reuse')
    work['old_exclusion_exact_rechecks']+=1
    return b.save(out/'EXACT_OLD_M_ISOMORPHISM_PRIVATE.json',{'new_to_old_row_mapping':mapping,
        'lambda_file':b.save(out/'MAPPED_OLD_LAMBDA.f64le',struct.pack('<'+'d'*len(mapped),*mapped),True),
        'beta':b.packed(beta),'g':list(map(b.packed,g)),'g_squared':b.packed(g2),'R0_squared':b.packed(radius),
        'strict_original_ball_exclusion':True,'scope':'same exact conservative INNER system only'})


def admit(p,b,budget,work):
    data=b.admit_and_build(p,budget,work)
    old_con=json.loads(gzip.decompress(read(p['old_M_constraints'])))
    need(old_con==data['constraints'], 'unchanged original L and reconstructed complete old M constraints')
    root_trace(p,b,data,work)
    selected=build(p['branch'],b,data,budget,work)
    oldmap=row_mapping(data['rows'],selected['rows'])
    duplicate=None
    if p['branch']=='bellman_safe':
        first=build('score_safe',b,data,budget,work)
        duplicate=row_mapping(first['rows'],selected['rows'])
    data['rows']=selected['rows']
    data['constraints']={'variable':'stored_q_minus_original_cce6_q','original_radius_squared':b.packed(data['radius']),
        'margin':b.packed(b.MARGIN),'solver_guard':b.packed(b.GUARD),'branch':p['branch'],
        'rows':[{'a':list(map(b.packed,r['a'])),'inner':b.packed(r['inner'])} for r in selected['rows']],
        'memberships':selected['memberships']}
    proof=copy.deepcopy(data['witness_proof']);proof['scope']='original16_same_M_floor_new_fixed_witness';proof['branch']=p['branch']
    proof['choice_counts']=selected['choice_counts']
    for w,wp in zip(data['worlds'],proof['worlds']):
        w['witness']=selected['witnesses'][w['id']];wp['witness']=w['witness']
    data['witness_proof']=proof
    work['selected_unique_INNER_rows']=len(selected['rows']);work['selected_INNER_memberships']=len(selected['memberships'])
    return data,selected,oldmap,duplicate


def produce(p,b,data,selected,oldmap,duplicate,out,budget,work):
    cp=b.save(out/'CONSTRAINTS_PRIVATE.json.gz',gzip.compress(canonical(data['constraints']),mtime=0),True)
    fp=b.save(out/'FLOOR_WITNESS_PRIVATE.json.gz',gzip.compress(canonical(data['witness_proof']),mtime=0),True)
    common={'branch':p['branch'],'method_sha256':b.method_sha(p),'constraints':cp,'floor_proof':fp,
            'choice_counts':selected['choice_counts'],'source_anchor':b.ANCHOR,'floor_parent':b.CURRENT}
    if oldmap is not None:
        cert=recheck_old_exclusion(p,b,selected,oldmap,data['radius'],out,work)
        return {**common,'status':'EXCLUDED_IDENTICAL_OLD_M_EXACTLY_RECHECKED_NO_QP','isomorphism_certificate':cert}
    if duplicate is not None:
        mapping=b.save(out/'EXACT_BRANCH_DUPLICATE_PRIVATE.json',{'new_branch':p['branch'],'equivalent_to':'score_safe',
            'new_to_score_safe_row_mapping':duplicate,'all_exact_coefficients_and_RHS_equal':True,
            'exclusion_claim':False,'quality_claim':False,'reason':'No independent solve of the identical exact system; score_safe outcome remains separately reported'})
        return {**common,'status':'DUPLICATE_SCORE_SAFE_EXACT_SYSTEM_NO_INDEPENDENT_QP','isomorphism':mapping}
    import numpy as np
    import scipy
    from scipy.optimize import minimize
    need(np.__version__=='2.3.5' and scipy.__version__=='1.17.0','fixed finite proposal profile')
    rows=data['rows'];need(not any(not any(r['a']) and r['inner']>0 for r in rows),'positive zero row; no alternative witness')
    def up(x):
        v=float(x);return math.nextafter(v,math.inf) if b.exact(v)<x else v
    A=np.asarray([[float(x) for x in r['a']] for r in rows],dtype=np.float64)
    rhs=np.asarray([up(r['inner']+b.GUARD) for r in rows],dtype=np.float64)
    need(np.isfinite(A).all() and np.isfinite(rhs).all() and
         all(b.exact(float(x))==v for ar,r in zip(A,rows) for x,v in zip(ar,r['a'])),'exact finite A casts')
    ap=b.save(out/'A.f64le',A.astype('<f8').tobytes(),True);bp=b.save(out/'B_SOLVER.f64le',rhs.astype('<f8').tobytes(),True)
    print(json.dumps({'phase':'FIXED_NEW_WITNESSES_AND_COMPLETE_SYSTEM_BEFORE_ONE_QP','branch':p['branch'],
        'rows':len(rows),'memberships':len(selected['memberships']),'choice_counts':selected['choice_counts'],
        'cost':budget.spent()}),flush=True)
    def fun(x):budget.check();work['objective_calls']+=1;return .5*float(x@x)
    def jac(x):budget.check();work['objective_jacobian_calls']+=1;return x
    def con(x):budget.check();work['constraint_calls']+=1;return A@x-rhs
    def cjac(x):budget.check();work['constraint_jacobian_calls']+=1;return A
    def callback(x):budget.check();work['solver_callbacks']+=1
    work['solver_calls']+=1
    result=minimize(fun,np.zeros(147,dtype=np.float64),jac=jac,
        constraints=[{'type':'ineq','fun':con,'jac':cjac}],method='SLSQP',callback=callback,
        options={'maxiter':64,'ftol':1e-12,'disp':False})
    x=np.asarray(result.x,dtype=np.float64);lam=np.asarray(getattr(result,'multipliers',[]),dtype=np.float64)
    b.save(out/'SOLVER_X.f64le',x.astype('<f8').tobytes(),True);b.save(out/'SOLVER_LAMBDA.f64le',lam.astype('<f8').tobytes(),True)
    finite_x=bool(np.isfinite(x).all());finite_lambda=bool(np.isfinite(lam).all())
    sp=b.save(out/'SOLVER_PROPOSAL_PRIVATE.json',{'success':bool(result.success),'status':int(result.status),
        'message':str(result.message),'iterations':int(result.nit),'finite_x':finite_x,'finite_lambda':finite_lambda,
        'x':[float(v) for v in x] if finite_x else None,'lambda':[float(v) for v in lam] if finite_lambda else [],
        'solver_status_is_not_quality_gate':True})
    budget.check();need(finite_x and len(x)==147,'one complete finite x required; no return/timeout cannot advance')
    q=[float(float(a)+float(v)) for a,v in zip(data['q0'],x)];need(all(math.isfinite(v) for v in q),'finite stored head')
    model=copy.deepcopy(data['current'])
    for a in range(3):model['network']['w2'][a]=q[a*49:a*49+48];model['network']['b2'][a]=q[a*49+48]
    model_pin=b.save(out/'CANDIDATE_PRIVATE.MODEL.json',model)
    need(list(map(b.word,b.head(json.loads(read(model_pin)))[:147]))==list(map(b.word,q)),'all147 serialized words')
    return {**common,'status':'ONE_FIXED_QP_PROPOSAL_REQUIRES_EXACT_VALIDATION','candidate':model_pin,
            'A':ap,'b_solver':bp,'solver_proposal':sp,'solver_success':bool(result.success),'solver_status':int(result.status),
            'finite_return_only_not_acceptance':True,'objective_center':b.ANCHOR}


def main():
    ap=argparse.ArgumentParser();ap.add_argument('mode',choices=('produce','validate'));ap.add_argument('--protocol',required=True);ap.add_argument('--protocol-sha256',required=True);a=ap.parse_args()
    raw=Path(a.protocol).read_bytes();need(sha(raw)==a.protocol_sha256,'whole stage protocol');p=json.loads(raw)
    need(p['review_status']=='APPROVED_FIXED_METHOD' and p['branch'] in BRANCHES and read(p['source'])==Path(__file__).read_bytes(),'actual approved fixed branch/source')
    b=load('fixed_M_admission_and_exact_quality_gate',p['base_module'])
    out=Path(p['execution_paths'][p['branch']][a.mode]['child_output']);out.mkdir(parents=True,exist_ok=False)
    limits=p['budgets'][a.mode];need(limits=={'cpu_seconds':15 if a.mode=='produce' else 20,'wall_seconds':60},'fixed stage cap')
    budget=b.Budget(limits)
    work={'stored_oracle_state_equations_checked':0,'stored_oracle_edge_terms_checked':0,'current_argmax_reused_rows':0,
        'exact_action_equations':0,'exact_action_edge_terms':0,'witness_floor_equations_verified':0,'unique_INNER_rows':0,'INNER_memberships':0,
        'solver_calls':0,'objective_calls':0,'objective_jacobian_calls':0,'constraint_calls':0,'constraint_jacobian_calls':0,'solver_callbacks':0,
        'exact_stored_INNER_checks':0,'candidate_Q_RN':{},'candidate_argmax_state_rows':0,'new_policy_DP_solves':0,'new_policy_DP_state_equations':0,
        'new_policy_DP_edge_terms':0,'new_hidden_forwards':0,'old_current_RN_recomputations':0,'neural_backpropagations':0,
        'neural_optimizer_training_steps':0,'new_worlds':0,'live_model_mutations':0,'root_only_argmax_reused_rows':0,'new_branch_builds':0,
        'new_branch_comparison_memberships':0,'selected_unique_INNER_rows':0,'selected_INNER_memberships':0,'old_exclusion_exact_rechecks':0}
    b.save(out/'CLAIM.json',{'branch':p['branch'],'mode':a.mode,'method_sha256':b.method_sha(p),'protocol_sha256':a.protocol_sha256,'source':p['source'],'base_module':p['base_module'],'no_replay':True})
    def timeout(signum,frame):raise TimeoutError('fixed branch stage cap')
    signal.signal(signal.SIGALRM,timeout);signal.signal(signal.SIGXCPU,timeout);signal.setitimer(signal.ITIMER_REAL,60);resource.setrlimit(resource.RLIMIT_CPU,(limits['cpu_seconds']-1,limits['cpu_seconds']))
    try:
        for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):need(os.environ.get(k)=='1','one-thread CPU profile')
        available=sorted(os.sched_getaffinity(0));os.sched_setaffinity(0,{available[min(BRANCHES.index(p['branch']),len(available)-1)]})
        data,selected,oldmap,duplicate=admit(p,b,budget,work)
        if a.mode=='produce':
            need('production_receipt' not in p,'one producer only');result=produce(p,b,data,selected,oldmap,duplicate,out,budget,work)
        else:
            proposal=json.loads(read(p['production_receipt']));need(proposal['branch']==p['branch'] and oldmap is None and duplicate is None,'same distinct full candidate branch')
            result=b.validate(p,data,out,budget,work);result['branch']=p['branch'];result['solver_success']=proposal['solver_success'];result['solver_status']=proposal['solver_status']
        budget.check();result.update(work=work,source=p['source'],base_module=p['base_module'],protocol_sha256=a.protocol_sha256,cost_before_final_write=budget.spent())
        b.save(out/'RESULT.json',result);budget.check();print(json.dumps({'branch':p['branch'],'mode':a.mode,'status':result['status'],'work':work}),flush=True)
    except BaseException as error:
        signal.setitimer(signal.ITIMER_REAL,0);b.save(out/'FAILURE.json',{'branch':p['branch'],'mode':a.mode,'type':type(error).__name__,'message':str(error),'work':work,'no_retry':True,'any_result_is_not_accepted_if_failure_exists':True});raise
    finally:
        signal.setitimer(signal.ITIMER_REAL,0);b.save(out/'COMPLETE_COST.json',budget.spent())


if __name__=='__main__':main()
