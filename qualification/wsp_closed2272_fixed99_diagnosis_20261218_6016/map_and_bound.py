"""Fixed99 certificate attribution and algebraic radius bound; no numerical search."""
from pathlib import Path
from fractions import Fraction as F
import collections,gzip,hashlib,io,json,math,os,resource,signal,sys,time,traceback
START=time.monotonic(); CPU=time.process_time()
resource.setrlimit(resource.RLIMIT_CPU,(15,15))
resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912))
resource.setrlimit(resource.RLIMIT_FSIZE,(8388608,8388608))
os.sched_setaffinity(0,{0})
signal.signal(signal.SIGALRM,lambda *_:(_ for _ in ()).throw(TimeoutError('fixed99 wall25')))
signal.alarm(25)
import numpy as np

COUNTS={'mapped_support_rows':0,'saved_score_argmax_rows':0,'saved_envelope_state_lookups':0,
 'exact_H_norms':0,'fixed_multiplier_radius_bounds':0,'new_solver':0,'new_Actor':0,
 'new_head':0,'new_value_DP':0,'new_Boolean_DP':0,'new_native':0,'new_worlds':0,
 'new_backward':0,'new_weights':0,'new_policy_selection':0,'multiplier_search':0}
def sha(b):return hashlib.sha256(b).hexdigest()
def need(v,s):
    if not v:raise ValueError(s)
def fr(x):return F(int(x['numerator']),int(x['denominator']))
def exact(x):return F.from_float(float(x))
def packed(x):return {'numerator':str(x.numerator),'denominator':str(x.denominator)}
def clean(x):
    if isinstance(x,F):return packed(x)
    if isinstance(x,dict):return {k:clean(v) for k,v in x.items()}
    if isinstance(x,(list,tuple)):return [clean(v) for v in x]
    return x
def read(item):
    p=Path(item['path']);need(p.is_file() and not p.is_symlink(),'regular pinned input')
    b=p.read_bytes();need((len(b),sha(b))==(item['bytes'],item['sha256']),'input SHA '+str(p));return b
