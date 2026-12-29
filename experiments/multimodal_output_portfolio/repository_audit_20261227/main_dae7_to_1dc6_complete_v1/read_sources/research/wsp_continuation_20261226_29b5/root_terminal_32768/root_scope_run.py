"""Fixed-final-endpoint root-only study. No fitting or repeated entropy."""
from pathlib import Path
from fractions import Fraction as F
from collections import Counter
import argparse,gzip,hashlib,json,os,struct,sys,time,traceback
from root_scope_actor import Policies,Evaluation,LABELS,ROLES,THREAD_KEYS,need,wire,pin,read,put
from root_scope_core import (ConservativeMixture,MEAN_BET_FRACTIONS,TAIL_BET_FRACTIONS,
 MEAN_TARGET,TAIL_TARGET,COORDINATE_ALPHA,source_support_check)
N=32768;LAWS=('learned','independent');NAMESPACE='hepta-wsp-29b5/e6-public-price-root-terminal-v3'
IMPLEMENTATION=('root_scope_actor.py','root_scope_core.py','root_scope_run.py')

def verify_request(r):
 need(r['N']==N and r['namespace']==NAMESPACE,'FIXED_SAMPLE_DESIGN')
 need(r['cohorts']==['ood'] and r['labels']==list(LABELS) and r['laws']==list(LAWS),'FIXED_FAMILY')
 need(r['mean_bets']==list(map(str,MEAN_BET_FRACTIONS)) and r['tail_bets']==list(map(str,TAIL_BET_FRACTIONS)),'FIXED_MIXTURES')
 need(F(r['mean_target'])==MEAN_TARGET and F(r['tail_target'])==TAIL_TARGET and F(r['coordinate_alpha'])==COORDINATE_ALPHA,'FIXED_TARGETS_ALPHA')
 need(set(r['models'])==set(ROLES),'COMPLETE_MODEL_SET')
 need(r['coordinates']==10 and r['final_endpoint_only'] is True and r['pass_latching'] is False,'FIXED_END_ONLY')
 need(r['unique_output_F64_words']==50 and r['observation_byte_limit']==512*2**20,'COMPLETE_OUTPUT_AND_CAP')
 need(r['CPU_limit']==1800 and r['wall_limit']==3600 and r['flush_every']==256,'FIXED_RESOURCE_LIMITS')
 for n,ident in r['implementation'].items():need(pin(Path(__file__).with_name(n).read_bytes())==ident,'CURRENT_IMPLEMENTATION')
 need(set(r['implementation'])==set(IMPLEMENTATION),'IMPLEMENTATION_EXTENT')
 root=Path(r['source_root'])
 for n,ident in r['source_pins'].items():read(root/n,ident)
 assets=json.loads(read(root/'reference/original_ASSETS.json',r['source_pins']['reference/original_ASSETS.json']))
 for n,ident in assets['learned_sources'].items():read(root/'reference/assets/learned'/n,ident)
 read(root/'reference/assets/learned/generator.json',assets['generator'])
 for n,ident in assets['evaluation_sources'].items():read(Path(r['evaluation_root'])/n,ident)
 for label,item in r['models'].items():read(item['path'],item['identity'])
 read(r['fenv_contract']['path'],r['fenv_contract']['identity'])
 for key in ('mechanics','mechanics_request','statistics_qualification','budget','design','previous_error_design','execution_driver','integration_qualification'):
  item=r[key];read(item['path'],item['identity'])
 mech=json.loads(read(r['mechanics']['path'],r['mechanics']['identity']))
 old_request_raw=read(r['mechanics_request']['path'],r['mechanics_request']['identity']);old_request=json.loads(old_request_raw)
 need(mech['request']==pin(old_request_raw),'MECHANICS_REQUEST_IDENTITY')
 for key in ('source_root','source_pins','evaluation_root','models','model_contracts','fenv_contract'):
  need(wire(r[key])==wire(old_request[key]),'MECHANICS_DEPENDENCIES:'+key)
 integration=json.loads(read(r['integration_qualification']['path'],r['integration_qualification']['identity']))
 need(integration['passed'] and integration['implementation']==r['implementation'],'FROZEN_INTEGRATION_QUALIFICATION')
 need(mech['passed'] and mech['models']=={l:r['models'][l]['identity'] for l in ROLES},'SAME_MODEL_MECHANICS')
 need(mech['counts']['old_worlds_complete']==32 and mech['counts']['old_endpoint_exact_checks']==24 and mech['counts']['old_parent_words_different']==0,'OLD_POINT_WORD_QUALIFICATION')
 need(mech['implementation']=={n:r['implementation'][n] for n in ('root_scope_actor.py','root_scope_core.py')},'SAME_ACTOR_IMPLEMENTATION')
 stats=json.loads(read(r['statistics_qualification']['path'],r['statistics_qualification']['identity']))
 need(stats['completed'] and stats['total_checks']==6332 and stats['sources']['root_scope_core.py']==r['implementation']['root_scope_core.py'],'SAME_STATISTICS_QUALIFICATION')
 need(stats['mean_bet_menu']==r['mean_bets'] and stats['tail_bet_menu']==r['tail_bets'],'QUALIFIED_MENUS')
 previous=json.loads(read(r['previous_error_design']['path'],r['previous_error_design']['identity']))
 old=F(previous['error_ledger']['exact_total_upper']);need(F(r['total_error_upper'])==old+10*COORDINATE_ALPHA<F(1,20),'EXACT_ERROR_LEDGER')
 return mech

