"""Synthetic 019 chains derived from the pinned 018 complete-contract builder.
No original phone observations, raw UI, model execution, or input authority.
Functions are loaded in the explicit qualification namespace.
"""
TIME_FIELDS={
 'started_elapsed_ms','finished_elapsed_ms','began_elapsed_ms','completed_elapsed_ms',
 'request_deadline_elapsed_ms','original_deadline_elapsed_ms','original_observation_finished_elapsed_ms',
 'read_deadline_elapsed_ms','original_preparation_deadline_elapsed_ms','query_returned_elapsed_ms',
 'returned_elapsed_ms','ended_elapsed_ms'}

def shift_objects(values,delta,threshold=0):
 seen=set()
 def walk(value):
  if not isinstance(value,(dict,list)) or id(value) in seen:return
  seen.add(id(value))
  if isinstance(value,list):
   for item in value:walk(item)
  else:
   for key,item in value.items():
    if key in TIME_FIELDS and type(item) is int and item>=threshold:value[key]=item+delta
    else:walk(item)
 for value in values:walk(value)

def rehash_ax(ax):
 ax['graph_sha256']=C.sha(json.dumps(ax['nodes'],sort_keys=True,ensure_ascii=False))
 for name in ('ordinary_authentication_surface_restriction','read_only_authentication_restriction'):
  ax[name]['graph_sha256']=ax['graph_sha256']

