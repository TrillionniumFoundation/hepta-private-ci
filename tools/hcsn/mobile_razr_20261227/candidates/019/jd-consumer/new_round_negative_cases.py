"""Adversarial full-contract fixtures plus explicitly labelled validator boundaries."""
BASE_TRUE=build_new_round(True)
BASE_FALSE=build_new_round(False)

legacy=legacy_frame_chain();legacy_result=validate(legacy)
assert legacy_result['numeric_policy']['query_submission_and_fresh_read_verified']
assert legacy_result['numeric_policy']['unclaimed_home_discard_count']==1
assert legacy_result['numeric_policy']['unclaimed_home_retirement_count']==0
ok('complete legacy FRAME recovery still uses its original16s deadline')
for key,value in {'original_read_deadline_elapsed_ms':30000,'first_dispatch_started_elapsed_ms':0,
 'action_attempts':1,'consumed_attempts':1,'claim_stamp_seen':True}.items():
 f=copy.deepcopy(legacy);f['legacy_frame']['discard'][key]=value
 refuse('legacy original discard boundary preserved '+key,lambda f=f:validate(f))
f=copy.deepcopy(legacy);f['legacy_frame']['read']['original_read_deadline_elapsed_ms']=30000
refuse('legacy new read cannot replace old16s deadline',lambda:validate(f))

BASELINE=load('frozen018_consumer_control',DEPS/'ordinary_hcsn_jd_workflow.py')
BASELINE.configure(ORIGINAL)
baseline_control=BASELINE.validate(*(legacy[k] for k in ('data','state','identity','owner','terminal','control')))
for key in ('typed_decisions','accepted_inputs','verified_input_effects','unclaimed_home_discard_count',
 'home_recovery_reads','original_home_read_deadline_elapsed_ms','state_sha256','query_submission_and_fresh_read_verified'):
 assert baseline_control['numeric_policy'][key]==legacy_result['numeric_policy'][key],key
baseline_controls=[{'name':'frozen018 and candidate produce identical legacy FRAME evidence decisions','pass':True}]
try:BASELINE.validate(*(BASE_TRUE[k] for k in ('data','state','identity','owner','terminal','control')))
except ValueError as e:baseline_controls.append({'name':'frozen018 refuses new protocol rather than silently treating it as old recovery','pass':True,'refusal':str(e)})
else:raise AssertionError('frozen018 unexpectedly accepted new protocol')

for authentication in (False,True):
 f=retirement_at_model_budget_limit(authentication)
 refuse('retirement requires a remaining original model round auth='+str(authentication),
  lambda f=f:validate(f),'JD_NEW_HOME_ORIGINAL_MODEL_ROUND_AVAILABLE')

partial_positives=[]
for authentication in (False,True):
 for stage in ('retirement','read','numeric','selected','admitted','returned','effect'):
  f=stopped_new_round(stage,authentication);result=validate(f)
  p=result['numeric_policy']
  assert not p['query_submission_and_fresh_read_verified'] and result['independent_visible_products'] is None
  assert p['verified_input_effects']==int(authentication)
  assert p['state_sha256']==C.float_hash(([.625]+[.5]*63) if authentication else [.5]*64)
  assert result['producer_goal_verified'] is False and result['verified'] is False
  partial_positives.append({'authentication':authentication,'stage':stage,'numeric_policy':p})
  ok('partial new round retains only original committed state '+stage+' auth='+str(authentication))
for authentication in (False,True):
 f=stopped_new_round('read',authentication,True);result=validate(f)
 assert result['numeric_policy']['new_home_round_reads']==1
 assert not result['numeric_policy']['query_submission_and_fresh_read_verified']
 ok('one complete unready read terminates without another model round auth='+str(authentication))

def negative(name,mutate,code=None,authentication=True):
 f=copy.deepcopy(BASE_TRUE if authentication else BASE_FALSE);mutate(f)
 refuse(name,lambda:validate(f),code)

def event_cases(name,values):
 for key,value in values.items():
  negative('new '+name+' rejects '+key,
    lambda f,key=key,value=value:f['new_round'][name].__setitem__(key,value))