def prepare(request_path,output):
 raw=read(request_path);r=json.loads(raw);mech=verify_request(r)
 freeze={'schema':'hepta.root-scope.fixed-final-freeze.v3','candidate_frozen_unix_ns':time.time_ns(),
  'request':r,'request_identity':pin(raw),'numeric_profile':mech['numeric_profile'],
  'implementation':r['implementation'],'new_entropy_acquisitions':0,'new_worlds':0,
  'model_graph':'public first-price scope + original initial state + parent SUBMIT + candidate q4/q5 side',
  'not_the_old_unprotected_weight_only_policy':True,'prior_development_informed_design':True,
  'old_evaluation_asset_bytes_were_read_to_bind_identity':True}
 ident=put(output,wire(freeze));print(json.dumps({'prepared':True,'freeze':str(output),'identity':ident}),flush=True)

class Stats:
 def __init__(self):
  self.models={};self.sums=Counter();self.signs=Counter();self.count=0
  for law in LAWS:
   for label in LABELS:self.models[(law,label)]=ConservativeMixture(-2,2,MEAN_TARGET,bet_fractions=MEAN_BET_FRACTIONS)
   self.models[(law,'tail')]=ConservativeMixture(0,1,TAIL_TARGET,bet_fractions=TAIL_BET_FRACTIONS)
 def update(self,gains,tails):
  snapshots={k:(list(m.values),m.count) for k,m in self.models.items()}
  sums,signs=Counter(self.sums),Counter(self.signs)
  try:
   for law in LAWS:
    for label in LABELS:
     x=gains[law][label];self.models[law,label].update(x);sums[law,label]+=x
     signs[law,label,'positive' if x>0 else 'negative' if x<0 else 'zero']+=1
    self.models[law,'tail'].update(tails[law]);sums[law,'tail']+=tails[law]
  except BaseException:
   for k,(values,count) in snapshots.items():self.models[k].values,self.models[k].count=values,count
   raise
  self.sums,self.signs=sums,signs;self.count+=1
 def record(self,complete):
  need(not complete or self.count==N,'FULL_FINAL_SAMPLE_REQUIRED')
  coords=[{'law':law,'coordinate':label,**m.record(),'empirical_mean':str(self.sums[law,label]/self.count) if self.count else None} for (law,label),m in self.models.items()]
  quality=[]
  for label in LABELS:
   ok=complete and all(self.models[law,label].passed() and self.models[law,'tail'].passed() for law in LAWS)
   quality.append({'proposal':label,'conditional_model_quality_pass':bool(ok),'risk_rule':'shared population tail premise plus preserved stopping and fee',
    'cohort_non_degradation_and_pooled_strict_improvement':bool(ok),
    'OOD_improvement_lower':{'mean':str(MEAN_TARGET),'risk':'0','calls':'0','J':str(MEAN_TARGET)} if ok else None,
    'pooled_improvement_lower':{'mean':str(MEAN_TARGET/2),'risk':'0','calls':'0','J':str(MEAN_TARGET/2)} if ok else None,
    'IID_differences_exact':'0 by source support and policy identity',
    'empirical_OOD_mean':{law:str(self.sums[law,label]/self.count) if self.count else None for law in LAWS},
    'sign_counts':{law:{s:self.signs[law,label,s] for s in ('positive','negative','zero')} for law in LAWS}})
  return {'schema':'hepta.root-scope.fixed-final-statistics.v3','count':self.count,'complete':complete,'coordinates':coords,'quality':quality,
   'final_endpoint_only':True,'pass_latching':False,'family_alpha':'1/1000','family_size':10,
   'external_population_provenance_verified':False,'all_world_implementation_domain_proved':False,
   'model_and_sampling_premises_required':True,'auxiliary_compute_priced_in_original_J':False,'production_eligible':False}

