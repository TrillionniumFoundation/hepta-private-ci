"""Strict data-only HCSN JD controller consumer with bounded original read recovery.

The producer's partial result is preserved. Independent visible-card semantics
are reported separately and never rewrite old result flags or recurrent state.
"""
import base64
from hcsn_receipt_common import *
import hcsn_jd_result_verifier as JD
from hcsn_input_read_proof import validate_prepared_input

PACKAGE=JD.PACKAGE
SCHEMA='hepta.hcsn-jd-query-workflow.v1'
MAX_LINKED_FILES=192
MAX_LINKED_BYTES=32*1024*1024
_original=None
HEADS={'OBSERVE':20,'OPEN_SEARCH':21,'TYPE_QUERY':22,'SEARCH':21,'DISMISS_AUTHENTICATION':21}

def configure(original_api):
    global _original
    need(_original is None and callable(getattr(original_api,'final_input',None)),'JD_CONFIGURE_ORIGINAL_FINAL_INPUT_ONCE')
    _original=original_api

def applies(terminal,state=None):
    if type(terminal) is not dict or terminal.get('model_profile')!=PROFILE:return False
    w=terminal.get('hcsn_jd_query_workflow')
    if type(w) is not dict or w.get('schema')!=SCHEMA:return False
    return state is None or (type(state) is dict and state.get('expected_profile')==PROFILE
      and state.get('expected_compute')=='gpu' and state.get('selection_mode')=='general'
      and state.get('target_package')==PACKAGE and state.get('target_user')==10)

def _workflow(terminal,task):
    need(applies(terminal) and exact_id(task) and terminal.get('task_id')==task,'JD_ORIGINAL_TASK')
    w=terminal['hcsn_jd_query_workflow'];fields(w,{'task_id':task,'checkpoint_sha256':CHECKPOINT,'edit_epoch':1,
      'checkpoint_provenance':'locally-authored-and-weight-edited; no upstream pretrained checkpoint',
      'pending_branch_committed':False,'goal_verified':False,'business_success_claimed':False,
      'requires_result_surface_qualification':True,'input_permission_from_original_dispatch':True,
      'main_display_input':False,'language_model_generated_parameters':False,'general_language_model_claimed':False,
      'external_model_used':False,'old_llm_used':False},'JD_PRODUCER_SCOPE_AND_PARTIAL_BOUNDARY')
    events=w.get('events');need(type(events) is list and len(events)<=192 and all(type(e) is dict for e in events),'JD_EVENTS_BOUND')
    numeric=[e for e in events if e.get('kind')=='actual_hcsn_numeric_candidate']
    need(integer(w.get('actual_gpu_forward_calls')) and w['actual_gpu_forward_calls']==len(numeric)
      and 1<=len(numeric)<=64,'JD_GPU_COUNT_BOUND')
    c=terminal.get('model_cleanup');need(type(c) is dict and c.get('task_id')==task
      and exact_id(c.get('generation')) and c['generation']!=task,'JD_ORIGINAL_CLEANUP_GENERATION')
    return w,c,numeric

def binary_path(path):return False
def _recovery(w):
    r=w.get('initial_read_recovery')
    if r is None:return None
    fields(r,{'schema':'hepta.hcsn-jd-initial-read-recovery.v1',
      'typed_failure':'GENERAL_APP_ROOT_REFRESH_STALE','maximum_recoveries':1,'complete':True,
      'live_gate_unchanged':True,'gpu_open_before_recovery':False,
      'actual_gpu_forward_calls_before_recovery':0,'numeric_decisions_before_recovery':0,
      'numeric_state_committed':False,'input_replayed':False,
      'serialized_evidence_grants_authority':False},'JD_INITIAL_RECOVERY_BEFORE_GPU_ONLY')
    fields(r,{k:w[k] for k in ('task_id','owner_sha256','generation','target_sha256','display_id')},
      'JD_INITIAL_RECOVERY_WORKFLOW_SCOPE')
    need(exact_id(r.get('original_observation_id')) and exact_id(r.get('fresh_observation_id'))
      and r['original_observation_id']!=r['fresh_observation_id'],'JD_INITIAL_RECOVERY_DISTINCT_FULL_READS')
    return r

def _domain(path,task,generation):
    if type(path) is not str:return False
    base='files/general-app-v1/'+task+'/';gpu='files/hcsn-model-runs-v1/'+generation+'/'
    if path.startswith(base):return match(r'hcsn-jd-query\.json|hcsn-jd-proposal-'+ID+r'\.json|'
      r'observation-'+ID+r'\.json|attempt-'+UUID+r'\.(?:claim|result)\.json',path[len(base):])
    if not path.startswith(gpu):return False
    tail=path[len(gpu):]
    if tail in ('READY.json','GPU-CLEANUP.json'):return True
    m=re.fullmatch(r'FORWARD-([0-9]{6})\.json',tail);return m is not None and 1<=int(m[1])<=64

def paths_for(terminal,task,data=None):
    w,c,numeric=_workflow(terminal,task);data={} if data is None else data
    base='files/general-app-v1/'+task+'/';paths=[base+'hcsn-jd-query.json'];ids=set();models=set();attempts=set()
    def oid(value):
        if value is not None:need(exact_id(value),'JD_OBSERVATION_PATH_ID');ids.add(value)
    recovery=_recovery(w)
    if recovery is not None:
        oid(recovery['original_observation_id']);oid(recovery['fresh_observation_id'])
    for e in w['events']:
        oid(e.get('observation_id'))
        if e.get('kind')=='home_prepared_before_model':oid(e.get('source_observation_id'))
        if e.get('kind') in ('unclaimed_home_frame_rejection_discarded','unclaimed_home_node_rejection_discarded',
          'unclaimed_home_proposal_retired_for_new_round'):
            oid(e.get('failed_observation_id'))
        if e.get('kind')=='unclaimed_home_node_rejection_discarded':
            need(match(UUID,e.get('attempt_id')),'JD_UNCLAIMED_NODE_ATTEMPT_PATH')
            attempts.add(e['attempt_id'])
        if e.get('kind')=='actual_hcsn_numeric_candidate' and e.get('selected') is True:
            need(exact_id(e.get('model_run_id')),'JD_MODEL_RUN_PATH');models.add(e['model_run_id'])
        if e.get('kind')=='original_dispatch_returned':
            r=e.get('receipt');need(type(r) is dict and r.get('task_id')==task and match(UUID,r.get('attempt_id')),'JD_ORIGINAL_ATTEMPT_PATH')
            attempts.add(r['attempt_id']);oid(r.get('observation_id'));oid(r.get('fresh_observation_id'))
    candidate=w.get('result_candidate')
    if type(candidate) is dict:oid(candidate.get('observation_id'))
    oid(terminal.get('last_observation_id'))
    paths += [base+'hcsn-jd-proposal-'+m+'.json' for m in sorted(models)]
    for aid in sorted(attempts):paths += [base+'attempt-'+aid+'.'+s+'.json' for s in ('claim','result')]
    for p in paths:
        if p.endswith('.result.json') and p in data.get('files',{}):oid(record(data,p).get('fresh_observation_id'))
    paths += [base+'observation-'+o+'.json' for o in sorted(ids)]
    gpu='files/hcsn-model-runs-v1/'+c['generation']+'/'
    paths += [gpu+'READY.json']+[gpu+'FORWARD-%06d.json'%i for i in range(1,len(numeric)+1)]+[gpu+'GPU-CLEANUP.json']
    paths=list(dict.fromkeys(paths));need(len(paths)<=MAX_LINKED_FILES and all(_domain(p,task,c['generation']) for p in paths),'JD_CLOSED_PATH_BOUND')
    return paths

def bind_paths(terminal,state,data=None):
    need(applies(terminal,state) and state.get('start_attempted') is True,'JD_BIND_STARTED_DOMAIN')
    task=state.get('general_task_id');w,c,_=_workflow(terminal,task)
    need(type(state.get('instruction')) is str and sha(state['instruction'])==state.get('instruction_sha256')==w.get('owner_sha256'),'JD_BIND_OWNER_BYTES')
    need(state.get('hcsn_jd_model_generation') in (None,c['generation']),'JD_GENERATION_CANNOT_CHANGE')
    paths=paths_for(terminal,task,data);prior=state.get('hcsn_jd_evidence_paths',[])
    need(type(prior) is list and set(prior).issubset(paths),'JD_PATH_CLOSURE_CANNOT_SHRINK')
    state['hcsn_jd_model_generation']=c['generation'];state['hcsn_jd_evidence_paths']=paths;return paths

def allowed_path(path,state):
    if type(state) is not dict or state.get('expected_profile')!=PROFILE or state.get('expected_compute')!='gpu':return False
    if state.get('selection_mode')!='general' or state.get('target_package')!=PACKAGE or state.get('target_user')!=10 or state.get('start_attempted') is not True:return False
    task=state.get('general_task_id');gen=state.get('hcsn_jd_model_generation');ps=state.get('hcsn_jd_evidence_paths')
    return exact_id(task) and exact_id(gen) and type(ps) is list and len(ps)<=MAX_LINKED_FILES and path in ps and _domain(path,task,gen)

def _owner(text,request):
    need(type(text) is str,'JD_OWNER_STRING')
    m=re.fullmatch(r'在京东搜索“([^“”\r\n]{1,32})”，只查看(?:搜索)?结果。',text)
    need(m is not None,'JD_COMPLETE_FINITE_OWNER');query=m[1];length=len(query.encode('utf-16-le','strict'))//2
    need(1<=length<=32 and query==query.strip() and '\t' not in query,'JD_LITERAL_UTF16_BOUND')
    fields(request,{'schema':'hepta.jd-readonly-search-request.v1','owner':text,'owner_sha256':sha(text),
      'package':PACKAGE,'kind':'search','query_literal':query,'query_sha256':sha(query),
      'query_start_utf16':6,'query_end_utf16':6+length,'detail_required':False,
      'query_executed':False,'business_verified':False,'grants_action_authority':False,
      'grants_tool_authority':False},'JD_ORIGINAL_OWNER_CONTRACT')
    need(digest(request.get('contract_sha256')),'JD_ORIGINAL_CONTRACT_REFERENCE')
    return query

def _target(identity):
    wire=identity.get('target_wire');need(match(r'[A-Za-z0-9_-]+',wire) and len(wire)<=16384 and len(wire)%4!=1,'JD_CANONICAL_TARGET_WIRE')
    raw=base64.b64decode(wire+'='*((-len(wire))%4),altchars=b'-_',validate=True)
    need(base64.urlsafe_b64encode(raw).rstrip(b'=').decode()==wire,'JD_CANONICAL_TARGET_ENCODING');pos=0
    def number(size):
        nonlocal pos
        need(pos+size<=len(raw),'JD_TARGET_TRUNCATED');v=int.from_bytes(raw[pos:pos+size],'big',signed=True);pos+=size;return v
    def text():
        nonlocal pos
        n=number(2);need(0<=n<=8192 and pos+n<=len(raw),'JD_TARGET_TEXT_BOUND');v=raw[pos:pos+n].decode('ascii','strict');pos+=n;return v
    wire_schema=text()
    need(wire_schema in ('hepta.profile-target.v1','hepta.explicit-profile-target.v2'),
      'JD_TARGET_SCHEMA')
    user,serial,parent=number(4),number(8),number(4);kind=text();uid=number(4);pkg=text();component=text();version=number(8)
    count=number(4);need(1<=count<=32,'JD_APK_COUNT');apks={};order=[]
    for _ in range(count):
        name,dig=text(),text();need(name not in apks and digest(dig),'JD_APK_SET');apks[name]=dig;order.append(name)
    count=number(4);need(1<=count<=4,'JD_SIGNER_COUNT');signers=[text() for _ in range(count)]
    need(pos==len(raw) and order==sorted(order) and signers==[JD.SIGNER] and apks.get('base')==JD.APK
      and version==JD.VERSION and user==10 and parent==0 and serial>=0 and uid//100000==10
      and kind=='android.os.usertype.profile.MANAGED' and pkg==PACKAGE and component.startswith(PACKAGE+'/'),'JD_EXACT_PINNED_INSTALLATION')
    fields(identity.get('target'),{'schema':wire_schema,'user':user,'serial':serial,
      'parent_user':parent,'user_type':kind,'uid':uid,'package':pkg,'component':component,
      'version_code':version,'apk_hashes':apks,'signer_sha256':signers,
      'wire_bytes_sha256':sha(raw)},'JD_PARENT_TARGET_JOIN')
    return identity['target']

