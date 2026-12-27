"""Only map the frozen50-row certificate to saved policies and safe sets."""
from pathlib import Path
from fractions import Fraction as F
import collections,gzip,hashlib,io,json,os,resource,signal,sys,time
START=time.monotonic();CPU=time.process_time()
resource.setrlimit(resource.RLIMIT_CPU,(10,10));resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912))
os.sched_setaffinity(0,{0})
def expire(*_):raise TimeoutError('read-only support map wall20')
signal.signal(signal.SIGALRM,expire);signal.alarm(20)
import numpy as np
def sha(b):return hashlib.sha256(b).hexdigest()
def need(v,s):
    if not v:raise ValueError(s)
def frac(x):return F(int(x['numerator']),int(x['denominator']))
def packed(x):return {'numerator':str(x.numerator),'denominator':str(x.denominator)}
def read(item):
    b=Path(item['path']).read_bytes();need((len(b),sha(b))==(item['bytes'],item['sha256']),'pinned read');return b
def actions(mask):return [i for i in range(6) if mask&(1<<i)]
need(len(sys.argv)==3,'protocol path and SHA')
raw=Path(sys.argv[1]).read_bytes();need(sha(raw)==sys.argv[2],'same read-only protocol');p=json.loads(raw)
need(sha(Path(__file__).read_bytes())==p['source']['sha256'],'source identity')
out=Path(p['output']);out.mkdir(exist_ok=False)
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS','BLIS_NUM_THREADS'):need(os.environ[k]=='1','bounded import threads')
data_raw=read(p['inputs']['combined']);z=np.load(io.BytesIO(data_raw),allow_pickle=False)
data={k:z[k].copy() for k in ('BP4_q','masks','desired_actions','world_indices','local_states','global_ids','domain')};z.close()
certificate=json.loads(read(p['inputs']['certificate']));system=json.loads(gzip.decompress(read(p['inputs']['system'])))
old=json.loads(read(p['inputs']['old_index']));selector=json.loads(read(p['inputs']['selector']))
viability=json.loads(read(p['inputs']['viability_freeze']));sq={x['world']:x for x in viability['records'] if x['mode']=='SQ'}
need(len(old['worlds'])==161 and len(selector['worlds'])==128,'same finite world domains')
index=certificate['positive_indices'];weight=[frac(x) for x in certificate['positive_weights']]
need(len(index)==len(weight)==50 and len(set(index))==50 and all(x>0 for x in weight),'unchanged complete50 support')
need(certificate['fixed_labels_F32_original_radius_infeasible_proved'],'read existing proved certificate only')
offsets=[];acc=0
for i,w in enumerate(selector['worlds']):
    need(selector['world_order'][i]==w['world'] and w['split']==w['world'].split('_')[0] and w['index']==int(w['world'].split('_')[1]),'global list order and stratum-local index')
    offsets.append(acc);acc+=w['states']
