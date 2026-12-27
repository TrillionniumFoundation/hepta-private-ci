"""Independently check retained seven-arm PMFs and every local FOSD witness.
Read-only evidence arithmetic: no checkpoint loading, Actor calls, training or sampling.
"""
from pathlib import Path
from fractions import Fraction as F
from collections import Counter,defaultdict
import argparse,gzip,hashlib,json,math,struct,time
LABELS=('e6','direct','adam','gated_direct','gated_adam','fosd_direct','fosd_adam')
FOSD=('fosd_direct','fosd_adam')
LAWS=('learned','independent')
MODEL_HASHES={'e6':'da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d',
'direct':'1b557abbd3826a8e280da9d60c33cc42a731413f8c9fb244335344a61b33f3c7',
'adam':'a4179b70d98ea810404622f44bbd3e5a71aba0f20babbbdd59e320ef46ff9488'}
REVIEWED_RUNNER='d4f46d7a92046914b75450297499fff0b0358e089d489959cbcadc2c67e5ac2a'
REVIEWED_GUARD='8407021b6d309f10382894a167be1946144c96687e1632203a68c49619302e07'
NAMESPACE='hepta-wsp-29b5/e6-model-fosd-seven-arm-holdout-v1'
def need(ok,msg):
 if not ok:raise ValueError(msg)