def build_new_round(authentication=True):
 roles=('DISMISS_AUTHENTICATION','OPEN_SEARCH','TYPE_QUERY','SEARCH') if authentication else ('OPEN_SEARCH','TYPE_QUERY','SEARCH')
 f=build(roles);w=f['workflow'];open_index=int(authentication);p=f['phases'][open_index]
 source=p['source'];old=copy.deepcopy(source)
 old['observation_id']='90000000000000000000000000000001'
 next(n for n in old['nodes'] if n['id']=='n2')['bounds'][2]=500
 rehash_ax(old)
 if authentication:
  auth=f['phases'][0];auth['current']=old
  auth['effect'].update(observation_id=old['observation_id'],graph_sha256=old['graph_sha256'])
  for e in w['events']:
   if e.get('kind')=='verified_effect_numeric_commit' and e['role']=='DISMISS_AUTHENTICATION':
    e['observation_id']=old['observation_id']
 # Move only the new OPEN_SEARCH and later phases. Original auth evidence and
 # its existing deadlines are not rewritten into the new round's interval.
 targets=f['phases'][open_index:]+f['forwards'][open_index*2:]+[f['clean'],f['final']]
 shift_objects(targets,20000)
 source['started_elapsed_ms']=source['finished_elapsed_ms']-7206
 shift_objects(targets,7196,p['fresh']['finished_elapsed_ms'])
 assert p['fresh']['finished_elapsed_ms']-p['fresh']['started_elapsed_ms']==7206
 assert source['finished_elapsed_ms']-source['started_elapsed_ms']==7206
 for i,phase in enumerate(f['phases']):
  for e in phase['group']:
   e['features'][25]=C.f32((40-i)/40)
   e['features'][27]=0 if e['role']=='OBSERVE' else C.f32(1/40)
  if phase['role']!='SEARCH':
   for e in w['events']:
    if e.get('kind')=='verified_effect_numeric_commit' and e['model_run_id']==phase['group'][0]['model_run_id']:
     e['verified_effect_attempt_id']=phase['receipt']['attempt_id']
 selection=source['finished_elapsed_ms']+1500
 for e in p['group']:e['original_deadline_elapsed_ms']=selection
 for v in f['forwards'][open_index*2:open_index*2+2]:v['request_deadline_elapsed_ms']=selection
 for v in f['forwards']:
  for name,digest_key in (('features','input_sha256'),('state_before','state_before_sha256'),
    ('state_after','state_after_sha256'),('heads','heads_sha256')):
   v['numeric'][digest_key]=C.float_hash(v['numeric'][name])
 failed=copy.deepcopy(old);failed['observation_id']='90000000000000000000000000000002'
 next(n for n in failed['nodes'] if n['id']=='n2')['bounds'][2]=600
 failed.update(started_elapsed_ms=old['finished_elapsed_ms']+90,
   finished_elapsed_ms=old['finished_elapsed_ms']+90+7206)
 rehash_ax(failed);f['observations'] += [old,failed]
 old_mid='90000000000000000000000000000003';old_group=copy.deepcopy(p['group'])
 for e in old_group:e.update(model_run_id=old_mid,observation_id=old['observation_id'],
   graph_sha256=old['graph_sha256'],original_deadline_elapsed_ms=old['finished_elapsed_ms']+1500)
 old_packet=copy.deepcopy(p['packet']);old_packet.update(model_run_id=old_mid,observation_id=old['observation_id'],
   graph_sha256=old['graph_sha256'],numeric_candidates=old_group,selected_numeric_candidate=old_group[0])
 old_packet['typed_proposal']['observation_id']=old['observation_id']
 f['records']['hcsn-jd-proposal-'+old_mid+'.json']=old_packet
 old_forwards=copy.deepcopy(f['forwards'][open_index*2:open_index*2+2])
 for i,v in enumerate(old_forwards):
  v.update(began_elapsed_ms=old['finished_elapsed_ms']+10+i*10,
    completed_elapsed_ms=old['finished_elapsed_ms']+15+i*10,
    request_deadline_elapsed_ms=old['finished_elapsed_ms']+1500)
 f['forwards'][open_index*2:open_index*2]=old_forwards
 for i,v in enumerate(f['forwards'],1):v['sequence']=i
 decisions=open_index+1;actions=open_index;work=f['identity']['raw_journal']['expires_elapsed_ms']-30000
 retired_at=failed['finished_elapsed_ms']+20;old_start=old['finished_elapsed_ms']+50
 old_deadline=min(work,old_start+16000,old['started_elapsed_ms']+90000)
 rid='90000000-0000-4000-8000-000000000004';state_sha=C.float_hash([.5]*64)
 retirement={'kind':'unclaimed_home_proposal_retired_for_new_round','retirement_id':rid,
  'model_run_id':old_mid,'numeric_proposal_sha256':record(old_packet)['sha256'],
  'observation_id':old['observation_id'],'graph_sha256':old['graph_sha256'],
  'failed_observation_id':failed['observation_id'],'failed_observation_sha256':record(failed)['sha256'],
  'first_dispatch_started_elapsed_ms':old_start,'old_preparation_deadline_elapsed_ms':old_deadline,
  'retired_elapsed_ms':retired_at,'original_work_deadline_elapsed_ms':work,
  'typed_failure':'GENERAL_APP_ACTION_GENERAL_APP_AX_CONTINUITY_TARGET_STATE_CHANGED',
  'maximum_retirements':1,'old_pending_retired':True,'claim_stamp_seen':False,'live_gate_unchanged':True,
  'action_attempts':actions,'consumed_attempts':actions,'retired_proposal_action_attempts':0,
  'retired_proposal_consumed_attempts':0,'retired_proposal_dispatch_attempted':False,
  'typed_numeric_decisions':decisions,'actual_gpu_forward_calls':2*decisions,'model_rounds':decisions,
  'prior_verified_effect_role':'DISMISS_AUTHENTICATION' if authentication else None,
  'prior_verified_effect_attempt_id':f['phases'][0]['receipt']['attempt_id'] if authentication else None,
  'prior_verified_effect_observation_id':old['observation_id'] if authentication else None,
  'prior_verified_effect_state_sha256':state_sha if authentication else None,
  'numeric_state_sha256':state_sha,'numeric_state_committed':False,'input_replayed':False,
  'old_proposal_deadline_extended':False,'dispatch_gate_replaced':False,'task_or_lease_replaced':False,
  'serialized_evidence_grants_authority':False}
 read={'kind':'fresh_home_new_round_read','retirement_id':rid,'retired_model_run_id':old_mid,
  'observation_id':source['observation_id'],'graph_sha256':source['graph_sha256'],'sample':1,'home_ready':True,
  'original_work_deadline_elapsed_ms':work,'numeric_state_sha256':state_sha,'action_attempts':actions,
  'consumed_attempts':actions,'model_rounds':decisions,'numeric_state_committed':False,'input_replayed':False}
 selected={'kind':'new_home_round_proposal_selected','retirement_id':rid,'retired_model_run_id':old_mid,
  'model_run_id':p['group'][0]['model_run_id'],'numeric_proposal_sha256':record(p['packet'])['sha256'],
  'observation_id':source['observation_id'],'graph_sha256':source['graph_sha256'],
  'model_rounds':decisions+1,'selection_deadline_elapsed_ms':selection,
  'original_work_deadline_elapsed_ms':work,'numeric_state_sha256':state_sha,
  'numeric_state_committed':False,'input_replayed':False,'old_proposal_deadline_extended':False}
 admitted={k:selected[k] for k in ('retirement_id','retired_model_run_id','model_run_id',
  'numeric_proposal_sha256','observation_id','graph_sha256','selection_deadline_elapsed_ms',
  'original_work_deadline_elapsed_ms','numeric_state_committed','input_replayed','old_proposal_deadline_extended')}
 admission_start=source['finished_elapsed_ms']+40
 admitted.update(kind='new_home_round_dispatch_admitted',preparation_started_elapsed_ms=admission_start,
  preparation_deadline_elapsed_ms=min(work,admission_start+16000,source['started_elapsed_ms']+90000))
 index=next(i for i,e in enumerate(w['events']) if e is p['group'][0])
 w['events'][index:index]=old_group+[retirement,read]
 index=next(i for i,e in enumerate(w['events']) if e is p['returned'])
 w['events'][index:index]=[selected,admitted]
 w['actual_gpu_forward_calls']=len(f['forwards']);w['typed_numeric_decisions']=len(roles)+1
 f['terminal'].update(model_rounds=len(roles)+1,max_model_rounds=40)
 f['clean']['forward_count']=len(f['forwards'])
 f['new_round']={'retirement':retirement,'read':read,'selected':selected,'admitted':admitted,
  'old_source':old,'failed':failed,'old_packet':old_packet,'old_group':old_group,'source':source,
  'phase':p,'open_index':open_index,'old_forwards':old_forwards}
 vary_numeric_states(f)
 seal(f)
 assert source['finished_elapsed_ms']>old_deadline
 assert p['receipt']['finished_elapsed_ms']<admitted['preparation_deadline_elapsed_ms']
 return f

