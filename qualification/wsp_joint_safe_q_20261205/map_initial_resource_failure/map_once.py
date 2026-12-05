"""Complete prespecified target map; no forward, holdout or policy selection feedback."""
from array import array
from collections import Counter
from datetime import datetime, timezone
from fractions import Fraction as F
import copy
import gzip
import hashlib
import io
import json
import math
import os
from pathlib import Path
import resource
import shutil
import signal
import struct
import sys
import time
import traceback
import verify_witness

HERE=Path(__file__).resolve().parent
PRIMARY=Path('/home/qian-qi/.local/state/wsp-train64-joint-safe-q-20261205-v1')
CERT=Path('/home/qian-qi/.local/state/wsp-train64-joint-certificate-20261205-v1')
FEATURE=Path('/home/qian-qi/.local/state/wsp-train64-features-20261204-v3')
DELTA,EPSILON=F(1,2**20),F(1,2**35)
ALLOW=set(range(4128,4272))|{4320,4321,4322}
CAP,RESERVE=128*1024**2,16*1024**2
PINS={}; CHECKS=Counter()


def check(ok,name):
    if not ok:raise AssertionError(name)
    CHECKS[name]+=1


def sha(raw):return hashlib.sha256(raw).hexdigest()


def read(path):
    name=str(path);check(name in PINS,'declared_input')
    raw=Path(name).read_bytes();p=PINS[name]
    check(len(raw)==p['bytes'] and sha(raw)==p['sha256'],'input_identity')
    return raw


def doc(path):return json.loads(read(path))


