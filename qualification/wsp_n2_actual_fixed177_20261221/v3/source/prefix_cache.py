"""Explicit failed-run byte reuse. This never promotes the old run or calls a model/DP."""
from pathlib import Path,PurePosixPath
from fractions import Fraction as F
import gzip,json
from value_io import need,checked_file
from n3_binding import same,bind_numeric_profile

PREFIX_KEY='wsp4f65-n2-original-profile-actual-value177-20261221-v2'
PARTIAL_NAMES=('SAVED_BASELINE_PINS.json','candidate_FORWARD.f64le','candidate_H48.f64le',
 'FIXED_NONQ_WORD_COMPARISON.json','FULL_INPUT_IDENTITY.json','candidate_ACTIONS.u8',
 'ACTUAL_ACTION_BRIDGE.json','H48_IDENTITY.json','ACTION_CHANGES_FROM_SAVED_ENDPOINTS.json',
 'STRUCTURAL_DIAGNOSTIC.json','ORIGINAL_PATHS.json','candidate_independent_VALUES.json.gz',
 'candidate_independent_ALL_PAIRED_DELTAS.json.gz')
SEMANTIC_FIELDS=('Python_binary','numeric_dependency_pins','profile_fields_before_model_or_world',
 'candidate_inputs','retained_inputs','baseline_arms','binding_pin','old_execution_root','e6_execution_root',
 'prior177','original_full_group_archive','group_identity','value_contract','quality','support')

def planned_laws(ordinal):
 need(type(ordinal) is int and 154<=ordinal<177,'only fixed missing suffix')
 return ('learned',) if ordinal==154 else ('independent','learned')

def unique_pins(rows):
 need(type(rows) is list,'file pin list');out={}
 for r in rows:
  need(type(r) is dict and type(r.get('path')) is str,'file pin path')
  n=r['path'];q=PurePosixPath(n)
  need(not q.is_absolute() and '..' not in q.parts and '\\' not in n and str(q)==n and n not in out,'unique confined pin')
  need(type(r.get('bytes')) is int and r['bytes']>=0 and type(r.get('sha256')) is str
       and len(r['sha256'])==64 and all(c in '0123456789abcdef' for c in r['sha256']),'literal pin schema')
  out[n]=r
 return out

def metadata_admission(p,cases,parent,entry,worker,old_protocol):
 pins=p['prefix_inputs'];oldpin=pins['protocol']
 need(parent['scientific_key']==entry['scientific_key']==worker['scientific_key']==old_protocol['scientific_key']==PREFIX_KEY,'one original failed key')
 need(all(x['protocol']==oldpin for x in (parent,entry,worker)),'same full old protocol pin')
 need(all(old_protocol[k]==p[k] for k in SEMANTIC_FIELDS),'all candidate/support/value/profile semantics unchanged')
 need(parent['scientific_completed'] is False and worker['scientific_completed'] is False
      and entry['scientific_completed'] is False and parent['status']==worker['status']=='FAILED_OR_INCOMPLETE_DIAGNOSTIC','original failures stay failures')
 need(parent['work_accounting']=='unknown_partial_bounded_by_durable_intents_and_protocol'
      and parent['terminal_admission']['passed'] is False and parent['terminal_admission']['unknown_partial_work'] is True,'old unknown is not zero or complete')
 need(parent['terminal']['reaped'] is True and parent['terminal']['timed_out'] is True
      and type(parent['terminal']['exit_code']) is int and parent['terminal']['exit_code']==-15,'original parent TERM and reaping retained')
 need(parent['input_source_bytes_unchanged'] is True and entry['status']=='WORKER_RETURNED' and entry['worker_invoked'] is True,'original observed return and byte recheck')
 for d in (worker['counts'],entry['worker_counts'],parent['worker_counts']):
  need(type(d) is dict and all(type(v) is int and v>=0 for v in d.values()) and d==p['prefix_expected_counts'],'exact literal partial counters')
 need(worker['completed_worlds']==154 and type(worker['completed_worlds']) is int
      and worker['completed_cases']==[r['case_id'] for r in cases[:154]],'all and only complete old cases')
 need(worker['partial_streams']=={} and worker['denied_events']==[] and worker['errors'] and
      len(worker['errors'])==1 and worker['errors'][0]['message']=='whole worker wall stop','known original stop without incomplete streams')
 need(worker['active']=={'case_id':cases[154]['case_id'],'completed_rows':562,'ordinal':154,'phase':'new_candidate_exact_DP'},'exact partial boundary')
 end=parent['durable_prefix']['last_complete_event'];dp=parent['durable_prefix']['last_durable_operation_prefix']
 need(end['kind']=='TERMINAL' and end['completed_body'] is False and end['counts']==worker['counts'],'durable failed terminal')
 need(dp['kind']=='DP_COMPLETE' and dp['ordinal']==154 and dp['law']=='independent' and dp['states']==562 and dp['completed_passes']==309,'last complete DP only')
 a=unique_pins(parent['files_before_parent_result']);b=unique_pins(worker['fully_completed_artifacts'])
 need(len(a)==2488 and len(b)==2481,'full original inventories')
 for n,r in b.items():need('worker/'+n in a and same(a['worker/'+n],r),'worker-parent artifact join')
 for role,name in (('worker','worker/RESULT.json'),('entry','ENTRY_RESULT.json'),('profile','worker/NUMERIC_PROFILE_BEFORE.json'),('events','worker/EVENTS.jsonl')):
  need(name in a and same(a[name],pins[role]),'frozen prefix input '+role)
 need('worker/NUMERIC_PROFILE_AFTER.json' not in a,'missing old after snapshot remains explicit')
 prefix='cases/154_'+cases[154]['case_id']+'/'
 need({n[len(prefix):] for n in b if n.startswith(prefix)}==set(PARTIAL_NAMES),'exact partial outputs and no learned result')
 return a,b