def _binding(data,state,identity,owner,terminal,w):
    need(applies(terminal,state) and state.get('start_attempted') is True and same(data.get('runtime'),RUNTIME),'JD_EXACT_RUNTIME')
    target=_target(identity);journal=identity.get('raw_journal');need(type(journal) is dict,'JD_ORIGINAL_JOURNAL')
    need(type(state.get('instruction')) is str and sha(state['instruction'])==state.get('instruction_sha256'),'JD_OWNER_BYTE_HASH')
    b={'task_id':state['general_task_id'],'owner_sha256':state['instruction_sha256'],'generation':identity['generation'],
      'display_id':identity['display_id'],'target_sha256':target['wire_bytes_sha256'],'target_uid':target['uid'],
      'authorization_sha256':journal['authorization_sha256'],'runtime_generation':terminal['runtime_generation'],
      'runtime_config_sha256':owner['runtime_config_sha256'],'package':PACKAGE,'owner_uid':10481,
      'original_work_deadline_elapsed_ms':journal['expires_elapsed_ms']-30000,
       'original_lease_deadline_elapsed_ms':journal['expires_elapsed_ms']}
    need(match(UUID,b['generation']) and integer(b['display_id']) and b['display_id']>1
      and exact_id(b['runtime_generation']) and digest(b['runtime_config_sha256']) and digest(b['authorization_sha256']),
      'JD_OWNED_GENERATIONS_AND_VD')
    fields(owner,{'owner':state['instruction'],'model_profile':PROFILE,'compute':'gpu','runtime_generation':b['runtime_generation']},'JD_ORIGINAL_OWNER_RUNTIME')
    need(state['start_settings']['files']['runtime']['sha256']==b['runtime_config_sha256'],'JD_ORIGINAL_RUNTIME_BYTES')
    fields(terminal,{k:b[k] for k in ('task_id','owner_sha256','generation','target_sha256','runtime_generation')},'JD_PARENT_SCOPE')
    fields(terminal,{'schema':'hepta.general-app-task-terminal.v1','physical_input_count':0,'external_model_used':False,
      'model_reported_complete':False,'goal_verified':False,'tool_workflow_complete':False,'cleanup_known':True},'JD_PARENT_PARTIAL_UNCHANGED')
    fields(w,{k:b[k] for k in ('task_id','owner_sha256','generation','target_sha256','runtime_generation','runtime_config_sha256','display_id')},'JD_WORKFLOW_SCOPE')
    return b

def _observe(data,base,oid,b,allow_authentication=False):
    need(exact_id(oid),'JD_OBSERVATION_ID');v=record(data,base+'observation-'+oid+'.json')
    fields(v,{k:b[k] for k in ('task_id','owner_sha256','generation','authorization_sha256','target_sha256','display_id')},'JD_OBSERVATION_SCOPE')
    fields(v,{'schema':'hepta.general-app-observation.v1','observation_id':oid,'package':PACKAGE,'complete':True,
      'physical_input_count':0,'observation_alone_grants_input':False},'JD_COMPLETE_READ_ONLY_OBSERVATION')
    need(digest(v.get('graph_sha256')) and digest(v.get('window_set_sha256')) and integer(v.get('window_id'))
      and v['window_id']>=0 and integer(v.get('task_id_android')) and v['task_id_android']>0
      and integer(v.get('started_elapsed_ms')) and integer(v.get('finished_elapsed_ms'))
      and 0<=v['started_elapsed_ms']<=v['finished_elapsed_ms']<b['original_work_deadline_elapsed_ms'],'JD_OBSERVATION_TIMES')
    windows=v.get('window_set');need(type(windows) is list and len(windows)==1,'JD_ONE_OWNED_WINDOW')
    fields(windows[0],{'id':v['window_id'],'display':b['display_id'],'task':v['task_id_android'],'type':1,
      'package':PACKAGE,'root_refreshed':True,'root_window':v['window_id']},'JD_ACTUAL_WINDOW')
    for key in ('window_before','window_after'):
        x=v.get(key);fields(x,{'schema':'hepta.profile-window-ownership.v1','generation':b['generation'],
          'target_identity_sha256':b['target_sha256'],'display_id':b['display_id'],'window_id':v['window_id'],
          'task_id':v['task_id_android'],'user_id':10,'full_uid':b['target_uid'],
          'serialized_token_is_authority':False,'grants_action_authority':False},'JD_ORIGINAL_OWNED_WINDOW')
        need(match(UUID,x.get('task_token_id')) and digest(x.get('proof_sha256')) and integer(x.get('expires_elapsed_ms'))
          and x['expires_elapsed_ms']>v['finished_elapsed_ms'],'JD_WINDOW_PROOF_TIME')
    auth=v.get('ordinary_authentication_surface_restriction')
    fields(auth,{'schema':'hepta.ordinary-authentication-surface-restriction.v1',
      'package':PACKAGE,'profile_user_id':10,'full_uid':b['target_uid'],'grants_action_authority':False},'JD_AUTHENTICATION_SURFACE_IDENTITY')
    need(type(auth.get('authentication_page')) is bool,'JD_AUTHENTICATION_PAGE_FLAG')
    if auth['authentication_page']:
        need(allow_authentication is True,'JD_NO_AUTHENTICATION_SURFACE')
        _authentication_dismisses(v)
    else:need(auth['authentication_page'] is False,'JD_NO_AUTHENTICATION_SURFACE')
    for key in ('task_id','generation','owner_sha256','authorization_sha256','target_sha256','display_id',
      'window_id','task_id_android','graph_sha256','window_set_sha256'):need(same(auth.get(key),v[key]),'JD_AUTH_SCOPE_'+key)
    JD.nodes(v);return v

def _authentication_fields(ax,active):
    """Read-only policy evidence; never creates input authority."""
    read=ax.get('read_only_authentication_restriction')
    fields(read,{'schema':'hepta.read-only-authentication-restriction.v1',
      'original_read_only_task_matched':True,'authentication_page':active,
      'owner_sha256':ax['owner_sha256'],'graph_sha256':ax['graph_sha256'],
      'window_set_sha256':ax['window_set_sha256'],'grants_action_authority':False,
      'current_input_text_supplies_role':False,'authentication_performed':False},
      'JD_CURRENT_READ_ONLY_AUTHENTICATION_SCOPE')
    auth=ax.get('ordinary_authentication_surface_restriction')
    fields(auth,{'schema':'hepta.ordinary-authentication-surface-restriction.v1',
      'authentication_page':active,'package':PACKAGE,'profile_user_id':10,
      'grants_action_authority':False},'JD_CURRENT_ORDINARY_AUTHENTICATION_SCOPE')
    for key in ('task_id','generation','owner_sha256','authorization_sha256','target_sha256',
      'display_id','window_id','task_id_android','graph_sha256','window_set_sha256'):
        need(same(auth.get(key),ax[key]),'JD_CURRENT_AUTHENTICATION_'+key)
    return read,auth

def _authentication_dismisses(ax):
    read,auth=_authentication_fields(ax,True);ns,_=JD.nodes(ax)
    ids=read.get('observed_dismiss_nodes')
    need(type(ids) is list and len(ids)==1 and same(ids,auth.get('observed_dismiss_nodes')),
      'JD_ONE_CURRENT_POLICY_AUTHENTICATION_DISMISS')
    n=ns.get(ids[0]);denied=read.get('denied_authentication_nodes')
    need(type(denied) is list and all(type(v) is str for v in denied)
      and ids[0] not in denied,'JD_DISMISS_IS_NOT_AUTHENTICATION_FIELD')
    need(n is not None and n['id'] in ax.get('click_nodes',[])
      and ax.get('action_policy',{}).get(n['id'])=='ordinary_local_navigation'
      and n['window']==ax['window_id'] and JD.usable(n) and n['clickable']
      and not n['editable'] and n.get('checkable') is False and 16 in n['actions']
      and 2097152 not in n['actions'] and n['class']=='android.widget.Button'
      and n['description']=='关闭' and n['text']=='' and n['hint']==''
      and n['resource']=='com.jd.lib.login.feature:id/fu',
      'JD_CURRENT_EXPLICIT_LOGIN_CLOSE_ONLY')
    return [n]

def _dismiss_observation_ids(w):
    """Only the first close source and its original preparation may be auth AX."""
    events=w['events'];positions=[i for i,e in enumerate(events)
      if e.get('kind')=='actual_hcsn_numeric_candidate' and e.get('role')=='DISMISS_AUTHENTICATION']
    if not positions:return set()
    need(positions==[0] and len(events)>=2 and events[1].get('kind')=='actual_hcsn_numeric_candidate'
      and events[1].get('role')=='OBSERVE','JD_AUTHENTICATION_ONE_FIRST_CANDIDATE')
    first=events[0];oid=first.get('observation_id');mid=first.get('model_run_id')
    need(exact_id(oid) and exact_id(mid) and events[1].get('observation_id')==oid
      and events[1].get('model_run_id')==mid,'JD_AUTHENTICATION_FIRST_GROUP')
    ids={oid}
    r=w.get('initial_read_recovery')
    if r is not None:
        need(r.get('fresh_observation_id')==oid and exact_id(r.get('original_observation_id')),
          'JD_AUTHENTICATION_ORIGINAL_INITIAL_READ_JOIN')
        ids.add(r['original_observation_id'])
    returned=[e for e in events if e.get('kind')=='original_dispatch_returned'
      and e.get('model_run_id')==mid]
    need(len(returned)<=1,'JD_AUTHENTICATION_ONE_ORIGINAL_RETURN')
    if returned:
        receipt=returned[0].get('receipt')
        need(type(receipt) is dict and receipt.get('observation_id')==oid
          and exact_id(receipt.get('fresh_observation_id')),'JD_AUTHENTICATION_ORIGINAL_PREPARED_ID')
        ids.add(receipt['fresh_observation_id'])
    return ids

def _initial_read_recovery(data,base,b,terminal,w,observe,target):
    """Join a single pre-GPU recapture to full original files; never grant input."""
    r=_recovery(w)
    if r is None:return None
    fields(r,{k:b[k] for k in ('task_id','owner_sha256','generation','target_sha256','display_id')},
      'JD_INITIAL_RECOVERY_ORIGINAL_SCOPE')
    original=observe(r['original_observation_id']);fresh=observe(r['fresh_observation_id'])
    need(r.get('original_graph_sha256')==original['graph_sha256']
      and r.get('original_window_set_sha256')==original['window_set_sha256']
      and same(r.get('original_window_ownership'),original['window_after'])
      and r.get('fresh_graph_sha256')==fresh['graph_sha256'],'JD_INITIAL_RECOVERY_ORIGINAL_BYTES_JOIN')
    start,finish,deadline=(r.get(k) for k in ('started_elapsed_ms','finished_elapsed_ms',
      'original_capture_deadline_elapsed_ms'))
    need(all(integer(v) for v in (start,finish,deadline,b['original_work_deadline_elapsed_ms']))
      and original['started_elapsed_ms']<=9223372036854775807-16000
      and deadline==min(b['original_work_deadline_elapsed_ms'],original['started_elapsed_ms']+16000)
      and original['finished_elapsed_ms']<=start<=fresh['started_elapsed_ms']
      <=fresh['finished_elapsed_ms']<=finish<deadline,'JD_INITIAL_RECOVERY_ORIGINAL_DEADLINE')
    need(original['window_id']==fresh['window_id'] and original['task_id_android']==fresh['task_id_android']
      and original['window_set_sha256']==fresh['window_set_sha256']
      and same(original['window_set'],fresh['window_set']),'JD_INITIAL_RECOVERY_SAME_COMPLETE_WINDOW_SET')
    prior=original['window_after']
    for ax in (original,fresh):
        for which in ('window_before','window_after'):
            window=ax[which]
            fields(window,{'user_serial':target['serial']},'JD_INITIAL_RECOVERY_PINNED_PROFILE_SERIAL')
            for key in ('display_id','window_id','task_id','parent_task_id','user_id','user_serial','full_uid'):
                need(integer(prior.get(key)) and same(window.get(key),prior[key]),
                  'JD_INITIAL_RECOVERY_FULL_OWNERSHIP_'+key)
            need(window.get('task_token_id')==prior['task_token_id'],'JD_INITIAL_RECOVERY_ORIGINAL_TASK_TOKEN')
    events=w['events']
    need(bool(events) and events[0].get('kind')=='actual_hcsn_numeric_candidate'
      and events[0].get('observation_id')==fresh['observation_id']
      and events[0].get('graph_sha256')==fresh['graph_sha256']
      and all(e.get('observation_id')!=original['observation_id'] for e in events),
      'JD_INITIAL_RECOVERY_FRESH_FIRST_DECISION_AND_RETIRED_ORIGINAL')
    generation=terminal['model_cleanup']['generation'];ready_path='files/hcsn-model-runs-v1/'+generation+'/READY.json'
    ready=record(data,ready_path);gpu_identity(ready,b,generation)
    need(integer(ready.get('began_elapsed_ms')) and ready['began_elapsed_ms']>=finish,
      'JD_INITIAL_RECOVERY_FINISHED_BEFORE_GPU_OPEN')
    return {'schema':'hepta.controller-hcsn-jd-initial-read-proof.v1','verified':True,
      'original_observation_id':original['observation_id'],'fresh_observation_id':fresh['observation_id'],
      'original_observation_sha256':data['files'][base+'observation-'+original['observation_id']+'.json']['sha256'],
      'fresh_observation_sha256':data['files'][base+'observation-'+fresh['observation_id']+'.json']['sha256'],
      'gpu_ready_sha256':data['files'][ready_path]['sha256'],
      'original_capture_deadline_elapsed_ms':deadline,'finished_elapsed_ms':finish,
      'gpu_began_elapsed_ms':ready['began_elapsed_ms'],'recovery_count':1,
      'complete_current_reads_joined':True,'original_state_rewritten':False,'input_replayed':False,
      'grants_action_authority':False,'business_success_claimed':False}

def _search_label(text):
    return type(text) is str and text.lower() in ('搜索','搜索文件','查找','搜索文件和文件夹','search','search files','search files and folders')
def _query_node(n):
    return JD.usable(n) and n['editable'] and 2097152 in n['actions'] and (_search_label(n['hint'])
      or _search_label(n['description']) or re.search(r'search|query',n['resource'],re.I) is not None)
