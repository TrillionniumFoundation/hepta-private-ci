"""Read-only HCSN Notes receipt joins; no phone, input, network or cleanup authority.

The original controller provides byte-verified Notally business helpers. This
consumer verifies a distinct HCSN numeric origin and same-task independent NPU business records;
it never rewrites evidence into a retired language-model schema.
"""
import hashlib
import json
import math
import re
import struct

PROFILE = 'hepta-hcsn-razr-edit1-qnn237-htp-fp16-retire-drain-business'
PACKAGE = 'com.philkes.notallyx'
CHECKPOINT = 'cf801d92029d8d346abf6cd53b22356f80ce48cff913738292f02db0a2a1aced'
FEATURE_ABI = 'hepta.razr.hcsn.features32.v1'
ARCHITECTURE = 'hepta.razr.hcsn-renewal.v1'
RUNTIME = None  # Only the pinned numeric API installs the closed NPU schema.
WORKFLOW_SCHEMA = 'hepta.notally-write-workflow.v1'
PLAN_SCHEMA = 'hepta.notally-write-plan.v1'
CHILD_SCHEMA = 'hepta.notally-write-child.v1'
STEPS = (('click','create_note'),('type','title_value'),('type','body_value'),
         ('back','leave_created_editor'),('click','reopen_exact_title'))
ID = r'[0-9a-f]{32}'
UUID = r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}'
DIGEST = r'[0-9a-f]{64}'
MAX_FORWARDS = 64
MAX_FILES = 128
_original = None
_npu = None

def need(ok, why):
    if not ok: raise ValueError('HCSN_NOTE_PROOF_'+why)

def exact_id(value): return type(value) is str and re.fullmatch(ID,value) is not None
def digest(value): return type(value) is str and re.fullmatch(DIGEST,value) is not None
def integer(value): return type(value) is int
def sha(value): return hashlib.sha256(value.encode('utf-8','strict')).hexdigest()

def configure(original_notally_api, npu_numeric_api):
    global _original, _npu, RUNTIME
    need(npu_numeric_api is not None and npu_numeric_api.PROFILE == PROFILE, "PINNED_NPU_NUMERIC_API")
    _npu = npu_numeric_api
    RUNTIME = dict(_npu.NPU_RUNTIME)
    need(_original is None and original_notally_api is not None,'HELPERS_CONFIGURED_ONCE')
    for name in ('flat_proposal','original_literal_fields','hcsn_quoted_owner_literal_v1','require_record','same_json','same_scope',
                 'readback','validate_notally_edit','original_json_record'):
        helper=getattr(original_notally_api,name,None)
        need(callable(helper),'ORIGINAL_BUSINESS_HELPER_'+name)
        globals()[name]=helper
    _original=original_notally_api

def applies(terminal, state=None):
    if type(terminal) is not dict or terminal.get('model_profile')!=PROFILE:return False
    if state is not None and (type(state) is not dict or state.get('expected_profile')!=PROFILE
            or state.get('expected_compute')!='npu' or state.get('target_package')!=PACKAGE
            or state.get('target_user')!=10 or state.get('selection_mode')!='general'):
        return False
    work=terminal.get('notally_tool_workflow')
    return type(work) is dict and work.get('schema')==WORKFLOW_SCHEMA

def _scope(terminal, task):
    need(type(terminal) is dict and exact_id(task) and terminal.get('task_id')==task
         and terminal.get('model_profile')==PROFILE,'PATH_ORIGINAL_TASK')
    work=terminal.get('notally_tool_workflow');need(type(work) is dict and work.get('schema')==WORKFLOW_SCHEMA,'PATH_WORKFLOW')
    binding=work.get('binding');need(type(binding) is dict and binding.get('task_id')==task
         and binding.get('target_package')==PACKAGE and binding.get('target_user')==10
         and integer(binding.get('display_id')) and binding['display_id']>1
         and exact_id(work.get('workflow_id')) and exact_id(binding.get('parent_model_run_id'))
         and digest(binding.get('owner_sha256')),'PATH_OWNED_BINDING')
    cleanup=terminal.get('model_cleanup');need(type(cleanup) is dict and cleanup.get('task_id')==task
         and exact_id(cleanup.get('generation')) and cleanup['generation']!=task,'PATH_MODEL_GENERATION')
    return work,binding,cleanup