class PrefixCache:
 def __init__(self,p,cases,bridge,current_profile,cost):
  self.p=p;self.cases=cases;self.cost=cost;self.root=Path(p['prefix_execution_root'])
  self.stats={'verified_files_before':0,'verified_files_after':0,'verified_bytes':0,'member_reads':0,'member_read_bytes':0}
  pins=p['prefix_inputs'];j={k:json.loads(checked_file(v)) for k,v in pins.items() if k in ('parent','entry','worker','protocol','profile')}
  self.parent,self.worker=j['parent'],j['worker'];self.old_profile=j['profile']
  self.all,self.records=metadata_admission(p,cases,j['parent'],j['entry'],j['worker'],j['protocol'])
  self.all['PARENT_RESULT.json']={'path':'PARENT_RESULT.json','bytes':pins['parent']['bytes'],'sha256':pins['parent']['sha256']}
  bind_numeric_profile(current_profile,self.old_profile)
  self.verify_all('before')
  self.verify_event_prefix()
  for i,rec in enumerate(cases[:155]):
   pre='cases/%03d_%s/'%(i,rec['case_id']);n=rec['states'];h=self.obj(pre+'H48_IDENTITY.json')
   need(h['case_id']==rec['case_id'] and h['ordinal']==i and h['states']==n and h['shape']==[n,48]
        and h['world_input']==rec['world'] and h['candidate']==p['candidate_inputs']['checkpoint']
        and h['same_tanh_return_object'] is True and h['additional_body_or_forward_calls']==0,'cached actual observation identity')
   for field,tail,size in (('H48','candidate_H48.f64le',384*n),('forward50','candidate_FORWARD.f64le',400*n),('actions','candidate_ACTIONS.u8',n)):
    need(h[field]['path']==pre+tail and same(h[field],self.records[pre+tail]) and h[field]['bytes']==size,'cached full observation pin')
   ident=self.obj(pre+'FULL_INPUT_IDENTITY.json');axis=bridge.axes[i]
   need(same(ident['new_H48'],h['H48']) and same(ident['original_H48'],axis['H48'])
        and ident['fixed_terminal_projection_sha256']==axis['projected_terminal_sha256'],'original full decision input identity retained')
   nonq=self.obj(pre+'FIXED_NONQ_WORD_COMPARISON.json')
   need(type(nonq['compared_words']) is int and nonq['compared_words']==47*n and type(nonq['different_words']) is int
        and nonq['different_words']==0 and nonq['differences']==[],'cached non-Q identity')
  cost['cached_actor_blocks_bound']=155;cost['cached_actor_rows_bound']=67240
  cost['cached_DP_passes_bound']=309;cost['cached_DP_updates_bound']=133918
 def verify_all(self,phase):
  for name,r in self.all.items():
   b=checked_file({'path':str(self.root/name),'bytes':r['bytes'],'sha256':r['sha256']})
   self.stats['verified_files_'+phase]+=1;self.stats['verified_bytes']+=len(b)
  need(self.stats['verified_files_'+phase]==2489,'complete original byte preservation')
 def read(self,name):
  need(name in self.records,'only fully completed cached member');r=self.records[name]
  b=checked_file({'path':str(self.root/'worker'/name),'bytes':r['bytes'],'sha256':r['sha256']})
  self.stats['member_reads']+=1;self.stats['member_read_bytes']+=len(b)
  need(self.stats['member_reads']<=4096 and self.stats['member_read_bytes']<=67108864,'bounded cached metadata reads')
  return b
 def obj(self,name):
  b=self.read(name);return json.loads(gzip.decompress(b) if name.endswith('.gz') else b)
 def verify_event_prefix(self):
  events=[json.loads(x) for x in self.read('EVENTS.jsonl').splitlines()]
  need(len(events)==3480 and events[-1]['kind']=='TERMINAL','complete event log original count')
  expected={(i,law) for i in range(154) for law in ('independent','learned')}|{(154,'independent')}
  for kind in ('DP_BEGIN','DP_COMPLETE'):
   rows=[(x['ordinal'],x['law']) for x in events if x['kind']==kind]
   need(len(rows)==309 and len(set(rows))==309 and set(rows)==expected,'exact cached DP operation set '+kind)
  for kind in ('ARGMAX_BEGIN','ARGMAX_COMPLETE'):
   need([x['ordinal'] for x in events if x['kind']==kind]==list(range(155)),'exact cached actual argmax set')
  need([x['ordinal'] for x in events if x['kind']=='CASE_COMPLETE']==list(range(154)),'exact cached complete cases')
 def restore_partial(self,out,rec):
  prefix='cases/154_'+rec['case_id']+'/'
  for tail in PARTIAL_NAMES:
   out.save(prefix+tail,self.read(prefix+tail));self.cost['cached_partial_files_copied']+=1
  obj=self.obj(prefix+'candidate_independent_ALL_PAIRED_DELTAS.json.gz')
  need(obj['case_id']==rec['case_id'] and obj['law']=='independent' and obj['root']==rec['root']
       and obj['delta_order']=='original state list','saved independent difference identity')
  paired=summarize_saved_deltas(obj['deltas'],rec['states'],rec['root'],self.cost)
  acts=list(self.read(prefix+'candidate_ACTIONS.u8'));self.cost['cached_partial_action_bytes_decoded']+=len(acts)
  return {'forward':out.records[prefix+'candidate_FORWARD.f64le'],'H48':out.records[prefix+'candidate_H48.f64le'],
   'actions_pin':out.records[prefix+'candidate_ACTIONS.u8'],'actions':acts,'paired':paired,
   'value_pin':out.records[prefix+'candidate_independent_VALUES.json.gz'],
   'changes':self.obj(prefix+'ACTION_CHANGES_FROM_SAVED_ENDPOINTS.json'),
   'structural':self.obj(prefix+'STRUCTURAL_DIAGNOSTIC.json'),'paths':self.obj(prefix+'ORIGINAL_PATHS.json')}
 def complete_summaries(self):
  reports=[];details=[]
  for i,rec in enumerate(self.cases[:154]):
   pre='cases/%03d_%s/'%(i,rec['case_id']);x=self.obj(pre+'CASE_SUMMARY.json');d=x['detail']
   need(d['ordinal']==i and d['case_id']==rec['case_id'] and d['states']==rec['states']
        and d['root']==rec['root'] and x['paired']['case_id']==rec['case_id'],'cached summary axes')
   need(set(x['paired']['paired'])=={'independent','learned'} and set(d['values'])=={'independent','learned'},'both completed laws')
   for field,tail in (('forward','candidate_FORWARD.f64le'),('H48','candidate_H48.f64le'),('actions','candidate_ACTIONS.u8')):
    need(d[field]['path']==pre+tail and same(d[field],self.records[pre+tail]),'cached summary artifact')
   for law in ('independent','learned'):
    name=pre+'candidate_'+law+'_VALUES.json.gz';need(d['values'][law]['path']==name and same(d['values'][law],self.records[name]),'cached summary law artifact')
   reports.append(x['paired']);details.append(d);self.cost['cached_complete_case_summaries']+=1
  return reports,details

def summarize_saved_deltas(deltas,n,root,cost):
 need(type(n) is int and n>0 and type(root) is int and 0<=root<n,'saved delta extent')
 need(type(deltas) is dict and set(deltas)=={'reference_r3','native_final','adam_final','shared_e6'},'same four saved endpoints')
 out={}
 for name,raw in deltas.items():
  need(type(raw) is list and len(raw)==n and all(type(x) is str for x in raw),'complete saved exact differences')
  ds=[F(x) for x in raw];cost['cached_partial_delta_fraction_parses']+=n
  out[name]={'states':n,'positive':sum(x>0 for x in ds),'zero':sum(x==0 for x in ds),'negative':sum(x<0 for x in ds),
   'minimum_exact':str(min(ds)),'maximum_exact':str(max(ds)),'root_delta_exact':str(ds[root]),
   'negative_state_indices':[i for i,x in enumerate(ds) if x<0]}
 return out