def _button(n):
    return JD.usable(n) and not n['editable'] and n['clickable'] and 16 in n['actions'] and bool(n['text'] or n['description'])
    
def _queries(ax):
    byid,_=JD.nodes(ax);return [n for n in byid.values() if n['id'] in ax.get('editable_nodes',[]) and _query_node(n)]

def _home_passive_supplement(region,byid,displayed):
    """Data-only mirror of the typed two-leaf layout; never supplies input authority."""
    import unicodedata
    try:
        def plain(n,window):
            return (type(n) is dict and n['window']==window and JD.usable(n)
              and all(n[k] is False for k in ('editable','password','scrollable','checkable','checked','showing_hint_text'))
              and len(n['bounds'])==4 and all(integer(x) for x in n['bounds'])
              and min(n['bounds'][:2])>=0 and n['bounds'][0]<n['bounds'][2] and n['bounds'][1]<n['bounds'][3])
        def empty(n,*keys):return all(n[k]=='' for k in keys)
        def child(parent,index):
            if parent is None:return None
            direct=[n for n in byid.values() if n['parent']==parent['id']]
            found=[n for n in direct if n['path']==parent['path']+'/'+str(index)]
            return (found[0] if len(direct)==parent['children'] and len(found)==1
              and JD.inside(parent['bounds'],found[0]['bounds']) else None)
        def group(n,count):
            return (plain(n,window) and n['class']=='android.view.ViewGroup' and n['clickable'] is True
              and 16 in n['actions'] and n['children']==count and empty(n,'text','description','hint','resource'))
        def button(n,label,count):
            return (plain(n,window) and n['class']=='android.widget.Button' and n['description']==label
              and n['clickable'] is True and 16 in n['actions'] and n['children']==count and empty(n,'text','hint','resource'))
        def leaf(n):
            return (plain(n,window) and n['class']=='android.widget.TextView' and n['clickable'] is False
              and n['children']==0 and n['resource']=='')
        def valid_text(s):
            return (type(s) is str and 0<len(s.encode('utf-16-le','surrogatepass'))//2<=128
              and all(unicodedata.category(c) not in ('Cc','Cf') for c in s))
        def passive(n):
            return (leaf(n) and all(n[k] is False for k in ('heading','collection','focused','selected'))
              and valid_text(n['text']) and type(n['actions']) is list and len(n['actions'])<=8
              and all(integer(a) for a in n['actions']) and len(set(n['actions']))==len(n['actions'])
              and set(n['actions'])<={1,4,8,64,256,512,131072,16908342})
        def no_descendants(n):
            return not any(x['parent']==n['id'] or x['path'].startswith(n['path']+'/') for x in byid.values())
        if (type(byid) is not dict or not 1<=len(byid)<=512 or type(region) is not dict
          or byid.get(region['id']) is not region or region['children']!=2):return False
        window=region['window']
        if not integer(window) or window<0:return False
        paths=set()
        for key,n in byid.items():
            if (type(n) is not dict or key!=n['id'] or re.fullmatch(r'n[0-9]{1,5}',n['id']) is None
              or n['path'] in paths or n['window']!=window or n['editable'] is not False or n['password'] is not False):return False
            paths.add(n['path'])
        row=byid.get(region['parent']);bar=None if row is None else byid.get(row['parent'])
        root=None if bar is None else byid.get(bar['parent'])
        if not (plain(root,window) and root['class']=='android.widget.FrameLayout'
          and plain(bar,window) and bar['class']=='android.widget.RelativeLayout'
          and bar['resource']==PACKAGE+':id/bwe' and bar['description']=='搜索栏'
          and bar['clickable'] is False and empty(bar,'text','hint') and bar['children']==1
          and JD.inside(root['bounds'],bar['bounds']) and group(row,4) and group(region,2)
          and child(bar,0) is row and child(row,1) is region):return False
        bars=[n for n in byid.values() if n['resource']==PACKAGE+':id/bwe']
        homes=[n for n in byid.values() if n['class']=='android.view.View' and n['description']=='首页' and n['selected'] is True]
        if not (len(bars)==1 and len(homes)==1 and plain(homes[0],window) and homes[0]['clickable'] is True
          and 16 in homes[0]['actions'] and homes[0]['parent']==root['id'] and JD.inside(root['bounds'],homes[0]['bounds'])):return False
        scan,camera,search=child(row,0),child(row,2),child(row,3)
        if not (button(scan,'扫啊扫',0) and button(camera,'拍照购',0) and button(search,'搜索',1)):return False
        search_text=child(search,0)
        if not (leaf(search_text) and search_text['text']=='搜索' and empty(search_text,'description','hint')):return False
        primary,extra=child(region,0),child(region,1)
        if not (passive(primary) and passive(extra) and primary['text']==primary['description']
          and empty(extra,'description','hint') and primary['hint']=='' and primary['text']!=extra['text']
          and no_descendants(primary) and no_descendants(extra)):return False
        p,s=primary['bounds'],extra['bounds']
        return (primary['text']==displayed and p[2]<=s[0] and p[1]<=s[1] and s[3]<=p[3]
          and region['bounds'][2]<=camera['bounds'][0] and region['bounds'][2]<=search['bounds'][0]
          and scan['bounds'][2]<=region['bounds'][0])
    except (KeyError,TypeError,ValueError,AttributeError,IndexError):
        return False

def _home_displayed_text(region,byid,displayed):
    # The installed JD exposes a clickable text container and one TextView leaf.
    # This data-only check binds the displayed label to that exact complete subtree.
    if type(displayed) is not str or not displayed or not JD.usable(region):return False
    if region['text']==displayed:return True
    if region['children']==2:return _home_passive_supplement(region,byid,displayed)
    if region['text'] or region['description'] or region['class']!='android.view.ViewGroup' or region['children']!=1:return False
    children=[n for n in byid.values() if n['parent']==region['id']]
    if len(children)!=1:return False
    leaf=children[0]
    return (leaf['path']==region['path']+'/0' and JD.usable(leaf)
      and leaf['window']==region['window'] and JD.inside(region['bounds'],leaf['bounds'])
      and leaf['class']=='android.widget.TextView' and leaf['children']==0
      and not leaf['editable'] and not leaf['clickable'] and not leaf['showing_hint_text']
      and 16 not in leaf['actions'] and 2097152 not in leaf['actions']
      and leaf['text']==displayed and leaf['description'] in ('',displayed))

def _home(ax,request):
    projection=ax.get('jd_home_observed_roles');fields(projection,{'schema':'hepta.jd-home-observed-roles.v1',
      'owner_sha256':ax['owner_sha256'],'target_sha256':ax['target_sha256'],'window_id':ax['window_id'],
      'search_bar_resource':PACKAGE+':id/bwe','explicit_read_only_search_owner':True,'read_only_search_request':request,
      'explicit_diagnostic_owner':False,'editable_query_node_observed':False,'editor_destination_verified':False,
      'query_input_or_submission_proved':False,'business_verified':False,'grants_action_authority':False},'JD_ORIGINAL_HOME_ROLE')
    ns,_=JD.nodes(ax);text=ns.get(projection.get('text_region_node'));button=ns.get(projection.get('right_button_node'))
    bars=[n for n in ns.values() if n['resource']==PACKAGE+':id/bwe']
    need(len(bars)==1 and text is not None and button is not None and text is not button,'JD_REAL_HOME_BAR_AND_ROLES')
    bar=bars[0];need(JD.usable(bar) and JD.descendant(text,bar) and JD.descendant(button,bar)
      and JD.inside(bar['bounds'],text['bounds']) and JD.inside(bar['bounds'],button['bounds'])
      and text['bounds'][2]<=button['bounds'][0] and _home_displayed_text(text,ns,projection['displayed_search_bar_text'])
      and text['path']==projection['text_region_path'] and button['path']==projection['right_button_path']
      and _button(button) and (_search_label(button['text']) or _search_label(button['description'])),'JD_ACTUAL_HOME_TEXT_REGION_NOT_RIGHT_BUTTON')
    return text

def _options(ax,role,query,request):
    ns,_=JD.nodes(ax);fields=_queries(ax)
    if role=='DISMISS_AUTHENTICATION':options=_authentication_dismisses(ax)
    elif role=='OPEN_SEARCH':need(not fields,'JD_HOME_OPEN_ONLY_WITHOUT_EDITOR');options=[_home(ax,request)]
    elif role=='TYPE_QUERY':options=fields
    elif role=='SEARCH':
        need(len(fields)==1 and fields[0]['text']==query and not fields[0]['showing_hint_text'],'JD_EXACT_QUERY_BEFORE_SUBMIT')
        field=fields[0];options=[]
        for button in ns.values():
            if not _button(button) or button['id'] not in ax.get('click_nodes',[]) or ax.get('action_policy',{}).get(button['id'])!='ordinary_local_navigation':continue
            if (button['text'] and not _search_label(button['text'])) or (button['description'] and not _search_label(button['description'])):continue
            container=ns.get(field['parent'])
            while container is not None and not (container['parent'] and JD.usable(container) and JD.descendant(button,container)):
                container=ns.get(container['parent'])
            if container is None:continue
            members=[n for n in ns.values() if JD.usable(n) and JD.descendant(n,container)]
            buttons=[n for n in members if _button(n) and (not n['text'] or _search_label(n['text'])) and (not n['description'] or _search_label(n['description']))]
            only=all(not (n['editable'] or n['clickable']) or JD.descendant(n,field) or JD.descendant(n,button) for n in members)
            if len(buttons)==1 and only:options.append(button)
    else:need(False,'JD_UNKNOWN_CURRENT_ROLE')
    if role!='DISMISS_AUTHENTICATION':
        fields_auth=ax.get('ordinary_authentication_surface_restriction')
        need(type(fields_auth) is dict and fields_auth.get('authentication_page') is False,'JD_QUERY_ROLES_EXCLUDE_AUTHENTICATION')
        read_auth=ax.get('read_only_authentication_restriction')
        if read_auth is not None:need(read_auth.get('authentication_page') is False,'JD_QUERY_ROLES_EXCLUDE_READ_ONLY_AUTHENTICATION')
    need(1<=len(options)<=16,'JD_BOUNDED_REAL_ROLE_CANDIDATES')
    for n in options:
        need(JD.usable(n) and n['id'] in ax.get('editable_nodes' if role=='TYPE_QUERY' else 'click_nodes',[])
          and (2097152 if role=='TYPE_QUERY' else 16) in n['actions']
          and (n['editable'] if role=='TYPE_QUERY' else n['clickable'] and ax.get('action_policy',{}).get(n['id'])=='ordinary_local_navigation'),
          'JD_ORIGINAL_OFFERED_ORDINARY_ROLE')
    return options

def _group(block,state,ax,query,request,budget,actions,verified,error):
    need(2<=len(block)<=17 and block[-1].get('role')=='OBSERVE','JD_ROLE_OBSERVE_GROUP')
    role=block[0].get('role');options=_options(ax,role,query,request)
    need(len(block)==len(options)+1 and {e.get('node_id') for e in block[:-1]}=={n['id'] for n in options},'JD_ALL_SAME_ROLE_CANDIDATES')
    need(integer(budget) and 0<budget<=64 and 0<=actions<budget,'JD_ORIGINAL_INPUT_BUDGET')
    ns,_=JD.nodes(ax);mid=block[0].get('model_run_id');need(exact_id(mid),'JD_GROUP_MODEL_ID')
    for e in block:
        r=e.get('role');head=HEADS.get(r);need(head is not None and r in (role,'OBSERVE'),'JD_EXPLICIT_HEAD_ROLE')
        need(e.get('model_run_id')==mid and e.get('observation_id')==ax['observation_id'] and e.get('graph_sha256')==ax['graph_sha256']
          and same(e.get('parent_state'),state) and e.get('selected_head_index')==head and e.get('abstain_head_index')==27,'JD_SAME_PARENT_AND_OBSERVATION')
        x=vector(e.get('features'),32,True);heads=vector(e.get('heads'),28);vector(e.get('next_state'),64,True)
        expected={0:1,1:0,2:0,3:1,4:int(role in ('OPEN_SEARCH','DISMISS_AUTHENTICATION')),5:int(role not in ('OPEN_SEARCH','DISMISS_AUTHENTICATION')),6:0,7:0,14:1,15:1,16:1,
          17:int(r=='TYPE_QUERY'),18:0,19:int(verified>0),24:.5 if len(options)>1 else 0,
          25:f32((budget-actions)/budget),27:0 if r=='OBSERVE' else f32(1/budget),28:0,29:1,30:0,31:1}
        need(all(x[k]==v for k,v in expected.items()) and sum(x[20:24])==1 and x[head]==1,'JD_REAL_FEATURE_SEMANTICS')
        need(x[26]==block[0]['features'][26] and x[13]==block[0]['features'][13] and x[13] in (0,1),'JD_SAME_DECISION_CONTEXT')
        need(x[13]==0 or ax.get('scoped_system_back_available') is True or ax.get('back_node') in ns,'JD_BACK_HAS_SOURCE_CAPABILITY')
        if r=='OBSERVE':need(e.get('node_id') is None and x[8:13]==[0]*5,'JD_NO_FAKE_OBSERVE_NODE')
        else:
            n=ns[e['node_id']];need(x[8:13]==[int(n[k]) for k in ('visible','enabled','editable','clickable','scrollable')],'JD_EXACT_NODE_FEATURES')
        need(e.get('score')==f32(heads[head]-heads[27]),'JD_ACTUAL_RAW_HEAD_SCORE')
    winners=[e for e in block if e.get('selected') is True]
    if not winners:need(error is not None,'JD_ABSTENTION_NOT_SUCCESS');return None
    need(len(winners)==1 and winners[0]['role']==role,'JD_ONE_CURRENT_ROLE_WINNER');winner=winners[0]
    margin=f32(winner['score']-max(e['score'] for e in block if e is not winner))
    need(winner['score']>=.5 and margin>=f32(.1) and winner.get('margin')==margin
      and winner.get('minimum_score')==.5 and winner.get('minimum_margin')==f32(.1),'JD_REAL_NUMERIC_MARGIN')
    return winner