def vary_numeric_states(f):
 """Distinct chosen, discarded and OBSERVE states expose accidental commits."""
 nr=f['new_round'];w=f['workflow'];state=[.5]*64
 for phase in f['phases']:
  if phase['role']=='OPEN_SEARCH':
   for e in nr['old_group']:
    e['parent_state']=list(state);e['next_state']=list(state)
    e['next_state'][0]=.9375 if e['role']=='OPEN_SEARCH' else .3125
   sh=C.float_hash(state)
   for name in ('retirement','read','selected'):nr[name]['numeric_state_sha256']=sh
   if nr['retirement']['prior_verified_effect_role'] is not None:
    nr['retirement']['prior_verified_effect_state_sha256']=sh
  chosen=list(state);chosen[0]+=.125
  for e in phase['group']:
   e['parent_state']=list(state);e['next_state']=list(chosen if e['role']!='OBSERVE' else state)
   if e['role']=='OBSERVE':e['next_state'][1]=.25
  if phase['role']!='SEARCH':
   state=chosen
   for event in w['events']:
    if event.get('kind')=='verified_effect_numeric_commit' and event['model_run_id']==phase['group'][0]['model_run_id']:
     event['state_sha256']=C.float_hash(state)
 candidates=[e for e in w['events'] if e['kind']=='actual_hcsn_numeric_candidate']
 assert len(candidates)==len(f['forwards'])
 for e,v in zip(candidates,f['forwards']):
  n=v['numeric'];n.update(features=list(e['features']),state_before=list(e['parent_state']),
    state_after=list(e['next_state']),heads=list(e['heads']))
  for key,hsh in (('features','input_sha256'),('state_before','state_before_sha256'),
    ('state_after','state_after_sha256'),('heads','heads_sha256')):n[hsh]=C.float_hash(n[key])
 w['state_sha256']=C.float_hash(state)
 nr['retirement']['numeric_proposal_sha256']=record(nr['old_packet'])['sha256']
 nr['selected']['numeric_proposal_sha256']=record(nr['phase']['packet'])['sha256']
 nr['admitted']['numeric_proposal_sha256']=nr['selected']['numeric_proposal_sha256']

