"""New fixed2288 necessary-only LP after two K completions and16 H; no candidate."""
from pathlib import Path
from fractions import Fraction as F
import gzip,hashlib,io,json,math,os,resource,signal,sys,time,traceback,warnings

START=time.monotonic();CPU=time.process_time()
WRITTEN_BYTES=0
COUNTS={'new_QP_solver_calls':0,'new_LP_solver_calls':0,'completed_LP_returns':0,'new_Actor':0,'new_head_forward':0,
 'new_value_DP':0,'new_Boolean_DP':0,'new_backward':0,'new_native':0,'new_worlds':0,
 'new_entropy':0,'new_weight_checkpoints':0,'intermediate_or_final_Q_selection':0,
 'compiled_editable_rows':0,'exact_certificate_rows':0}
def need(ok,text):
    if not ok:raise ValueError(text)
def sha(b):return hashlib.sha256(b).hexdigest()
def clean(x):
    if isinstance(x,F):return {'numerator':str(x.numerator),'denominator':str(x.denominator)}
    if isinstance(x,dict):return {k:clean(v) for k,v in x.items()}
    if isinstance(x,(list,tuple)):return [clean(v) for v in x]
    return x
def canonical(x):return (json.dumps(clean(x),sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def write(name,raw):
    global WRITTEN_BYTES
    need(len(raw)<=8388608 and WRITTEN_BYTES+len(raw)<=8388608,'bounded total worker artifacts8MiB')
    p=OUT/name;p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    WRITTEN_BYTES+=len(raw)
    return {'path':name,'bytes':len(raw),'sha256':sha(raw)}
def save(name,x):
    b=canonical(x)
    if name.endswith('.gz'):b=gzip.compress(b,compresslevel=9,mtime=0)
    return write(name,b)
def array_save(name,**arrays):
    b=io.BytesIO();np.savez_compressed(b,**arrays);return write(name,b.getvalue())
def pinned(item):
    path=Path(item['path']);need(path.is_file() and not path.is_symlink(),'regular pinned file')
    b=path.read_bytes();need((len(b),sha(b))==(item['bytes'],item['sha256']),'input/source SHA '+str(path));return b
def fr(x):return F.from_float(float(x))
def dot(a,b):return sum((x*y for x,y in zip(a,b)),F(0))
def sqrt_bounds(v):
    need(v>=0,'nonnegative square root');k=math.isqrt((v.numerator<<160)//v.denominator)
    lo=F(k,2**80);hi=lo if lo*lo==v else lo+F(1,2**80)
    need(lo*lo<=v<=hi*hi,'exact enclosing square root');return lo,hi
def lower_float(x):
    y=float(x)
    if fr(y)>x:y=float(np.nextafter(y,-np.inf))
    need(math.isfinite(y) and fr(y)<=x,'outward LP RHS rounding');return y
def upper_float(x):
    y=float(x)
    if fr(y)<x:y=float(np.nextafter(y,np.inf))
    need(math.isfinite(y) and fr(y)>=x,'outward LP box rounding');return y
def timeout(*_):raise TimeoutError('predeclared worker wall75')

need(len(sys.argv)==3,'protocol path and SHA')
raw=Path(sys.argv[1]).read_bytes();need(sha(raw)==sys.argv[2],'protocol identity');P=json.loads(raw)
OUT=Path(P['execution_root'])/'output';need(OUT.is_dir() and not any(OUT.iterdir()),'empty sole output')
signal.setitimer(signal.ITIMER_PROF,0)
resource.setrlimit(resource.RLIMIT_CPU,(60,60));resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912))
resource.setrlimit(resource.RLIMIT_FSIZE,(8388608,8388608));os.sched_setaffinity(0,{0})
signal.signal(signal.SIGALRM,timeout);signal.alarm(75)
sys.path.insert(0,str(Path(__file__).parent))
import numpy as np
import scipy
from scipy.optimize import linprog
from scipy.sparse import csc_matrix
from solver_environment import observe
from f32_codec import decode_f32

def run():
    need(P['schema']=='hepta.closed2288-necessary-outer-LP-once.v1','new diagnostic protocol')
    for item in P['source_pins'].values():pinned(item)
    pinned(P['method'])
    expected=json.loads(pinned(P['numeric_profile']))
    need(observe()==expected,'frozen LOCAL multiplier-search platform')
    save('NUMERIC_PROFILE_BEFORE.json',expected)
    inputs={name:pinned(item) for name,item in P['inputs'].items()}
    cr=json.loads(inputs['capture_result']);cf=json.loads(inputs['H16_capture_freeze'])
    ce=json.loads(inputs['capture_execution_receipt']);cp=json.loads(inputs['capture_protocol'])
    cm=json.loads(inputs['merge_freeze']);cs=json.loads(inputs['capture_selector'])
    pre=json.loads(inputs['preflight_result']);alias=json.loads(inputs['exact_alias_diagnosis'])
    metadata=json.loads(inputs['row_identities'])
    def bound(pin,role):return pin['bytes']==len(inputs[role]) and pin['sha256']==sha(inputs[role])
    need(cr['status']=='COMPLETE_ORIGINAL_PROFILE16_CAPTURE_AND_VERSIONED2288_MERGE'
         and cr['all_five_original_BP4_output_fields_bit_equal'] is True and cr['exact_original_numeric_profile_pass'] is True,
         'actual complete original16 capture')
    need(cr['protocol_sha256']==cf['protocol_sha256']==ce['protocol_sha256']==cm['protocol_sha256']
         ==sha(inputs['capture_protocol'])==P['capture_protocol_sha256'],'capture identity chain')
    need(ce['exit_code']==0 and ce['error'] is None and ce['result_sha256']==sha(inputs['capture_result']),
         'actual unique capture terminal')
    need(cr['counts']['new_Actor_calls_started']==cr['counts']['new_Actor_calls_completed']==16
         and cr['counts']['saved_output_field_bitchecks']==80 and cr['counts']['old_root_H_rows_reused']==2,
         'exactly16 original captures and two reused roots')
    for field,role in [('combined2288','combined2288'),('row_identities','row_identities'),('capture_freeze','H16_capture_freeze'),
                       ('merge_freeze','merge_freeze'),('exact_alias_diagnosis','exact_alias_diagnosis')]:
        need(bound(cr[field],role),'capture output pin '+role)
    need(bound(cm['combined'],'combined2288') and bound(cm['row_identities'],'row_identities')
         and cm['new16_capture_freeze_sha256']==sha(inputs['H16_capture_freeze']),
         'new combined inputs frozen after actual H')
    need(cm['replacement_rows']==cm['source_policy_metadata_changed_only_at_old_root_rows']==[1599,2043]
         and cm['appended_rows']==16 and cm['old_H_rows_reused']==2272
         and cm['old_nonlabel_array_prefix_exact'] is True and cm['old_row_order_unchanged'] is True,
         'only two previous roots changed and sixteen appended')
    need(cf['BP4_sha256']==sha(inputs['BP4'])==cp['BP4_sha256']
         and cf['original_Actor_AST_sha256']==cp['original_Actor_AST_sha256']
         and cf['physical_template_identity']==cp['physical_template_identity']
         and cf['all_five_original_BP4_output_fields_bit_equal'] is True
         and cf['all_saved_BP4_actions_equal'] is True and cf['exact_original_numeric_profile_pass'] is True,
         'same original full BP4, physical model and Actor')
    need(cf['fresh_inputs']==cr['fresh16'] and cf['counts_before_merge']['hidden_rows_captured']==16,
         'actual H16 frozen identity')
    need(sha(inputs['original_Actor_profile'])==cp['external_inputs']['original_numeric_profile']['sha256']
         and len(inputs['original_Actor_profile'])==cp['external_inputs']['original_numeric_profile']['bytes'],
         'original Actor platform qualification retained as identity, not local equivalence')
    need(cs['merge_plan_sha256']==cp['declarations']['merge_plan']['sha256']
         and cs['worlds']==cm['worlds'] and cs['new_Actor_budget']==16
         and cs['counts_before_first_new_Actor']['new_Actor_calls_started']==0,'selector preceded capture')
    need(pre['status']=='SAVED2288_COMPARISON_IDENTITIES_FROZEN'
         and pre['input_npz_sha256']==sha(inputs['combined2288'])
         and pre['input_row_identities_sha256']==sha(inputs['row_identities'])
         and pre['editable_inequalities']==5760 and pre['fixed_comparisons']==1822
         and pre['protected_states']==2288 and bound(pre['row_identities'],'preflight_row_identities'),
         'new deterministic comparison identities')
    need(alias['combined_npz_sha256']==sha(inputs['combined2288']) and alias['rows']==2288
         and alias['minimum_nonzero_H_raw_dyadic_power']==-69,'same observed original H grid')
    need(metadata['domain_codes']=={'0':'design161','1':'fresh128'} and len(metadata['rows'])==2288,
         'complete versioned row provenance')
    save('NEW_INDEPENDENT_DIAGNOSTIC_BINDING.json',{'actual16_capture_result_sha256':sha(inputs['capture_result']),
      'actual16_capture_protocol_sha256':P['capture_protocol_sha256'],'new_combined2288_sha256':sha(inputs['combined2288']),
      'previous2272_input_and_proof_unchanged':True,'old99_certificate_not_reused':True,
      'reason':'New explicit fixed2288 target input: two completed C_K root replacements and16 real qualified H rows. One fresh necessary-outer diagnosis; no repetition of old fixed-label QP.',
      'no_QP_or_weight_candidate_or_old_multiplier_used_as_initialization':True})
    spec={'hidden49':((2288,49),'<f8'),'BP4_q':((2288,6),'<f8'),'masks':((2288,6),'|b1'),
      'desired_actions':((2288,),'|u1'),'world_indices':((2288,),'<i4'),'local_states':((2288,),'<i4'),
      'global_ids':((2288,),'<i8'),'domain':((2288,),'|u1'),'reference_head':((4,49),'<f8'),
      'old1387_target_position':((),'<i8')}
    with np.load(io.BytesIO(inputs['combined2288']),allow_pickle=False) as z:
        need(len(z.files)==len(spec) and set(z.files)==set(spec),'complete ten original array roles')
        data={k:z[k].copy() for k in z.files}
    need(all(data[k].shape==shape and data[k].dtype==np.dtype(dt) for k,(shape,dt) in spec.items()),'complete original dtypes and shapes')
    for i,x in enumerate(metadata['rows']):
        need(x['world_index']==int(data['world_indices'][i]) and x['state']==int(data['local_states'][i])
             and x['global_state']==int(data['global_ids'][i])
             and x['domain']==('design161' if int(data['domain'][i])==0 else 'fresh128'),'all row provenance fields')
        need(set(x)==({'domain','world_index','state','global_state'} if i<1387 else
                       {'domain','world','world_index','state','global_state','source_policy'}),'complete metadata field sets')
    need(len(set(zip(data['domain'].tolist(),data['world_indices'].tolist(),data['local_states'].tolist())))==2288,'unique complete row identities')
    with np.load(io.BytesIO(inputs['preflight_row_identities']),allow_pickle=False) as z:ids={k:z[k].copy() for k in z.files}
    bp4={k:np.asarray(v,np.float64) for k,v in decode_f32(inputs['BP4']).items()}
    R={k:np.asarray(v,np.float64) for k,v in decode_f32(inputs['R']).items()}
    H=data['hidden49'];scores=data['BP4_q'];B=data['reference_head'];masks=data['masks'];labels=data['desired_actions']
    need(H.shape==(2288,49) and scores.shape==(2288,6) and B.shape==(4,49),'complete2288 shapes')
    need(P['problem']['protected_states']==2288 and P['problem']['editable_inequalities']==5760
         and P['problem']['fixed_comparisons']==1822 and P['problem']['full196_radius_squared']==16,'frozen new problem counts and original radius')
    need(H.dtype==scores.dtype==B.dtype==np.float64 and masks.dtype==bool and labels.dtype==np.uint8,'original dtypes')
    need(masks.shape==(2288,6) and labels.shape==(2288,),'legal/label dimensions')
    need(all(np.isfinite(a).all() for a in (H,scores,B)) and np.all(np.abs(H)<=1),'finite bounded hidden and scores')
    need(np.all(H[:,-1].view(np.uint64)==0x3ff0000000000000),'exact bias one')
    need(np.array_equal(data['domain'],np.r_[np.zeros(1387,np.uint8),np.ones(901,np.uint8)]),'frozen old/new partition')
    need(all(np.array_equal(bp4[k].view(np.uint64),R[k].view(np.uint64)) for k in ('w1','b1')),'common body')
    head=np.column_stack((bp4['w2'],bp4['b2']));rhead=np.column_stack((R['w2'],R['b2']))
    need(np.array_equal(B.view(np.uint64),head.view(np.uint64)),'actual saved BP4 reference words')
    min_power=0
    for word in H.view(np.uint64).ravel().tolist():
        if word&0x7fffffffffffffff:
            e=(word>>52)&2047;min_power=min(min_power,-1074 if e==0 else e-1075)
    need(min_power==-69,'qualified binary grid')
    p=[fr(x) for x in B[:3].ravel()];r=[fr(x) for x in rhead[:3].ravel()]
    fixed=sum(((fr(x)-fr(y))**2 for x,y in zip(B[3],rhead[3])),F(0));rho2=F(16)-fixed
    need(rho2>0,'original196 R-radius remaining Q budget');rho_lo,rho_hi=sqrt_bounds(rho2)
    changed=np.flatnonzero(np.where(masks,scores,-np.inf).argmax(1)!=labels).astype(int).tolist()
    need(len(changed)==21 and changed[0]==703 and np.array_equal(np.asarray(changed,np.int32),ids['changed_state_rows']),'new21 prescribed changes, including appended2277 and2283')
    HF=[[fr(x) for x in row] for row in H];gamma=F(100,2**53-100)
    A=np.zeros((5760,147),np.float64);rhs=[];rows=[];identity=[];fixed_rows=[]
    for i,h in enumerate(HF):
        ah=[abs(x) for x in h];h2=dot(h,h);w=int(labels[i]);legal=np.flatnonzero(masks[i]).astype(int).tolist()
        need(w in legal,'prescribed legal action')
        for u in legal:
            if u==w:continue
            gap=fr(scores[i,w])-fr(scores[i,u]);strict=u<w;m=int(w in (1,2,3))+int(u in (1,2,3))
            if not m:
                passed=gap>0 if strict else gap>=0;need(passed,'unchangeable terminal comparison')
                fixed_rows.append([i,w,u,int(strict),int(passed)]);continue
            k=len(rows);need(k<5760,'declared comparison bound');sold=F(0);rabs=F(0);center=F(0)
            for sign,a in ((1,w),(-1,u)):
                if a in (1,2,3):
                    j=(a-1)*49;A[k,j:j+49]=sign*H[i]
                    sold+=dot(ah,[abs(x) for x in p[j:j+49]])
                    rabs+=dot(ah,[abs(x) for x in r[j:j+49]])
                    center+=sign*dot(h,[x-y for x,y in zip(p[j:j+49],r[j:j+49])])
            _,support=sqrt_bounds(rho2*m*h2)
            error=gamma*(sold+rabs+support)
            c=center-gap-error
            rhs.append(c);identity.append([i,w,u,int(strict),int(i in changed)])
            rows.append({'row':k,'position':i,'winner':w,'competitor':u,'strict_relaxed_to_weak':strict,
                         'editable_action_count':m,'saved_gap':gap,'old_weighted_L1':sold,
                         'R_weighted_L1':rabs,'ball_support_upper':support,
                         'old_plus_stored_new_error_upper':error,'rhs_for_A_times_Q_minus_R':c})
    need(len(rows)==5760 and len(fixed_rows)==1822,'all frozen2288 comparisons')
    need(np.array_equal(np.asarray(identity,np.int32),ids['comparison_rows']) and
         np.array_equal(np.asarray(fixed_rows,np.int32),ids['fixed_rows']),'same new frozen row identities')
    COUNTS['compiled_editable_rows']=len(rows)
    rho_box=upper_float(rho_hi);rhs_float=np.asarray([lower_float(x) for x in rhs],np.float64)
    constraints=csc_matrix(-np.column_stack((A,np.ones(5760))))
    objective=np.r_[np.zeros(147),1.0];bounds=[(-rho_box,rho_box)]*147+[(0,None)]
    system=save('EXACT_NECESSARY_OUTER_SYSTEM.json.gz',{'schema':'closed2288-necessary-outer-system.v1',
      'fixed_B_distance_squared':fixed,'remaining_Q_radius_squared':rho2,'rho_lower':rho_lo,'rho_upper':rho_hi,
      'LP_box_upper_exact_F64':fr(rho_box),'gamma100':gamma,'rows':rows,'fixed_terminal_rows':fixed_rows,
      'source_comparison_identities_sha256':P['inputs']['preflight_row_identities']['sha256'],
      'margins_cast_reserves_removed':True,'strict_relaxed_to_weak':True,
      'all_actual_finite_F32_original_radius_solutions_satisfy_this_outer':True})
    approximation=array_save('LP_NUMERICAL_INPUT.npz',data=constraints.data,indices=constraints.indices,
      indptr=constraints.indptr,shape=np.asarray(constraints.shape,np.int64),rhs=-rhs_float,
      objective=objective,box=np.asarray(rho_box))
    options={'time_limit':30.0,'maxiter':100000,'presolve':True,'disp':False,'threads':1,'parallel':False,
      'random_seed':0,'dual_feasibility_tolerance':1e-7,'primal_feasibility_tolerance':1e-7,
      'simplex_dual_edge_weight_strategy':'steepest-devex'}
    need(P['LP_options']==options and P['LP_method']=='highs-ds','fixed one LP algorithm')
    save('BEFORE_LP_FROZEN.json',{'exact_outer':system,'approximation':approximation,'counts':COUNTS.copy(),
      'new_LP_has_not_run':True,'variables':148,'inequalities':5760,'displacement_box_bounds':294,
      'slack_lower_bound':0,'matrix_nonzeros':int(constraints.nnz),'original_profile_equivalence_claim':False})
    need(observe()==expected,'unchanged profile before sole LP')
    COUNTS['new_LP_solver_calls']+=1
    save('LP_ENTERED.json',{'counts':COUNTS.copy(),'method':'highs-ds','options':options})
    begin=time.monotonic()
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter('always')
        result=linprog(objective,A_ub=constraints,b_ub=-rhs_float,bounds=bounds,method='highs-ds',options=options)
    COUNTS['completed_LP_returns']+=1
    marg=getattr(getattr(result,'ineqlin',None),'marginals',None)
    raw_marg=np.asarray(marg,np.float64) if marg is not None else np.empty(0,np.float64)
    schema_ok=raw_marg.shape==(5760,)
    multipliers_pin=array_save('RAW_INEQUALITY_MARGINALS.npz',marginals=raw_marg)
    finite=lambda x:float(x) if x is not None and np.isfinite(x) else None
    lp={'status':int(result.status),'success':bool(result.success),'message':str(result.message),
        'nit':int(result.nit),'crossover_nit':int(getattr(result,'crossover_nit',0)),
        'phase_I_objective':finite(result.fun),'wall_seconds':time.monotonic()-begin,
        'warnings':[str(x.message) for x in caught],'marginals_shape':list(raw_marg.shape),
        'inequality_marginals':multipliers_pin,'primal_Q_or_displacement_saved':False,
        'phase_I_objective_not_an_infeasibility_certificate':True}
    save('LP_RETURN.json',lp)
    lam=[max(F(0),-fr(x)) if np.isfinite(x) else F(0) for x in raw_marg] if schema_ok else [F(0)]*5760
    maximum=max(lam,default=F(0));weights=[x/maximum for x in lam] if maximum>0 else lam
    positive=[i for i,x in enumerate(weights) if x>0];normal=[F(0)]*147;Bsum=F(0)
    for k in positive:
        w=weights[k];m=rows[k];h=HF[m['position']];Bsum+=w*rhs[k]
        for sign,a in ((1,m['winner']),(-1,m['competitor'])):
            if a in (1,2,3):
                for j,hj in enumerate(h):normal[(a-1)*49+j]+=sign*w*hj
    COUNTS['exact_certificate_rows']=len(positive)
    need(all(x>=0 for x in weights),'nonnegative exact certificate multipliers')
    norm2=dot(normal,normal);_,support=sqrt_bounds(rho2*norm2);separation=Bsum-support
    certificate={'schema':'closed2288-exact-necessary-outer-ball-certificate.v1',
      'raw_marginals_schema_ok':schema_ok,'normalization_positive_maximum':maximum,
      'nonfinite_marginals_replaced_by_zero':int(np.sum(~np.isfinite(raw_marg))) if schema_ok else None,
      'positive_indices':positive,'positive_weights':[weights[k] for k in positive],
      'summed_normal':normal,'weighted_required_rhs':Bsum,'summed_normal_norm_squared':norm2,
      'remaining_Q_radius_squared':rho2,'ball_support_upper':support,'exact_separation_margin':separation,
      'fixed_labels_F32_original_radius_infeasible_proved':separation>0,
      'LP_success_or_objective_is_not_used_as_proof':True,'additional_multiplier_searches':0,
      'scope':'Only these fixed2288 labels/H/B and full196 L2-to-R<=4, under previously qualified original Actor arithmetic. Not alternative safe policies, changed B/body, unbounded Q, or impossibility of global root-value repair.'}
    cert_pin=save('EXACT_SEPARATION_CERTIFICATE.json',certificate)
    need(observe()==expected,'unchanged frozen local LP platform after proof')
    for item in P['inputs'].values():pinned(item)
    save('NUMERIC_PROFILE_AFTER.json',observe())
    return {'status':'FIXED_LABELS_F32_WITHIN_ORIGINAL_RADIUS_INFEASIBLE_PROVED' if separation>0 else 'UNRESOLVED_BY_ONE_NECESSARY_OUTER_LP',
      'counts':COUNTS.copy(),'LP_return':lp,'certificate':cert_pin,
      'infeasibility_proved':separation>0,'exact_separation_margin':separation,
      'selected_checkpoint_sha256':P['inputs']['BP4']['sha256'],'no_new_model_candidate':True,'artifact_output_bytes_before_result':WRITTEN_BYTES,
      'prior2241_SLSQP_failure_and_proof_unchanged':True,'prior2272_QP_technical_failure_unchanged':True,'prior2272_exact_infeasibility_proof_unchanged':True,'automatic_scientific_retry':False,
      'new_policy_or_parameter_selection':False,'original_Actor_platform_equivalence_claim':False,
      'CPU_seconds':time.process_time()-CPU,'wall_seconds':time.monotonic()-START,
      'maxrss_KiB':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}

exit_code=0
try:answer=run()
except BaseException as e:
    exit_code=1;answer={'status':'FAILED_CLOSED','error':repr(e),'traceback':traceback.format_exc(),
     'counts':COUNTS.copy(),'automatic_scientific_retry':False,'infeasibility_proved':False,
     'CPU_seconds':time.process_time()-CPU,'wall_seconds':time.monotonic()-START}
signal.alarm(0)
save('RESULT.json',answer)
files=[]
for p in sorted(OUT.rglob('*')):
    if p.is_file():
        b=p.read_bytes();files.append({'path':str(p.relative_to(OUT)),'bytes':len(b),'sha256':sha(b)})
save('OUTPUT_MANIFEST.json',{'protocol_sha256':sha(raw),'files':files})
print(json.dumps(clean(answer),sort_keys=True),flush=True)
raise SystemExit(exit_code)