def _proposal(data,base,b,block,winner,query):
    mid=winner['model_run_id'];path=base+'hcsn-jd-proposal-'+mid+'.json';p=record(data,path)
    fields(p,{k:b[k] for k in ('task_id','owner_sha256','generation','target_sha256','display_id','runtime_generation')},'JD_PROPOSAL_SAME_SCOPE')
    fields(p,{'schema':'hepta.hcsn-jd-typed-proposal.v1','model_run_id':mid,'checkpoint_sha256':CHECKPOINT,
      'edit_epoch':1,'observation_id':winner['observation_id'],'graph_sha256':winner['graph_sha256'],
      'numeric_candidates':block,'selected_numeric_candidate':winner,'owner_literal_preserved':True,
      'language_model_generated_text':False,'numeric_model_issued_selection':True,'grants_input_authority':False,
      'external_model_used':False,'old_llm_used':False},'JD_REAL_NUMERIC_PROPOSAL_ORIGIN')
    typed=p.get('typed_proposal');need(type(typed) is dict and type(typed.get('node_label')) is str
      and 0<len(typed['node_label'])<=512,'JD_OBSERVED_NODE_LABEL')
    expected={'action':'type' if winner['role']=='TYPE_QUERY' else 'click','observation_id':winner['observation_id'],
      'package':PACKAGE,'node_id':winner['node_id'],'node_label':typed['node_label']}
    if winner['role']=='TYPE_QUERY':expected['text']=query
    need(same(typed,expected),'JD_EXACT_TYPED_ACTION_AND_LITERAL')
    return p,data['files'][path]['sha256']

def _returned(data,base,b,event,pending,observe,query):
    winner,packet,packetsha=pending;mid=winner['model_run_id'];r=event.get('receipt')
    need(type(r) is dict and match(UUID,r.get('attempt_id')),'JD_ORIGINAL_RETURN_ID');aid=r['attempt_id']
    need(event.get('attempt_id')==aid and event.get('model_run_id')==mid and event.get('proposal_sha256')==packetsha
      and event.get('numeric_state_committed') is False,'JD_DISPATCH_NOT_EFFECT')
    path=base+'attempt-'+aid+'.result.json';actual=record(data,path,event.get('receipt_sha256'))
    need(same(actual,r),'JD_ORIGINAL_RETURN_BYTES_JOIN');claim=record(data,base+'attempt-'+aid+'.claim.json')
    source=observe(winner['observation_id']);action='type' if winner['role']=='TYPE_QUERY' else 'click'
    for v in (claim,r):
        fields(v,{k:b[k] for k in ('task_id','owner_sha256','generation','authorization_sha256','target_sha256','display_id')},'JD_DISPATCH_ORIGINAL_SCOPE')
        fields(v,{'schema':'hepta.general-app-action-attempt.v1','attempt_id':aid,'model_run_id':mid,
          'action':action,'observation_id':source['observation_id'],'source_graph_sha256':source['graph_sha256'],
          'proposed_node_id':winner['node_id'],'actor_kind':'hcsn_numeric_typed_proposal','model_issued':True,
          'model_receipt_sha256':packetsha,'hcsn_checkpoint_sha256':CHECKPOINT,'hcsn_edit_epoch':1,
          'typed_literal_parameters':True,'language_model_generated_text':False,'hcsn_numeric_proposal_only':True,
          'physical_input':False,'requires_human_confirmation':False},'JD_ORIGINAL_TYPED_DISPATCH')
    fields(claim,{'dispatch_attempted':False,'accepted':None},'JD_CLAIM_BEFORE_INPUT')
    fields(r,{'dispatch_attempted':True,'accepted':True},'JD_ACCEPTED_INPUT')
    need('error' not in r and integer(r.get('finished_elapsed_ms')),'JD_RETURN_WITHOUT_ERROR')
    for k,v in claim.items():
        if k not in ('accepted','dispatch_attempted'):need(same(v,r.get(k)),'JD_IMMUTABLE_CLAIM_'+k)
    fresh=observe(r.get('fresh_observation_id'))
    need(fresh['observation_id']!=source['observation_id'] and source['finished_elapsed_ms']<=fresh['started_elapsed_ms']
      <=fresh['finished_elapsed_ms']<=r['finished_elapsed_ms']<b['original_work_deadline_elapsed_ms']
      and fresh['window_id']==source['window_id'] and fresh['window_set_sha256']==source['window_set_sha256']
      and fresh['task_id_android']==source['task_id_android'] and r.get('graph_sha256')==fresh['graph_sha256']
      and same(r.get('window_ownership'),fresh['window_after']),'JD_PREPARED_ORIGINAL_INPUT_ORDER')
    if winner['role']=='DISMISS_AUTHENTICATION':
        a=_authentication_dismisses(source)[0];z=_authentication_dismisses(fresh)[0]
        need(a['id']==winner['node_id']==r.get('proposed_node_id') and z['id']==r.get('node_id')
          and a['path']==z['path']==r.get('node_path'),'JD_ORIGINAL_CLOSE_TARGET_CONTINUITY')
        for v in (claim,r):fields(v,{'text_utf8_bytes':0,'text_sha256':None,
          'requires_human_confirmation':False},'JD_AUTHENTICATION_DISMISS_HAS_NO_TEXT')
    validate_prepared_input(_original,r,source,fresh,dict(b,task_id_android=source['task_id_android']),lambda ax:JD.nodes(ax)[0])
    if action=='type':need(r.get('text_sha256')==sha(query)
      and r.get('text_utf8_bytes')==len(query.encode()),'JD_EXACT_TYPED_UTF8')
    return source,r,data['files'][path]['sha256']

def _fresh(source,current,returned,b):
    need(current['observation_id']!=source['observation_id'] and current['started_elapsed_ms']>=returned,'JD_FRESH_READ_AFTER_RETURN')
    for key in ('task_id','parent_task_id','user_id','user_serial','full_uid','task_token_id'):
        need(same(source['window_after'].get(key),current['window_after'].get(key)),'JD_SAME_OWNED_EFFECT_WINDOW_'+key)

def _progress(ax):
    result=ax.get('literal_read_result')
    fields(result,{'schema':'hepta.general-read-task-result.v1','supported':True,'verified':False,
      'model_report_is_proof':False,'grants_action_authority':False},'JD_ORIGINAL_RESULT_FLAG_NOT_PROMOTED')
    p=result.get('jd_query_progress')
    if p is None:return None
    fields(p,{'schema':'hepta.jd-read-query-progress.v1','result_surface_verified':False,
      'model_report_is_proof':False,'grants_action_authority':False},'JD_ORIGINAL_PROGRESS_NOT_PRODUCT_PROOF')
    return p

def _query_join(p,source,returned):
    fields(p,{'literal_query_edit_accepted':True,'literal_query_readback_verified':True,'query_chain_current':True,
      'query_attempt_id':returned['attempt_id'],'query_source_observation_id':source['observation_id'],
      'query_source_graph_sha256':source['graph_sha256'],'query_returned_elapsed_ms':returned['finished_elapsed_ms']},'JD_ACTUAL_QUERY_EDIT_JOIN')

def _effect(role,source,current,returned,query,typed_source,typed_return):
    if role=='DISMISS_AUTHENTICATION':
        _authentication_dismisses(source)
        _authentication_fields(current,False)
        return True
    if role=='OPEN_SEARCH':return bool(_queries(current)) and current.get('jd_home_observed_roles') is None
    p=_progress(current)
    if p is None:return False
    if role=='TYPE_QUERY':
        good=all(p.get(k) is True for k in ('literal_query_edit_accepted','literal_query_readback_verified','query_chain_current'))
        if not good:return False
        _query_join(p,source,returned);query_fields=_queries(current)
        need(len(query_fields)==1 and query_fields[0]['text']==query and not query_fields[0]['showing_hint_text'],'JD_ACTUAL_LITERAL_FIELD_READBACK')
        old=JD.nodes(source)[0][returned['proposed_node_id']]
        for key in ('path','resource','class','hint'):need(query_fields[0][key]==old[key],'JD_SAME_TYPED_FIELD_'+key)
        return True
    good=p.get('submit_accepted_and_bound') is True and p.get('fresh_current_read_after_submit') is True
    if not good:return False
    need(typed_source is not None and typed_return is not None,'JD_PREVIOUS_VERIFIED_QUERY_EDIT')
    _query_join(p,typed_source,typed_return)
    fields(p.get('submit'),{'attempt_id':returned['attempt_id'],'source_observation_id':source['observation_id'],
      'source_graph_sha256':source['graph_sha256'],'returned_elapsed_ms':returned['finished_elapsed_ms']},'JD_ACTUAL_QUERY_SUBMIT_JOIN')
    return True

def _candidate(candidate,ax,b):
    fields(candidate,{k:b[k] for k in ('task_id','owner_sha256','generation','display_id','target_sha256')},'JD_RESULT_CANDIDATE_SCOPE')
    fields(candidate,{'schema':'hepta.hcsn-jd-result-candidate.v1','observation_id':ax['observation_id'],
      'graph_sha256':ax['graph_sha256'],'actual_query_progress':_progress(ax),
      'accepted_query_dispatch_joined':True,'fresh_ax_read_after_submit':True,
      'literal_fields_are_product_results':False,'product_price_attribution_verified':False,
      'original_result_verified':False,'independent_product_result_verified':False,
      'business_success_claimed':False,'grants_action_authority':False,'status':'partial',
      'reason':'jd_result_card_semantics_not_device_qualified'},'JD_ORIGINAL_CANDIDATE_FLAGS_UNCHANGED')
    literals=[];truncated=False
    for n in ax['nodes']:
        if not n['visible'] or n['password'] or n['editable'] or n['window']!=ax['window_id']:continue
        if not n['text'] and not n['description']:continue
        if len(n['text'].encode('utf-16-le','strict'))//2>256 or len(n['description'].encode('utf-16-le','strict'))//2>256:
            truncated=True;continue
        if len(literals)>=64:truncated=True;break
        literals.append({'node_id':n['id'],'path':n['path'],'resource':n['resource'],'text':n['text'],'description':n['description']})
    need(same(candidate.get('literal_ax_fields'),literals) and candidate.get('literal_fields_truncated') is truncated,'JD_LITERAL_PROJECTION_FROM_FULL_REAL_AX')

def _home_same_owned_task(original,current):
    for ax in (original,current):
        fields(ax.get('ordinary_authentication_surface_restriction'),{'authentication_page':False},
          'JD_HOME_NO_ORDINARY_AUTHENTICATION_SURFACE')
        fields(ax.get('read_only_authentication_restriction'),
          {'schema':'hepta.read-only-authentication-restriction.v1','authentication_page':False,
           'owner_sha256':ax['owner_sha256'],'graph_sha256':ax['graph_sha256'],
           'window_set_sha256':ax['window_set_sha256'],'grants_action_authority':False},
          'JD_HOME_NO_READ_ONLY_AUTHENTICATION_SURFACE')
    for key in ('task_id','generation','owner_sha256','authorization_sha256','target_sha256',
      'display_id','task_id_android','package'):
        need(same(original.get(key),current.get(key)),'JD_HOME_ORIGINAL_SCOPE_'+key)
    prior=original['window_after']
    for side in ('window_before','window_after'):
        now=current[side]
        for key in ('display_id','task_id','parent_task_id','user_id','user_serial','full_uid','task_token_id'):
            need(same(prior.get(key),now.get(key)),'JD_HOME_ORIGINAL_OWNERSHIP_'+key)