def stopped_new_round(stage,authentication=True,unready=False):
 f=build_new_round(authentication);nr=f['new_round'];w=f['workflow'];xs=w['events']
 if stage=='numeric':last=nr['phase']['group'][-1]
 elif stage=='returned':last=nr['phase']['returned']
 elif stage=='effect':last=nr['phase']['effect']
 else:last=nr[stage]
 w['events']=xs[:next(i for i,e in enumerate(xs) if e is last)+1]
 if unready:
  assert stage=='read'
  ax=nr['source'];ax['nodes']=[node(0,'0',None,0)];ax['jd_home_observed_roles']=None
  ax['click_nodes']=[];ax['editable_nodes']=[];ax['action_policy']={};rehash_ax(ax)
  nr['read'].update(home_ready=False,graph_sha256=ax['graph_sha256'])
 mids={e['model_run_id'] for e in w['events'] if e['kind']=='actual_hcsn_numeric_candidate'}
 returns=[e for e in w['events'] if e['kind']=='original_dispatch_returned']
 commits=[e for e in w['events'] if e['kind']=='verified_effect_numeric_commit']
 numeric=[e for e in w['events'] if e['kind']=='actual_hcsn_numeric_candidate']
 aids={e['attempt_id'] for e in returns}
 names={'hcsn-jd-proposal-'+mid+'.json' for mid in mids}
 names.update('attempt-'+aid+'.'+suffix+'.json' for aid in aids for suffix in ('claim','result'))
 f['records']={k:v for k,v in f['records'].items() if k in names}
 f['phases']=[p for p in f['phases'] if p['receipt']['attempt_id'] in aids]
 ids={e['observation_id'] for e in w['events'] if e.get('observation_id') is not None}
 ids.add(nr['failed']['observation_id'])
 for e in returns:ids.update((e['receipt']['observation_id'],e['receipt']['fresh_observation_id']))
 if stage=='retirement':latest=nr['failed']
 elif stage in ('returned','effect'):
  latest=nr['phase']['fresh'] if stage=='returned' else nr['phase']['current']
 else:latest=nr['source']
 ids.add(latest['observation_id']);f['observations']=[a for a in f['observations'] if a['observation_id'] in ids]
 f['forwards']=f['forwards'][:len(numeric)]
 state_hash=commits[-1]['state_sha256'] if commits else C.float_hash([.5]*64)
 w.update(status='failed',error='EXPLICIT_HOST_SYNTHETIC_STOP_'+stage,
  result_candidate=None,actual_gpu_forward_calls=len(numeric),typed_numeric_decisions=len(mids),
  verified_input_effects=len(commits),state_sha256=state_hash,
  numeric_branch_pending=stage not in ('retirement','read'))
 f['terminal'].update(model_rounds=len(mids),action_attempts=len(returns),last_observation_id=latest['observation_id'])
 f['clean'].update(forward_count=len(numeric),ended_elapsed_ms=latest['finished_elapsed_ms']+100)
 f['final']=latest
 seal(f)
 return f