def save(name,value,compressed=False,final=False):
    raw=(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
    if compressed:raw=gzip.compress(raw,compresslevel=4,mtime=0)
    used=sum(p.stat().st_size for p in (HERE/'output').iterdir() if p.is_file())
    check(used+len(raw)<=(CAP if final else CAP-RESERVE),'evidence_cap')
    check(shutil.disk_usage(HERE).free>=len(raw)+64*1024**2,'filesystem_reserve')
    path=HERE/'output'/name
    with path.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    return {'path':str(path),'bytes':len(raw),'sha256':sha(raw)}


def finite_words(encoded,n):
    raw=bytes.fromhex(encoded);check(len(raw)==8*n,'word_count')
    words=struct.unpack('<'+'d'*n,raw)
    check(all(math.isfinite(x) for x in words),'finite_native_words')
    return words


def common_integers(values):
    exponent=max(x.as_integer_ratio()[1].bit_length()-1 for x in values)
    result=[]
    for x in values:
        n,d=x.as_integer_ratio();result.append(n<<(exponent-(d.bit_length()-1)))
    return result,exponent


def q_values(model):
    return [x for a in range(3) for x in model['network']['w2'][a]+[model['network']['b2'][a]]]


def network_words(model):
    n=model['network']
    check(len(n['w1'])==48 and all(len(r)==85 for r in n['w1']) and len(n['b1'])==48,'encoder_shape')
    check(len(n['w2'])==4 and all(len(r)==48 for r in n['w2']) and len(n['b2'])==4,'head_shape')
    words=[x for r in n['w1'] for x in r]+n['b1']+[x for r in n['w2'] for x in r]+n['b2']
    check(len(words)==4324 and all(math.isfinite(x) and abs(x)<=1e6 for x in words),'model_admission')
    return [struct.pack('<d',x) for x in words]


def float_down(numerator,exponent):
    q=F(numerator,1<<exponent);value=float(q)
    if F.from_float(value)>q:value=math.nextafter(value,-math.inf)
    check(F.from_float(value)<=q,'directed_RHS')
    return value


def plain(value):
    if isinstance(value,dict):return {str(k):plain(v) for k,v in value.items()}
    if hasattr(value,'tolist'):return plain(value.tolist())
    if isinstance(value,(list,tuple)):return [plain(x) for x in value]
    if isinstance(value,float) and not math.isfinite(value):return {'nonfinite':repr(value)}
    return value


def main():
    start=time.perf_counter();os.umask(0o077)
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_AS,(2*1024**3,)*2)
    resource.setrlimit(resource.RLIMIT_CPU,(1600,1630));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[k]='1'
    def expired(signum,frame):raise TimeoutError('fixed complete target-map budget')
    signal.signal(signal.SIGALRM,expired);signal.signal(signal.SIGXCPU,expired);signal.setitimer(signal.ITIMER_REAL,1800)
    plan_raw=(HERE/'PLAN.json').read_bytes();check(len(sys.argv)==2 and sha(plan_raw)==sys.argv[1],'explicit_plan')
    plan=json.loads(plan_raw);check(plan['status']=='SEALED_BEFORE_TARGET_MAP','prospective_map')
    PINS.update({p['path']:p for p in plan['inputs']+plan['sources']})
    check(len(PINS)==len(plan['inputs'])+len(plan['sources']),'unique_pins')
    check(shutil.disk_usage(HERE).free>=256*1024**2,'initial_headroom')
    (HERE/'output').mkdir(mode=0o700,exist_ok=False)
    save('STARTED.json',{'plan_sha256':sha(plan_raw),'utc':datetime.now(timezone.utc).isoformat()})
    report={'schema':'hepta.train64.joint-safe.complete-target-map.v1','status':'RUNNING',
            'plan_sha256':sha(plan_raw),'started_utc':datetime.now(timezone.utc).isoformat(),
            'new_optimizer_calls':0,'new_model_calls':0,'new_draws':0,'fresh64_accessed':False,'blind256_accessed':False,
            'native_eligible':False,'targets':[]}
    try:
        for path in PINS:read(path)
        prior=doc(PRIMARY/'output/RESULT.json');seal=doc(PRIMARY/'output/SAFE_SET_AND_TARGET_SEAL.json')
        check(prior['status']=='NO_ACCEPTED_NUMERICAL_PROPOSAL' and prior['inputs_unchanged'],'prior_failure')
        menus=doc(seal['all_root_menus']['path']);descs=json.loads(gzip.decompress(read(seal['descriptions']['path'])))
        check(len(menus['roots'])==64 and len(descs['rows'])==31799,'complete_prior_system')
        targets=[]
        for root in menus['roots']:
            for a in root['actions']:
                if a['eligible']:
                    check(not a['exclusion_reasons'] and F(a['linear_advantage'][0])>0
                          and F(a['ndu_advantage_at_c0'][0])>0 and a['ndu_all_costs']['all_closed_costs_safe'],
                          'declared_joint_root')
                    targets.append({'ordinal':root['ordinal'],'state':root['state'],'action':a['action'],
                                    'joint_lower':a['joint_score'],'linear_lower':a['linear_advantage'][0],
                                    'ndu_c0_lower':a['ndu_advantage_at_c0'][0]})
        targets.sort(key=lambda t:(-F(t['joint_lower']),t['ordinal'],t['action']))
        check(targets==plan['fixed_targets'] and len(targets)==25,'exact_fixed_target_order')
        certificate=doc(CERT/'output/RESULT.json');witness_raw=read(CERT/'output/EXACT_WITNESS.json')
        witness=json.loads(witness_raw)
        proof=verify_witness.verify(CERT/'output/EXACT_WITNESS.json')
        check(proof['status']=='EXACT_FIXED_TARGET_INFEASIBLE' and certificate['exact_infeasible']
              and certificate['inputs_unchanged'] and proof['witness_sha256']==sha(witness_raw), 'reused_exact_certificate')
        check(witness['primary_result_sha256']==sha(read(PRIMARY/'output/RESULT.json'))
              and witness['target']==seal['target']==prior['selected_root_target'], 'certificate_same_system')
        check((targets[0]['state'],targets[0]['action'])==(witness['target']['state'],witness['target']['action']),
              'certified_first_target')
        report['targets'].append({'index':0,'target':targets[0],'status':'CERTIFIED_INFEASIBLE_REUSED',
                                  'new_optimizer_calls':0,'certificate_result':PINS[str(CERT/'output/RESULT.json')],
                                  'portable_verification':proof,'old_primary_solve_seconds':prior['solve_seconds'],
                                  'old_certificate_solve_seconds':certificate['solve_seconds']})
        model_raw=read(FEATURE/'artifacts/TRAINED_MODEL.json');model=json.loads(model_raw)
        check(sha(model_raw)=='608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937','true_trained_anchor')
        original_words=network_words(model);original_q=q_values(model)
        check(max(abs(x) for x in original_q)<1,'original_Q_bound')
        hidden_raw=read(seal['hidden']['path']);hidden=array('d');hidden.frombytes(hidden_raw)
        if sys.byteorder!='little':hidden.byteswap()
        check(len(hidden)==29215*48 and all(math.isfinite(x) and abs(x)<=1 for x in hidden),'hidden_domain')
        hidden_int,H=common_integers(hidden)
        locations=descs['state_locations'];check(len(locations)==29215,'state_locations')
        scores=[None]*29215;legal=[None]*29215;baseline=[None]*29215;safemask=[None]*29215
        extraction=doc(FEATURE/'extraction/RESULT.json');check(extraction['rows']==29215 and extraction['worlds']==64,'feature_scope')
        count=0
        for ci,call in enumerate(extraction['calls']):
            check(call['ordinals']==[2*ci,2*ci+1],'feature_pair_order')
            rq=gzip.decompress(read(call['request']['path']));rp=gzip.decompress(read(call['response']['path']))
            check(sha(rq)==call['request_sha256'] and sha(rp)==call['response_sha256'],'feature_message_pins')
            request,response=json.loads(rq),json.loads(rp)
            check(response['request_sha256']==sha(rq) and request['original_json'].encode()==model_raw
                  and request['candidate_json'].encode()==model_raw,'original_noop_features')
            check(request['expected_implementation_sha256']==response['source_identity']['implementation_sha256']
                  =='052673d78d67935a838974e5716b99763188de4f244746ad9a9d17fa4d2ebeb1','feature_implementation')
            check(sha(request['environment_reference_json'].encode())==response['environment_reference_sha256']
                  =='776d8403bf00e8ed36c9b9d64a4826818e8f37c455b6f364b40ecdc87edcb6b7','fixed_reference')
            check(len(response['worlds'])==2 and response['quality']['complete_requested_cohort_evaluated'],'complete_feature_pair')
            for ordinal,world in zip(call['ordinals'],response['worlds']):
                mask=json.loads(gzip.decompress(read(seal['safe_actions'][ordinal]['path'])))
                check(mask['ordinal']==ordinal and len(mask['states'])==len(world['rows']),'mask_world')
                for local,row in enumerate(world['rows']):
                    sid=count;count+=1
                    check(locations[sid]==[ordinal,local] and row['native_state_index']==local,'full_state_order')
                    check(bytes.fromhex(row['feature_hidden_f64_le_hex'])==hidden_raw[384*sid:384*(sid+1)],'all_hidden_bytes')
                    check(row['feature_scores_bit_identical_to_native_node'] and
                          row['baseline_scores_f64_le_hex']==row['candidate_scores_f64_le_hex'],'feature_score_binding')
                    score=finite_words(row['baseline_scores_f64_le_hex'],6);lm=row['legal']
                    check(len(lm)==6 and all(type(v) is bool for v in lm),'legal_mask')
                    selected=max((a for a in range(6) if lm[a]),key=lambda a:(score[a],-a))
                    check(selected==row['baseline_action']==row['candidate_action'],'actual_original_argmax')
                    mr=mask['states'][local]
                    check(mr['native_state_index']==local and mr['global_state_index']==sid and mr['baseline']==selected
                          and mr['legal']==lm and selected in mr['safe_actions'],'mask_record')
                    check(sha(json.dumps(row['state'],sort_keys=True,separators=(',',':')).encode())==mr['canonical_state_json_sha256'],
                          'mask_state_identity')
                    check(set(mr['safe_actions'])=={a for a in mr['linear_safe_actions'] if mr['ndu_actions'][str(a)]['all_closed_costs_safe']},
                          'joint_intersection')
                    scores[sid],legal[sid],baseline[sid],safemask[sid]=score,lm,selected,set(mr['safe_actions'])
        check(count==29215,'complete_29215_features')
        terminal_exp=max(x.as_integer_ratio()[1].bit_length()-1 for row in scores for x in (row[0],row[4],row[5]))

        def exact_scores(head):
            ints,T=common_integers(head);E=max(H+T,terminal_exp,35)
            qshift=E-H-T;result=[];bias_factor=1<<H
            for sid,observed in enumerate(scores):
                row=[];offset=48*sid
                for a in range(6):
                    if a in (1,2,3):
                        base=49*(a-1)
                        num=sum(hidden_int[offset+j]*ints[base+j] for j in range(48))+bias_factor*ints[base+48]
                        row.append(num<<qshift)
                    else:
                        n,d=observed[a].as_integer_ratio();row.append(n<<(E-(d.bit_length()-1)))
                result.append(row)
            return result,E

        old_scores,old_E=exact_scores(original_q)
        # Fixed independent integer/Fraction equivalence controls on every target.
        for t in targets:
            sid=t['state'];h=[F.from_float(x) for x in hidden[48*sid:48*(sid+1)]]+[F(1)]
            for a in range(3):
                exact=sum(x*F.from_float(w) for x,w in zip(h,original_q[49*a:49*(a+1)]))
                check(exact==F(old_scores[sid][a+1],1<<old_E),'target_integer_fraction_identity')
        preservation=[d for d in descs['rows'] if d['kind']=='preservation']
        check(len(preservation)==31795 and descs['rows'][:31795]==preservation
              and all(d['kind']=='improvement' for d in descs['rows'][31795:]),'shared_preservation_rows')
        constants=descs['fixed_comparisons']
        check(len(constants)==38210,'shared_fixed_comparisons')
        for d in preservation+constants:
            sid,w,o=d['state'],d['winner'],d['opponent']
            check(d['kind']=='preservation' and w==baseline[sid] and o not in safemask[sid]
                  and legal[sid][w] and legal[sid][o],'shared_safety_semantics')
        for d in constants:
            sid,w,o=d['state'],d['winner'],d['opponent']
            check(w in (0,4,5) and o in (0,4,5) and (scores[sid][w],-w)>(scores[sid][o],-o),
                  'immutable_native_order')
        import numpy as np
        import scipy
        from scipy.optimize import linprog
        from scipy.sparse import csr_matrix,vstack
        arrays=np.load(io.BytesIO(read(prior['numerical_lp']['path'])),allow_pickle=False)
        old_A=csr_matrix((arrays['data'],arrays['indices'],arrays['indptr']),shape=tuple(arrays['shape']))
        check(old_A.shape==(32094,294),'prior_matrix_shape')
        common_A=old_A[:31795,:].copy();common_b=arrays['b'][:31795].copy()
        aux_A=old_A[31799:,:].copy();aux_b=arrays['b'][31799:].copy()
        lower=np.r_[np.full(147,-16.),np.zeros(147)];upper=np.full(294,16.)
        check(np.array_equal(lower,arrays['lower']) and np.array_equal(upper,arrays['upper']),'same_budget_box')
        check(np.array_equal(arrays['c'],np.r_[np.zeros(147),np.ones(147)]),'same_minimum_L1_objective')
        margin_num=1<<(old_E-19);eps_num=1<<(old_E-35)

        def row_coefficients(sid,winner,opponent):
            out={}
            if opponent in (1,2,3):
                out.update({49*(opponent-1)+j:float(hidden[48*sid+j]) for j in range(48) if hidden[48*sid+j]})
                out[49*(opponent-1)+48]=1.
            if winner in (1,2,3):
                out.update({49*(winner-1)+j:-float(hidden[48*sid+j]) for j in range(48) if hidden[48*sid+j]})
                out[49*(winner-1)+48]=-1.
            return out

        for i,d in enumerate(preservation):
            sid,w,o=d['state'],d['winner'],d['opponent'];r=common_A.getrow(i)
            expected=row_coefficients(sid,w,o)
            check({int(k):float(v) for k,v in zip(r.indices,r.data)}==expected,'all_preservation_matrix_coefficients')
            n=int(w in (1,2,3))+int(o in (1,2,3))
            rhs=old_scores[sid][w]-old_scores[sid][o]-margin_num-n*eps_num
            check(struct.pack('<d',float(common_b[i]))==struct.pack('<d',float_down(rhs,old_E)),'all_preservation_internal_RHS')
        # Independently reconstruct all 295 budget rows.
        for j in range(295):
            r=aux_A.getrow(j)
            expected={j//2:1. if j%2==0 else -1.,147+j//2:-1.} if j<294 else {k:1. for k in range(147,294)}
            check({int(k):float(v) for k,v in zip(r.indices,r.data)}==expected
                  and float(aux_b[j])==(0. if j<294 else 128.),'all_auxiliary_rows')
        freeze=save('TARGET_MAP_SEAL.json',{'plan_sha256':sha(plan_raw),'utc':datetime.now(timezone.utc).isoformat(),
                    'targets':targets,'preservation_rows':31795,'fixed_comparisons':38210,
                    'prior_numerical_lp':prior['numerical_lp'],'original_target_seal':prior['target_seal'],
                    'reused_certificate':PINS[str(CERT/'output/RESULT.json')],
                    'hidden_denominator_exponent':H,'original_score_denominator_exponent':old_E,
                    'new_optimizer_calls_before':0})
        report.update(target_map_seal=freeze,construction_seconds=time.perf_counter()-start,
                      numpy_version=np.__version__,scipy_version=scipy.__version__)
        options={'presolve':True,'time_limit':60.,'primal_feasibility_tolerance':1e-9,
                 'dual_feasibility_tolerance':1e-9,'threads':1,'parallel':False}
        for ti,t in enumerate(targets[1:],start=1):
            elapsed=time.perf_counter();sid,w=t['state'],t['action']
            check(w in safemask[sid] and legal[sid][w],'target_joint_safe')
            target_desc=[];constant_target=[];rr=[];cc=[];vv=[];bb=[]
            for o in range(6):
                if o==w or not legal[sid][o]:continue
                d={'state':sid,'winner':w,'opponent':o,'kind':'improvement'}
                if w in (0,4,5) and o in (0,4,5):
                    check((scores[sid][w],-w)>(scores[sid][o],-o),'target_fixed_terminal_order')
                    constant_target.append(d);continue
                coef=row_coefficients(sid,w,o);index=len(target_desc);target_desc.append(d)
                for col,val in sorted(coef.items()):rr.append(index);cc.append(col);vv.append(val)
                nq=int(w in (1,2,3))+int(o in (1,2,3))
                bb.append(float_down(old_scores[sid][w]-old_scores[sid][o]-margin_num-nq*eps_num,old_E))
            target_A=csr_matrix((vv,(rr,cc)),shape=(len(target_desc),294))
            A=vstack((common_A,target_A,aux_A),format='csr');b=np.r_[common_b,np.asarray(bb),aux_b]
            target_pin=save(f'{ti:02d}.TARGET.json',{'index':ti,'target':t,'action_comparisons':target_desc,
                'constant_comparisons':constant_target,'target_matrix':{'data':target_A.data.tolist(),'indices':target_A.indices.tolist(),
                'indptr':target_A.indptr.tolist(),'shape':list(target_A.shape),'b':bb},'common_seal_sha256':freeze['sha256']})
            entry={'index':ti,'target':t,'target_constraints':target_pin,'status':'RUNNING','new_optimizer_calls':1}
            report['new_optimizer_calls']+=1
            solve_start=time.perf_counter()
            solution=linprog(arrays['c'],A_ub=A,b_ub=b,bounds=list(zip(lower,upper)),method='highs-ds',options=options)
            entry['solve_seconds']=time.perf_counter()-solve_start
            entry['solver_output']=save(f'{ti:02d}.SOLVER.json',plain(dict(solution)))
            entry.update(solver_success=bool(solution.success),solver_status=int(solution.status),solver_message=str(solution.message))
            if not solution.success:
                entry['status']='NUMERICALLY_INFEASIBLE_NOT_PROVEN' if solution.status==2 else 'NO_NUMERICAL_PROPOSAL'
            else:
                check(solution.x is not None and len(solution.x)==294 and np.isfinite(solution.x).all(),'finite_candidate_proposal')
                candidate=copy.deepcopy(model)
                for a in range(3):
                    for j in range(48):candidate['network']['w2'][a][j]=float(model['network']['w2'][a][j]+float(solution.x[49*a+j]))
                    candidate['network']['b2'][a]=float(model['network']['b2'][a]+float(solution.x[49*a+48]))
                candidate_pin=save(f'{ti:02d}.CANDIDATE_MODEL.json',candidate)
                candidate=json.loads((HERE/'output'/f'{ti:02d}.CANDIDATE_MODEL.json').read_bytes())
                updated=network_words(candidate);changed=[j for j,(x,y) in enumerate(zip(original_words,updated)) if x!=y]
                check(set(changed)<=ALLOW and all(x==y for j,(x,y) in enumerate(zip(original_words,updated)) if j not in ALLOW),
                      'protected_4177_words')
                remaining=copy.deepcopy(candidate);remaining['network']['w2'][:3]=model['network']['w2'][:3]
                remaining['network']['b2'][:3]=model['network']['b2'][:3]
                check(remaining==model,'all_non_Q_fields_unchanged')
                cq=q_values(candidate);both,Ebudget=common_integers(cq+original_q)
                displacement=[both[j]-both[147+j] for j in range(147)]
                l1=sum(abs(x) for x in displacement);linf=max(abs(x) for x in displacement)
                budget=l1<=(128<<Ebudget) and linf<=(16<<Ebudget) and max(abs(x) for x in cq)<17
                new_scores,E=exact_scores(cq);delta_num=1<<(E-20);round_num=1<<(E-35)
                constraints=preservation+target_desc;slacks=[];violations=[]
                for i,d in enumerate(constraints):
                    s0,win,opp=d['state'],d['winner'],d['opponent']
                    nq=int(win in (1,2,3))+int(opp in (1,2,3))
                    slack=new_scores[s0][win]-new_scores[s0][opp]-delta_num-nq*round_num
                    slacks.append(str(slack))
                    if slack<0:violations.append({'constraint':i,'description':d,'numerator':str(slack)})
                entry['exact_slacks']=save(f'{ti:02d}.EXACT_SLACKS.json.gz',{'common_denominator_power':E,'numerators':slacks},True)
                entry['candidate']=candidate_pin
                entry['exact_gate']={'pass':budget and not violations,'budget':budget,'constraints':len(constraints),
                    'violations':violations,'margin':str(DELTA),'per_Q_roundoff':str(EPSILON),'changed_words':len(changed),
                    'changed_indices':changed,'protected_words':4177,'L1':str(F(l1,1<<Ebudget)),'Linf':str(F(linf,1<<Ebudget)),
                    'minimum_slack':str(F(min(map(int,slacks)),1<<E)),'arithmetic':'exact dyadic integers after F64 serialization'}
                entry['status']='EXACT_PROPOSAL_REQUIRES_NATIVE' if entry['exact_gate']['pass'] else 'SERIALIZED_EXACT_GATE_FAILED'
            entry['elapsed_seconds']=time.perf_counter()-elapsed
            entry['receipt']=save(f'{ti:02d}.RESULT.json',entry)
            report['targets'].append(entry)
            print(json.dumps({'target_index':ti,'ordinal':t['ordinal'],'action':t['action'],'status':entry['status'],
                              'solve_seconds':entry['solve_seconds'],'completed':len(report['targets'])}),flush=True)
        check(len(report['targets'])==25 and report['new_optimizer_calls']==24,'complete_prespecified_map')
        passing=[t for t in report['targets'] if t['status']=='EXACT_PROPOSAL_REQUIRES_NATIVE']
        selection={'after_complete_target_count':25,'candidate_chosen_from_native_feedback':False,
                   'rule':'first in predeclared decreasing exact joint-lower order, ordinal, action',
                   'selected':passing[0] if passing else None,'exact_candidates':len(passing)}
        report['selection']=save('SELECTION.json',selection)
        report.update(status='COMPLETE_EXACT_PROPOSAL_REQUIRES_NATIVE' if passing else 'COMPLETE_NO_EXACT_PROPOSAL',
                      selected_target_index=passing[0]['index'] if passing else None,
                      selected_candidate=passing[0]['candidate'] if passing else None,
                      exact_candidates=len(passing),target_status_counts=dict(Counter(x['status'] for x in report['targets'])))
    except BaseException as error:
        report.update(status='INCOMPLETE',error=repr(error),traceback=traceback.format_exc())
    finally:
        signal.setitimer(signal.ITIMER_REAL,0)
        try:
            for path in PINS:read(path)
            check((HERE/'PLAN.json').read_bytes()==plan_raw,'plan_unchanged');report['inputs_unchanged']=True
        except BaseException as error:report.update(status='FAILED_INPUT_RECHECK',inputs_unchanged=False,input_recheck_error=repr(error))
        report['native_eligible']=report['status']=='COMPLETE_EXACT_PROPOSAL_REQUIRES_NATIVE' and report['inputs_unchanged']
        report.update(finished_utc=datetime.now(timezone.utc).isoformat(),wall_seconds=time.perf_counter()-start,
                      cpu_seconds=time.process_time(),peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                      checks=dict(CHECKS),check_count=sum(CHECKS.values()))
        pin=save('RESULT.json',report,final=True)
        print(json.dumps({'status':report['status'],'result':pin,'new_optimizer_calls':report['new_optimizer_calls'],
                          'native_eligible':report['native_eligible'],'selected_target_index':report.get('selected_target_index'),
                          'wall_seconds':report['wall_seconds'],'error':report.get('error')}),flush=True)
        if report['status'] in ('INCOMPLETE','FAILED_INPUT_RECHECK'):raise SystemExit(1)


if __name__=='__main__':main()