event_cases('retirement',{
 'retirement_id':'../escape','model_run_id':'0'*32,'numeric_proposal_sha256':'0'*64,
 'observation_id':'0'*32,'graph_sha256':'0'*64,'failed_observation_id':'0'*32,
 'failed_observation_sha256':'0'*64,'first_dispatch_started_elapsed_ms':0,
 'old_preparation_deadline_elapsed_ms':999999,'retired_elapsed_ms':30000,
 'original_work_deadline_elapsed_ms':30001,
 'typed_failure':'GENERAL_APP_ACTION_GENERAL_APP_AX_CONTINUITY_TARGET_REPLACED_OR_MISSING',
 'maximum_retirements':2,'old_pending_retired':False,'claim_stamp_seen':True,
 'live_gate_unchanged':False,'action_attempts':0,'consumed_attempts':0,
 'retired_proposal_action_attempts':1,'retired_proposal_consumed_attempts':1,
 'retired_proposal_dispatch_attempted':True,'typed_numeric_decisions':1,
 'actual_gpu_forward_calls':2,'model_rounds':1,'prior_verified_effect_role':'TYPE_QUERY',
 'prior_verified_effect_attempt_id':'00000000-0000-4000-8000-000000000099',
 'prior_verified_effect_observation_id':'0'*32,'prior_verified_effect_state_sha256':'0'*64,
 'numeric_state_sha256':'0'*64,'numeric_state_committed':True,'input_replayed':True,
 'old_proposal_deadline_extended':True,'dispatch_gate_replaced':True,
 'task_or_lease_replaced':True,'serialized_evidence_grants_authority':True})
event_cases('read',{
 'retirement_id':'00000000-0000-4000-8000-000000000099','retired_model_run_id':'0'*32,
 'observation_id':'0'*32,'graph_sha256':'0'*64,'sample':2,'home_ready':False,
 'original_work_deadline_elapsed_ms':30001,'numeric_state_sha256':'0'*64,
 'action_attempts':0,'consumed_attempts':0,'model_rounds':1,
 'numeric_state_committed':True,'input_replayed':True})
event_cases('selected',{
 'retirement_id':'00000000-0000-4000-8000-000000000099','retired_model_run_id':'0'*32,
 'model_run_id':'0'*32,'numeric_proposal_sha256':'0'*64,'observation_id':'0'*32,
 'graph_sha256':'0'*64,'model_rounds':2,'selection_deadline_elapsed_ms':30000,
 'original_work_deadline_elapsed_ms':30001,'numeric_state_sha256':'0'*64,
 'numeric_state_committed':True,'input_replayed':True,'old_proposal_deadline_extended':True})
event_cases('admitted',{
 'retirement_id':'00000000-0000-4000-8000-000000000099','retired_model_run_id':'0'*32,
 'model_run_id':'0'*32,'numeric_proposal_sha256':'0'*64,'observation_id':'0'*32,
 'graph_sha256':'0'*64,'preparation_started_elapsed_ms':0,'preparation_deadline_elapsed_ms':30001,
 'selection_deadline_elapsed_ms':30000,'original_work_deadline_elapsed_ms':30001,
 'numeric_state_committed':True,'input_replayed':True,'old_proposal_deadline_extended':True})

def events(f):return f['workflow']['events']
def remove_event(f,name):
 target=f['new_round'][name];events(f)[:]=[e for e in events(f) if e is not target]
def duplicate_event(f,name):
 target=f['new_round'][name];i=next(i for i,e in enumerate(events(f)) if e is target)
 events(f).insert(i+1,copy.deepcopy(target))
for name in ('retirement','read','selected','admitted'):
 negative('missing required '+name,lambda f,name=name:remove_event(f,name))
 negative('second '+name+' is never accepted',lambda f,name=name:duplicate_event(f,name))
def swap_admission(f):
 xs=events(f);a=xs.index(f['new_round']['selected']);b=xs.index(f['new_round']['admitted']);xs[a],xs[b]=xs[b],xs[a]
negative('admission cannot precede selection',swap_admission)
def add_legacy(f,kind):
 value=copy.deepcopy(f['new_round']['retirement']);value['kind']=kind
 events(f).insert(events(f).index(f['new_round']['read']),value)
for kind in ('unclaimed_home_frame_rejection_discarded','unclaimed_home_node_rejection_discarded','fresh_home_frame_read'):
 negative('new retirement cannot also enter legacy '+kind,lambda f,kind=kind:add_legacy(f,kind))