def legacy_frame_chain():
 """A complete old FRAME recovery remains inside its original16s window."""
 f=build_new_round(False);nr=f['new_round'];w=f['workflow'];p=nr['phase']
 targets=f['phases']+f['forwards'][2:]+[f['clean'],f['final']]
 shift_objects(targets,-10000)
 nr['source']['started_elapsed_ms']=nr['source']['finished_elapsed_ms']-10
 shift_objects(targets,-7196,p['fresh']['finished_elapsed_ms'])
 old=nr['retirement']
 discard={'kind':'unclaimed_home_frame_rejection_discarded','model_run_id':old['model_run_id'],
  'numeric_proposal_sha256':old['numeric_proposal_sha256'],'observation_id':old['observation_id'],
  'graph_sha256':old['graph_sha256'],'failed_observation_id':old['failed_observation_id'],
  'failed_observation_sha256':old['failed_observation_sha256'],
  'first_dispatch_started_elapsed_ms':old['first_dispatch_started_elapsed_ms'],
  'original_read_deadline_elapsed_ms':old['old_preparation_deadline_elapsed_ms'],
  'typed_failure':'GENERAL_APP_FRAME_CHANGED_BEFORE_ACTION','maximum_recoveries':1,
  'claim_stamp_seen':False,'live_gate_unchanged':True,'action_attempts':0,'consumed_attempts':0,
  'numeric_state_sha256':old['numeric_state_sha256'],'numeric_state_committed':False,
  'input_replayed':False,'serialized_evidence_grants_authority':False}
 read={'kind':'fresh_home_frame_read','observation_id':nr['source']['observation_id'],
  'graph_sha256':nr['source']['graph_sha256'],'sample':1,'home_ready':True,'loading_only':False,
  'original_read_deadline_elapsed_ms':discard['original_read_deadline_elapsed_ms'],
  'numeric_state_committed':False,'input_replayed':False}
 new_events=[]
 for e in w['events']:
  if e is nr['retirement']:new_events.append(discard)
  elif e is nr['read']:new_events.append(read)
  elif e is nr['selected'] or e is nr['admitted']:continue
  else:new_events.append(e)
 w['events']=new_events;f['legacy_frame']={'discard':discard,'read':read,'phase':p}
 seal(f)
 assert nr['source']['started_elapsed_ms']>=nr['failed']['finished_elapsed_ms']
 assert p['receipt']['finished_elapsed_ms']<discard['original_read_deadline_elapsed_ms']
 return f

def retirement_at_model_budget_limit(authentication=True):
 """A complete synthetic prefix whose old decision exhausts the round budget.
 The producer must refuse retirement even though no replacement was selected.
 """
 f=stopped_new_round('retirement',authentication)
 budget=f['new_round']['retirement']['model_rounds']
 f['terminal']['max_model_rounds']=budget
 actions=0;numeric=[]
 for e in f['workflow']['events']:
  if e['kind']=='original_dispatch_returned':actions+=1
  elif e['kind']=='actual_hcsn_numeric_candidate':
   e['features'][25]=C.f32((budget-actions)/budget)
   e['features'][27]=0 if e['role']=='OBSERVE' else C.f32(1/budget)
   numeric.append(e)
 assert len(numeric)==len(f['forwards'])
 for e,v in zip(numeric,f['forwards']):
  v['numeric']['features']=list(e['features'])
  v['numeric']['input_sha256']=C.float_hash(e['features'])
 f['new_round']['retirement']['numeric_proposal_sha256']=record(f['new_round']['old_packet'])['sha256']
 seal(f)
 return f