def save(name,obj):
    b=(json.dumps(clean(obj),sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    with (OUT/name).open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
    return {'path':name,'bytes':len(b),'sha256':sha(b)}
def sqrt_bounds(v):
    need(v>=0,'nonnegative exact radicand');k=math.isqrt((v.numerator<<160)//v.denominator)
    lo=F(k,2**80);hi=lo if lo*lo==v else lo+F(1,2**80)
    need(lo*lo<=v<=hi*hi,'outward square root');return lo,hi
def actions(mask):return [i for i in range(6) if mask&(1<<i)]

need(len(sys.argv)==3,'protocol path and SHA')
raw=Path(sys.argv[1]).read_bytes();need(sha(raw)==sys.argv[2],'frozen protocol')
P=json.loads(raw);need(sha(Path(__file__).read_bytes())==P['source']['sha256'],'frozen source')
OUT=Path(P['output']);OUT.mkdir(exist_ok=False)
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS','BLIS_NUM_THREADS'):
    need(os.environ.get(k)=='1','one-thread import environment')

def run():
    inp={k:read(v) for k,v in P['inputs'].items()}
    cert=json.loads(inp['certificate']);system=json.loads(gzip.decompress(inp['system']))
    identities=json.loads(inp['identities'])['rows'];old=json.loads(inp['old_index'])
    selector=json.loads(inp['selector']);capture=json.loads(inp['capture_selector'])
    with np.load(io.BytesIO(inp['combined']),allow_pickle=False) as z:
        data={k:z[k].copy() for k in ('hidden49','BP4_q','masks','desired_actions','world_indices','local_states','global_ids','domain')}
    need(len(identities)==len(data['hidden49'])==2272,'frozen2272')
    need(data['hidden49'].shape==(2272,49) and data['BP4_q'].shape==(2272,6),'array dimensions')
    need(len(old['worlds'])==161 and len(selector['worlds'])==128,'fixed domains')
    positive=cert['positive_indices'];weights=[fr(x) for x in cert['positive_weights']]
    need(len(positive)==len(weights)==99 and len(set(positive))==99 and all(x>0 for x in weights),'all unchanged99 supports')
    need(cert['fixed_labels_F32_original_radius_infeasible_proved'] and fr(cert['exact_separation_margin'])>0,'existing strict certificate')
    need(len(system['rows'])==5714 and len(system['fixed_terminal_rows'])==1814,'original exact system')
    offsets=[];acc=0
    for wi,w in enumerate(selector['worlds']):
        need(selector['world_order'][wi]==w['world'] and w['index']==int(w['world'].split('_')[1]) and w['split']==w['world'].split('_')[0],'split-local index versus enumeration')
        offsets.append(acc);acc+=w['states']
    need(acc==56392,'same saved fresh128 state count')
    replacement={w['world']:w for w in capture['worlds']}
    need(set(replacement)=={'iid_43','iid_49','ood_51'},'three prescribed changed worlds')
    newrows={r['combined_row']:r for w in capture['worlds'] for r in w['new_H_rows']}
    roots={w['old_combined_root_row']:w for w in capture['worlds']}
    need(set(newrows)==set(range(2241,2272)) and set(roots)=={1847,1948,2202},'original31 appended and3 root changes')
    gamma=fr(system['gamma100']);rho2=fr(system['remaining_Q_radius_squared'])
    need(gamma==F(100,2**53-100),'original arithmetic reserve')
    records=[];cache={};classified={};normal=[F(0)]*147
    C=F(0);Kpart=F(0);Bsum=F(0);contributions=collections.defaultdict(F)
    terminal_sensitivity=collections.defaultdict(F);norm_cache={}
    for k,lam in zip(positive,weights):
        row=system['rows'][k];need(row['row']==k,'saved row index');pos=row['position']
        need(0<=pos<2272,'row index range');ident=identities[pos]
        dom=int(data['domain'][pos]);wi=int(data['world_indices'][pos]);state=int(data['local_states'][pos]);gid=int(data['global_ids'][pos])
        expected_domain='design161' if dom==0 else 'fresh128'
        need(dom in (0,1) and ident['domain']==expected_domain and ident['world_index']==wi and ident['state']==state and ident['global_state']==gid,'all identity fields')
        legal=np.flatnonzero(data['masks'][pos]).astype(int).tolist();scores=data['BP4_q'][pos]
        need(exact(scores[0])==0 and exact(scores[4])+exact(scores[5])==0,'actual fixed terminal antisymmetry')
        if pos not in classified:
            classified[pos]=max(legal,key=lambda a:float(scores[a]));COUNTS['saved_score_argmax_rows']+=1
        old_action=classified[pos];target=int(data['desired_actions'][pos]);u=int(row['competitor'])
        need(row['winner']==target and target in legal and u in legal and u!=target,'frozen requested comparison')
        need(fr(row['saved_gap'])==exact(scores[target])-exact(scores[u]),'saved FP64 word gap')
        if dom==0:
            need(set(ident)=={'domain','global_state','state','world_index'},'old four-key identity')
            meta=old['worlds'][wi];tag=meta['key'];need(gid==meta['offset']+state,'old global state')
            source='design161_pi_star';origin='original1387';closure='old_pi_star';safe=None
        else:
            need(set(ident)=={'domain','global_state','source_policy','state','world','world_index'},'fresh six-key provenance')
            meta=selector['worlds'][wi];tag=meta['world'];source=ident['source_policy']
            need(ident['world']==tag and gid==offsets[wi]+state,'fresh global state and world')
            if pos in newrows:
                rr=newrows[pos];need(all(rr[k0]==ident[k0] for k0 in ('world','world_index','state','global_state','source_policy')) and rr['action']==target,'exact new31 merge record')
                need(source=='FORCED_WAIT_V3' and state in replacement[tag]['new_union_closure'],'forced31 closure')
                origin='new31';closure='forced_WAIT_v3'
            elif pos in roots:
                rr=roots[pos];need(rr['world']==tag and state==rr['root'] and target==rr['new_root_target']==1 and source=='FORCED_WAIT_V3','exact replaced root record')
                origin='replaced_root_label';closure='forced_WAIT_v3'
            else:
                need(pos<2241 and source==meta['source_policy'] and state in meta['union_closure'],'unchanged original854 provenance')
                rr={r['state']:r for r in meta['required_rows']}[state]
                need(rr['action']==target and rr['legal_mask']==sum(1<<a for a in legal),'old exact selector row')
                origin='original854';closure=source
            safe=None
            if tag in P['envelope_inputs']:
                if tag not in cache:cache[tag]=json.loads(gzip.decompress(read(P['envelope_inputs'][tag])))
                env=cache[tag];need(env['world']==tag and env['signature_sha256']==meta['signature_sha256'],'same saved physical signature')
                s=env['states_complete'][state];COUNTS['saved_envelope_state_lookups']+=1
                need(s['state']==state and s['BP4_action']==old_action and s['legal_mask']==sum(1<<a for a in legal),'saved envelope state')
                need(s['joint_safe_mask']==(s['safe_masks']['independent']&s['safe_masks']['learned']),'two fixed-law safe intersection')
                need(s['joint_Q_safe_mask']==(s['joint_safe_mask']&s['Q_only_pointwise_mask']),'Q-only safe intersection')
                safe={'joint_safe_mask':s['joint_safe_mask'],'joint_Q_safe_mask':s['joint_Q_safe_mask'],
                    'joint_Q_safe_actions':actions(s['joint_Q_safe_mask']),
                    'fixed_first_legal_terminal_winner':s['fixed_first_legal_winner'],
                    'required_action_is_joint_Q_safe':bool(s['joint_Q_safe_mask']&(1<<target)),
                    'BP4_action_is_joint_Q_safe':bool(s['joint_Q_safe_mask']&(1<<old_action)),
                    'other_joint_Q_safe_actions':[a for a in actions(s['joint_Q_safe_mask']) if a!=target],
                    'per_law_safe_masks':s['safe_masks'],
                    'one_step_advantages_for_required_and_alternatives':{law:{str(a):s['one_step_advantages'][law][str(a)] for a in actions(s['joint_Q_safe_mask'])} for law in ('independent','learned')},
                    'alternative_policy_or_shared_head_feasibility_not_evaluated':True}
        role='required_action_change' if old_action!=target else 'protected_original_action'
        h=[exact(x) for x in data['hidden49'][pos]]
        need(all(abs(x)<=1 for x in h) and h[-1]==1,'saved bounded hidden')
        m=int(target in (1,2,3))+int(u in (1,2,3));need(m==row['editable_action_count'] and m in (1,2),'editable blocks')
        for sign,a in ((1,target),(-1,u)):
            if a in (1,2,3):
                for j,v in enumerate(h):normal[(a-1)*49+j]+=sign*lam*v
        normkey=(pos,m)
        if normkey not in norm_cache:
            h2=sum((v*v for v in h),F(0));norm_cache[normkey]=sqrt_bounds(m*h2)[1]
            COUNTS['exact_H_norms']+=1
        alpha_up=norm_cache[normkey]
        ci=fr(row['rhs_for_A_times_Q_minus_R'])+gamma*fr(row['ball_support_upper'])
        C+=lam*ci;Kpart+=lam*alpha_up;bi=lam*fr(row['rhs_for_A_times_Q_minus_R']);Bsum+=bi
        for group in ('domain:'+expected_domain,'role:'+role,'origin:'+origin,'pair:'+str((target,u))):contributions[group]+=bi
        # t(s)=q5(s)=2 belief(s)-1; q4=-t. Only fixed terminal parts have this coefficient.
        kappa=int(target==5)-int(target==4)-int(u==5)+int(u==4)
        terminal_sensitivity[(expected_domain,tag,state)]+=lam*kappa
        records.append({'comparison_row':k,'combined_position':pos,'domain':expected_domain,'world':tag,
            'world_index':wi,'local_state':state,'domain_global_state':gid,'is_root':state==meta['root'],
            'policy_source':source,'row_origin':origin,'closure_source':closure,'role':role,
            'saved_BP4_action':old_action,'required_action':target,'competitor':u,'legal_actions':legal,
            'editable_action_count':m,'comparison_has_Belief_terminal':bool(kappa),
            'comparison_is_Q_to_Q':target in (1,2,3) and u in (1,2,3),
            'fixed_Belief_terminal_coefficient':kappa,
            'lambda':lam,'exact_rhs':fr(row['rhs_for_A_times_Q_minus_R']),'contribution_to_B':bi,
            'radius_independent_C_row':ci,'contribution_to_C':lam*ci,'sqrt_m_times_Hnorm_upper':alpha_up,
            'saved_pair_scores_hex':{str(a):float(scores[a]).hex() for a in (target,u)},
            'saved_safe_set_evidence':safe})
        COUNTS['mapped_support_rows']+=1
    need(normal==[fr(x) for x in cert['summed_normal']],'same fixed-lambda exact normal')
    need(Bsum==fr(cert['weighted_required_rhs']),'same original weighted RHS')
    norm2=sum((v*v for v in normal),F(0));need(norm2==fr(cert['summed_normal_norm_squared']),'same exact normal norm')
    normal_upper=sqrt_bounds(norm2)[1];K=normal_upper+gamma*Kpart
    need(C>0 and K>0,'positive radius lower-bound numerator/denominator')
    lower=C/K;full2=lower*lower+fr(system['fixed_B_distance_squared'])
    full_lower=sqrt_bounds(full2)[0];COUNTS['fixed_multiplier_radius_bounds']=1
    radius={'schema':'hepta.closed2272-fixed99-radius-necessary-bound.v1',
        'C':C,'normal_norm_upper':normal_upper,'weighted_sqrt_m_Hnorm_upper':Kpart,'K_upper':K,
        'Q_L2_to_R_lower_bound':lower,'Q_L2_decimal_display':float(lower),
        'full196_squared_L2_lower_bound':full2,'full196_L2_lower_bound':full_lower,
        'full196_L2_decimal_display':float(full_lower),
        'fixed_B_distance_squared':fr(system['fixed_B_distance_squared']),
        'rho2_original':rho2,'exceeds_original_R4_squared':full2>16,
        'derivation':'For t=||q32-r||, each necessary row obeys A_i(q32-r)>=c_i^0-gamma*t*sqrt(m_i)||h_i||. Weighting by the SAME nonnegative lambda and Cauchy gives C<=(||n||+gamma*sum(lambda alpha_i))*t<=K_upper*t. Thus t>=C/K_upper.',
        'additional_multiplier_searches':0,
        'scope':'Any actual finite F32 Q under the same fixed2272 labels, H, B, terminal and qualified dot model. This is a necessary radius lower bound, not feasibility at that radius or an unbounded impossibility theorem. No clipping/tanh/Belief change was modeled.',
        'actor_range_basis':'|h|<=1 and 49*maxFiniteF32<2^134; frozen hidden integer grid >=2^-69 and F32 grid >=2^-149 make nonzero product/sum grid >=2^-218; no F64 overflow or subnormal dot terms in the fixed domain.'}
    radpin=save('NECESSARY_RADIUS_LOWER_BOUND.json',radius)
    sensitivity=[{'domain':d,'world':w,'state':s,'same_lambda_terminal_t_coefficient':v}
                 for (d,w,s),v in sorted(terminal_sensitivity.items()) if v]
    summary={'schema':'hepta.closed2272-fixed99-support-attribution.v1','protocol_sha256':sha(raw),
        'certificate_sha256':P['inputs']['certificate']['sha256'],
        'action_enum':{'0':'STOP','1':'WAIT','2':'READ','3':'REPAIR','4':'SUBMIT_0','5':'SUBMIT_1'},
        'counts':COUNTS.copy(),'distinct_states':len(classified),
        'domain_counts':dict(collections.Counter(r['domain'] for r in records)),
        'role_counts':dict(collections.Counter(r['role'] for r in records)),
        'origin_counts':dict(collections.Counter(r['row_origin'] for r in records)),
        'pair_counts':{str(k):v for k,v in collections.Counter((r['required_action'],r['competitor']) for r in records).items()},
        'Belief_terminal_comparisons':sum(r['comparison_has_Belief_terminal'] for r in records),
        'Q_to_Q_comparisons_unchanged_by_B_only':sum(r['comparison_is_Q_to_Q'] for r in records),
        'same_lambda_C_sensitivity_to_terminal_t_changes':sensitivity,
        'terminal_t_sensitivity_formula':'Holding H/Q numeric contract, replacing fixed terminal t_s by t_s+Delta_t_s changes C by -sum_s(coefficient_s*Delta_t_s). Shared B49 cannot independently choose every Delta_t_s; this mapping is not a feasibility witness.',
        'exact_B_contributions_by_group':dict(contributions),'radius_bound':radpin,
        'changed_support_rows':[r for r in records if r['role']=='required_action_change'],
        'records':records,'saved_envelope_worlds_read':sorted(cache),
        'scope':'Attribution of this sufficient99-row certificate, not a minimal infeasible core or proof any single root alone is impossible. No alternative policy chosen and no new shared-Q/B/body solution exists here.',
        'CPU_seconds':time.process_time()-CPU,'wall_seconds':time.monotonic()-START}
    mappin=save('SUPPORT_MAP.json',summary)
    return {'status':'COMPLETED_READONLY_FIXED99_ATTRIBUTION','counts':COUNTS.copy(),
        'support_map':mappin,'radius_bound':radpin,'domain_counts':summary['domain_counts'],
        'role_counts':summary['role_counts'],'origin_counts':summary['origin_counts'],'pair_counts':summary['pair_counts'],
        'Q_L2_to_R_lower_bound_decimal':float(lower),'full196_L2_lower_bound_decimal':float(full_lower),
        'CPU_seconds':time.process_time()-CPU,'wall_seconds':time.monotonic()-START,
        'maxrss_KiB':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}

code=0
try:result=run()
except BaseException as exc:
    code=1;result={'status':'FAILED_CLOSED','error':repr(exc),'traceback':traceback.format_exc(),
        'counts':COUNTS.copy(),'automatic_retry':False,'CPU_seconds':time.process_time()-CPU,'wall_seconds':time.monotonic()-START}
signal.alarm(0)
save('RESULT.json',result)
files=[]
for p in sorted(OUT.iterdir()):
    if p.is_file():
        b=p.read_bytes();files.append({'path':p.name,'bytes':len(b),'sha256':sha(b)})
save('OUTPUT_MANIFEST.json',{'protocol_sha256':sha(raw),'files':files})
print(json.dumps(clean(result),sort_keys=True),flush=True)
raise SystemExit(code)