def reused_model(f):
 for e in f['new_round']['phase']['group']:e['model_run_id']=f['new_round']['retirement']['model_run_id']
negative('replacement cannot reuse retired model UUID',reused_model,'JD_NEW_HOME_NEW_MODEL_ORIGINAL_SELECTION_WINDOW')
def reused_observation(f,which):
 old=f['new_round'][which];f['new_round']['read'].update(observation_id=old['observation_id'],graph_sha256=old['graph_sha256'])
for which in ('old_source','failed'):
 negative('read cannot reuse '+which+' JSON as a fresh graph',lambda f,which=which:reused_observation(f,which))
def wrong_parent(f,mode):
 state=[.5]*64 if mode=='initial' else f['new_round']['old_group'][0]['next_state']
 for e in f['new_round']['phase']['group']:e['parent_state']=list(state)
negative('new numeric parent cannot reset to initial state',lambda f:wrong_parent(f,'initial'))
negative('discarded selected next state never becomes parent',lambda f:wrong_parent(f,'discarded'))
def duplicate_commit(f):
 e=next(e for e in events(f) if e['kind']=='verified_effect_numeric_commit')
 events(f).insert(events(f).index(e)+1,copy.deepcopy(e))
negative('verified effect cannot commit twice',duplicate_commit,'JD_ONLY_VERIFIED_FIELD_BRANCH_COMMITS')
def missing_commit_annotation(f):
 e=next(e for e in events(f) if e['kind']=='verified_effect_numeric_commit');e.pop('verified_effect_attempt_id')
negative('retirement requires the exact annotated verified prefix',missing_commit_annotation,'JD_NEW_HOME_VERIFIED_DISMISS_PREFIX')
def bad_commit_attempt(f):
 e=next(e for e in events(f) if e['kind']=='verified_effect_numeric_commit');e['verified_effect_attempt_id']='00000000-0000-4000-8000-000000000099'
negative('commit annotation cannot substitute attempt',bad_commit_attempt,'JD_VERIFIED_EFFECT_ATTEMPT_JOIN')
for key,value in {'model_rounds':4,'action_attempts':0,'max_model_rounds':4}.items():
 negative('original terminal budget/counters '+key,lambda f,key=key,value=value:f['terminal'].__setitem__(key,value))
for key,value in {'typed_numeric_decisions':4,'verified_input_effects':2,'numeric_branch_pending':False,'state_sha256':'0'*64}.items():
 negative('final workflow counters/state '+key,lambda f,key=key,value=value:f['workflow'].__setitem__(key,value))
for name in ('retirement','read','selected','admitted'):
 negative('bool is not an integer original deadline '+name,
   lambda f,name=name:f['new_round'][name].__setitem__('original_work_deadline_elapsed_ms',True))

def update_failed(f,mutate):
 ax=f['new_round']['failed'];mutate(ax)
 f['new_round']['retirement']['failed_observation_sha256']=record(ax)['sha256']
def same_target(f):
 old=f['new_round']['old_source'];failed=f['new_round']['failed'];failed['nodes']=copy.deepcopy(old['nodes'])
 # Keep a distinct graph digest to test the target-subtree predicate, rather
 # than failing merely because the two outer digests are identical.
 f['new_round']['retirement']['failed_observation_sha256']=record(failed)['sha256']
negative('unrelated graph digest cannot invent target state change',same_target,'JD_NEW_HOME_REAL_TARGET_STATE_CHANGE')
def no_graph_change(f):
 failed=f['new_round']['failed'];failed['graph_sha256']=f['new_round']['old_source']['graph_sha256']
 for key in ('ordinary_authentication_surface_restriction','read_only_authentication_restriction'):
  failed[key]['graph_sha256']=failed['graph_sha256']
 f['new_round']['retirement']['failed_observation_sha256']=record(failed)['sha256']
negative('original failed recheck must retain distinct graph SHA',no_graph_change,'JD_NEW_HOME_ORIGINAL_FAILED_READ_BYTES')
def after_old_deadline(f):
 failed=f['new_round']['failed'];end=f['new_round']['retirement']['old_preparation_deadline_elapsed_ms']
 failed['finished_elapsed_ms']=end;f['new_round']['retirement']['retired_elapsed_ms']=end+1
 f['new_round']['retirement']['failed_observation_sha256']=record(failed)['sha256']