def paths_for(terminal, task):
    """Only task-relative business paths and the terminal's exact model generation."""
    work,binding,cleanup=_scope(terminal,task)
    base='files/general-app-v1/'+task+'/'
    mid,wid=binding['parent_model_run_id'],work['workflow_id']
    paths=[base+'notally-plan-'+wid+'.json',base+'notally-workflow-'+wid+'.json',
           base+'hcsn-note-macro-'+mid+'.json']
    need(exact_id(binding.get('request_observation_id')),'PATH_ORIGINAL_CONTEXT')
    paths.append(base+'observation-'+binding['request_observation_id']+'.json')
    children=work.get('children');need(type(children) is list and len(children)<=5,'PATH_CHILD_BOUND')
    seen=set()
    for i,record in enumerate(children,1):
        need(type(record) is dict and all(type(record.get(k)) is dict for k in ('child','source','returned_receipt')),'PATH_CHILD')
        child,source,receipt=record['child'],record['source'],record['returned_receipt']
        cid,oid,attempt=child.get('child_id'),source.get('observation_id'),receipt.get('attempt_id')
        need(exact_id(cid) and exact_id(oid) and type(attempt) is str and re.fullmatch(UUID,attempt)
             and attempt not in seen and child.get('child_index')==i and child.get('workflow_id')==wid
             and child.get('parent_model_run_id')==mid and receipt.get('task_id')==task,'PATH_CHILD_IDENTITY')
        seen.add(attempt)
        paths += [base+'notally-child-'+cid+'.claim.json',base+'observation-'+oid+'.json',base+'attempt-'+attempt+'.result.json']
        if child.get('action')=='type':
            need(i in (2,3) and child.get('semantic_role')=={2:'title_value',3:'body_value'}[i]
                 and receipt.get('tool_workflow')==child,'PATH_TYPED_EDIT')
            paths.append(base+'edit-rpc-'+attempt+'.json')
    for record in (work.get('final_observation'),{'observation_id':terminal.get('last_observation_id')}):
        if record is not None:
            need(type(record) is dict and exact_id(record.get('observation_id')),'PATH_FINAL_OBSERVATION')
            paths.append(base+'observation-'+record['observation_id']+'.json')
    policy=work.get('hcsn_policy');need(type(policy) is dict,'PATH_HCSN_POLICY')
    count=policy.get('actual_npu_forward_calls')
    need(integer(count) and 0<=count<=MAX_FORWARDS,'PATH_FORWARD_BOUND')
    gpu='files/hcsn-model-runs-v1/'+cleanup['generation']+'/'
    paths += [gpu+'READY.json',gpu+'NPU-BUSINESS-CLEANUP.json']
    npu=gpu+'npu-business/'
    paths += [npu+n for n in ('OPEN.json','OPEN.native.json','PROBE.json','PROBE.native.json','CLEANUP.json','CLEANUP.native.json')]
    for i in range(1,count+1):
        paths += [gpu+'FORWARD-%06d.json'%i,npu+'FORWARD-%06d.json'%i,npu+'FORWARD-%06d.native.json'%i]
    paths=list(dict.fromkeys(paths));need(len(paths)<=MAX_FILES,'PATH_TOTAL_BOUND');return paths

def bind_paths(terminal, state):
    need(applies(terminal,state) and state.get('start_attempted') is True,'BIND_STARTED_ORIGINAL_TASK')
    task=state.get('general_task_id');work,binding,cleanup=_scope(terminal,task)
    need(binding['owner_sha256']==state.get('instruction_sha256')
         and type(state.get('instruction')) is str and sha(state['instruction'])==binding['owner_sha256'],'BIND_ORIGINAL_OWNER')
    old=state.get('hcsn_npu_note_model_generation')
    need(old is None or old==cleanup['generation'],'MODEL_GENERATION_CANNOT_CHANGE')
    paths=paths_for(terminal,task)
    state['hcsn_npu_note_model_generation']=cleanup['generation'];state['hcsn_npu_note_evidence_paths']=paths
    return paths

def allowed_path(relative, state):
    if type(relative) is not str or type(state) is not dict:return False
    if (state.get('selection_mode')!='general' or state.get('expected_profile')!=PROFILE
            or state.get('expected_compute')!='npu' or state.get('start_attempted') is not True
            or state.get('target_package')!=PACKAGE or state.get('target_user')!=10):return False
    task=state.get('general_task_id');generation=state.get('hcsn_npu_note_model_generation');paths=state.get('hcsn_npu_note_evidence_paths')
    if not exact_id(task) or not exact_id(generation) or type(paths) is not list or len(paths)>MAX_FILES or relative not in paths:return False
    base='files/general-app-v1/'+task+'/'
    if relative.startswith(base):
        tail=relative[len(base):]
        return re.fullmatch(r'(?:notally-(?:plan|workflow)-'+ID+r'\.json|notally-child-'+ID+r'\.claim\.json|'
            r'observation-'+ID+r'\.json|attempt-'+UUID+r'\.result\.json|edit-rpc-'+UUID+r'\.json|hcsn-note-macro-'+ID+r'\.json)',tail) is not None
    gpu='files/hcsn-model-runs-v1/'+generation+'/'
    if relative.startswith(gpu):
        tail=relative[len(gpu):]
        if tail in ('READY.json','NPU-BUSINESS-CLEANUP.json'):return True
        if tail in tuple('npu-business/'+n for n in ('OPEN.json','OPEN.native.json','PROBE.json','PROBE.native.json','CLEANUP.json','CLEANUP.native.json')):return True
        m=re.fullmatch(r'(?:npu-business/)?FORWARD-([0-9]{6})(?:\.native)?\.json',tail)
        return m is not None and 1<=int(m.group(1))<=MAX_FORWARDS
    return False