need(acc==56392,'fresh total state count')
cache={};records=[];contributions=collections.defaultdict(F)
for k,lam in zip(index,weight):
    row=system['rows'][k];need(row['row']==k,'comparison index')
    pos=row['position'];domain=int(data['domain'][pos]);wi=int(data['world_indices'][pos]);state=int(data['local_states'][pos]);gid=int(data['global_ids'][pos])
    legal=np.flatnonzero(data['masks'][pos]).astype(int).tolist();scores=data['BP4_q'][pos]
    old_action=max(legal,key=lambda a:float(scores[a]));target=int(data['desired_actions'][pos])
    need(row['winner']==target and row['competitor'] in legal,'original comparison label/mask')
    if domain==0:
        meta=old['worlds'][wi];tag=meta['key'];need(gid==meta['offset']+state,'design global state index')
        source_policy='design161_pi_star';branch=None;safe=None
    else:
        need(domain==1,'two domains only');meta=selector['worlds'][wi];tag=meta['world']
        need(gid==offsets[wi]+state,'fresh global state index')
        source_policy=meta['source_policy'];need(state in meta['union_closure'],'original prescribed root closure')
        rr={x['state']:x for x in meta['required_rows']}[state]
        need(rr['action']==target and rr['legal_mask']==sum(1<<a for a in legal),'saved selector exact state action/mask')
        branch=sq[tag]['branch'] if source_policy=='SQ' else None
        if tag in p['envelope_inputs']:
            if tag not in cache:cache[tag]=json.loads(gzip.decompress(read(p['envelope_inputs'][tag])))
            env=cache[tag];need(env['world']==tag and env['signature_sha256']==meta['signature_sha256'],'same physical world')
            s=env['states_complete'][state];need(s['state']==state and s['BP4_action']==old_action and s['legal_mask']==sum(1<<a for a in legal),'saved envelope identity')
            need(s['joint_safe_mask']==(s['safe_masks']['independent']&s['safe_masks']['learned']),'saved two-law intersection')
            need(s['joint_Q_safe_mask']==(s['joint_safe_mask']&s['Q_only_pointwise_mask']),'saved Q-only intersection')
            safe={'joint_safe_mask':s['joint_safe_mask'],'joint_safe_actions':actions(s['joint_safe_mask']),
              'joint_Q_safe_mask':s['joint_Q_safe_mask'],'joint_Q_safe_actions':actions(s['joint_Q_safe_mask']),
              'fixed_first_legal_terminal_winner':s['fixed_first_legal_winner'],
              'per_law_safe_masks':s['safe_masks'],'BP4_action_is_joint_Q_safe':bool(s['joint_Q_safe_mask']&(1<<old_action)),
              'required_action_is_joint_Q_safe':bool(s['joint_Q_safe_mask']&(1<<target)),
              'other_joint_Q_safe_actions':[a for a in actions(s['joint_Q_safe_mask']) if a!=target],
              'one_step_advantages_for_required_and_alternatives':{law:{str(a):s['one_step_advantages'][law][str(a)] for a in actions(s['joint_Q_safe_mask'])} for law in ('independent','learned')},
              'alternative_closure_viability_or_shared_Q_feasibility_not_evaluated':True}
        else:safe=None
    changed=old_action!=target;role='required_action_change' if changed else 'protected_original_action'
    c=frac(row['rhs_for_A_times_Q_minus_R']);contribution=lam*c
    contributions['domain:'+str(domain)]+=contribution;contributions['role:'+role]+=contribution
    records.append({'comparison_row':k,'combined_position':pos,'domain':'design161' if domain==0 else 'fresh128',
      'world':tag,'world_index':wi,'local_state':state,'domain_global_state':gid,'is_root':state==meta['root'],
      'policy_source':source_policy,'viability_construction_branch':branch,'role':role,
      'saved_BP4_action':old_action,'required_action':target,'competitor':row['competitor'],'legal_actions':legal,
      'exact_positive_multiplier':packed(lam),'exact_rhs':row['rhs_for_A_times_Q_minus_R'],
      'exact_contribution_to_B':packed(contribution),'saved_pair_scores_hex':{str(a):float(scores[a]).hex() for a in (target,row['competitor'])},
      'saved_safe_set_evidence':safe})
need(sum((frac(x['exact_contribution_to_B']) for x in records),F(0))==frac(certificate['weighted_required_rhs']),'same original B decomposition')
pair_counts=collections.Counter((x['required_action'],x['competitor']) for x in records)
need(set(pair_counts)=={(1,4),(1,5),(4,1),(5,1)},'actual action names: WAIT versus SUBMIT only')
summary={'schema':'closed2241-fixed-certificate-support-map.v1','action_enum':{'0':'STOP','1':'WAIT','2':'READ','3':'REPAIR','4':'SUBMIT_0','5':'SUBMIT_1'},
 'protocol_sha256':sha(raw),'certificate_sha256':p['inputs']['certificate']['sha256'],'mapped_support_rows':50,
 'distinct_states':len({(x['domain'],x['world'],x['local_state']) for x in records}),
 'domain_counts':dict(collections.Counter(x['domain'] for x in records)),
 'policy_source_counts':dict(collections.Counter(x['policy_source'] for x in records)),
 'role_counts':dict(collections.Counter(x['role'] for x in records)),
 'pair_counts':{str(k):v for k,v in pair_counts.items()},
 'changed_support_rows':[x for x in records if x['role']=='required_action_change'],
 'exact_B_contributions_by_group':{k:packed(v) for k,v in contributions.items()},
 'records':records,'read_saved_envelope_worlds':sorted(cache),
 'new_solver_Actor_head_native_DP_policy_or_weight_selection':0,
 'scope':'Mapping of this sufficient50-row contradiction witness, not a minimal infeasible core or proof any individual requested root alone is impossible. Saved local safe alternatives do not establish a closed policy or shared-Q realizability.',
 'CPU_seconds':time.process_time()-CPU,'wall_seconds':time.monotonic()-START}
blob=(json.dumps(summary,sort_keys=True,indent=2)+'\n').encode();(out/'SUPPORT_MAP.json').write_bytes(blob)
receipt={'source_sha256':p['source']['sha256'],'protocol_sha256':sha(raw),'result_sha256':sha(blob),'result_bytes':len(blob),
  'CPU_seconds':summary['CPU_seconds'],'wall_seconds':summary['wall_seconds'],'maxrss_KiB':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
  'new_solver_Actor_DP_weight_candidates':0,'data_fields_decoded':list(data),'hidden49_array_decoded_or_recomputed':False}
(out/'EXECUTION_RECEIPT.json').write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n')
print(json.dumps({'result':receipt,'domain_counts':summary['domain_counts'],'role_counts':summary['role_counts'],
 'changed_rows':[{k:x[k] for k in ('comparison_row','domain','world','local_state','policy_source','viability_construction_branch','saved_BP4_action','required_action')} for x in summary['changed_support_rows']]}),flush=True)