def _home_unclaimed_discard(data,base,b,pending,event,observe,state,decisions,actions,commits):
    need(pending is not None and pending[0]['role']=='OPEN_SEARCH'
      and decisions==1 and actions==0 and commits==0,'JD_HOME_DISCARD_ONLY_FIRST_UNCLAIMED_DECISION')
    winner,packet,packetsha=pending;source=observe(winner['observation_id'])
    fields(event,{'kind':'unclaimed_home_frame_rejection_discarded',
      'model_run_id':winner['model_run_id'],'numeric_proposal_sha256':packetsha,
      'observation_id':source['observation_id'],'graph_sha256':source['graph_sha256'],
      'typed_failure':'GENERAL_APP_FRAME_CHANGED_BEFORE_ACTION','maximum_recoveries':1,
      'claim_stamp_seen':False,'live_gate_unchanged':True,'action_attempts':0,'consumed_attempts':0,
      'numeric_state_sha256':float_hash(state),'numeric_state_committed':False,
      'input_replayed':False,'serialized_evidence_grants_authority':False},'JD_HOME_DISCARD_ORIGINAL_PROPOSAL')
    failed=observe(event.get('failed_observation_id'))
    need(failed['observation_id']!=source['observation_id']
      and event.get('failed_observation_sha256')==data['files'][base+'observation-'+failed['observation_id']+'.json']['sha256'],
      'JD_HOME_FAILED_COMPLETE_READ_BYTES')
    _home_same_owned_task(source,failed)
    need(source['graph_sha256']!=failed['graph_sha256'] or source['window_id']!=failed['window_id'],
      'JD_HOME_REAL_FRAME_CHANGE_REQUIRED')
    start=event.get('first_dispatch_started_elapsed_ms');deadline=event.get('original_read_deadline_elapsed_ms')
    need(integer(start) and integer(deadline) and source['finished_elapsed_ms']<=start
      and start-source['started_elapsed_ms']<90000 and start<=9223372036854775807-16000
      and source['started_elapsed_ms']<=9223372036854775807-90000
      and deadline==min(b['original_work_deadline_elapsed_ms'],start+16000,source['started_elapsed_ms']+90000)
      and start+1500<=deadline and start<=failed['started_elapsed_ms']<=failed['finished_elapsed_ms']<deadline,
      'JD_HOME_DISCARD_ORIGINAL_PREPARATION_DEADLINE')
    return {'source':source,'failed':failed,'deadline':deadline,'last':failed,'reads':0,'ready':None,
      'seen_read_ids':{source['observation_id'],failed['observation_id']},'replacement_selected':False}

def _home_target_continuity(source,current,proposed_id,current_id):
    """Same complete subtree as the inherited final-input consumer, without input."""
    old,_=JD.nodes(source);new,_=JD.nodes(current)
    a=old.get(proposed_id);z=new.get(current_id)
    need(a is not None and z is not None and a['path']==z['path'],'JD_HOME_ORIGINAL_TARGET_PATH')
    def subtree(rows,root):
        return {n['path'][len(root['path']):]:{k:v for k,v in n.items() if k not in ('id','parent','path')}
          for n in rows.values() if n['path']==root['path'] or n['path'].startswith(root['path']+'/')}
    need(same(subtree(old,a),subtree(new,z)),'JD_HOME_ORIGINAL_TARGET_SUBTREE')