def _vector(value, size, state=False):
    need(type(value) is list and len(value)==size,'NUMERIC_SHAPE')
    for v in value:
        need(type(v) in (int,float) and math.isfinite(v),'NUMERIC_FINITE')
        if state:need(0<=v<=1,'NUMERIC_INVARIANT')
        need(struct.unpack('<f',struct.pack('<f',v))[0]==v,'STORED_F32_VALUE')
    return value

def _float_hash(value):return hashlib.sha256(struct.pack('<'+'f'*len(value),*value)).hexdigest()

def _numeric(record):
    need(type(record) is dict,'NUMERIC_RECORD')
    fields=(('features',32,True,'input_sha256'),('state_before',64,True,'state_before_sha256'),
            ('state_after',64,True,'state_after_sha256'),('heads',28,False,'heads_sha256'))
    for key,size,bounded,digest_key in fields:
        values=_vector(record.get(key),size,bounded)
        need(record.get(digest_key)==_float_hash(values),'NUMERIC_HASH_'+key)
    need(record['features'][31]==1,'NUMERIC_BIAS_ONE')

def _finite_owner(owner, proposal):
    parsed = hcsn_quoted_owner_literal_v1(owner)
    need(parsed is not None
         and proposal == {'tool':'write_note','title':parsed['title'],'content':parsed['content']},
         'WHOLE_FINITE_OWNER_LITERAL_EQUALITY')

def _lease_hash(binding):
    fields=[binding['task_id'],binding['owner_sha256'],binding['generation'],str(binding['display_id'])]
    return sha('hepta.mobi047.display-binding.v1\n'+''.join(str(len(v))+':'+v+'\n' for v in fields))



def _exact_record(data,path,expected_sha=None):
    need(_original is not None,'ORIGINAL_HELPERS_REQUIRED')
    value,wire,_=_original.original_json_record(data,path)
    if expected_sha is not None:need(data['files'][path]['sha256']==expected_sha,'ORIGINAL_FILE_HASH')
    return value