class Writer:
 def __init__(self,path):
  self.path=Path(path);self.path.mkdir(exist_ok=False,parents=True);self.files={};self.observation_bytes=0;self.rows=[];self.chunk=0
 def json(self,name,obj):self.bytes(name,wire(obj))
 def bytes(self,name,b):self.files[name]=put(self.path/name,b)
 def add(self,obj):
  raw=wire(obj);self.observation_bytes+=len(raw);need(self.observation_bytes<=512*2**20,'UNCOMPRESSED_OBSERVATION_CAP')
  self.rows.append(raw)
 def flush(self):
  if self.rows:
   self.bytes(f'observations/{self.chunk:04d}.jsonl.gz',gzip.compress(b''.join(self.rows),mtime=0));self.rows=[];self.chunk+=1
 def finish(self):self.flush();put(self.path/'OUTPUT_MANIFEST.private.json',wire({'files':self.files,'uncompressed_observation_bytes':self.observation_bytes}))

class CountedRng:
 def __init__(self,rng):self.rng,self.calls=rng,0
 def choice(self,*args,**kwargs):self.calls+=1;return self.rng.choice(*args,**kwargs)

def run(freeze_path,receipt_path,outdir):
 start,wall=time.process_time(),time.monotonic();fr=read(freeze_path);f=json.loads(fr);r=f['request'];verify_request(r)
 receipt=json.loads(read(receipt_path));need(receipt['status']=='succeeded' and receipt['freeze']==pin(fr) and type(receipt['library_file_id']) is str,'PREFRESH_LIBRARY_PERSISTENCE')
 out=Writer(outdir);stats=Stats();counts=Counter();policies=ev=None;failure=None;seen=set()
 result={'schema':'hepta.root-scope.fresh-result.v3','completed':False,'freeze':pin(fr),'request':f['request_identity'],
  'models':{l:v['identity'] for l,v in r['models'].items()},'candidate_frozen_unix_ns':f['candidate_frozen_unix_ns'],
  'new_entropy_acquisitions':0,'old_raw_world_reads_during_run':0,'source_and_checkpoint_writes':0,
  'fixed_endpoint_only':True,'pass_latching':False,'new_training':0,'full_PMF_flows':0,
  'production_eligible':False,'external_population_provenance_verified':False}
 def budget():
  need(time.process_time()<=r['CPU_limit'] and time.monotonic()-wall<=r['wall_limit'],'WHOLE_STUDY_BUDGET')
 try:
  out.json('FROZEN_BINDING.private.json',f);out.json('PREFRESH_LIBRARY_RECEIPT.private.json',receipt)
  policies=Policies(r);need(wire(policies.profile)==wire(f['numeric_profile']),'FROZEN_NUMERIC_PROFILE')
  out.json('NUMERIC_PROFILE.private.json',policies.profile);out.json('ACTOR_IDENTITIES_BEFORE.private.json',policies.before)
  out.json('MODEL_GEOMETRY.private.json',policies.geometry);out.json('ACTOR_CAPSULE.public.json',policies.capsule)
  source_support_check(policies.interfaces.ctx.protocol)
  seal=wire({'stage':'candidates_frozen','selection_law':'learned','freeze':pin(fr),'models':result['models'],'new_entropy':0})
  out.bytes('CANDIDATES_BEFORE_EVALUATION.private.json',seal)
  started=time.time_ns();need(started>f['candidate_frozen_unix_ns'],'TRUE_CHRONOLOGY');result['holdout_started_unix_ns']=started
  out.json('HOLDOUT_STARTED.private.json',{'holdout_started_unix_ns':started,'freeze':pin(fr),'candidate_frozen_unix_ns':f['candidate_frozen_unix_ns']})
  ev=Evaluation(policies,seal);budget()
  out.json('ENTROPY_INTENT.private.json',{'bytes':16*N,'calls':1,'fixed_N':N,'namespace':NAMESPACE,
   'source':'os.urandom','randomness_is_external_assumption':True,'no_redraw':True,'duplicates_retained':True})
  counts['entropy_attempts']+=1;tape=os.urandom(16*N);counts['entropy_returns']+=1
  need(len(tape)==16*N,'COMPLETE_ENTROPY_TAPE');out.bytes('ENTROPY.private.bin',tape);result['new_entropy_acquisitions']=1
  entropy_pin=pin(tape);out.json('ENTROPY_RETAINED.private.json',entropy_pin);result['entropy_identity']=entropy_pin
  ctx=policies.interfaces.ctx;dom=ctx.protocol['ood_domain'];np=policies.np
  for index in range(N):
   budget();cpu0,wall0=time.process_time_ns(),time.monotonic_ns()
   seed=int.from_bytes(tape[16*index:16*(index+1)],'big');generator=np.random.default_rng(seed)
   need(type(generator.bit_generator) is np.random.PCG64,'ORIGINAL_PCG64');rng=CountedRng(generator)
   counts['generator_attempts']+=1
   public=policies.interfaces.draw({'namespace':NAMESPACE,'prior_distances':ctx.protocol['prior_distances']},ctx,dom,rng,'ood',index)
   counts['generator_returns']+=1;counts['rng_choices']+=rng.calls
   need(rng.calls==6 and public['id']==NAMESPACE+'/ood/'+str(index),'ONE_ORIGINAL_PROPOSAL')
   counts['generation_CPU_ns']+=time.process_time_ns()-cpu0;counts['generation_wall_ns']+=time.monotonic_ns()-wall0
   sig=hashlib.sha256(policies.interfaces.signature(public).encode()).hexdigest();duplicate=sig in seen;seen.add(sig)
   counts['duplicate_worlds_retained']+=int(duplicate)
   decision=policies.decide(public);need(decision['scope'] is True,'FROZEN_OOD_PUBLIC_SUPPORT')
   ps,gains,tails=ev.observe(public,decision);counts['root_submit_worlds']+=int(decision['parent_action'] in (4,5))
   row={'schema':'hepta.root-scope.actual-world.v3','index':index,'tape_block':index,'public':public,
    'signature_sha256':sig,'duplicate_retained':duplicate,'decision':decision,
    'endpoint_f64le_hex':{k:None if v is None else struct.pack('<d',float(v)).hex() for k,v in ps.items()},
    'gains':{law:{label:str(v) for label,v in gs.items()} for law,gs in gains.items()},'root_tail':{law:str(v) for law,v in tails.items()}}
   cpu0,wall0=time.process_time_ns(),time.monotonic_ns();out.add(row)
   counts['observation_serialization_CPU_ns']+=time.process_time_ns()-cpu0;counts['observation_serialization_wall_ns']+=time.monotonic_ns()-wall0
   cpu0,wall0=time.process_time_ns(),time.monotonic_ns();stats.update(gains,tails)
   counts['statistics_CPU_ns']+=time.process_time_ns()-cpu0;counts['statistics_wall_ns']+=time.monotonic_ns()-wall0
   counts['worlds_complete']+=1
   if (index+1)%256==0:
    cpu0,wall0=time.process_time_ns(),time.monotonic_ns();out.flush();policies.verify_unchanged()
    out.json(f'checkpoints/{index+1:05d}.private.json',{'worlds_complete':index+1,'statistics':stats.record(False),
     'counts':dict(counts),'Actor_counts':dict(policies.counts),'evaluation_counts':dict(ev.counts),'actual_unix_ns':time.time_ns()})
    counts['checkpoint_IO_and_fingerprint_CPU_ns']+=time.process_time_ns()-cpu0;counts['checkpoint_IO_and_fingerprint_wall_ns']+=time.monotonic_ns()-wall0
    if (index+1)%1024==0:print(json.dumps({'phase':'RUNNING','worlds_complete':index+1,'CPU_seconds':time.process_time()-start,'wall_seconds':time.monotonic()-wall}),flush=True)
  need(stats.count==N and counts['worlds_complete']==N and counts['rng_choices']==6*N,'COMPLETE_FIXED_SAMPLE')
  need(counts['entropy_attempts']==counts['entropy_returns']==1,'EXACTLY_ONE_ENTROPY_ACQUISITION')
  need(policies.counts['e6_predict_returns']==N and sum(policies.counts[l+'_predict_returns'] for l in LABELS)==4*counts['root_submit_worlds'],'EXPECTED_FULL_PREDICT_EXTENT')
  need(all(ev.counts[law+'_endpoint_returns']==counts['root_submit_worlds'] for law in LAWS),'EXACT_ENDPOINT_EXTENT')
  budget();result['completed']=True
 except BaseException as exc:
  failure={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()};result['failure']=failure
 finally:
  try:
   if policies is not None:
    out.json('ACTOR_IDENTITIES_AFTER.private.json',policies.verify_unchanged())
    for path,ident in policies.profile['binary_identities'].items():read(path,ident)
   verify_request(r);budget();result['all_bound_inputs_unchanged']=True
  except BaseException as exc:
   result['completed']=False;result['finalization_failure']={'type':type(exc).__name__,'message':str(exc)}
  result['new_entropy_acquisitions']=counts['entropy_returns']
  result.update(counts=dict(counts),Actor_counts={} if policies is None else dict(policies.counts),
   evaluation_counts={} if ev is None else dict(ev.counts),CPU_seconds=time.process_time()-start,
   process_CPU_observed_including_imports=time.process_time(),wall_seconds=time.monotonic()-wall,
   uncompressed_observation_bytes=out.observation_bytes)
  report=stats.record(result['completed']);out.json('STATISTICS.public.json',report)
  result['conditional_model_passes']=sum(q['conditional_model_quality_pass'] for q in report['quality'])
  result['declared_model_and_sampling_premises_required']=True
  result['outer_process_success_and_budget_receipt_required']=True
  result['all_world_implementation_domain_proved']=False
  if policies is not None:result['original_evaluation_matmul_audit']=dict(policies.interfaces.checked_audit)
  out.json('RESULT.public.json',result);out.finish()
 print(json.dumps({'phase':'COMPLETE','completed':result['completed'],'conditional_model_passes':result['conditional_model_passes'],
  'worlds':stats.count,'CPU_seconds':result['CPU_seconds'],'wall_seconds':result['wall_seconds'],'failure':failure}),flush=True)
 need(result['completed'],'FIXED_STUDY_FAILED')

def main():
 p=argparse.ArgumentParser();p.add_argument('--prepare');p.add_argument('--freeze');p.add_argument('--receipt');p.add_argument('--output',required=True);a=p.parse_args()
 need(bool(a.prepare)^bool(a.freeze),'ONE_MODE')
 if a.prepare:prepare(a.prepare,a.output)
 else:
  need(a.receipt is not None,'LIBRARY_RECEIPT_REQUIRED');run(a.freeze,a.receipt,a.output)
if __name__=='__main__':main()