def _home_click_hash(typed):
    # Exact ActionDecision.parse general-app click + GeneralAppConfirmation
    # encoding: Java UTF-16 lengths, null markers, and absent integer -1s.
    need(type(typed) is dict and set(typed)=={'action','observation_id','package','node_id','node_label'}
      and typed['action']=='click' and typed['package']==PACKAGE
      and all(type(v) is str for v in typed.values()),'JD_HOME_NODE_EXACT_CLICK_ACTION')
    values=['hepta.general-app-action.v1',typed['action'],typed['observation_id'],typed['package'],
      typed['node_id'],typed['node_label'],None,None,None,None,'-1','-1','-1']
    return sha(''.join(('-1:' if v is None else str(len(v.encode('utf-16-le','strict'))//2)+':'+v)+'\n'
      for v in values))

def _home_node_unclaimed_discard(data,base,b,pending,event,observe,state,decisions,actions,commits):
    # A stored claim stamp precedes finalInputRead. Only the live producer Gate
    # can authorize the later input; these original bytes grant no authority.
    need(pending is not None and pending[0]['role']=='OPEN_SEARCH'
      and decisions==1 and actions==0 and commits==0,'JD_HOME_NODE_ONLY_FIRST_UNCLAIMED_DECISION')
    winner,packet,packetsha=pending;source=observe(winner['observation_id'])
    fields(event,{'kind':'unclaimed_home_node_rejection_discarded',
      'model_run_id':winner['model_run_id'],'numeric_proposal_sha256':packetsha,
      'observation_id':source['observation_id'],'graph_sha256':source['graph_sha256'],
      'typed_failure':'GENERAL_APP_NODE_REFRESH_STALE','maximum_recoveries':1,
      'claim_stamp_seen':True,'dispatch_gate_unclaimed':True,'live_gate_unchanged':True,
      'action_attempts':0,'consumed_attempts':0,'numeric_state_sha256':float_hash(state),
      'numeric_state_committed':False,'input_replayed':False,
      'serialized_evidence_grants_authority':False},'JD_HOME_NODE_DISCARD_ORIGINAL_PROPOSAL')
    aid=event.get('attempt_id');need(match(UUID,aid) and digest(event.get('claim_sha256'))
      and digest(event.get('result_sha256')),'JD_HOME_NODE_ORIGINAL_ATTEMPT_HASHES')
    claim=record(data,base+'attempt-'+aid+'.claim.json',event['claim_sha256'])
    result=record(data,base+'attempt-'+aid+'.result.json',event['result_sha256'])
    failed=observe(event.get('failed_observation_id'))
    need(failed['observation_id']!=source['observation_id']
      and event.get('failed_observation_sha256')==data['files'][base+'observation-'+failed['observation_id']+'.json']['sha256'],
      'JD_HOME_NODE_FAILED_COMPLETE_READ_BYTES')
    _home_same_owned_task(source,failed)
    need(source['graph_sha256']==failed['graph_sha256'] and source['window_id']==failed['window_id']
      and source['window_set_sha256']==failed['window_set_sha256']
      and same(source['window_set'],failed['window_set']),'JD_HOME_NODE_EQUAL_ORIGINAL_COMPLETE_READS')
    for v in (claim,result):
        need({'accepted','confirmation_nonce','text_sha256'}.issubset(v),
          'JD_HOME_NODE_EXPLICIT_NULL_FIELDS')
        fields(v,{k:b[k] for k in ('task_id','owner_sha256','generation','authorization_sha256','target_sha256','display_id')},
          'JD_HOME_NODE_ATTEMPT_ORIGINAL_SCOPE')
        fields(v,{'schema':'hepta.general-app-action-attempt.v1','attempt_id':aid,
          'model_run_id':winner['model_run_id'],'model_receipt_sha256':packetsha,
          'observation_id':source['observation_id'],'fresh_observation_id':failed['observation_id'],
          'source_graph_sha256':source['graph_sha256'],'graph_sha256':failed['graph_sha256'],
          'source_window_set_sha256':source['window_set_sha256'],'window_id':source['window_id'],
          'task_id_android':source['task_id_android'],'window_ownership':failed['window_after'],
          'action':'click','proposed_node_id':winner['node_id'],'node_id':winner['node_id'],
          'node_path':JD.nodes(source)[0][winner['node_id']]['path'],
          'target_continuity':'same_live_ax_identity_and_subtree',
          'actor_kind':'hcsn_numeric_typed_proposal','model_issued':True,
          'hcsn_checkpoint_sha256':CHECKPOINT,'hcsn_edit_epoch':1,'typed_literal_parameters':True,
          'language_model_generated_text':False,'hcsn_numeric_proposal_only':True,
          'dispatch_attempted':False,'accepted':None,'physical_input':False,
          'requires_human_confirmation':False,'confirmation_nonce':None,
          'text_utf8_bytes':0,'text_sha256':None},'JD_HOME_NODE_ORIGINAL_UNCLAIMED_STAMP')
    need(not any(k in claim for k in ('error','finished_elapsed_ms','final_input_read','replay_allowed')),
      'JD_HOME_NODE_CLAIM_PRECEDES_FAILED_READ')
    for key,value in claim.items():
        need(key in result and same(value,result[key]),'JD_HOME_NODE_IMMUTABLE_CLAIM_'+key)
    need(set(result)==set(claim)|{'error','finished_elapsed_ms','replay_allowed','final_input_read'},
      'JD_HOME_NODE_EXACT_FAILED_READ_ADDITIONS')
    fields(result,{'error':'GENERAL_APP_NODE_REFRESH_STALE','replay_allowed':False},'JD_HOME_NODE_RESULT_IS_REJECTION')
    need(result.get('action_sha256')==_home_click_hash(packet.get('typed_proposal')),
      'JD_HOME_NODE_ORIGINAL_ACTION_HASH')
    _home_target_continuity(source,failed,winner['node_id'],result['node_id'])
    read=result.get('final_input_read')
    need(type(read) is dict and {'graph_sha256','window_set_sha256'}.issubset(read),
      'JD_HOME_NODE_EXPLICIT_INCOMPLETE_GRAPH')
    fields(read,{'schema':'hepta.general-app-final-input-read.v1','complete':False,
      'original_observation_finished_elapsed_ms':failed['finished_elapsed_ms'],
      'expected_graph_sha256':source['graph_sha256'],'expected_window_set_sha256':source['window_set_sha256'],
      'complete_graph_equality_required':False,'target_continuity':'same_live_ax_identity_and_subtree',
      'prepared_node_id':winner['node_id'],'graph_sha256':None,'window_set_sha256':None,
      'original_window_ownership':failed['window_after'],'proof_renewed':False,'graph_reads':1,
      'input_or_model_replayed':False,'freshness_ms':2500,'freshness_origin':'actual_final_read_start'},
      'JD_HOME_NODE_INCOMPLETE_ORIGINAL_FINAL_READ')
    start=event.get('first_dispatch_started_elapsed_ms');deadline=event.get('original_read_deadline_elapsed_ms')
    prep=read.get('original_preparation_deadline_elapsed_ms');limit=read.get('read_deadline_elapsed_ms')
    began=read.get('started_elapsed_ms');finished=read.get('finished_elapsed_ms');returned=result.get('finished_elapsed_ms')
    expires=failed['window_after'].get('expires_elapsed_ms')
    need(all(integer(v) for v in (start,deadline,prep,limit,began,finished,returned,expires))
      and same(event.get('original_preparation_deadline_elapsed_ms'),prep)
      and same(event.get('original_final_read_deadline_elapsed_ms'),limit)
      and source['finished_elapsed_ms']<=start<=failed['started_elapsed_ms']<=failed['finished_elapsed_ms']
      <=began<=finished<=returned<deadline<=expires
      and start-source['started_elapsed_ms']<90000 and start<=9223372036854775807-16000
      and source['started_elapsed_ms']<=9223372036854775807-90000
      and deadline==min(b['original_work_deadline_elapsed_ms'],start+16000,source['started_elapsed_ms']+90000,prep,limit)
      and start+1500<=deadline,'JD_HOME_NODE_ORIGINAL_MINIMUM_DEADLINE')
    return {'source':source,'failed':failed,'deadline':deadline,'last':failed,'reads':0,'ready':None,
      'seen_read_ids':{source['observation_id'],failed['observation_id']},'replacement_selected':False,
      'node_rejection':True,'rejected_attempt_id':aid,'original_node_id':winner['node_id'],
      'rejection_finished_elapsed_ms':returned}

def _home_loading_only(ax):
    if ax.get('jd_home_observed_roles') is not None or ax.get('click_nodes') or ax.get('editable_nodes'):return False
    progress=False
    for n in ax['nodes']:
        if not n['visible']:continue
        if n['password'] or n['editable'] or n['text'] or n['description']:return False
        if n['class']=='android.widget.ProgressBar' and n['enabled']:progress=True
    return progress

def _home_recovery_read(recovery,event,observe,request):
    need(recovery is not None and not recovery['replacement_selected'] and recovery['ready'] is None
      and recovery['reads']<8,'JD_HOME_BOUNDED_ORIGINAL_REOBSERVATION')
    current=observe(event.get('observation_id'));_home_same_owned_task(recovery['source'],current)
    fields(event,{'kind':'fresh_home_frame_read','sample':recovery['reads']+1,
      'graph_sha256':current['graph_sha256'],'original_read_deadline_elapsed_ms':recovery['deadline'],
      'numeric_state_committed':False,'input_replayed':False},'JD_HOME_FRESH_READ_EVENT')
    need(current['observation_id'] not in recovery['seen_read_ids']
      and recovery['last']['finished_elapsed_ms']<=current['started_elapsed_ms']
      <=current['finished_elapsed_ms']<recovery['deadline'],'JD_HOME_FRESH_ORDERED_READ_CLOCK')
    if recovery.get('node_rejection'):
        need(recovery['rejection_finished_elapsed_ms']<=current['started_elapsed_ms'],
          'JD_HOME_NODE_NEW_READ_AFTER_REJECTED_FINAL_READ')
    ready=current.get('jd_home_observed_roles') is not None and not _queries(current)
    if ready:
        target=_home(current,request)
        source=recovery['source']
        need(source['window_id']==current['window_id'] and source['window_set_sha256']==current['window_set_sha256']
          and same(source['window_set'],current['window_set']),'JD_HOME_RESTORED_ORIGINAL_COMPLETE_WINDOW')
        if recovery.get('node_rejection'):
            _home_target_continuity(source,current,recovery['original_node_id'],target['id'])
    loading=not ready and _home_loading_only(current)
    need(type(event.get('home_ready')) is bool and event['home_ready'] is ready
      and type(event.get('loading_only')) is bool and event['loading_only'] is loading,
      'JD_HOME_INDEPENDENT_SURFACE_CLASSIFICATION')
    # A failed producer may retain its final unexpected read, but never turn it into an action.
    recovery['seen_read_ids'].add(current['observation_id'])
    recovery['reads']+=1;recovery['last']=current;recovery['ready']=current if ready else None
    recovery['unexpected']=not (ready or loading)

def _home_return_deadline(recovery,role,receipt):
    if recovery is None or role!='OPEN_SEARCH':return
    need(recovery['replacement_selected'] and recovery['ready'] is not None,
      'JD_HOME_REPLACEMENT_REQUIRES_READY_READ')
    last=receipt.get('final_input_read')
    # The inherited reader retains its own declared deadline. Its complete
    # validator still runs above; this narrower live scope binds actual times.
    need(type(last) is dict and integer(last.get('started_elapsed_ms'))
      and integer(last.get('finished_elapsed_ms')) and integer(receipt.get('finished_elapsed_ms'))
      and recovery['ready']['finished_elapsed_ms']<=last['started_elapsed_ms']
      <=last['finished_elapsed_ms']<=receipt['finished_elapsed_ms']<recovery['deadline'],
      'JD_HOME_ACCEPTED_INPUT_WITHIN_ORIGINAL_PREPARATION_DEADLINE')

def _home_new_round_scope(source,current):
    _home_same_owned_task(source,current)
    need(source['window_id']==current['window_id']
      and source['window_set_sha256']==current['window_set_sha256']
      and same(source['window_set'],current['window_set']),'JD_NEW_HOME_SAME_COMPLETE_WINDOW')

def _home_new_round_prepare(start,source,work):
    need(integer(start) and integer(work) and 0<=source['started_elapsed_ms']<=source['finished_elapsed_ms']<=start
      and start-source['started_elapsed_ms']<90000 and start<=9223372036854775807-16000
      and source['started_elapsed_ms']<=9223372036854775807-90000,'JD_NEW_HOME_PREPARATION_CLOCK')
    deadline=min(work,start+16000,source['started_elapsed_ms']+90000)
    need(start+1500<=deadline,'JD_NEW_HOME_PREPARATION_MINIMUM')
    return deadline

def _home_retired_proposal(data,base,b,pending,event,observe,state,decisions,actions,commits,last_commit):
    need(pending is not None and pending[0]['role']=='OPEN_SEARCH'
      and actions==commits and actions in (0,1) and decisions==actions+1,
      'JD_NEW_HOME_EXACT_UNCLAIMED_PREFIX')
    winner,packet,packetsha=pending;source=observe(winner['observation_id'])
    rid=event.get('retirement_id');need(match(UUID,rid),'JD_NEW_HOME_RETIREMENT_ID')
    fields(event,{'kind':'unclaimed_home_proposal_retired_for_new_round',
      'model_run_id':winner['model_run_id'],'numeric_proposal_sha256':packetsha,
      'observation_id':source['observation_id'],'graph_sha256':source['graph_sha256'],
      'typed_failure':'GENERAL_APP_ACTION_GENERAL_APP_AX_CONTINUITY_TARGET_STATE_CHANGED',
      'maximum_retirements':1,'old_pending_retired':True,'claim_stamp_seen':False,
      'live_gate_unchanged':True,'action_attempts':actions,'consumed_attempts':actions,
      'retired_proposal_action_attempts':0,'retired_proposal_consumed_attempts':0,
      'retired_proposal_dispatch_attempted':False,'typed_numeric_decisions':decisions,
      'actual_gpu_forward_calls':decisions*2,'model_rounds':decisions,
      'numeric_state_sha256':float_hash(state),'numeric_state_committed':False,'input_replayed':False,
      'old_proposal_deadline_extended':False,'dispatch_gate_replaced':False,'task_or_lease_replaced':False,
      'serialized_evidence_grants_authority':False,
      'original_work_deadline_elapsed_ms':b['original_work_deadline_elapsed_ms']},'JD_NEW_HOME_RETIREMENT_ORIGIN')
    prior={'prior_verified_effect_role':None,'prior_verified_effect_attempt_id':None,
      'prior_verified_effect_observation_id':None,'prior_verified_effect_state_sha256':None}
    if actions:
        need(last_commit is not None and last_commit['annotated']
          and last_commit['role']=='DISMISS_AUTHENTICATION'
          and last_commit['observation_id']==source['observation_id']
          and last_commit['state_sha256']==float_hash(state),'JD_NEW_HOME_VERIFIED_DISMISS_PREFIX')
        prior=dict(zip(prior,('DISMISS_AUTHENTICATION',last_commit['attempt_id'],
          source['observation_id'],last_commit['state_sha256'])))
    else:need(last_commit is None,'JD_NEW_HOME_NO_UNDECLARED_PRIOR_COMMIT')
    fields(event,prior,'JD_NEW_HOME_EXACT_PRIOR_EFFECT_JOIN')
    failed=observe(event.get('failed_observation_id'));_home_new_round_scope(source,failed)
    need(failed['observation_id']!=source['observation_id'] and failed['graph_sha256']!=source['graph_sha256']
      and event.get('failed_observation_sha256')==data['files'][base+'observation-'+failed['observation_id']+'.json']['sha256'],
      'JD_NEW_HOME_ORIGINAL_FAILED_READ_BYTES')
    old,_=JD.nodes(source);new,_=JD.nodes(failed);target=old[winner['node_id']]
    current=[n for n in new.values() if n['path']==target['path']]
    need(len(current)==1,'JD_NEW_HOME_FAILED_TARGET_PATH')
    def subtree(rows,root):
        return {n['path'][len(root['path']):]:{k:v for k,v in n.items() if k not in ('id','parent','path')}
          for n in rows.values() if n['path']==root['path'] or n['path'].startswith(root['path']+'/')}
    need(not same(subtree(old,target),subtree(new,current[0])),'JD_NEW_HOME_REAL_TARGET_STATE_CHANGE')
    start=event.get('first_dispatch_started_elapsed_ms');work=b['original_work_deadline_elapsed_ms']
    old_deadline=_home_new_round_prepare(start,source,work)
    need(same(event.get('old_preparation_deadline_elapsed_ms'),old_deadline),'JD_NEW_HOME_OLD_DEADLINE_UNMODIFIED')
    retired=event.get('retired_elapsed_ms')
    need(integer(retired) and failed['finished_elapsed_ms']<old_deadline
      and start<=failed['started_elapsed_ms']<=failed['finished_elapsed_ms']
      <=retired<work,'JD_NEW_HOME_RETIREMENT_TIME')
    return {'retirement_id':rid,'retired_model':winner['model_run_id'],'source':source,'failed':failed,
      'retired_at':retired,'old_deadline':old_deadline,'work_deadline':work,'state_sha256':float_hash(state),
      'decisions':decisions,'actions':actions,'commits':commits,'stage':'retired','reads':0,
      'ready':None,'ready_flag':False}

def _home_new_round_read(round,event,observe,request,state,decisions,actions,commits):
    need(round is not None and round['stage']=='retired' and round['reads']==0,
      'JD_NEW_HOME_EXACTLY_ONE_FULL_READ')
    need(decisions==round['decisions'] and actions==round['actions'] and commits==round['commits']
      and float_hash(state)==round['state_sha256'],'JD_NEW_HOME_NO_COUNTER_OR_STATE_RESET')
    current=observe(event.get('observation_id'));_home_new_round_scope(round['source'],current)
    fields(event,{'kind':'fresh_home_new_round_read','retirement_id':round['retirement_id'],
      'retired_model_run_id':round['retired_model'],'sample':1,'graph_sha256':current['graph_sha256'],
      'original_work_deadline_elapsed_ms':round['work_deadline'],'numeric_state_sha256':round['state_sha256'],
      'action_attempts':actions,'consumed_attempts':actions,'model_rounds':decisions,
      'numeric_state_committed':False,'input_replayed':False},'JD_NEW_HOME_FRESH_READ_ORIGIN')
    need(current['observation_id'] not in (round['source']['observation_id'],round['failed']['observation_id'])
      and round['retired_at']<=current['started_elapsed_ms']<=current['finished_elapsed_ms']<round['work_deadline'],
      'JD_NEW_HOME_FRESH_READ_ORDER')
    ready=current.get('jd_home_observed_roles') is not None and not _queries(current)
    if ready:_home(current,request)
    need(type(event.get('home_ready')) is bool and event['home_ready'] is ready,'JD_NEW_HOME_INDEPENDENT_READY')
    round.update(stage='read',reads=1,ready=current,ready_flag=ready)

def _home_new_round_numeric(round,block,source,b):
    need(round['stage']=='read' and round['ready_flag'] and round['ready'] is not None
      and source['observation_id']==round['ready']['observation_id']
      and block[0].get('role')=='OPEN_SEARCH','JD_NEW_HOME_DECISION_REQUIRES_READY_READ')
    need(source['finished_elapsed_ms']<=9223372036854775807-1500,'JD_NEW_HOME_SELECTION_CLOCK')
    deadline=min(source['finished_elapsed_ms']+1500,b['original_work_deadline_elapsed_ms'])
    need(all(integer(e.get('original_deadline_elapsed_ms')) and e['original_deadline_elapsed_ms']==deadline
      and e.get('model_run_id')!=round['retired_model'] for e in block),'JD_NEW_HOME_NEW_MODEL_ORIGINAL_SELECTION_WINDOW')

def _home_new_round_selected(round,event,pending,b,state,decisions,actions,commits):
    need(round is not None and round['stage']=='read' and round['ready_flag'] and pending is not None
      and pending[0]['role']=='OPEN_SEARCH' and decisions==round['decisions']+1
      and actions==round['actions'] and commits==round['commits'] and float_hash(state)==round['state_sha256'],
      'JD_NEW_HOME_ONE_NEW_DECISION_NO_STATE_COMMIT')
    winner,packet,packetsha=pending;source=round['ready']
    need(winner['model_run_id']!=round['retired_model'] and winner['observation_id']==source['observation_id'],
      'JD_NEW_HOME_NEW_MODEL_AND_SOURCE')
    selection=min(source['finished_elapsed_ms']+1500,b['original_work_deadline_elapsed_ms'])
    fields(event,{'kind':'new_home_round_proposal_selected','retirement_id':round['retirement_id'],
      'retired_model_run_id':round['retired_model'],'model_run_id':winner['model_run_id'],
      'numeric_proposal_sha256':packetsha,'observation_id':source['observation_id'],'graph_sha256':source['graph_sha256'],
      'model_rounds':decisions,'selection_deadline_elapsed_ms':selection,
      'original_work_deadline_elapsed_ms':round['work_deadline'],'numeric_state_sha256':round['state_sha256'],
      'numeric_state_committed':False,'input_replayed':False,'old_proposal_deadline_extended':False},
      'JD_NEW_HOME_SELECTED_PROPOSAL_JOIN')
    round.update(stage='selected',model=winner['model_run_id'],proposal_sha256=packetsha,selection_deadline=selection)

def _home_new_round_admitted(round,event,pending,b):
    need(round is not None and round['stage']=='selected' and pending is not None
      and pending[0]['model_run_id']==round['model'] and pending[2]==round['proposal_sha256'],
      'JD_NEW_HOME_ADMISSION_REQUIRES_CURRENT_SELECTED')
    source=round['ready'];start=event.get('preparation_started_elapsed_ms')
    deadline=_home_new_round_prepare(start,source,round['work_deadline'])
    need(start<round['selection_deadline'],'JD_NEW_HOME_ADMISSION_BEFORE_SELECTION_EXPIRY')
    fields(event,{'kind':'new_home_round_dispatch_admitted','retirement_id':round['retirement_id'],
      'retired_model_run_id':round['retired_model'],'model_run_id':round['model'],
      'numeric_proposal_sha256':round['proposal_sha256'],'observation_id':source['observation_id'],
      'graph_sha256':source['graph_sha256'],'preparation_deadline_elapsed_ms':deadline,
      'selection_deadline_elapsed_ms':round['selection_deadline'],
      'original_work_deadline_elapsed_ms':round['work_deadline'],
      'numeric_state_committed':False,'input_replayed':False,'old_proposal_deadline_extended':False},
      'JD_NEW_HOME_ORIGINAL_DISPATCH_ADMISSION')
    round.update(stage='admitted',admission_started=start,admission_deadline=deadline)

def _home_new_round_returned(round,pending,returned):
    if round is None or pending[0]['role']!='OPEN_SEARCH':return
    need(round['stage']=='admitted' and pending[0]['model_run_id']==round['model']
      and pending[2]==round['proposal_sha256'],'JD_NEW_HOME_RETURN_REQUIRES_ADMISSION')
    receipt=returned[1];read=receipt.get('final_input_read')
    need(type(read) is dict and integer(read.get('started_elapsed_ms'))
      and integer(read.get('finished_elapsed_ms')) and integer(receipt.get('finished_elapsed_ms'))
      and round['admission_started']<=read['started_elapsed_ms']<=read['finished_elapsed_ms']
      <=receipt['finished_elapsed_ms']<round['admission_deadline'],'JD_NEW_HOME_ORIGINAL_RETURN_IN_NEW_PREPARATION_WINDOW')
    round['stage']='returned'


# A single full preparation before the HOME model proposal. Legacy recovery
# functions above keep their original 16s contract and rejection rules.
def _prepared_home_common(p,event):
    fields(event,p['common'],'JD_PREPARED_HOME_IMMUTABLE_PREPARATION')

def _prepared_home_start(event,b,observe,request,state,decisions,actions,commits,last_commit):
    need(actions==commits and actions in (0,1) and decisions==actions,
      'JD_PREPARED_HOME_UNSELECTED_PREFIX')
    pid=event.get('preparation_id');need(match(UUID,pid),'JD_PREPARED_HOME_PREPARATION_ID')
    anchor=observe(event.get('source_observation_id'));current=observe(event.get('observation_id'))
    _home_new_round_scope(anchor,current)
    need(anchor['observation_id']!=current['observation_id'],'JD_PREPARED_HOME_DISTINCT_FULL_READ')
    start=event.get('preparation_started_elapsed_ms');work=b['original_work_deadline_elapsed_ms']
    lease=b['original_lease_deadline_elapsed_ms']
    need(integer(lease) and lease>=work,'JD_PREPARED_HOME_ORIGINAL_LEASE')
    deadline=min(_home_new_round_prepare(start,anchor,work),lease)
    before=current['window_before'];after=current['window_after']
    expiry=before.get('expires_elapsed_ms');observed=after.get('observed_elapsed_ms');end=after.get('expires_elapsed_ms')
    need(all(integer(v) for v in (expiry,observed,end))
      and start<=observed<=current['finished_elapsed_ms']<expiry
      and 0<end-observed<=10000,'JD_PREPARED_HOME_ORIGINAL_PROOF_CLOCK')
    input_deadline=min(deadline,expiry,end)
    need(start<=current['started_elapsed_ms']<=current['finished_elapsed_ms']<input_deadline,
      'JD_PREPARED_HOME_FULL_READ_INSIDE_ORIGINAL_WINDOW')
    common={'preparation_id':pid,
      'source_observation_id':anchor['observation_id'],'source_graph_sha256':anchor['graph_sha256'],
      'observation_id':current['observation_id'],'graph_sha256':current['graph_sha256'],
      'preparation_started_elapsed_ms':start,'preparation_deadline_elapsed_ms':deadline,
      'input_deadline_elapsed_ms':input_deadline,'original_work_deadline_elapsed_ms':work,
      'original_lease_deadline_elapsed_ms':lease,'before_proof_sha256':before['proof_sha256'],
      'after_proof_sha256':after['proof_sha256'],'proof_observed_elapsed_ms':observed,
      'proof_expires_elapsed_ms':end,'before_proof_expires_elapsed_ms':expiry,
      'window_id':current['window_id'],'task_id_android':current['task_id_android'],
      'display_id':current['display_id'],'window_set_sha256':current['window_set_sha256'],
      'numeric_state_sha256':float_hash(state),'action_attempts':actions,'consumed_attempts':actions,
      'typed_numeric_decisions_before':decisions,'actual_gpu_forward_calls_before':decisions*2,
      'verified_effects_before':commits,'complete_preparation_before_model':True,'new_proposal_only':True,
      'same_live_proof_objects':True,'serialized_evidence_grants_authority':False,
      'numeric_state_committed':False,'input_replayed':False,'proof_deadline_extended':False,
      'preparation_deadline_extended':False}
    fields(event,dict(common,kind='home_prepared_before_model'),'JD_PREPARED_HOME_ORIGINAL_COMPLETE_READ')
    prior={'prior_verified_effect_role':None,'prior_verified_effect_attempt_id':None,
      'prior_verified_effect_observation_id':None,'prior_verified_effect_state_sha256':None}
    if actions:
        need(last_commit is not None and last_commit['annotated']
          and last_commit['role']=='DISMISS_AUTHENTICATION'
          and last_commit['observation_id']==anchor['observation_id']
          and last_commit['state_sha256']==float_hash(state),'JD_PREPARED_HOME_VERIFIED_PREFIX')
        prior=dict(zip(prior,('DISMISS_AUTHENTICATION',last_commit['attempt_id'],
          anchor['observation_id'],last_commit['state_sha256'])))
    else:need(last_commit is None,'JD_PREPARED_HOME_NO_UNDECLARED_EFFECT')
    fields(event,prior,'JD_PREPARED_HOME_EXACT_PRIOR_EFFECT')
    ready=current.get('jd_home_observed_roles') is not None and not _queries(current)
    if ready:_home(current,request)
    need(type(event.get('home_ready')) is bool and event['home_ready'] is ready,
      'JD_PREPARED_HOME_INDEPENDENT_READY')
    return {'common':common,'source':current,'anchor':anchor,'stage':'read','ready':ready,
      'decisions':decisions,'actions':actions,'commits':commits,'state':float_hash(state),
      'deadline':input_deadline,'preparation_deadline':deadline}

def _prepared_home_numeric(p,block,source,b):
    need(p['stage']=='read' and p['ready'] and block[0].get('role')=='OPEN_SEARCH'
      and source['observation_id']==p['source']['observation_id'],
      'JD_PREPARED_HOME_MODEL_USES_PREPARED_LIVE_SOURCE')
    selection=min(source['finished_elapsed_ms']+1500,b['original_work_deadline_elapsed_ms'],p['deadline'])
    need(source['finished_elapsed_ms']<selection
      and all(integer(e.get('original_deadline_elapsed_ms'))
        and e['original_deadline_elapsed_ms']==selection for e in block),
      'JD_PREPARED_HOME_NO_SELECTION_OR_PROOF_RENEWAL')

def _prepared_home_selected(p,event,pending,b,state,decisions,actions,commits):
    need(p is not None and p['stage']=='read' and p['ready'] and pending is not None
      and pending[0]['role']=='OPEN_SEARCH' and decisions==p['decisions']+1
      and actions==p['actions'] and commits==p['commits'] and float_hash(state)==p['state'],
      'JD_PREPARED_HOME_ONE_SELECTION_NO_COMMIT')
    _prepared_home_common(p,event);winner,packet,packetsha=pending;source=p['source']
    selection=min(source['finished_elapsed_ms']+1500,b['original_work_deadline_elapsed_ms'],p['deadline'])
    fields(event,{'kind':'prepared_home_proposal_selected','model_run_id':winner['model_run_id'],
      'numeric_proposal_sha256':packetsha,'model_rounds':decisions,'selection_deadline_elapsed_ms':selection},
      'JD_PREPARED_HOME_PROPOSAL_JOIN')
    need(winner['observation_id']==source['observation_id'],'JD_PREPARED_HOME_NO_SOURCE_SUBSTITUTION')
    p.update(stage='selected',model=winner['model_run_id'],proposal_sha256=packetsha,selection=selection)

def _prepared_home_admitted(p,event,pending):
    need(p is not None and p['stage']=='selected' and pending is not None
      and pending[0]['model_run_id']==p['model'] and pending[2]==p['proposal_sha256'],
      'JD_PREPARED_HOME_ONE_SELECTED_ADMISSION')
    _prepared_home_common(p,event);start=event.get('dispatch_started_elapsed_ms')
    need(integer(start) and p['source']['finished_elapsed_ms']<=start<p['selection'],
      'JD_PREPARED_HOME_ADMISSION_CLOCK')
    fields(event,{'kind':'prepared_home_dispatch_admitted','model_run_id':p['model'],
      'numeric_proposal_sha256':p['proposal_sha256'],'selection_deadline_elapsed_ms':p['selection'],
      'dispatch_deadline_elapsed_ms':p['deadline']},'JD_PREPARED_HOME_DEADLINE_NOT_RESTARTED')
    p.update(stage='admitted',admitted=start)

def _prepared_home_returned(p,pending,returned,observe):
    if p is None or pending[0]['role']!='OPEN_SEARCH':return
    need(p['stage']=='admitted' and pending[0]['model_run_id']==p['model']
      and pending[2]==p['proposal_sha256'],'JD_PREPARED_HOME_RETURN_AFTER_ADMISSION')
    source=p['source'];receipt=returned[1];fresh=observe(receipt.get('fresh_observation_id'))
    _home_new_round_scope(source,fresh)
    need(fresh['observation_id']!=source['observation_id']
      and p['admitted']<=fresh['started_elapsed_ms']<=fresh['finished_elapsed_ms']
      <=receipt['finished_elapsed_ms']<p['deadline'],'JD_PREPARED_HOME_UNEXTENDED_INPUT_WINDOW')
    for side in ('window_before','window_after'):
        need(same(fresh[side],source[side]),'JD_PREPARED_HOME_ORIGINAL_PROOF_NOT_REPLACED')
    detail=fresh.get('hcsn_jd_prepared_home');_prepared_home_common(p,detail)
    fields(detail,{'phase':'new_complete_ax_under_original_live_preparation'},
      'JD_PREPARED_HOME_NEW_AX_NOT_SERIALIZED_AUTHORITY')
    read=receipt.get('final_input_read')
    need(type(read) is dict,'JD_PREPARED_HOME_ORIGINAL_FINAL_INPUT')
    fields(read,{'original_preparation_deadline_elapsed_ms':p['deadline'],'proof_renewed':False},
      'JD_PREPARED_HOME_ORIGINAL_FINAL_INPUT_CLOCK')
    need(integer(read.get('started_elapsed_ms')) and integer(read.get('finished_elapsed_ms'))
      and fresh['finished_elapsed_ms']<=read['started_elapsed_ms']<=read['finished_elapsed_ms']
      <=receipt['finished_elapsed_ms']<p['deadline'],'JD_PREPARED_HOME_FINAL_READ_WITHIN_PREPARATION')
    p['stage']='returned'

def _policy(data,base,b,terminal,w,query,observe):
    events=w['events'];state=[.5]*64;pending=None;returned=None;last_read=None
    typed_source=None;typed_return=None;decisions=0;commits=0;actions=0;read_count=0
    seen_models=set();seen_attempts=set();seen_roles=set();next_role=None;result_ax=None;index=0
    home_recovery=None;home_discards=0;authentication_attempts=0;authentication_commits=0
    new_home_round=None;home_retirements=0;last_commit=None;prepared_home=None
    while index<len(events):
        e=events[index];kind=e.get('kind')
        if kind=='actual_hcsn_numeric_candidate':
            need(pending is None and returned is None,'JD_NO_REPLACING_UNVERIFIED_STATE');block=[]
            while index<len(events) and events[index].get('kind')=='actual_hcsn_numeric_candidate':
                block.append(events[index]);index+=1
                if block[-1].get('role')=='OBSERVE':break
            ax=observe(block[0].get('observation_id'))
            if block[0].get('role')=='DISMISS_AUTHENTICATION':
                need(authentication_attempts==0 and decisions==0 and actions==0 and commits==0
                  and not seen_roles and home_recovery is None and len(block)==2,
                  'JD_AUTHENTICATION_DISMISS_ONLY_ONCE_BEFORE_QUERY')
                authentication_attempts=1
            if home_recovery is not None and not home_recovery['replacement_selected']:
                ready=home_recovery['ready']
                need(ready is not None and not home_recovery.get('unexpected')
                  and ax['observation_id']==ready['observation_id'] and block[0].get('role')=='OPEN_SEARCH'
                  and all(integer(e.get('original_deadline_elapsed_ms')) and
                    ax['finished_elapsed_ms']<e['original_deadline_elapsed_ms']<=home_recovery['deadline']
                    for e in block),'JD_HOME_NEW_MODEL_DECISION_WITHIN_ORIGINAL_DEADLINE')
                home_recovery['replacement_selected']=True
            if new_home_round is not None and new_home_round['stage'] in ('retired','read'):
                _home_new_round_numeric(new_home_round,block,ax,b)
            if prepared_home is not None and prepared_home['stage']=='read':
                _prepared_home_numeric(prepared_home,block,ax,b)
            winner=_group(block,state,ax,query,w['owner_request'],terminal.get('max_model_rounds'),actions,commits,w.get('error'))
            if winner is None:need(index==len(events),'JD_ABSTENTION_TERMINATES');break
            role=winner['role'];need(role not in seen_roles and ((next_role is None and role in ('DISMISS_AUTHENTICATION','OPEN_SEARCH','TYPE_QUERY'))
              or role==next_role),'JD_FINITE_VERIFIED_PHASE_ORDER')
            mid=winner['model_run_id'];need(mid not in seen_models,'JD_ONE_USE_MODEL_PROPOSAL');seen_models.add(mid);seen_roles.add(role)
            packet,packetsha=_proposal(data,base,b,block,winner,query);pending=(winner,packet,packetsha);decisions+=1
            continue
        index+=1
        if kind=='home_prepared_before_model':
            need(prepared_home is None and home_recovery is None and new_home_round is None
              and home_discards==home_retirements==0 and pending is None and returned is None,
              'JD_PREPARED_HOME_ONE_NEW_UNSELECTED_PREPARATION')
            prepared_home=_prepared_home_start(e,b,observe,w['owner_request'],state,decisions,actions,commits,last_commit)
            if not prepared_home['ready']:
                need(index==len(events) and w.get('error') is not None,'JD_PREPARED_HOME_UNREADY_STOPS')
        elif kind=='prepared_home_proposal_selected':
            need(returned is None,'JD_PREPARED_HOME_SELECTION_BEFORE_INPUT')
            _prepared_home_selected(prepared_home,e,pending,b,state,decisions,actions,commits)
        elif kind=='prepared_home_dispatch_admitted':
            need(returned is None,'JD_PREPARED_HOME_ADMISSION_BEFORE_INPUT')
            _prepared_home_admitted(prepared_home,e,pending)
        elif kind=='unclaimed_home_proposal_retired_for_new_round':
            need(prepared_home is None,'JD_PREPARED_HOME_NO_LEGACY_RETIREMENT_MIXING')
            need(home_recovery is None and home_discards==0 and home_retirements==0 and returned is None,
              'JD_HOME_ONE_DISTINCT_RETIREMENT')
            need(integer(terminal.get('max_model_rounds')) and decisions<terminal['max_model_rounds'],
              'JD_NEW_HOME_ORIGINAL_MODEL_ROUND_AVAILABLE')
            new_home_round=_home_retired_proposal(data,base,b,pending,e,observe,state,decisions,actions,commits,last_commit)
            home_retirements=1;pending=None;seen_roles.remove('OPEN_SEARCH');next_role='OPEN_SEARCH'
        elif kind=='fresh_home_new_round_read':
            need(pending is None and returned is None,'JD_NEW_HOME_READ_WITHOUT_PENDING_INPUT')
            _home_new_round_read(new_home_round,e,observe,w['owner_request'],state,decisions,actions,commits)
            if not new_home_round['ready_flag']:
                need(index==len(events) and w.get('error') is not None,'JD_NEW_HOME_UNREADY_TERMINATES')
        elif kind=='new_home_round_proposal_selected':
            need(returned is None,'JD_NEW_HOME_SELECTION_BEFORE_RETURN')
            _home_new_round_selected(new_home_round,e,pending,b,state,decisions,actions,commits)
        elif kind=='new_home_round_dispatch_admitted':
            need(returned is None,'JD_NEW_HOME_ADMISSION_BEFORE_RETURN')
            _home_new_round_admitted(new_home_round,e,pending,b)
        elif kind in ('unclaimed_home_frame_rejection_discarded','unclaimed_home_node_rejection_discarded'):
            need(prepared_home is None,'JD_PREPARED_HOME_NO_LEGACY_RECOVERY_MIXING')
            need(new_home_round is None and home_discards==0 and returned is None,'JD_HOME_ONE_UNCLAIMED_DISCARD')
            if kind=='unclaimed_home_node_rejection_discarded':
                home_recovery=_home_node_unclaimed_discard(data,base,b,pending,e,observe,state,decisions,actions,commits)
                aid=home_recovery['rejected_attempt_id']
                need(aid not in seen_attempts,'JD_NO_INPUT_REPLAY');seen_attempts.add(aid)
            else:
                home_recovery=_home_unclaimed_discard(data,base,b,pending,e,observe,state,decisions,actions,commits)
            home_discards=1;pending=None;seen_roles.remove('OPEN_SEARCH');next_role='OPEN_SEARCH'
        elif kind=='fresh_home_frame_read':
            need(new_home_round is None and pending is None and returned is None and actions==0 and commits==0,
              'JD_HOME_READ_WITHOUT_PENDING_INPUT_OR_STATE')
            _home_recovery_read(home_recovery,e,observe,w['owner_request'])
            if home_recovery.get('unexpected'):need(index==len(events) and w.get('error') is not None,
              'JD_HOME_UNEXPECTED_READ_TERMINATES')
        elif kind=='original_dispatch_returned':
            need(pending is not None and returned is None,'JD_ONE_CURRENT_DISPATCH')
            returned=_returned(data,base,b,e,pending,observe,query)
            _home_return_deadline(home_recovery,pending[0]['role'],returned[1])
            _home_new_round_returned(new_home_round,pending,returned)
            _prepared_home_returned(prepared_home,pending,returned,observe)
            need(returned[1]['attempt_id'] not in seen_attempts,'JD_NO_INPUT_REPLAY');seen_attempts.add(returned[1]['attempt_id'])
            actions+=1;last_read=None;read_count=0
        elif kind=='fresh_effect_read':
            need(pending is not None and returned is not None and read_count<8,'JD_BOUNDED_EFFECT_READ_AFTER_DISPATCH')
            role=pending[0]['role'];fields(e,{'expected_effect':role,'business_result_verified':False,
              'numeric_state_committed':False},'JD_EFFECT_READ_IS_NOT_STATE_COMMIT')
            current=observe(e.get('observation_id'));need(current['graph_sha256']==e.get('graph_sha256'),'JD_EFFECT_GRAPH')
            _fresh(returned[0],current,returned[1]['finished_elapsed_ms'],b)
            if last_read is not None:need(current['observation_id']!=last_read[0]['observation_id']
              and current['started_elapsed_ms']>=last_read[0]['finished_elapsed_ms'],'JD_DISTINCT_ORDERED_EFFECT_READS')
            actual=_effect(role,returned[0],current,returned[1],query,typed_source,typed_return)
            need(type(e.get('effect_readback_condition')) is bool and e['effect_readback_condition'] is actual,'JD_INDEPENDENT_EFFECT_CONDITION')
            last_read=(current,actual);read_count+=1
        elif kind=='verified_effect_numeric_commit':
            need(pending is not None and returned is not None and last_read is not None and last_read[1]
              and pending[0]['role'] in ('DISMISS_AUTHENTICATION','OPEN_SEARCH','TYPE_QUERY'),'JD_ONLY_VERIFIED_FIELD_BRANCH_COMMITS')
            winner=pending[0];fields(e,{'observation_id':last_read[0]['observation_id'],'model_run_id':winner['model_run_id'],
              'role':winner['role'],'accepted_receipt_sha256':returned[2],'numeric_state_committed':True},'JD_ORIGINAL_ACCEPTED_EFFECT_COMMIT')
            state=winner['next_state'];need(e.get('state_sha256')==float_hash(state),'JD_SELECTED_BRANCH_HASH')
            annotated='verified_effect_attempt_id' in e
            if annotated:need(e['verified_effect_attempt_id']==returned[1]['attempt_id'],'JD_VERIFIED_EFFECT_ATTEMPT_JOIN')
            last_commit={'role':winner['role'],'observation_id':last_read[0]['observation_id'],
              'attempt_id':returned[1]['attempt_id'],'state_sha256':float_hash(state),'annotated':annotated}
            commits+=1
            if new_home_round is not None and winner['role']=='OPEN_SEARCH':
                need(new_home_round['stage']=='returned','JD_NEW_HOME_COMMIT_AFTER_ORIGINAL_RETURN')
                new_home_round['stage']='committed'
            if prepared_home is not None and winner['role']=='OPEN_SEARCH':
                need(prepared_home['stage']=='returned','JD_PREPARED_HOME_COMMIT_AFTER_INPUT')
                prepared_home['stage']='committed'
            if winner['role']=='DISMISS_AUTHENTICATION':
                need(authentication_attempts==1 and authentication_commits==0,'JD_ONE_VERIFIED_AUTHENTICATION_DISMISS')
                authentication_commits=1;next_role=None
            else:next_role='TYPE_QUERY' if winner['role']=='OPEN_SEARCH' else 'SEARCH'
            if winner['role']=='TYPE_QUERY':typed_source,typed_return=returned[0],returned[1]
            pending=None;returned=None;last_read=None
        elif kind=='accepted_search_and_fresh_read_result_unverified':
            need(pending is not None and pending[0]['role']=='SEARCH' and returned is not None and last_read is not None
              and last_read[1] and index==len(events) and e.get('numeric_state_committed') is False,'JD_SEARCH_BRANCH_REMAINS_PENDING')
            result_ax=last_read[0]
            need(e.get('observation_id')==result_ax['observation_id'] and e.get('graph_sha256')==result_ax['graph_sha256']
              and same(e.get('result_candidate'),w.get('result_candidate')),'JD_CANDIDATE_FINAL_READ_JOIN')
            _candidate(w['result_candidate'],result_ax,b)
        else:need(False,'JD_UNKNOWN_POLICY_EVENT_'+str(kind))
    need(w.get('typed_numeric_decisions')==decisions and w.get('verified_input_effects')==commits
      and w.get('state_sha256')==float_hash(state) and w.get('numeric_branch_pending') is (pending is not None),
      'JD_ACTUAL_COUNTERS_AND_STATE')
    need(terminal.get('model_rounds')==decisions and integer(terminal.get('action_attempts'))
      and integer(terminal.get('max_model_rounds')) and decisions<=terminal['max_model_rounds']
      and actions<=terminal['action_attempts']<=decisions<=3+home_discards+home_retirements+authentication_attempts,'JD_ORIGINAL_PARENT_COUNTERS')
    if authentication_attempts:
        fields(w,{'authentication_dismiss_attempted':True,'authentication_performed':False},
          'JD_DECLARED_ONE_LOCAL_DISMISS_NOT_LOGIN')
    else:
        need(w.get('authentication_dismiss_attempted',False) is False
          and w.get('authentication_performed',False) is False,'JD_NO_UNOBSERVED_AUTHENTICATION_ACTION')
    if result_ax is not None:
        need('TYPE_QUERY' in seen_roles and 'SEARCH' in seen_roles
          and authentication_commits==authentication_attempts,'JD_DISMISS_ALONE_IS_NOT_QUERY')
        need(actions==decisions-home_discards-home_retirements and commits==decisions-home_discards-home_retirements-1 and w.get('status')=='partial' and w.get('error') is None,'JD_COMPLETE_QUERY_PARTIAL_RESULT_COUNTS')
        if new_home_round is not None:need(new_home_round['stage']=='committed','JD_NEW_HOME_RESULT_REQUIRES_ORIGINAL_COMMIT')
    else:need(w.get('result_candidate') is None,'JD_NO_UNJOINED_RESULT_CANDIDATE')
    if new_home_round is not None and result_ax is None:
        need(w.get('error') is not None,'JD_NEW_HOME_INCOMPLETE_SEQUENCE_REQUIRES_FAILURE')
    if prepared_home is not None:
        if result_ax is not None:need(prepared_home['stage']=='committed','JD_PREPARED_HOME_RESULT_REQUIRES_COMMIT')
        else:need(w.get('error') is not None,'JD_PREPARED_HOME_INCOMPLETE_REQUIRES_FAILURE')
    return {'prepared_home_before_model_count':0 if prepared_home is None else 1,
      'prepared_home_original_deadline_elapsed_ms':None if prepared_home is None else prepared_home['preparation_deadline'],
      'prepared_home_input_deadline_elapsed_ms':None if prepared_home is None else prepared_home['deadline'],
      'typed_decisions':decisions,'accepted_inputs':actions,'verified_input_effects':commits,
      'authentication_dismiss_attempts':authentication_attempts,'verified_authentication_dismisses':authentication_commits,
      'authentication_performed':False,'unclaimed_home_discard_count':home_discards,'home_recovery_reads':0 if home_recovery is None else home_recovery['reads'],
      'original_home_read_deadline_elapsed_ms':None if home_recovery is None else home_recovery['deadline'],
      'unclaimed_home_retirement_count':home_retirements,
      'new_home_round_reads':0 if new_home_round is None else new_home_round['reads'],
      'new_home_round_preparation_deadline_elapsed_ms':None if new_home_round is None else new_home_round.get('admission_deadline'),
      'state_sha256':float_hash(state),'pending_branch_preserved':pending is not None,
      'query_submission_and_fresh_read_verified':result_ax is not None},result_ax

def validate(data,state,identity,owner,terminal,control):
    need(_original is not None,'JD_ORIGINAL_PURE_INPUT_HELPER_CONFIGURED')
    fields(control,{'cleanup_known':True,'active':False,'target_verified':True},'JD_INDEPENDENT_CONTROL_CLEANUP')
    w,cleanup,numerics=_workflow(terminal,state.get('general_task_id'));b=_binding(data,state,identity,owner,terminal,w)
    query=_owner(state['instruction'],w.get('owner_request'));base='files/general-app-v1/'+b['task_id']+'/'
    paths=paths_for(terminal,b['task_id'],data)
    need(set(paths).issubset(state.get('hcsn_jd_evidence_paths',[])) and all(allowed_path(p,state) for p in paths),'JD_COLLECTOR_FIXED_POINT')
    need(sum(data.get('files',{}).get(p,{}).get('bytes',0) for p in paths)<=MAX_LINKED_BYTES,'JD_TOTAL_LINKED_BYTES')
    need(same(record(data,base+'hcsn-jd-query.json'),w),'JD_ORIGINAL_WORKFLOW_BYTES')
    authentication_ids=_dismiss_observation_ids(w)
    def observe(oid):return _observe(data,base,oid,b,oid in authentication_ids)
    recovery=_initial_read_recovery(data,base,b,terminal,w,observe,identity['target'])
    gpu=numeric_gpu_chain(data,terminal,b,numerics,observe)
    policy,result_ax=_policy(data,base,b,terminal,w,query,observe)
    result=JD.verify_visible_products(result_ax,query) if result_ax is not None else None
    steps=terminal.get('steps');need(type(steps) is list and len(steps)<=64,'JD_ORIGINAL_SESSION_STEPS')
    matches=[s for s in steps if type(s) is dict and s.get('actor_kind')=='hcsn_numeric_typed_workflow']
    need(len(matches)==1 and same(matches[0].get('workflow'),w) and matches[0].get('business_success_claimed') is False,'JD_PARENT_WORKFLOW_JOIN')
    return {'schema':'hepta.controller-hcsn-jd-proof.v1','verified':False,'status':'partial',
      'task_id':b['task_id'],'owner_sha256':b['owner_sha256'],'generation':b['generation'],'display_id':b['display_id'],
      'literal_query':query,'gpu_verified':True,'gpu':gpu,'numeric_policy':policy,'initial_read_recovery':recovery,
      'independent_visible_products':result,
      'producer_goal_verified':False,'producer_result_flags_rewritten':False,'pending_model_branch_committed':False,
      'result_layout_device_qualification_claimed':False,'application_e2e_success_claimed':False,
      'partial_reason':w.get('error') or 'frozen producer and result layout still require device qualification',
      'old_llm_used':False,'external_model_used':False,'grants_input_authority':False,'cleanup_rewritten':False,
      'linked_original_files':[{'path':p,'bytes':data['files'][p]['bytes'],'sha256':data['files'][p]['sha256']}
        for p in paths if p in data.get('files',{})]}