def validate_hcsn_model(data,state,terminal,binding,plan,raw):
    task,mid=binding['task_id'],binding['parent_model_run_id']
    work,_,cleanup=_scope(terminal,task);policy=work.get('hcsn_policy')
    need(digest(cleanup.get('receipt_sha256')),'ORIGINAL_NPU_CLEANUP_HASH_REQUIRED')
    base='files/general-app-v1/'+task+'/';gpu='files/hcsn-model-runs-v1/'+cleanup['generation']+'/'
    need(plan.get('context_observation_used_as_model_input') is True
         and all(k not in plan for k in ('lfm_note_proposal','qwen_note_proposal','mobi_note_proposal','mini5_note_proposal')),
         'DISTINCT_HCSN_MODEL_ORIGIN')
    macro=_exact_record(data,base+'hcsn-note-macro-'+mid+'.json',binding['model_receipt_sha256'])
    expected={'schema':'hepta.hcsn-npu-business-note-proposal.v1','task_id':task,'owner_sha256':binding['owner_sha256'],
        'model_run_id':mid,'checkpoint_sha256':CHECKPOINT,'edit_epoch':1,'backend':_npu.BACKEND,
        'high_level_tool':'write_note','literal_parameters_from_complete_owner':True,
        'contains_controlled_save_and_leave_substep':True,'tool_internal_back_is_model_click':False,
        'raw_tool_proposal':raw,'raw_tool_proposal_sha256':sha(raw),'grants_input_authority':False,
        'external_model_used':False,'old_llm_used':False}
    need(all(type(macro.get(k)) is type(v) and macro[k]==v for k,v in expected.items())
         and same_json(plan.get('hcsn_note_proposal'),macro),'ORIGINAL_HCSN_MACRO_BYTES')
    policy_expected={'schema':'hepta.hcsn-npu-note-workflow-policy.v1','checkpoint_sha256':CHECKPOINT,'edit_epoch':1,
        'model_run_id':mid,'high_level_hcsn_tool':'write_note','phase_decisions':6,'actual_gpu_forward_calls':0,'actual_npu_forward_calls':12,
        'independently_verified_inputs':5,'terminal_goal_verified':True,'back_is_original_tool_internal_step':True,
        'back_encoded_as_clickable_node':False,'general_language_model_claimed':False,'external_model_used':False,'old_llm_used':False}
    need(type(policy) is dict and all(type(policy.get(k)) is type(v) and policy[k]==v for k,v in policy_expected.items()),'HCSN_POLICY_DOMAIN_AND_COUNTS')
    events=policy.get('events');need(type(events) is list and len(events)==18 and all(type(e) is dict for e in events),'HCSN_EVENT_COUNT')
    numeric=[e for e in events if e.get('kind')=='actual_hcsn_numeric_candidate']
    commits=[e for e in events if e.get('kind')=='independent_effect_readback']
    back=[e for e in events if e.get('kind')=='original_tool_internal_save_and_leave']
    need(len(numeric)==12 and len(commits)==5 and len(back)==1,'HCSN_DISTINCT_EVENT_KINDS')
    n='actual_hcsn_numeric_candidate';c='independent_effect_readback';b='original_tool_internal_save_and_leave'
    need([e['kind'] for e in events]==[n,n,n,n,c,n,n,c,n,n,c,b,c,n,n,c,n,n],
         'CHRONOLOGICAL_PROPOSAL_DISPATCH_EFFECT_ORDER')
    need(same_json(macro.get('actual_numeric_selection'),numeric[0]),'MACRO_REAL_SELECTED_NUMERIC_EVENT')
    need(_npu is not None,'PINNED_NPU_CORE_REQUIRED')
    roles={'ready':'READY.json','cleanup':'NPU-BUSINESS-CLEANUP.json',
        'open':'npu-business/OPEN.json','open_native':'npu-business/OPEN.native.json',
        'probe':'npu-business/PROBE.json','probe_native':'npu-business/PROBE.native.json',
        'session_cleanup':'npu-business/CLEANUP.json','native_cleanup':'npu-business/CLEANUP.native.json'}
    for i in range(1,13):
        roles['forward_%06d'%i]='FORWARD-%06d.json'%i
        roles['session_%06d'%i]='npu-business/FORWARD-%06d.json'%i
        roles['native_%06d'%i]='npu-business/FORWARD-%06d.native.json'%i
    records={role:_original.original_json_record(data,gpu+name)[1].encode('utf-8') for role,name in roles.items()}
    workflow_raw=_original.original_json_record(data,base+'notally-workflow-'+work['workflow_id']+'.json')[1].encode('utf-8')
    actions=[_original.original_json_record(data,base+'attempt-'+child['returned_receipt']['attempt_id']+'.result.json')[1].encode('utf-8') for child in work['children']]
    context=dict(binding=binding,worker_generation=cleanup['generation'],apk_sha256=state['apk_sha256'],
        display_lease_sha256=_lease_hash(binding),cleanup_sha256=cleanup['receipt_sha256'],
        workflow_raw=workflow_raw,action_raws=actions)
    native_chain=_npu.validate_records(records,context,policy,macro)
    ready=_exact_record(data,gpu+'READY.json')
    previous=ready['ready_elapsed_ms']
    for index,event in enumerate(numeric,1):
        value=_exact_record(data,gpu+'FORWARD-%06d.json'%index)
        need(value.get('stage')=='npu_business_forward_completed' and value.get('sequence')==index
             and value.get('state_committed_by_this_provider') is False,'NPU_FORWARDS_ORDER')
        n=value.get('numeric');_numeric(n)
        for k,p in (('features','features'),('state_before','parent_state'),('state_after','next_state'),('heads','heads')):
            need(same_json(n[k],event.get(p)),'NPU_POLICY_NUMERIC_JOIN_'+k)
        start,end=value.get('began_elapsed_ms'),value.get('completed_elapsed_ms')
        need(integer(start) and integer(end) and previous<=start<=end<value.get('request_deadline_elapsed_ms',-1)
             and value['request_deadline_elapsed_ms']==event.get('original_deadline_elapsed_ms')
             and value['request_deadline_elapsed_ms']<=binding['original_work_deadline'],'NPU_FORWARD_ORIGINAL_DEADLINE')
        previous=end
        need(event.get('task_id')==task and event.get('checkpoint_sha256')==CHECKPOINT and event.get('edit_epoch')==1
             and event.get('grants_input_authority') is False and event.get('same_parent_state_for_all_candidates') is True
             and integer(event.get('elapsed_nanos')) and event['elapsed_nanos']>0,'NUMERIC_EVENT_IDENTITY')
        oid=event.get('observation_id');need(exact_id(oid),'NUMERIC_ACTUAL_OBSERVATION_ID')
        observed=_exact_record(data,base+'observation-'+oid+'.json');same_scope(observed,binding,True)
        need(observed.get('observation_id')==oid and observed.get('graph_sha256')==event.get('graph_sha256')
             and integer(observed.get('finished_elapsed_ms')) and observed['finished_elapsed_ms']<=start
             and event['original_deadline_elapsed_ms']<=observed['finished_elapsed_ms']+1500,'NUMERIC_CURRENT_AX_JOIN')
        role=event.get('candidate_role');head={'OBSERVE':20,'CREATE':21,'TITLE':22,'BODY':22,'REOPEN':21,'FINISH':23}.get(role)
        need(head is not None and event.get('selected_head_index')==head and event.get('abstain_head_index')==27,'EXPLICIT_HEAD_MAPPING')
        f=n['features'];need(all(f[i]==v for i,v in {0:1,1:1,2:0,3:0,14:1,15:1,16:1,28:0,29:1,30:0,31:1}.items())
             and sum(f[4:8])==1 and sum(f[20:24])==1 and f[head]==1,'FEATURE_ABI_FACTS')
        if role in ('OBSERVE','FINISH'):need(event.get('node_id') is None and f[8:13]==[0]*5,'NO_FAKE_AX_NODE')
        else:
            nodes=observed.get('nodes');need(type(nodes) is list,'ACTUAL_AX_ROWS')
            actual=[v for v in nodes if type(v) is dict and v.get('id')==event.get('node_id')]
            need(len(actual)==1 and actual[0].get('visible') is True and actual[0].get('enabled') is True
                 and actual[0].get('password') is False,'ACTUAL_VISIBLE_NODE')
            need(f[8]==1 and f[9]==1 and f[12]==int(actual[0].get('scrollable') is True),'FEATURE_ACTUAL_NODE_FACTS')
            need(f[10 if role in ('TITLE','BODY') else 11]==1,'ACTUAL_TOOL_ACTION_FEATURE')
        score=struct.unpack('<f',struct.pack('<f',n['heads'][head]-n['heads'][27]))[0]
        need(type(event.get('score')) in (int,float) and score==event['score'],'ACTUAL_RAW_HEAD_SCORE')
    _validate_policy_transitions(data,base,binding,work,macro,policy,numeric,commits,back)
    need(cleanup.get('cleanup_known') is True and cleanup.get('receipt_valid') is True
         and cleanup.get('process_started') is False and cleanup.get('process_exit_observed') is False
         and cleanup.get('exit_code') is None,'NO_INVENTED_PROCESS_EXIT')
    return dict(native_chain,provider='ordinary-app-npu-business-native-and-independent-state-join',
        policy_decisions=6,tool_internal_back_count=1,numeric_state_commits_after_verified_effect=4,
        final_state_commit_after_goal=True,cpu_fallback=False,old_llm_used=False,
        general_language_model_claimed=False)