negative('failed original prepared read cannot finish at old deadline',after_old_deadline,'JD_NEW_HOME_RETIREMENT_TIME')
negative('new capture cannot start before retirement',
 lambda f:f['new_round']['source'].__setitem__('started_elapsed_ms',f['new_round']['retirement']['retired_elapsed_ms']-1))
negative('new full read cannot finish at task deadline',
 lambda f:f['new_round']['source'].__setitem__('finished_elapsed_ms',30000))
negative('new dispatch admission cannot occur at selection expiry',
 lambda f:f['new_round']['admitted'].__setitem__('preparation_started_elapsed_ms',f['new_round']['selected']['selection_deadline_elapsed_ms']),
 'JD_NEW_HOME_ADMISSION_BEFORE_SELECTION_EXPIRY')
def bad_owned(f,key,value,which):
 ax=f['new_round'][which]
 for side in ('window_before','window_after'):ax[side][key]=value
 if which=='failed':f['new_round']['retirement']['failed_observation_sha256']=record(ax)['sha256']
for which in ('failed','source'):
 for key,value in {'display_id':0,'task_id':2101,'parent_task_id':2098,'user_id':11,
  'user_serial':8,'full_uid':1012346,'task_token_id':'00000000-0000-4000-8000-000000000099'}.items():
  negative('owned '+which+' must preserve '+key,lambda f,key=key,value=value,which=which:bad_owned(f,key,value,which))
for key,value in {'task_id':'f'*32,'owner_sha256':'0'*64,'authorization_sha256':'0'*64,
 'target_sha256':'0'*64,'generation':'00000000-0000-4000-8000-000000000099','display_id':0,
 'task_id_android':2101,'package':'other.app','complete':False,'physical_input_count':1}.items():
 negative('new complete read keeps original scope '+key,lambda f,key=key,value=value:f['new_round']['source'].__setitem__(key,value))

# The original final-input implementation remains active for the new attempt.
for key,value in {'graph_reads':2,'complete':False,'proof_renewed':True,'input_or_model_replayed':True,
 'freshness_ms':5000,'prepared_node_id':'n3','current_node_path':'0/9','read_deadline_elapsed_ms':0}.items():
 negative('new round still uses original final-input guard '+key,
   lambda f,key=key,value=value:f['new_round']['phase']['receipt']['final_input_read'].__setitem__(key,value))

def actual_return_boundary(f):
 nr=f['new_round'];phase=nr['phase'];pending=(phase['group'][0],phase['packet'],record(phase['packet'])['sha256'])
 r={'stage':'admitted','model':phase['group'][0]['model_run_id'],'proposal_sha256':pending[2],
  'admission_started':nr['admitted']['preparation_started_elapsed_ms'],
  'admission_deadline':nr['admitted']['preparation_deadline_elapsed_ms']}
 returned=(phase['source'],copy.deepcopy(phase['receipt']),record(phase['receipt'])['sha256'])
 return r,pending,returned
r,p,ret=actual_return_boundary(BASE_TRUE);M._home_new_round_returned(r,p,ret)
assert r['stage']=='returned';ok('actual new return boundary accepts original validated receipt')
for bad in ('expired','before-admission','second-return'):
 r,p,ret=actual_return_boundary(BASE_TRUE)
 if bad=='expired':
  ret[1]['final_input_read']['finished_elapsed_ms']=r['admission_deadline']
  ret[1]['finished_elapsed_ms']=r['admission_deadline']+1
 elif bad=='before-admission':ret[1]['final_input_read']['started_elapsed_ms']=r['admission_started']-1
 else:r['stage']='returned'
 refuse('actual new return boundary '+bad,lambda r=r,p=p,ret=ret:M._home_new_round_returned(r,p,ret))
# The same accepted new-round receipt is intentionally too late for the old
# proposal. This calls the real, unchanged legacy validator, not a clone.
old_limit={'replacement_selected':True,'ready':BASE_TRUE['new_round']['source'],
 'deadline':BASE_TRUE['new_round']['retirement']['old_preparation_deadline_elapsed_ms']}
refuse('legacy16s never accepts the successful later new-round receipt',
 lambda:M._home_return_deadline(old_limit,'OPEN_SEARCH',BASE_TRUE['new_round']['phase']['receipt']),
 'JD_HOME_ACCEPTED_INPUT_WITHIN_ORIGINAL_PREPARATION_DEADLINE')