def wire(x):return (json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False)+'\n').encode()
def ident(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def fword(s):
 word=int(s);need(0<=word<1<<64,'U64');v=struct.unpack('<d',struct.pack('<Q',word))[0]
 need(math.isfinite(v),'FINITE_BOUND_WORD');return F(v),word
def joint(rows):
 need(type(rows) is list and rows,'NONEMPTY_JOINT');d={}
 for x,n,p in rows:
  x,p=F(x),F(p);need(type(n) is int and 1<=n<=7 and p>0 and (x,n) not in d,'JOINT_ROW')
  need(-3<=x<=1,'JOINT_REWARD');d[x,n]=p
 need(sum(d.values(),F())==1,'JOINT_MASS');return d
def marginal(d):
 p=defaultdict(F)
 for (x,n),v in d.items():p[x]+=v
 return dict(p)
def moments(d):return sum((x*p for (x,n),p in d.items()),F()),sum((n*p for (x,n),p in d.items()),F())
def cdf_review(parent,child):
 p,c=marginal(parent),marginal(child);cp=cc=F();rows=[]
 for x in sorted(set(p)|set(c)):
  cp+=p.get(x,F());cc+=c.get(x,F());rows.append([str(x),str(cp),str(cc),str(cp-cc)])
 need(cp==cc==1,'CDF_COMPLETE')
 return min(F(r[3]) for r in rows),moments(child)[0]-moments(parent)[0],rows
def distribution(d):
 j=joint(d['joint']);p=marginal(j)
 expected={F(x):F(m) for x,m in d['payoff']}
 need(len(expected)==len(d['payoff']) and expected==p,'JOINT_MARGINAL')
 mean,calls=moments(j);need(mean==F(d['mean']) and calls==F(d['calls']),'MEAN_AND_CALLS_IDENTITY')
 return j
def argmax(raw,legal):
 sizes={'out4':32,'q6':48,'belief':8,'mass':264,'bank':72}
 need(set(raw)==set(sizes),'COMPLETE_PREDICTION_FIELDS')
 for name,size in sizes.items():
  part=bytes.fromhex(raw[name]);need(len(part)==size and all(math.isfinite(v) for v in struct.unpack('<'+str(size//8)+'d',part)),'PREDICTION_WORD_EXTENT_AND_FINITE')
 need(bytes.fromhex(raw['out4'])[:24]==bytes.fromhex(raw['q6'])[8:32],'DUPLICATE_Q_WORDS')
 b=bytes.fromhex(raw['q6']);need(len(b)==48 and len(set(legal))==len(legal) and legal,'Q6_LEGAL')
 q=struct.unpack('<6d',b);need(all(math.isfinite(v) for v in q),'FINITE_Q6')
 return max(legal,key=lambda i:(F(q[i]),-i))
def run(root):
 start,wall=time.process_time(),time.monotonic();counts=Counter();inputs=[]
 def read_json(name):
  p=root/name;b=p.read_bytes();inputs.append({'relative_path':name,**ident(b)});return json.loads(b)
 def read_lines(name):
  p=root/name;b=p.read_bytes();inputs.append({'relative_path':name,**ident(b)})
  text=gzip.decompress(b);need(len(text)<=64<<20,'BOUNDED_UNCOMPRESSED_EVIDENCE')
  return [json.loads(line) for line in text.splitlines() if line]
 result=read_json('RESULT.private.json');freeze=read_json('FROZEN_BINDING.private.json')
 need(result['passed'] and result['pairs']==512 and result['worlds']==1024,'COMPLETE_FIXED_RESULT')
 need(freeze['evaluator']['sha256']==REVIEWED_RUNNER,'REVIEWED_EVALUATOR')
 need(freeze['request']['fosd_guard_module']['identity']['sha256']==REVIEWED_GUARD,'REVIEWED_GUARD')
 need(freeze['request']['namespace']==NAMESPACE,'NAMESPACE')
 need(result['candidate_frozen_unix_ns']==freeze['candidate_frozen_unix_ns']<result['holdout_started_unix_ns'],'FREEZE_CHRONOLOGY')
 need(result['model_updates']==result['checkpoint_writes']==0 and result['all_bound_input_bytes_and_models_unchanged'],'UNCHANGED_MODELS')
 for k,v in MODEL_HASHES.items():need(result['models'][k]['sha256']==v,'MODEL_PIN')
 observed_extrema={a:{'root_min_mean_gain':None,'root_min_calls_improvement':None} for a in FOSD}
 for split in ('iid','ood'):
  for index in range(512):
   suffix=split+'/'+f'{index:04d}'+'.jsonl.gz'
   worlds=read_lines('worlds/'+suffix);need(len(worlds)==1,'ONE_WORLD_RECORD');world=worlds[0]
   need(world['schema']=='hepta.wsp.fosd-seven-arm-world-pmfs.v1' and world['split']==split and world['index']==index and world['pair_id']==index,'WORLD_IDENTITY')
   need(world['name']==NAMESPACE+'/'+split+'/'+str(index),'WORLD_NAMESPACE')
   need(world['models']==result['models'] and world['policies']==result['policies'],'WORLD_BOUND_MODELS')
   need(set(world['laws'])==set(LAWS),'TWO_LAWS')
   js={}
   for law in LAWS:
    need(set(world['laws'][law])==set(LABELS),'SEVEN_ARMS')
    for label in LABELS:
     js[law,label]=distribution(world['laws'][law][label]);counts['complete_joint_and_marginal_PMF_checks']+=1
   proofs={r['label']:r for r in world['own_law_root_proofs']}
   need(set(proofs)==set(FOSD),'TWO_ROOT_PROOFS')
   for label in FOSD:
    base,child=js['learned','e6'],js['learned',label];margin,gain,rows=cdf_review(base,child)
    bm,bn=moments(base);cm,cn=moments(child)
    need(margin>=0 and gain>=0 and bn>=cn,'OWN_ROOT_DOMINANCE')
    pr=proofs[label];need(pr['root_cdf_union_support']==rows and F(pr['root_cdf_margin_lower'])==margin and F(pr['root_mean_gain'])==gain and F(pr['root_call_reduction'])==bn-cn,'ROOT_WITNESS_EXACT')
    callrows=[]
    for n in range(1,8):
     bp=sum((p for (x,k),p in base.items() if k<=n),F());cp=sum((p for (x,k),p in child.items() if k<=n),F())
     need(cp>=bp,'ROOT_DECISION_CDF');callrows.append([n,str(bp),str(cp),str(cp-bp)])
    need(pr['call_cdf']==callrows and not pr['independent_law_guarantee'] and not pr['extra_guard_compute_in_original_N'],'ROOT_SCOPE')
    counts['root_FOSD_checks']+=1;counts['root_decision_CDF_thresholds']+=7
    for field,value in [('root_min_mean_gain',gain),('root_min_calls_improvement',bn-cn)]:
     old=observed_extrema[label][field]
     if old is None or value<old:observed_extrema[label][field]=value
    if gain>0:counts[label+'_positive_mean_worlds']+=1
    else:counts[label+'_zero_mean_worlds']+=1
   local=read_lines('local_fosd/'+suffix);aux=read_lines('auxiliary_Actor/'+suffix);actions=read_lines('actions/'+suffix)
   aux_by={};actions_by={}
   for a in aux:
    need(a['arm'] in FOSD and a['role'] in ('parent','candidate'),'AUX_ROLE')
    key=(a['arm'],a['role'],a['state_identity']['sha256']);need(key not in aux_by,'UNIQUE_CACHED_FORWARD')
    need(ident(wire(a['state']))==a['state_identity'],'AUX_STATE_IDENTITY')
    need(argmax(a['prediction_f64le_hex'],a['legal'])==a['action'],'AUX_ORIGINAL_ARGMAX')
    aux_by[key]=a;counts[a['arm']+'_'+a['role']+'_Actor_rows']+=1;counts[a['arm']+'_'+a['purpose']+'_Actor_rows']+=1
   for a in actions:
    if a['label'] not in FOSD:continue
    key=(a['label'],a['state']['sha256']);need(key not in actions_by,'UNIQUE_FOSD_ACTION');actions_by[key]=a
    need(argmax(a['prediction_f64le_hex'],a['legal'])==a['action'],'SELECTED_ORIGINAL_ARGMAX')
   seen=set()
   for r in local:
    label=r['label'];statepin=r['state_identity'];key=(label,statepin['sha256'])
    need(label in FOSD and key not in seen and key in actions_by,'UNIQUE_LOCAL_DECISION');seen.add(key)
    need(ident(wire(r['state']))==statepin and r['public']==ident(wire(world['public'])),'LOCAL_INPUT_IDENTITY')
    pa=r['parent_action'];ca=r['candidate_action'] if r['proposal_computed'] else pa
    parent=aux_by[label,'parent',statepin['sha256']];need(pa==parent['action'],'PARENT_FORWARD_WITNESS')
    if r['proposal_computed']:
     candidate=aux_by[label,'candidate',statepin['sha256']];need(ca==candidate['action'] and pa in (1,2,3),'CHILD_FORWARD_WITNESS')
    else:need(pa in (0,4,5),'PARENT_TERMINAL_SKIPS_PROPOSER')
    eligible=pa in (1,2,3) and ca in (0,4,5);need(r['eligible_direction']==eligible,'ELIGIBILITY')
    complete=r['local_proof_computed'];reason=r['local_proof_unavailable_reason']
    need(type(complete) is bool and (not complete or eligible) and (reason is None if complete or not eligible else type(reason) is str and bool(reason)),'PROOF_COMPLETENESS_OR_DECLARED_FAILURE')
    if eligible:counts[label+'_eligible_local_proofs']+=1
    margin,gain=F(r['exact_cdf_margin_lower']),F(r['exact_mean_gain'])
    if complete:
     pj=joint(r['parent_joint_relative_payoff_remaining_calls']);cj=joint(r['candidate_joint_relative_payoff_remaining_calls'])
     m,g,rows=cdf_review(pj,cj);need((m,g)==(margin,gain) and rows==r['cdf_union_support'],'LOCAL_FULL_CDF_WITNESS')
     need(all(n==1 for x,n in cj),'IMMEDIATE_TERMINAL_ONE_DECISION')
     counts['local_exact_conditional_PMF_pairs']+=1;counts['local_CDF_thresholds']+=len(rows)
     counts[label+'_complete_local_proofs']+=1
     if margin>=0 and gain>0:counts[label+'_exact_local_passes']+=1
     else:counts[label+'_exact_local_rejections']+=1
    else:
     if eligible:
      allowed={'LOCAL_RATIONAL_CAPACITY','UNIT_PAYOFF','COMPLETE_CDF_SUPPORT','OWN_POSTERIOR','OWN_OUTCOME_EXTENT','OWN_EDGE_F64','SOURCE_F64_ROW_MASS','EXACT_SOURCE_CHARGE_DIFFERENCE','EXACT_NORMALIZED_OWN_ROW','COMPLETE_CONDITIONAL_BASELINE_PMF','CONDITIONAL_SUPPORT_AND_REMAINING_CALLS'}
      need(reason in allowed,'ONLY_DECLARED_LOCAL_FAILURE');counts[label+'_local_unavailable_fallbacks']+=1
     need(margin==-1 and gain==-4 and r['parent_joint_relative_payoff_remaining_calls'] is None and r['candidate_joint_relative_payoff_remaining_calls'] is None and r['cdf_union_support'] is None,'NO_FALSE_PROOF_FOR_UNAVAILABLE_OR_INELIGIBLE')
    receipt=r['native'];cdf_low,cword=fword(receipt['cdf_lower_word']);mean_low,mword=fword(receipt['mean_lower_word'])
    need(cdf_low<=margin and mean_low<=gain,'CONSERVATIVE_NATIVE_BOUND_TRANSPORT')
    need(receipt['scope']==1 and receipt['native_kernel']==freeze['request']['fosd_kernel']['identity'],'NATIVE_SCOPE_AND_PIN')
    native_rule=(pa in (1,2,3) and ca in (0,4,5) and (cword&((1<<63)-1))<0x7ff0000000000000 and cword<=1<<63 and 0<mword<0x7ff0000000000000)
    selected=ca if native_rule else pa;accepted=selected!=pa
    need(receipt['selected_action']==r['selected_action']==selected and r['accepted_stop']==accepted,'NATIVE_ACTION_RULE')
    if accepted:need(eligible and complete and margin>=0 and gain>0,'NO_UNPROVED_ACCEPTANCE')
    expected_role=label.removeprefix('fosd_') if accepted else 'e6';raw=candidate if accepted else parent
    action=actions_by[key]
    need(r['selected_actor_role']==action['selected_actor_role']==expected_role and action['action']==selected,'CHOSEN_ROLE_AND_ACTION')
    need(action['prediction_f64le_hex']==raw['prediction_f64le_hex'],'FULL_PREDICTION_PROVENANCE')
    need(action['native_fosd']==receipt and action['legal']==raw['legal'],'CALLBACK_RECEIPT')
    need(r['own_law_only'] and not r['evaluation_law_received'] and r['common_past_exact_fee_canceled'],'LOCAL_PROOF_SCOPE')
    counts[label+'_local_decisions']+=1;counts[label+('_accepted' if accepted else '_fallback')]+=1
    counts['conservative_bound_word_checks']+=2;counts['full_prediction_provenance_checks']+=1
   need(set(actions_by)==seen,'ALL_FOSD_ACTIONS_HAVE_LOCAL_RECEIPT');counts['worlds_checked']+=1
 need(counts['worlds_checked']==1024 and counts['complete_joint_and_marginal_PMF_checks']==14336 and counts['root_FOSD_checks']==2048,'COMPLETE_REVIEW')
 run_counts=result['counts']
 for a in FOSD:
  for role in ('parent','candidate'):
   need(counts[a+'_'+role+'_Actor_rows']==run_counts[a+'_'+role+'_Actor_returns'],'ACTOR_COUNT_ACCOUNTING')
  for purpose in ('online_parent','online_candidate','conditional_baseline','verification_baseline'):
   need(counts[a+'_'+purpose+'_Actor_rows']==run_counts.get(a+'_'+purpose+'_Actor_returns',0),'ACTOR_PURPOSE_ACCOUNTING')
  need(counts[a+'_local_decisions']==run_counts[a+'_policy_decisions']==run_counts[a+'_native_FOSD_returns'],'LOCAL_DECISION_COUNT')
  need(counts[a+'_accepted']==run_counts[a+'_accepted_stops'] and counts[a+'_fallback']==run_counts[a+'_parent_fallbacks'],'STOP_FALLBACK_ACCOUNTING')
  need(counts[a+'_eligible_local_proofs']==run_counts[a+'_local_proof_attempts'],'LOCAL_PROOF_COUNT')
  need(counts[a+'_complete_local_proofs']==run_counts.get(a+'_local_proof_completions',0),'LOCAL_PROOF_COMPLETION_COUNT')
  need(counts[a+'_local_unavailable_fallbacks']==run_counts.get(a+'_local_proof_unavailable_fallbacks',0),'LOCAL_UNAVAILABLE_FALLBACK_COUNT')
  need(counts[a+'_exact_local_passes']==run_counts.get(a+'_exact_FOSD_and_strict_mean',0),'EXACT_LOCAL_PASS_COUNT')
  need(counts[a+'_exact_local_rejections']==run_counts.get(a+'_exact_dominance_rejections',0),'EXACT_LOCAL_REJECTION_COUNT')
 input_raw=wire(inputs)
 return {'schema':'hepta.wsp.independent-retained-fosd-evidence-review.v2','passed':True,
 'scope':'Exact retained-PMF, local-CDF, bound-word, action/complete-prediction provenance and counter accounting. No new model/native execution or proof of external-law fidelity.',
 'counts':dict(counts),'extrema':{a:{k:str(v) for k,v in d.items()} for a,d in observed_extrema.items()},
 'input_file_count':len(inputs),'input_identity_list_sha256':hashlib.sha256(input_raw).hexdigest(),
 'reviewed_guard_sha256':REVIEWED_GUARD,'reviewed_runner_sha256':REVIEWED_RUNNER,
 'new_model_calls':0,'new_native_calls':0,'new_worlds':0,'model_updates':0,'production_eligible':False,
 'CPU_seconds':time.process_time()-start,'wall_seconds':time.monotonic()-wall},inputs
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--input-manifest',type=Path,required=True);a=p.parse_args()
 result,inputs=run(a.root);result['review_script_sha256']=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
 a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n');a.input_manifest.write_text(json.dumps(inputs,indent=2,sort_keys=True)+'\n')
 print(json.dumps(result))