def _validate_policy_transitions(data,base,binding,work,macro,policy,numeric,commits,backs):
    expected_roles=['CREATE','CREATE','TITLE','BODY','REOPEN','FINISH']
    state=[.5]*64;chosen=[]
    for group,role in enumerate(expected_roles):
        target,observe=numeric[group*2:group*2+2]
        need(target.get('candidate_role')==role and observe.get('candidate_role')=='OBSERVE'
             and target.get('selected') is True and 'selected' not in observe
             and target['observation_id']==observe['observation_id'] and target['graph_sha256']==observe['graph_sha256']
             and target['parent_state']==observe['parent_state']==state,'SAME_PARENT_BRANCH_AND_ROLE_SEQUENCE')
        margin=struct.unpack('<f',struct.pack('<f',target['score']-observe['score']))[0]
        need(target['score']>=.5 and margin>=struct.unpack('<f',struct.pack('<f',.1))[0]
             and target.get('margin')==margin and target.get('minimum_score')==.5
             and target.get('minimum_margin')==struct.unpack('<f',struct.pack('<f',.1))[0],'ACTUAL_SELECTED_MARGIN')
        chosen.append(target)
        if group:state=target['next_state']
        if group==0:need(target['observation_id']==binding['request_observation_id'],'MACRO_ORIGINAL_CONTEXT_NO_COMMIT')
    children=work['children'];need(len(children)==5,'POLICY_FIVE_ORIGINAL_CHILDREN')
    selected_by_child={1:chosen[1],2:chosen[2],3:chosen[3],5:chosen[4]}
    cumulative=[.5]*64
    for i,(commit,record) in enumerate(zip(commits,children),1):
        child=record['child'];selected=selected_by_child.get(i)
        need(commit.get('child_id')==child['child_id'] and commit.get('child_index')==i and commit.get('verified') is True
             and commit.get('accepted_dispatch_sha256')==record['returned_receipt_sha256']
             and commit.get('numeric_state_committed') is (i!=4),'EFFECT_COMMIT_ORIGINAL_CHILD')
        if selected:
            need(selected['node_id']==child['node_id'] and selected['observation_id']==child['source_observation_id'],'SELECTED_REAL_TYPED_CHILD')
            cumulative=selected['next_state']
        actual=commit.get('actual_observation');need(type(actual) is dict and exact_id(actual.get('observation_id')),'FRESH_EFFECT_OBSERVATION')
        observed=_exact_record(data,base+'observation-'+actual['observation_id']+'.json');same_scope(observed,binding,True)
        need(observed.get('graph_sha256')==actual.get('graph_sha256')
             and observed.get('started_elapsed_ms')==actual.get('started_elapsed_ms')
             and observed.get('finished_elapsed_ms')==actual.get('completed_elapsed_ms')
             and observed['started_elapsed_ms']>=record['returned_receipt'].get('finished_elapsed_ms',float('inf'))
             and actual['observation_id']!=child['source_observation_id']
             and commit.get('state_sha256')==_float_hash(cumulative),'STATE_ONLY_AFTER_REAL_EFFECT_READBACK')
    back=backs[0];need(back.get('child_id')==children[3]['child']['child_id']
         and back.get('observation_id')==children[3]['source']['observation_id']
         and back.get('hcsn_separate_action_issued') is False and back.get('fake_clickable_node') is False
         and back.get('parent_hcsn_tool')=='write_note' and back.get('original_dispatch_required') is True,'BACK_STAYS_ORIGINAL_TOOL_STEP')
    need(chosen[-1]['observation_id']==work['final_observation']['observation_id']
         and policy.get('state_sha256')==_float_hash(chosen[-1]['next_state']),'FINISH_AFTER_ORIGINAL_GOAL')

def validate(data, state, identity, owner, terminal, control):
    """Return true completion evidence, or raise. Never change original control cleanup."""
    need(type(terminal.get('grounding_rejections',[])) is list and terminal.get('grounding_rejections',[])==[], 'NOTALLY_NO_GROUNDING_REJECTION_IN_TYPED_BRANCH')
    need(terminal.get('tool_workflow_complete') is True
         and terminal.get('model_reported_complete') is False
         and terminal.get('goal_verified') is True and terminal.get('cleanup_known') is True
         and terminal.get('error') is None and terminal.get('external_model_used') is False
         and terminal.get('physical_input_count') == 0
         and terminal.get('model_rounds') == 1 and terminal.get('action_attempts') == 5,
         'PARENT_TERMINAL')
    need(_original is not None and applies(terminal,state),'ORIGINAL_HCSN_CONSUMER_SCOPE')
    profile=PROFILE;compute='npu'
    need(control.get('cleanup_known') is True and control.get('active') is False
         and control.get('target_verified') is True,'ORIGINAL_CONTROLLER_SCOPE')
    need(data.get('runtime')==RUNTIME,'EXACT_HCSN_RUNTIME')
    task = state.get('general_task_id')
    work = terminal.get('notally_tool_workflow')
    need(type(work) is dict and work.get('schema') == WORKFLOW_SCHEMA, 'WORKFLOW')
    binding = work.get('binding')
    need(type(binding) is dict and exact_id(work.get('workflow_id')), 'BINDING')
    target = identity['target']; journal = identity['raw_journal']
    expected = {'task_id':task,'generation':identity['generation'],
        'owner_sha256':state['instruction_sha256'],'target_sha256':target['wire_bytes_sha256'],
        'authorization_sha256':journal['authorization_sha256'],'owner_uid':10481,'target_user':10,
        'target_uid':target['uid'],'target_package':PACKAGE,'display_id':identity['display_id'],
        'runtime_generation':terminal['runtime_generation'],'runtime_config_sha256':owner['runtime_config_sha256'],
        'original_work_deadline':journal['expires_elapsed_ms']-30000,
        'serialized_binding_grants_authority':False}
    need(target.get('package') == PACKAGE and target.get('user') == 10
         and integer(binding.get('display_id')) and binding['display_id'] > 1
         and all(binding.get(k) == v and type(binding.get(k)) is type(v) for k,v in expected.items()),
         'ORIGINAL_BOUND_IDENTITIES')
    need(owner.get('owner') == state['instruction'] and sha(state['instruction']) == state['instruction_sha256']
         and owner.get('model_profile') == profile and owner.get('compute') == compute
         and owner.get('runtime_generation') == binding['runtime_generation']
         and state['start_settings']['files']['runtime']['sha256'] == binding['runtime_config_sha256']
         and exact_id(binding.get('parent_model_run_id')) and exact_id(binding.get('request_observation_id'))
         and digest(binding.get('model_receipt_sha256')), 'ORIGINAL_OWNER_RUNTIME_MODEL')
    need(work.get('actor_kind') == 'tool_workflow' and work.get('model_decisions') == 1
         and work.get('child_dispatch_calls') == 5 and work.get('accepted_child_inputs') == 5
         and work.get('maximum_inputs') == 5 and work.get('goal_verified') is True
         and work.get('model_reported_complete') is False and work.get('cleanup_known') is False
         and work.get('cleanup_claimed') is False and work.get('automatic_retry') is False
         and work.get('physical_input_count') == 0 and work.get('external_model_used') is False
         and work.get('failure_code') is None and work.get('terminal_record_grants_authority') is False,
         'WORKFLOW_RESULT')
    began, deadline = work.get('began_elapsed_ms'), work.get('deadline_elapsed_ms')
    need(integer(began) and integer(deadline) and 0 <= began < deadline
         and deadline == min(binding['original_work_deadline'],began+120000), 'ORIGINAL_DEADLINE')
    taskbase = 'files/general-app-v1/'+task+'/'
    wid, mid = work['workflow_id'], binding['parent_model_run_id']
    stored = require_record(data,taskbase+'notally-workflow-'+wid+'.json')
    need(stored == work, 'WORKFLOW_RECORD_CHANGED')
    plan = require_record(data,taskbase+'notally-plan-'+wid+'.json')
    need(plan.get('schema') == 'hepta.notally-model-proposal-binding.v1' and plan.get('binding') == binding
         and plan.get('workflow_id') == wid and plan.get('model_run_id') == mid
         and plan.get('model_receipt_sha256') == binding['model_receipt_sha256']
         and plan.get('model_decisions') == 1 and plan.get('child_actor_kind') == 'tool_workflow'
         and plan.get('proposal_is_business_success') is False and plan.get('serialized_record_grants_authority') is False
         and plan.get('external_model_used') is False and plan.get('physical_input_count') == 0, 'PLAN_RECORD')
    raw = plan.get('raw_model_output'); proposal = flat_proposal(raw)
    field_sources = None
    _finite_owner(state['instruction'],proposal)
    original_literal_fields(state['instruction'],proposal,field_sources)
    need(plan.get('raw_model_output_sha256') == sha(raw), 'MODEL_RAW_HASH')
    pe = work.get('plan')
    need(pe == plan.get('proposal') and type(pe) is dict and pe.get('schema') == PLAN_SCHEMA
         and pe.get('tool') == 'write_note' and pe.get('raw_proposal_sha256') == sha(raw)
         and pe.get('title_sha256') == sha(proposal['title']) and pe.get('content_sha256') == sha(proposal['content'])
         and pe.get('title_utf8_bytes') == len(proposal['title'].encode())
         and pe.get('content_utf8_bytes') == len(proposal['content'].encode())
         and pe.get('model_values_grant_authority') is False, 'PLAN_VALUES')
    model_source = validate_hcsn_model(data,state,terminal,binding,plan,raw)
    steps = terminal.get('steps')
    need(type(steps) is list and len(steps) == 1 and type(steps[0]) is dict
         and steps[0].get('actor_kind') == 'tool_workflow' and steps[0].get('model_issued') is False
         and steps[0].get('workflow') == work, 'ONE_MODEL_PLAN_WORKFLOW_AGGREGATE')
    children = work.get('children')
    need(type(children) is list and len(children) == 5, 'FIVE_CHILDREN')
    childids, observations, attempts = set(),set(),set()
    edit_commits = []
    previous = began
    for index,(record,(action,role)) in enumerate(zip(children,STEPS),1):
        child, source, receipt = record['child'],record['source'],record['returned_receipt']
        need(child.get('schema') == CHILD_SCHEMA and child.get('workflow_id') == wid
             and child.get('child_index') == index and child.get('actor_kind') == 'tool_workflow'
             and child.get('model_issued') is False and child.get('parent_model_run_id') == mid
             and child.get('proposal_sha256') == sha(raw) and child.get('semantic_role') == role
             and child.get('action') == action and child.get('original_workflow_deadline') == deadline
             and child.get('replay_allowed') is False and child.get('serialized_record_grants_authority') is False,
             'CHILD_LINEAGE_'+str(index))
        cid, oid, attempt = child.get('child_id'),source.get('observation_id'),receipt.get('attempt_id')
        need(exact_id(cid) and cid not in childids and exact_id(oid) and oid not in observations
             and child.get('source_observation_id') == oid and type(attempt) is str
             and re.fullmatch(UUID,attempt) and attempt not in attempts, 'UNIQUE_CHILD')
        childids.add(cid);observations.add(oid);attempts.add(attempt)
        start,end=source.get('started_elapsed_ms'),source.get('completed_elapsed_ms')
        need(integer(start) and integer(end) and previous <= start <= end < deadline, 'CHILD_CAPTURE_ORDER')
        previous=end
        claim = require_record(data,taskbase+'notally-child-'+cid+'.claim.json')
        need(claim.get('schema') == 'hepta.notally-workflow-child-claim.v1' and claim.get('binding') == binding
             and claim.get('tool_workflow') == child and claim.get('source') == source
             and claim.get('dispatch_attempted') is False and claim.get('input_authority_granted') is False
             and claim.get('automatic_retry') is False, 'CHILD_ORIGINAL_CLAIM')
        observed = require_record(data,taskbase+'observation-'+oid+'.json')
        same_scope(observed,binding,True)
        need(observed.get('observation_id') == oid and observed.get('graph_sha256') == source.get('graph_sha256')
             and observed.get('window_set_sha256') == source.get('window_set_sha256')
             and observed.get('started_elapsed_ms') == start and observed.get('finished_elapsed_ms') == end,
             'CHILD_CAPTURE_JOIN')
        need(digest(record.get('returned_receipt_sha256')), 'CHILD_RETURN_HASH_REQUIRED')
        actual = require_record(data,taskbase+'attempt-'+attempt+'.result.json',record['returned_receipt_sha256'])
        need(actual == receipt, 'CHILD_RETURN_BYTES')
        same_scope(receipt,binding)
        need(receipt.get('schema') == 'hepta.general-app-action-attempt.v1'
             and receipt.get('model_run_id') == mid and receipt.get('parent_model_run_id') == mid
             and receipt.get('model_receipt_sha256') == binding['model_receipt_sha256']
             and receipt.get('observation_id') == oid and receipt.get('graph_sha256') == source.get('graph_sha256')
             and receipt.get('action') == action and receipt.get('display_id') == binding['display_id']
             and receipt.get('accepted') is True and receipt.get('dispatch_attempted') is True
             and receipt.get('physical_input') is False and 'error' not in receipt
             and receipt.get('actor_kind') == 'tool_workflow' and receipt.get('model_issued') is False
             and receipt.get('tool_workflow') == child, 'CHILD_ACCEPTED_ORIGINAL_RETURN')
        if action != 'back':
            need(receipt.get('node_id') == child.get('node_id'), 'CHILD_NODE')
        if action == 'type':
            text = proposal['title' if index == 2 else 'content']
            need(child.get('value_sha256') == sha(text) and receipt.get('text_sha256') == sha(text)
                 and receipt.get('text_utf8_bytes') == len(text.encode()), 'EXACT_CHILD_TEXT')
            edit_commits.append(validate_notally_edit(data,binding,identity,receipt,text,role,deadline))
        else:
            need(child.get('value_sha256') is None, 'NO_EXTRA_CHILD_TEXT')
    need(len(edit_commits) == 2 and len({v['request_id'] for v in edit_commits}) == 2,
         'TWO_DISTINCT_EDIT_COMMITS')
    final = work.get('final_observation')
    need(type(final) is dict and exact_id(final.get('observation_id')) and final['observation_id'] not in observations,
         'NEW_REOPEN_OBSERVATION')
    finalrecord = require_record(data,taskbase+'observation-'+final['observation_id']+'.json')
    same_scope(finalrecord,binding,True)
    need(finalrecord.get('observation_id') == final['observation_id']
         and finalrecord.get('graph_sha256') == final.get('graph_sha256')
         and finalrecord.get('started_elapsed_ms') == final.get('started_elapsed_ms')
         and finalrecord.get('finished_elapsed_ms') == final.get('completed_elapsed_ms')
         and integer(final.get('started_elapsed_ms')) and integer(final.get('completed_elapsed_ms'))
         and previous <= final['started_elapsed_ms'] <= final['completed_elapsed_ms'] < deadline
         and final.get('title_sha256') == sha(proposal['title']) and final.get('content_sha256') == sha(proposal['content']),
         'FINAL_REOPEN_CAPTURE')
    readback(finalrecord.get('goal_proof'),binding,proposal,field_sources)
    last = terminal.get('last_observation_id')
    need(exact_id(last) and last not in observations and last != final['observation_id'], 'INDEPENDENT_TASK_FINAL_READ')
    need(digest(terminal.get('last_observation_sha256')), 'LAST_OBSERVATION_HASH_REQUIRED')
    lastrecord = require_record(data,taskbase+'observation-'+last+'.json',terminal['last_observation_sha256'])
    same_scope(lastrecord,binding,True)
    need(lastrecord.get('goal_proof') == terminal.get('result_proof') and lastrecord.get('goal_verified') is True,
         'PERSISTED_TASK_READBACK')
    readback(terminal.get('result_proof'),binding,proposal,field_sources)
    return {'verified':True,'schema':'hepta.hcsn-npu-notally-controller-completion.v1','task_id':task,
        'workflow_id':wid,'parent_model_run_id':mid,'model_decisions':1,'accepted_tool_children':5,
        'owner_sha256':binding['owner_sha256'],'model_receipt_sha256':binding['model_receipt_sha256'],
        'title_sha256':sha(proposal['title']),'content_sha256':sha(proposal['content']),
        'physical_input_count':0,'model_reported_complete':False,'cleanup_proof_from_original_controller':True,
        'notally_edit_commits':edit_commits,'actual_edit_virtual_key_events_accepted':4,
        'proof_grants_input_or_cleanup_authority':False,'workflow_schema':WORKFLOW_SCHEMA,
        'model_source':model_source,'sources':paths_for(terminal,task)}

