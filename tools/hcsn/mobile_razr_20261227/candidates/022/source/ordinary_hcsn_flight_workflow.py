"""HCSN Ctrip controller evidence consumer. Saved records grant no authority.

The numeric origin is verified here. Original calendar/flight helpers are used
only for independent business and current-input evidence, never old LLM proof.
"""
from hcsn_receipt_common import *
from hcsn_input_read_proof import validate_prepared_input

PACKAGE='ctrip.android.view'
SCHEMA='hepta.hcsn-flight-routing.v1'
POLICY='hepta.hcsn-search-workflow-policy.v1'
MAX_LINKED_FILES=384
MAX_LINKED_BYTES=96*1024*1024
_original=None
HEADS={'OBSERVE':20,'FLIGHT_ROUTE_ENTRY':21,'FLIGHT_ROUTE_OPEN':21,'FLIGHT_ROUTE_TYPE':22,
       'FLIGHT_ROUTE_SELECT':21,'FLIGHT_CITY_OPEN':21,'FLIGHT_CITY_SELECT':21,
       'FLIGHT_DATE_TOOL':21,'FLIGHT_QUERY':21,'FINISH':23}
ROLES={'PRE_FORM':'FLIGHT_ROUTE_ENTRY','OPEN_CITY':'FLIGHT_ROUTE_OPEN',
       'TYPE_CITY':'FLIGHT_ROUTE_TYPE','SELECT_CITY':'FLIGHT_ROUTE_SELECT'}

def configure(original_api):
    global _original
    need(_original is None and original_api is not None,'CONFIGURE_ONCE')
    for name in ('same_scope','require_form','owner_spec','calendar_chain','current_cards','accepted_attempt',
                 'grant_snapshot','business_values','nested_wire','exact_target','calendar_open_projection','_legacy_paths_for','final_input'):
        need(callable(getattr(original_api,name,None)),'ORIGINAL_PURE_HELPER_'+name)
    _original=original_api

def applies(terminal,state=None):
    if type(terminal) is not dict or terminal.get('model_profile')!=PROFILE:return False
    route=terminal.get('hcsn_flight_preparation')
    if type(route) is not dict or route.get('schema')!=SCHEMA:return False
    return state is None or (type(state) is dict and state.get('expected_profile')==PROFILE
      and state.get('expected_compute')=='gpu' and state.get('selection_mode')=='general'
      and state.get('target_package')==PACKAGE and state.get('target_user')==10)

def _parts(terminal,task):
    need(applies(terminal) and exact_id(task) and terminal.get('task_id')==task,'PATH_ORIGINAL_TASK')
    route=terminal['hcsn_flight_preparation'];mid=route.get('parent_model_run_id')
    need(route.get('task_id')==task and exact_id(mid) and digest(route.get('owner_sha256'))
         and integer(route.get('display_id')) and route['display_id']>1,'PATH_ROUTE_SCOPE')
    cleanup=terminal.get('model_cleanup')
    need(type(cleanup) is dict and cleanup.get('task_id')==task and exact_id(cleanup.get('generation'))
         and cleanup['generation']!=task,'PATH_MODEL_GENERATION')
    snapshots=[route.get('hcsn_policy')]
    for key in ('calendar_date_tool','flight_query_tool_workflow'):
        v=terminal.get(key)
        if type(v) is dict and v.get('hcsn_policy') is not None:snapshots.append(v['hcsn_policy'])
    previous=[]
    for p in snapshots:
        fields(p,{'schema':POLICY,'tool':'search_flights','model_run_id':mid,
          'checkpoint_sha256':CHECKPOINT,'edit_epoch':1,'language_model_generated_parameters':False,
          'general_language_model_claimed':False,'tool_internal_steps_retain_original_scope':True,
          'external_model_used':False,'old_llm_used':False},'POLICY_ORIGINAL_SCOPE')
        events=p.get('events');need(type(events) is list and len(events)<=384 and all(type(e) is dict for e in events),'POLICY_EVENTS_BOUND')
        numeric_events=[e for e in events if e.get('kind')=='actual_hcsn_numeric_candidate']
        need(integer(p.get('actual_gpu_forward_calls')) and p['actual_gpu_forward_calls']==len(numeric_events)
             and 1<=len(numeric_events)<=MAX_FORWARDS,'POLICY_COUNTS_SNAPSHOT')
        need(len(events)>=len(previous) and same(events[:len(previous)],previous),'IMMUTABLE_POLICY_PREFIX')
        previous=events
    return route,cleanup,snapshots[-1]

def binary_path(path):
    return type(path) is str and re.fullmatch(r'files/general-app-v1/'+ID+r'/(?:observation|visual-fresh|visual-rejected)-'+ID+r'\.png',path) is not None

def _safe_task_leaf(leaf):
    return match(r'(?:hcsn-flight-routing|typed-search-proposal)\.json|hcsn-search-macro-'+ID+r'\.json|'
      r'hcsn-flight-route-proposal-'+ID+r'\.json|observation-'+ID+r'\.(?:json|png)|visual-(?:fresh|rejected)-'+ID+r'\.png|'
      r'visual-semantics-'+ID+r'\.json|attempt-'+UUID+r'\.(?:claim|result)\.json|edit-rpc-'+UUID+r'\.json|'
      r'visual-(?:prepare|click)-rpc-'+UUID+r'\.json|calendar-tool-'+ID+r'-[a-z0-9-]{1,80}\.json|'
      r'flight-query-'+ID+r'-(?:plan|terminal)\.json',leaf)

def _path_domain(path,task,generation):
    base='files/general-app-v1/'+task+'/';gpu='files/hcsn-model-runs-v1/'+generation+'/'
    if type(path) is not str:return False
    if path.startswith(base):return _safe_task_leaf(path[len(base):])
    if not path.startswith(gpu):return False
    tail=path[len(gpu):]
    if tail in ('READY.json','GPU-CLEANUP.json'):return True
    m=re.fullmatch(r'FORWARD-([0-9]{6})\.json',tail)
    return m is not None and 1<=int(m[1])<=MAX_FORWARDS

def paths_for(terminal,task,data=None):
    """Bounded raw-evidence closure; repeat until stable, at most eight passes."""
    route,cleanup,policy=_parts(terminal,task);data={} if data is None else data
    base='files/general-app-v1/'+task+'/';mid=route['parent_model_run_id']
    paths=[base+'hcsn-flight-routing.json',base+'typed-search-proposal.json',base+'hcsn-search-macro-'+mid+'.json']
    observations=set();attempts=set();routes=set();rejected_routes=set();prepared_routes=set()
    def oid(v):
        if v is not None: need(exact_id(v),'PATH_OBSERVATION');observations.add(v)
    def receipt(v):
        need(type(v) is dict and v.get('task_id')==task and match(UUID,v.get('attempt_id')),'PATH_ATTEMPT')
        attempts.add(v['attempt_id']);oid(v.get('observation_id'));oid(v.get('fresh_observation_id'))
    for e in policy['events']:
        oid(e.get('observation_id'))
        if e.get('kind') in ('routing_prepared_before_model','prepared_route_proposal_selected'):
            oid(e.get('source_observation_id'))
            if e.get('kind')=='prepared_route_proposal_selected':
                need(exact_id(e.get('model_run_id')) and len(prepared_routes)<9,'PATH_PREPARED_ROUTING_BOUND')
                prepared_routes.add(e['model_run_id'])
        if e.get('kind')=='routed_original_dispatch_returned':
            need(exact_id(e.get('model_run_id')) and len(routes)<9,'PATH_ROUTING_BOUND')
            routes.add(e['model_run_id']);receipt(e.get('receipt'))
        elif e.get('kind')=='original_routing_preclaim_rejection_discarded':
            need(exact_id(e.get('model_run_id')) and not rejected_routes
                 and match(UUID,e.get('attempt_id')),'PATH_SINGLE_PRECLAIM_REJECTION')
            rejected_routes.add(e['model_run_id']);attempts.add(e['attempt_id'])
        p=e.get('proof')
        if type(p) is dict:oid(p.get('observation_id'));oid(p.get('readback_observation_id'))
    oid(terminal.get('last_observation_id'))
    form=route.get('form')
    if type(form) is dict:oid(form.get('observation_id'))
    grant=terminal.get('calendar_read_grant')
    if grant is not None:
        need(_original is not None and type(grant) is dict and grant.get('task_id')==task
             and grant.get('parent_model_run_id')==mid and exact_id(grant.get('grant_id')),'PATH_ORIGINAL_CALENDAR_GRANT')
        legacy=_original._legacy_paths_for(terminal,task,data)
        need(type(legacy) is list and len(legacy)<=96,'PATH_CALENDAR_BOUND')
        for p in legacy:
            if p.startswith(base) and _safe_task_leaf(p[len(base):]):paths.append(p)
    tool=terminal.get('flight_query_tool_workflow')
    if tool is not None:
        need(type(tool) is dict and tool.get('schema')=='hepta.general-flight-query-tool.v2','PATH_QUERY_TOOL')
        child=tool.get('child');need(type(child) is dict and child.get('task_id')==task
            and child.get('parent_model_run_id')==mid and exact_id(child.get('workflow_id')),'PATH_QUERY_CHILD')
        paths += [base+'flight-query-'+child['workflow_id']+'-'+s+'.json' for s in ('plan','terminal')]
        oid(child.get('source_observation_id'))
        reads=tool.get('result_reads');need(type(reads) is list and len(reads)<=12,'PATH_RESULT_READ_BOUND')
        for r in reads:need(type(r) is dict,'PATH_RESULT_READ');oid(r.get('observation_id'))
        if tool.get('query_effect') is not None:receipt(tool['query_effect'])
    need(not (routes & rejected_routes),'PATH_REJECTED_PROPOSAL_CANNOT_RETURN')
    paths += [base+'hcsn-flight-route-proposal-'+r+'.json' for r in sorted(routes | rejected_routes | prepared_routes)]
    for aid in sorted(attempts):paths += [base+'attempt-'+aid+'.'+k+'.json' for k in ('claim','result')]
    for p in list(paths):
        if p in data.get('files',{}) and p.endswith('.result.json'):
            v=record(data,p);need(v.get('task_id')==task,'PATH_CAPTURED_SAME_TASK_RESULT')
            oid(v.get('fresh_observation_id'))
    paths += [base+'observation-'+v+'.json' for v in sorted(observations)]
    gpu='files/hcsn-model-runs-v1/'+cleanup['generation']+'/'
    paths += [gpu+'READY.json']+[gpu+'FORWARD-%06d.json'%i for i in range(1,policy['actual_gpu_forward_calls']+1)]+[gpu+'GPU-CLEANUP.json']
    paths=list(dict.fromkeys(paths))
    need(len(paths)<=MAX_LINKED_FILES and all(_path_domain(p,task,cleanup['generation']) for p in paths),'PATH_TOTAL_CLOSED_BOUND')
    return paths

def bind_paths(terminal,state,data=None):
    need(applies(terminal,state) and state.get('start_attempted') is True,'BIND_STARTED_TASK')
    task=state.get('general_task_id');route,cleanup,_=_parts(terminal,task)
    need(type(state.get('instruction')) is str and sha(state['instruction'])==state.get('instruction_sha256')
         ==route['owner_sha256'],'BIND_OWNER_BYTES')
    old=state.get('hcsn_flight_model_generation')
    need(old is None or old==cleanup['generation'],'MODEL_GENERATION_CANNOT_CHANGE')
    paths=paths_for(terminal,task,data)
    prior=state.get('hcsn_flight_evidence_paths',[])
    need(type(prior) is list and set(prior).issubset(paths),'PATH_CLOSURE_CANNOT_SHRINK')
    state['hcsn_flight_model_generation']=cleanup['generation'];state['hcsn_flight_evidence_paths']=paths
    return paths

def allowed_path(relative,state):
    if type(state) is not dict or state.get('expected_profile')!=PROFILE or state.get('expected_compute')!='gpu':return False
    if state.get('selection_mode')!='general' or state.get('target_package')!=PACKAGE or state.get('target_user')!=10 or state.get('start_attempted') is not True:return False
    task=state.get('general_task_id');generation=state.get('hcsn_flight_model_generation');paths=state.get('hcsn_flight_evidence_paths')
    return exact_id(task) and exact_id(generation) and type(paths) is list and len(paths)<=MAX_LINKED_FILES and relative in paths and _path_domain(relative,task,generation)

def _binding(data,state,identity,owner,terminal):
    need(applies(terminal,state) and state.get('start_attempted') is True and same(data.get('runtime'),RUNTIME),'ORIGINAL_SELECTED_RUNTIME')
    task=state.get('general_task_id');route,_,_=_parts(terminal,task)
    target=identity.get('target');journal=identity.get('raw_journal')
    need(type(target) is dict and type(journal) is dict and target.get('package')==PACKAGE and target.get('user')==10,'EXACT_TARGET_USER')
    need(integer(identity.get('display_id')) and identity['display_id']>1 and match(UUID,identity.get('generation')),'OWNED_VIRTUAL_DISPLAY')
    need(type(state.get('instruction')) is str and sha(state['instruction'])==state.get('instruction_sha256'),'EXACT_OWNER_BYTES')
    binding={'task_id':task,'generation':identity['generation'],'owner_sha256':state['instruction_sha256'],
      'target_sha256':target['wire_bytes_sha256'],'authorization_sha256':journal['authorization_sha256'],
      'display_id':identity['display_id'],'runtime_generation':terminal['runtime_generation'],
      'runtime_config_sha256':owner['runtime_config_sha256'],'package':PACKAGE,'owner_uid':10481,
      'target_uid':target['uid'],'original_work_deadline_elapsed_ms':journal['expires_elapsed_ms']-30000}
    fields(owner,{'owner':state['instruction'],'model_profile':PROFILE,'compute':'gpu',
      'runtime_generation':binding['runtime_generation']},'OWNER_SAME_RUNTIME')
    need(exact_id(binding['runtime_generation']) and digest(binding['runtime_config_sha256'])
         and state['start_settings']['files']['runtime']['sha256']==binding['runtime_config_sha256'],'ORIGINAL_RUNTIME_HASH')
    fields(terminal,{k:binding[k] for k in ('task_id','generation','owner_sha256','target_sha256','runtime_generation')},'PARENT_ORIGINAL_SCOPE')
    fields(terminal,{'schema':'hepta.general-app-task-terminal.v1','external_model_used':False,
      'physical_input_count':0,'model_reported_complete':False,'cleanup_known':True},'PARENT_DOMAIN')
    fields(route,{k:binding[k] for k in ('task_id','generation','owner_sha256','target_sha256','display_id')},'ROUTE_SAME_SCOPE')
    fields(route,{'checkpoint_sha256':CHECKPOINT,'edit_epoch':1,'date_verified':False,
      'business_goal_verified':False,'month_scroll_supported':False,'grants_action_authority':False},'ROUTE_NOT_FLIGHT_SUCCESS')
    return binding

def _nodes(ax):
    rows=ax.get('nodes');need(type(rows) is list and 0<len(rows)<=10000,'AX_BOUND')
    byid={};paths={}
    for n in rows:
        need(type(n) is dict and match(r'n[0-9]+',n.get('id')) and match(r'0(?:/[0-9]+)*',n.get('path'))
             and n['id'] not in byid and n['path'] not in paths and n.get('window')==ax['window_id'],'AX_UNIQUE_IDENTITIES')
        need(type(n.get('actions')) is list and all(integer(x) for x in n['actions']),'AX_ACTIONS')
        for k in ('visible','enabled','password','editable','clickable','scrollable'):
            need(type(n.get(k)) is bool,'AX_BOOLEAN_'+k)
        byid[n['id']]=n;paths[n['path']]=n
    child_counts={k:0 for k in byid}
    for n in rows:
        if n['path']=='0':need(n.get('parent')=='','AX_ROOT')
        else:
            need(n.get('parent') in byid and byid[n['parent']]['path']==n['path'].rsplit('/',1)[0],'AX_PARENT')
            child_counts[n['parent']]+=1
    for n in rows:need(integer(n.get('children')) and n['children']==child_counts[n['id']],'AX_COMPLETE_CHILDREN')
    return byid

def _resource(nodes,suffix):
    found=[n for n in nodes.values() if n.get('resource')==PACKAGE+':id/'+suffix]
    need(len(found)==1,'UNIQUE_RESOURCE_'+suffix);return found[0]

def _usable(n,ax,edit=False):
    need(n.get('visible') is True and n.get('enabled') is True and n.get('password') is False
         and n.get('window')==ax['window_id'],'LIVE_AX_NODE')
    need(n['id'] in ax.get('editable_nodes' if edit else 'click_nodes',[]) and (2097152 if edit else 16) in n['actions'],'ORIGINAL_OFFERED_ACTION')
    if edit:need(n.get('editable') is True,'EDITABLE_NODE')
    else:need(n.get('clickable') is True and ax.get('action_policy',{}).get(n['id'])=='ordinary_local_navigation','ORIGINAL_ORDINARY_POLICY')

def _structural_form(ax,spec,owner_match=False):
    """Observed route values check structure only; owner equality is separate."""
    ns=_nodes(ax);a=_resource(ns,'tv_depart_city');b=_resource(ns,'tv_arrival_city')
    structural=dict(spec,**{'from':a['text'],'to':b['text']})
    actual=_original.require_form(ax,ax.get('flight_result',{}).get('form'),structural,False)
    if owner_match:need(a['text']==spec['from'] and b['text']==spec['to'],'ACTUAL_OWNER_ROUTE')
    return actual

def _role(plan,ax,spec):
    _route_source(ax,spec)
    fields(plan,{'source_observation_id':ax['observation_id'],'source_graph_sha256':ax['graph_sha256'],
      'data_only':True,'grants_action_authority':False},'ROLE_SOURCE')
    role=plan.get('role');need(role in ROLES,'EXPLICIT_FINITE_ROLE')
    ns=_nodes(ax);node=ns.get(plan.get('node_id'));need(node is not None,'REAL_ROLE_NODE')
    _usable(node,ax,role=='TYPE_CITY')
    if role!='PRE_FORM':
        key=plan.get('field');need(key in ('from','to') and plan.get('literal')==spec[key],'OWNER_ROLE_LITERAL')
        if role=='OPEN_CITY':
            actual=_structural_form(ax,spec)
            unresolved='from' if actual['from']['text']!=spec['from'] else 'to' if actual['to']['text']!=spec['to'] else None
            need(key==unresolved and node['id']==actual[key]['id'] and plan.get('phase')=='form','FIRST_UNRESOLVED_ACTUAL_FIELD')
        else:
            need(plan.get('phase')=='city_picker','CITY_PICKER_ROLE')
            title=_resource(ns,'city_list_main_title');need(title.get('text')==('选择出发地' if key=='from' else '选择目的地'),'REAL_PICKER_TITLE')
            if role=='TYPE_CITY':
                need(node is _resource(ns,'et_input') and (node.get('text')=='' or node.get('showing_hint_text') is True),'EMPTY_ACTUAL_CITY_QUERY')
            else:
                choices=[n for n in ns.values() if n.get('text')==spec[key] and n.get('visible') is True
                  and n.get('enabled') is True and n.get('editable') is False and 16 in n['actions']
                  and n['id'] in ax.get('click_nodes',[]) and ax.get('action_policy',{}).get(n['id'])=='ordinary_local_navigation']
                need(len(choices)==1 and choices[0] is node,'UNIQUE_LITERAL_OFFERED_CITY')
    else:
        need(plan.get('field')=='' and plan.get('literal')=='','PRE_FORM_NO_NEW_PARAMETERS')
        _pre_form(plan,node,ns,ax)
    return node

def _route_source(ax,spec):
    result=ax.get('flight_result')
    fields(result,{'supported':True,'actual_query_accepted':False},'ORIGINAL_UNSUBMITTED_FLIGHT')
    for k in ('task_id','generation','owner_sha256','authorization_sha256','target_sha256','package',
              'observation_id','graph_sha256','window_set_sha256','display_id','window_id','task_id_android'):
        need(same(result.get(k),ax.get(k)),'FLIGHT_RESULT_ORIGINAL_SCOPE_'+k)
    fields(result.get('request'),{k:spec[k] for k in ('from','to','departure_date','adults','trip','cabin',
      'booking_or_passenger_selection_authorized','order_submission_authorized')},'ORIGINAL_EXACT_FLIGHT_REQUEST')

def _pre_form(plan,node,ns,ax):
    phase=plan.get('phase')
    if phase=='dismiss_ad':
        _ad_dismiss(plan,node,ns,ax)
    elif phase=='flight_home':
        need(node is _resource(ns,'home_grid_flight_widget') and plan.get('node_label')=='机票查询入口','HOME_FLIGHT_TILE')
        pager=ns.get(node.get('parent'));need(type(pager) is dict and pager.get('class')=='androidx.viewpager.widget.ViewPager'
          and pager.get('scrollable') is True and pager.get('children')==15,'HOME_REAL_GRID')
        names=('hotel','flight','train','travel','strategy','apartment','package','bus','tickets','food','hotel_booking','airport_transfer','car','visa','finance')
        for i,name in enumerate(names):
            tile=_resource(ns,'home_grid_'+name+'_widget')
            need(tile.get('parent')==pager['id'] and tile.get('path')==pager['path']+'/'+str(i)
              and tile.get('class')=='android.view.ViewGroup' and tile.get('children')==0
              and tile.get('text')=='' and tile.get('description')=='' and tile.get('clickable') is True
              and tile.get('visible') is True and tile.get('enabled') is True and 16 in tile['actions'],'COMPLETE_HOME_TILES')
    elif phase=='global_search_detour':
        need(node is _resource(ns,'search_rec_back_btn') and node.get('description')=='返回'
          and plan.get('node_label')=='返回','GLOBAL_SEARCH_RETURN_ONLY')
        a=_resource(ns,'search_main_input2');b=_resource(ns,'search_right_search_btn')
        need(a.get('editable') is True and a.get('text')=='' and b.get('text')=='搜索'
          and a.get('parent')==b.get('parent')==node.get('parent'),'ACTUAL_GLOBAL_SEARCH_LAYOUT')
    elif phase=='login_detour':
        need(node is _resource(ns,'ivTitleBarLeftBtn') and node.get('class')=='android.widget.ImageView'
          and node.get('text')=='' and plan.get('node_label')=='返回','LOGIN_RETURN_ONLY')
        if node.get('description')=='':
            need(callable(getattr(_original,'login_return_layout',None)),'ORIGINAL_SMS_LAYOUT_HELPER')
            need(_original.login_return_layout(ax).get('id')==node['id'],'COMPLETE_SMS_RETURN_LAYOUT')
        else:
            need(node.get('description')=='返回' and _resource(ns,'bLoginBtn').get('text')=='本机号码一键登录'
              and _resource(ns,'tvPersonalizedSubtitle').get('text')=='账号安全，放心登录'
              and _resource(ns,'tvLoginMiddle').get('text')=='其他登录方式','ORIGINAL_ONE_CLICK_LOGIN_LAYOUT')
    else:need(False,'UNKNOWN_PRE_FORM_PHASE')

def _ad_installation(ax,identity):
    """Compare the recorded target with the exact, pinned Android ad domain.

    This is a data-only proof check. No observation or serialized match creates
    an offered action, a live ownership token, or authority to click.
    """
    target=identity.get('target');need(type(target) is dict,'AD_TARGET_IDENTITY')
    fields(target,{'package':PACKAGE,'user':10,'parent_user':0,
      'component':PACKAGE+'/ctrip.business.splash.CtripSplashActivity'},'AD_EXACT_COMPONENT')
    need(integer(target.get('uid')) and target['uid']//100000==10
         and 10000<=target['uid']%100000<90000 and integer(target.get('serial'))
         and 0<=target['serial']<2**63,'AD_TARGET_USER_UID_SERIAL')
    _original.exact_target(identity.get('target_wire'),identity)
    def utf(v):
        raw=v.encode('ascii','strict');return struct.pack('>H',len(raw))+raw
    raw=(utf('hepta.profile-target.v1')+struct.pack('>iqi',10,target['serial'],0)
      +utf('android.os.usertype.profile.MANAGED')+struct.pack('>i',target['uid'])
      +utf(PACKAGE)+utf(PACKAGE+'/ctrip.business.splash.CtripSplashActivity')+struct.pack('>qi',1779,1)
      +utf('base')+utf('666ce1e8234682c89247d5109c5cfa36451c6e67238ee38a545c2d84c88360fa')
      +struct.pack('>i',1)+utf('8155dc0644fed517e8ef6bef9718c363d0eb3eb2c22c06455044d88268bdcf0a'))
    need(sha(raw)==target.get('wire_bytes_sha256')==ax.get('target_sha256'),
      'AD_EXACT_CANONICAL_INSTALLATION_AND_SIGNER')
    for key in ('window_before','window_after'):
        fields(ax.get(key),{'user_serial':target['serial'],'full_uid':target['uid']},'AD_TARGET_WINDOW_'+key)

def _ad_dismiss(plan,node,ns,ax):
    """Independently recheck the complete eight-node SDK ad and unique close.

    Only the inert TextView's bounded text may vary. Parent and CTA are never
    selected. Original offered menus, numeric selection and fresh complete-graph
    input validation remain necessary outside this finite role projection.
    """
    label='关闭广告';resource=PACKAGE+':id/sdk_dis_ad_close';ad=ax.get('ctrip_ad_dismiss')
    fields(ax,{'schema':'hepta.general-app-observation.v1','package':PACKAGE,'complete':True,
      'physical_input_count':0,'observation_alone_grants_input':False},'AD_COMPLETE_OBSERVATION')
    need(integer(ax.get('display_id')) and ax['display_id']>1 and integer(ax.get('window_id'))
      and ax['window_id']>=0 and integer(ax.get('task_id_android')) and ax['task_id_android']>0
      and digest(ax.get('graph_sha256')) and digest(ax.get('window_set_sha256')),'AD_VIRTUAL_SCOPE')
    fields(ad,{'schema':'hepta.general-ctrip-ad-dismiss.v1','role':'dismiss_ad','resource':resource,
      'derived_label':label,'source':'exact_pinned_sdk_ad_parent_and_sibling_layout','version_code':1779,
      'apk_set_sha256':sha('base\t666ce1e8234682c89247d5109c5cfa36451c6e67238ee38a545c2d84c88360fa\n'),
      'complete_graph_equality_required':True,'model_selection_required':True,'automatic_dispatch':False,
      'grants_action_authority':False,'business_success_claimed':False},'AD_ORIGINAL_MATCH_NOT_AUTHORITY')
    for key in ('target_sha256','generation','display_id','window_id','task_id_android','graph_sha256'):
        need(same(ad.get(key),ax.get(key)),'AD_MATCH_SCOPE_'+key)
    need(integer(ad.get('target_uid')) and ad['target_uid']//100000==10,'AD_TARGET_UID')
    binding={'generation':ax['generation'],'target_sha256':ax['target_sha256'],
      'display_id':ax['display_id'],'target_uid':ad['target_uid']}
    need(callable(getattr(_original,'window_proof',None))
      and callable(getattr(_original,'ownership_wire',None)),'AD_ORIGINAL_WINDOW_HELPERS')
    for key in ('window_before','window_after'):
        _original.window_proof(ax.get(key),ax,binding);_original.ownership_wire(ax[key])
    before,after=ax['window_before'],ax['window_after']
    need(before['parent_task_id']==after['parent_task_id'] and before['task_token_id']==after['task_token_id']
      and before['user_serial']==after['user_serial'] and before['observed_elapsed_ms']<=after['observed_elapsed_ms']
      and before['proof_id']!=after['proof_id'],'AD_SAME_ORIGINAL_WINDOW_SEQUENCE')
    windows=ax.get('window_set');need(type(windows) is list and len(windows)==1,'AD_ONE_OWNED_WINDOW')
    fields(windows[0],{'id':ax['window_id'],'display':ax['display_id'],'task':ax['task_id_android'],
      'type':1,'package':PACKAGE,'root_refreshed':True,'root_window':ax['window_id'],'focused':True},'AD_SELECTED_WINDOW')
    need(type(windows[0].get('active')) is bool and integer(windows[0].get('layer')),'AD_WINDOW_FLAGS')
    paths=('0','0/0','0/0/0','0/0/1','0/0/1/0','0/0/1/0/0','0/0/1/0/1','0/0/1/0/1/0')
    classes=('android.widget.FrameLayout','android.widget.RelativeLayout','android.widget.ImageView',
      'androidx.viewpager.widget.ViewPager','android.widget.RelativeLayout','android.widget.ImageView',
      'android.widget.FrameLayout','android.widget.TextView')
    counts=(1,2,0,1,2,0,1,0);by_path={n['path']:n for n in ns.values()}
    need(len(ns)==8 and set(by_path)==set(paths),'AD_COMPLETE_EIGHT_NODE_LAYOUT')
    boxes={}
    for index,path in enumerate(paths):
        n=by_path[path]
        need(match(r'n[1-9][0-9]*',n.get('id')),'AD_NODE_ID')
        fields(n,{'class':classes[index],'children':counts[index],'window':ax['window_id'],
          'parent':'' if index==0 else by_path[path.rsplit('/',1)[0]]['id'],
          'visible':True,'enabled':True,'clickable':index in (1,2),'resource':resource if index==2 else '',
          'description':'广告素材' if index==5 else '','hint':''},'AD_EXACT_NODE_'+str(index))
        for key in ('editable','password','scrollable','heading','collection','focused','selected','checkable','checked','showing_hint_text'):
            need(n.get(key) is False,'AD_INERT_FLAGS_'+key)
        text=n.get('text');need(type(text) is str,'AD_TEXT_TYPE')
        if index==7:
            try:units=len(text.encode('utf-16-le','strict'))//2
            except UnicodeEncodeError:need(False,'AD_VALID_TEXT_UTF16')
            need(1<=units<=256,'AD_BOUNDED_INERT_COPY')
        else:need(text=='','AD_EMPTY_OTHER_LABELS')
        expected=([1,4,8,16,64,16908342] if index in (1,2) else [1,4,8,64,16908342] if index==3
          else [4,8,64,256,512,131072,16908342] if index in (5,7) else [4,8,64,16908342])
        actions=n.get('actions')
        need(type(actions) is list and all(integer(a) for a in actions)
          and len(actions)==len(expected) and set(actions)==set(expected),'AD_EXACT_ACTION_SET')
        box=n.get('bounds');need(type(box) is list and len(box)==4 and all(integer(v) for v in box)
          and 0<=box[0]<box[2]<=16384 and 0<=box[1]<box[3]<=16384,'AD_EXACT_BOUNDS')
        boxes[path]=box
        if index:
            parent=boxes[path.rsplit('/',1)[0]]
            need(parent[0]<=box[0] and parent[1]<=box[1] and box[2]<=parent[2] and box[3]<=parent[3],'AD_CHILD_CONTAINMENT')
    need(boxes[paths[0]]==boxes[paths[1]] and boxes[paths[2]][3]<=boxes[paths[3]][1]
      and boxes[paths[3]]==boxes[paths[4]]==boxes[paths[5]] and boxes[paths[6]]==boxes[paths[7]],'AD_CLOSE_SEPARATE_FROM_CTA')
    close=by_path['0/0/0']
    need(node is close and ad.get('node_id')==close['id'] and ad.get('node_path')==close['path']
      and plan.get('node_label')==label,'AD_UNIQUE_CLOSE_ONLY')

def _numeric_event(e,ax):
    role=e.get('role');head=HEADS.get(role);need(head is not None,'KNOWN_NUMERIC_ROLE')
    need(e.get('selected_head_index')==head and e.get('abstain_head_index')==27,'EXPLICIT_HEAD_MAPPING')
    x=vector(e.get('features'),32,True);heads=vector(e.get('heads'),28)
    vector(e.get('parent_state'),64,True);vector(e.get('next_state'),64,True)
    need(all(x[k]==v for k,v in {0:1,1:0,2:1,3:0,14:1,15:1,16:1,28:0,29:1,30:0,31:1}.items())
         and sum(x[4:8])==1 and sum(x[20:24])==1 and x[head]==1,'REAL_FLIGHT_FEATURE_ABI')
    # Retained005 grammar may suppress an otherwise available AX/system BACK
    # (mandatory city step and login-return domains). Positive availability
    # needs a real source capability; a zero is not an input grant or failure.
    back=ax.get('back_node')
    need(x[13] in (0,1) and (x[13]==0 or ax.get('scoped_system_back_available') is True
      or (type(back) is str and back in _nodes(ax))),'BACK_HAS_ORIGINAL_SOURCE_CAPABILITY')
    if role in ('OBSERVE','FINISH'):
        need(e.get('node_id') is None and x[8:13]==[0]*5 and x[27]==0,'NO_FAKE_AX_NODE')
    else:
        n=_nodes(ax).get(e.get('node_id'));need(n is not None,'NUMERIC_ACTUAL_NODE')
        _usable(n,ax,head==22)
        need(x[8:13]==[int(n[k]) for k in ('visible','enabled','editable','clickable','scrollable')],'EXACT_NODE_FEATURES')
    need(type(e.get('score')) in (int,float) and e['score']==f32(heads[head]-heads[27]),'RAW_HEAD_SCORE')

def _selected_block(block,state,observe,terminal_error,budget,actions,verified_inputs):
    need(2<=len(block)<=33,'CANDIDATE_GROUP_BOUND')
    observed=observe(block[0].get('observation_id'));wanted=block[0].get('role')
    need(wanted!='OBSERVE' and block[-1].get('role')=='OBSERVE','EXPLICIT_ROLE_AND_OBSERVE')
    stage=4 if wanted=='FLIGHT_ROUTE_ENTRY' else 7 if wanted=='FINISH' else 5
    need(integer(budget) and 0<budget<=64 and 0<=actions<=budget,'ORIGINAL_BUDGET_BOUNDS')
    if wanted!='FINISH':need(len({e.get('node_id') for e in block[:-1]})==len(block)-1,'DISTINCT_REAL_ROLE_CANDIDATES')
    for index,e in enumerate(block):
        _numeric_event(e,observed)
        need(e.get('observation_id')==observed['observation_id'] and e.get('graph_sha256')==observed['graph_sha256']
             and same(e['parent_state'],state) and e.get('role')==('OBSERVE' if index==len(block)-1 else wanted),
             'SAME_PARENT_REAL_CANDIDATES')
        role=e['role'];x=e['features']
        literal=role in ('FLIGHT_CITY_SELECT','FLIGHT_DATE_TOOL','FLIGHT_ROUTE_TYPE','FLIGHT_ROUTE_SELECT')
        cost=0 if role in ('OBSERVE','FINISH') else 2 if role=='FLIGHT_DATE_TOOL' else 1
        need(x[stage]==1 and x[17]==int(literal) and x[18]==int(wanted=='FINISH')
          and x[19]==int(verified_inputs>0) and x[24]==(.5 if len(block)>2 else 0)
          and x[25]==f32((budget-actions)/budget) and x[27]==f32(cost/budget),
          'REAL_PHASE_LITERAL_GOAL_HISTORY_BUDGET_AND_COST')
        need(x[26]==block[0]['features'][26],'SAME_PARENT_DECISION_TIME_BUDGET')
        need(x[13]==block[0]['features'][13] and (wanted!='FLIGHT_ROUTE_OPEN' or x[13]==0),
          'SAME_ORIGINAL_GRAMMAR_BACK_SUPPRESSION')
    selected=[e for e in block if e.get('selected') is True]
    if not selected:
        need(terminal_error is not None,'ABSTENTION_NOT_SUCCESS');return None
    need(len(selected)==1 and selected[0].get('role')==wanted,'ONE_ACTION_WINNER')
    winner=selected[0];others=[e['score'] for e in block if e is not winner]
    margin=f32(winner['score']-max(others))
    need(winner['score']>=.5 and margin>=f32(.1) and winner.get('margin')==margin
         and winner.get('minimum_score')==.5 and winner.get('minimum_margin')==f32(.1),'NUMERIC_MARGIN')
    return winner

def _owned_fresh(source,current,returned,binding):
    need(current['observation_id']!=source['observation_id'] and current['started_elapsed_ms']>=returned,'FRESH_EFFECT_READ')
    a,b=source.get('window_after'),current.get('window_after');need(type(a) is dict and type(b) is dict,'REAL_WINDOW_OWNERSHIP')
    for k in ('display_id','task_id','parent_task_id','full_uid','user_id','user_serial','task_token_id'):
        need(same(a.get(k),b.get(k)),'EFFECT_SAME_WINDOW_'+k)
    need(b.get('display_id')==binding['display_id'] and b.get('user_id')==10 and b.get('full_uid')==binding['target_uid'],'EFFECT_OWNED_USER')

def _route_effect(plan,source,current,proof,spec):
    _route_source(current,spec)
    fields(proof,{'observation_id':current['observation_id'],'graph_sha256':current['graph_sha256'],
      'business_goal_verified':False,'grants_action_authority':False},'EFFECT_PROOF_SCOPE')
    role=plan['role'];key=plan['field'];ns=_nodes(current)
    if role=='TYPE_CITY':
        q=_resource(ns,'et_input');old=_nodes(source)[plan['node_id']]
        fields(proof,{'literal_city_text_read_back':True,'field':key,'literal':spec[key],'query_node_id':q['id']},'TYPE_EFFECT')
        need(q.get('text')==spec[key] and q.get('showing_hint_text') is False and q.get('editable') is True
             and q.get('visible') is True and q.get('enabled') is True and q.get('password') is False
             and 2097152 in q['actions'],'ACTUAL_LITERAL_CITY_READBACK')
        for k in ('path','resource','class','hint'):need(q.get(k)==old.get(k),'SAME_CITY_FIELD_'+k)
        need(_resource(ns,'city_list_main_title').get('text')==('选择出发地' if key=='from' else '选择目的地'),'TYPE_EFFECT_PICKER')
    elif role=='SELECT_CITY':
        actual=_structural_form(current,spec);need(actual[key]['text']==spec[key],'SELECTED_LITERAL_IN_FORM')
        fields(proof,{'selected_city_read_back':True,'field':key,'literal':spec[key],
          'date_verified':False,'query_accepted':False},'CITY_EFFECT_NOT_QUERY')
        fields(proof,{k:actual[k]['text'] for k in ('from','to','adults','children','infants')},'SELECTED_ACTUAL_FORM_TEXT')
        fields(proof,{'displayed_date':actual['departure_date']['text'],'trip':'单程',
          'cabin':'经济舱'},'SELECTED_ACTUAL_FORM_OTHER_VALUES')
    else:
        nxt=proof.get('actual_next_role');need(type(nxt) is dict,'NEXT_ACTUAL_ROLE')
        if nxt.get('role')=='FORM_READY':
            _structural_form(current,spec,True)
            fields(nxt,{'phase':'form','field':'','literal':'','node_id':None,'node_label':None,
              'source_observation_id':current['observation_id'],'source_graph_sha256':current['graph_sha256'],
              'data_only':True,'grants_action_authority':False},'READY_FORM_DATA_ONLY')
        else:_role(nxt,current,spec)
        if role=='OPEN_CITY':
            need(proof.get('requested_city_picker_opened') is True and nxt.get('role') in ('TYPE_CITY','SELECT_CITY')
                 and nxt.get('field')==key and nxt.get('literal')==spec[key],'OPEN_MATCHING_PICKER')
        else:
            need(proof.get('pre_form_navigation_read_back') is True and
                 not (nxt.get('role')=='PRE_FORM' and nxt.get('phase')==plan['phase']),'NEW_PRE_FORM_PHASE')

def _route_dispatch(data,base,binding,packet,selection,returned,spec,observe,preclaim_event=None,routing_deadline=None,preparation=None):
    mid=packet.get('model_run_id');need(exact_id(mid),'ROUTE_MODEL_ID')
    fields(packet,{'schema':'hepta.hcsn-flight-routing-proposal.v1','checkpoint_sha256':CHECKPOINT,
      'edit_epoch':1,'language_model_generated_text':False,'parameters_are_original_owner_literals':True,
      'grants_action_authority':False,'external_model_used':False,'old_llm_used':False},'ROUTE_TYPED_ORIGIN')
    fields(packet,{k:binding[k] for k in ('task_id','generation','owner_sha256','target_sha256','display_id','runtime_generation')},'ROUTE_PACKET_SCOPE')
    need(same(packet.get('actual_numeric_selection'),selection),'ROUTE_ACTUAL_WINNER')
    source=observe(packet.get('observation_id'));need(packet.get('graph_sha256')==source['graph_sha256'],'ROUTE_SOURCE_GRAPH')
    plan=packet.get('role_contract');node=_role(plan,source,spec)
    need(selection.get('role')==ROLES[plan['role']] and selection.get('node_id')==node['id'],'ROUTE_SELECTED_REAL_ROLE')
    action='type' if plan['role']=='TYPE_CITY' else 'click'
    typed={'action':action,'observation_id':source['observation_id'],'package':PACKAGE,'node_label':plan['node_label'],'node_id':node['id']}
    if action=='type':typed['text']=spec[plan['field']]
    need(same(packet.get('typed_proposal'),typed),'EXACT_TYPED_LITERAL_PROPOSAL')
    aid=returned.get('attempt_id');need(match(UUID,aid),'ROUTE_ORIGINAL_ATTEMPT_ID')
    p=base+'attempt-'+aid+'.result.json';actual=record(data,p)
    need(same(actual,returned),'ORIGINAL_DISPATCH_BYTES_JOIN')
    claim=record(data,base+'attempt-'+aid+'.claim.json')
    for v in (claim,returned):
        fields(v,{k:binding[k] for k in ('task_id','generation','owner_sha256','authorization_sha256','target_sha256','display_id')},'DISPATCH_SAME_SCOPE')
        fields(v,{'schema':'hepta.general-app-action-attempt.v1','model_run_id':mid,'action':action,
          'observation_id':source['observation_id'],'source_graph_sha256':source['graph_sha256'],
          'proposed_node_id':node['id'],'physical_input':False,'requires_human_confirmation':False,
          'actor_kind':'hcsn_numeric_typed_proposal','model_issued':True,'hcsn_flight_routing':True,
          'hcsn_checkpoint_sha256':CHECKPOINT,'hcsn_edit_epoch':1,'typed_literal_parameters':True,
          'language_model_generated_text':False,'parent_model_run_id':packet['parent_model_run_id'],
          'model_receipt_sha256':data['files'][base+'hcsn-flight-route-proposal-'+mid+'.json']['sha256']},'ROUTE_ORIGINAL_ACTOR')
    fields(claim,{'dispatch_attempted':False,'accepted':None},'PREINPUT_CLAIM')
    if preclaim_event is not None:
        _preclaim_rejection(data,base,binding,packet,source,plan,claim,returned,preclaim_event,observe,routing_deadline)
        _prepared_route_dispatch(preparation,packet,source,observe(returned.get('fresh_observation_id')),
                                 claim,returned,binding,unclaimed=True)
        return source,plan,returned
    fields(returned,{'dispatch_attempted':True,'accepted':True},'ACCEPTED_INPUT_RETURN')
    need('error' not in returned and integer(returned.get('finished_elapsed_ms')),'RETURN_WITHOUT_ERROR')
    for k,v in claim.items():
        if k not in ('dispatch_attempted','accepted'):need(same(v,returned.get(k)),'IMMUTABLE_CLAIM_'+k)
    fresh=observe(returned.get('fresh_observation_id'))
    need(fresh['observation_id']!=source['observation_id'] and source['finished_elapsed_ms']<=fresh['started_elapsed_ms']
      <=fresh['finished_elapsed_ms']<=returned['finished_elapsed_ms']<binding['original_work_deadline_elapsed_ms']
      and source['window_id']==fresh['window_id'] and source['window_set_sha256']==fresh['window_set_sha256']
      and returned.get('graph_sha256')==fresh['graph_sha256'],'SOURCE_PREPARED_RETURN_ORDER')
    need(source['task_id_android']==fresh['task_id_android'] and same(returned.get('window_ownership'),fresh.get('window_after')),'ORIGINAL_OWNED_PREPARATION')
    b=dict(binding,task_id_android=source['task_id_android'])
    validate_prepared_input(_original,returned,source,fresh,b,_nodes,
      force_whole=plan['role']=='OPEN_CITY' or plan.get('phase') in ('login_detour','dismiss_ad'))
    _prepared_route_dispatch(preparation,packet,source,fresh,claim,returned,binding)
    if plan.get('phase')=='dismiss_ad':
        if preparation is None:
            _role(dict(plan,source_observation_id=fresh['observation_id'],source_graph_sha256=fresh['graph_sha256']),fresh,spec)
        else:
            # The original full preparation above already passed _role. The new
            # complete AX read retains that exact graph and action menu under
            # its original, separately checked live proof bracket. Do not
            # pretend that reused proofs were newly observed around this read.
            need(source['graph_sha256']==fresh['graph_sha256']
                 and same(source.get('nodes'),fresh.get('nodes'))
                 and same(source.get('click_nodes'),fresh.get('click_nodes'))
                 and same(source.get('action_policy'),fresh.get('action_policy')),
                 'PREPARED_AD_EXACT_COMPLETE_GRAPH_AND_MENU')
        need(same(source.get('ctrip_ad_dismiss'),fresh.get('ctrip_ad_dismiss')),'AD_FRESH_COMPLETE_MATCH_UNCHANGED')
    if action=='type':
        need(returned.get('text_sha256')==sha(typed['text'])
          and returned.get('text_utf8_bytes')==len(typed['text'].encode('utf-8','strict')),'TYPE_LITERAL_WIRE_AND_GRAPH')
    return source,plan,returned

def _preclaim_rejection(data,base,binding,packet,source,plan,claim,returned,event,observe,routing_deadline):
    """Validate original failed bytes. This record never grants replay authority."""
    need(plan.get('role')=='PRE_FORM' and plan.get('phase')=='flight_home'
         and packet['typed_proposal'].get('action')=='click','PRECLAIM_ONLY_ORIGINAL_HOME_CLICK')
    aid=returned['attempt_id'];mid=packet['model_run_id']
    fields(event,{'kind':'original_routing_preclaim_rejection_discarded',
      'model_run_id':mid,'observation_id':source['observation_id'],
      'graph_sha256':source['graph_sha256'],'attempt_id':aid,
      'numeric_proposal_sha256':data['files'][base+'hcsn-flight-route-proposal-'+mid+'.json']['sha256'],
      'claim_sha256':data['files'][base+'attempt-'+aid+'.claim.json']['sha256'],
      'result_sha256':data['files'][base+'attempt-'+aid+'.result.json']['sha256'],
      'typed_failure':'GENERAL_APP_NODE_REFRESH_STALE','live_gate_unchanged':True,
      'numeric_state_committed':False,'input_replayed':False,
      'serialized_evidence_grants_authority':False,'maximum_recoveries':1},
      'PRECLAIM_EXACT_DISCARD_EVENT')
    fields(returned,{'dispatch_attempted':False,'accepted':None,'replay_allowed':False,
      'error':'GENERAL_APP_NODE_REFRESH_STALE'},'PRECLAIM_NO_INPUT_OR_REPLAY')
    for key,value in claim.items():
        need(same(value,returned.get(key)),'PRECLAIM_IMMUTABLE_ORIGINAL_'+key)
    fresh=observe(returned.get('fresh_observation_id'))
    need(source['finished_elapsed_ms']<=fresh['started_elapsed_ms']<=fresh['finished_elapsed_ms'],
         'PRECLAIM_PREPARED_OBSERVATION_ORDER')
    _owned_fresh(source,fresh,source['finished_elapsed_ms'],binding)
    need(source['window_id']==fresh['window_id']
         and source['window_set_sha256']==fresh['window_set_sha256']
         and returned.get('graph_sha256')==fresh['graph_sha256']
         and same(returned.get('window_ownership'),fresh.get('window_after')),
         'PRECLAIM_PREPARED_OWNERSHIP')
    f=returned.get('final_input_read')
    fields(f,{'schema':'hepta.general-app-final-input-read.v1','complete':False,
      'original_observation_finished_elapsed_ms':fresh['finished_elapsed_ms'],
      'expected_graph_sha256':fresh['graph_sha256'],
      'expected_window_set_sha256':fresh['window_set_sha256'],
      'prepared_node_id':returned.get('node_id'),'graph_sha256':None,
      'window_set_sha256':None,'original_window_ownership':fresh['window_after'],
      'proof_renewed':False,'graph_reads':1,'input_or_model_replayed':False,
      'target_continuity':'same_live_ax_identity_and_subtree'},
      'PRECLAIM_EXACT_INCOMPLETE_FINAL_READ')
    for key in ('started_elapsed_ms','finished_elapsed_ms','read_deadline_elapsed_ms',
                'original_preparation_deadline_elapsed_ms'):
        need(integer(f.get(key)),'PRECLAIM_INTEGER_DEADLINE_'+key)
    need(integer(routing_deadline) and integer(returned.get('finished_elapsed_ms')),
         'PRECLAIM_ORIGINAL_ROUTING_CLOCK')
    deadline=min(routing_deadline,binding['original_work_deadline_elapsed_ms'],
                 f['original_preparation_deadline_elapsed_ms'],f['read_deadline_elapsed_ms'])
    need(fresh['finished_elapsed_ms']<=f['started_elapsed_ms']<=f['finished_elapsed_ms']
         <=returned['finished_elapsed_ms']<deadline
         <=f['original_preparation_deadline_elapsed_ms']<=binding['original_work_deadline_elapsed_ms']
         and f['read_deadline_elapsed_ms']<=f['original_preparation_deadline_elapsed_ms']
         and deadline<=fresh['window_after']['expires_elapsed_ms']
         and event.get('original_read_deadline_elapsed_ms')==deadline,
         'PRECLAIM_ORIGINAL_DEADLINES_NOT_RENEWED')

def _preclaim_fresh_selection(previous,current,plan,rejected,deadline,selected,block,binding,spec):
    need(selected.get('role')=='FLIGHT_ROUTE_ENTRY'
         and current['observation_id']!=previous['observation_id'],
         'PRECLAIM_REQUIRES_NEW_OBSERVATION_AND_DECISION')
    _owned_fresh(previous,current,rejected['finished_elapsed_ms'],binding)
    need(current['window_id']==previous['window_id']
         and current['window_set_sha256']==previous['window_set_sha256'],
         'PRECLAIM_SAME_ORIGINAL_WINDOW_SET')
    need(current['finished_elapsed_ms']<deadline
         and all(integer(v.get('original_deadline_elapsed_ms'))
                 and v['original_deadline_elapsed_ms']<=deadline for v in block),
         'PRECLAIM_REPLACEMENT_WITHIN_ORIGINAL_READ_DEADLINE')
    next_plan=dict(plan,node_id=selected.get('node_id'),
                   source_observation_id=current['observation_id'],source_graph_sha256=current['graph_sha256'])
    a=_role(plan,previous,spec);z=_role(next_plan,current,spec)
    need(plan.get('role')=='PRE_FORM' and plan.get('phase')=='flight_home'
         and a['path']==z['path'],'PRECLAIM_SAME_ORIGINAL_HOME_ROLE_AND_PATH')
    def subtree(ax,node):
        return {n['path'][len(node['path']):]:{k:v for k,v in n.items() if k not in ('id','parent','path')}
                for n in _nodes(ax).values()
                if n['path']==node['path'] or n['path'].startswith(node['path']+'/')}
    need(same(subtree(previous,a),subtree(current,z)),'PRECLAIM_ORIGINAL_TARGET_SUBTREE_UNCHANGED')

def _owner_spec(owner):
    m=re.fullmatch(r'在携程查询([0-9]{4})年([0-9]{1,2})月([0-9]{1,2})日([^，。\r\n]{1,24})到([^，。\r\n]{1,24})的单程机票，1位成人，经济舱，读取真实航班和价格。只查询，不预订、不提交订单、不支付。',owner)
    need(m is not None,'WHOLE_FINITE_FLIGHT_OWNER')
    import datetime
    date=datetime.date(int(m[1]),int(m[2]),int(m[3])).isoformat()
    spec=_original.owner_spec(owner)
    fields(spec,{'from':m[4],'to':m[5],'departure_date':date,'adults':1,'trip':'one_way','cabin':'economy',
      'booking_or_passenger_selection_authorized':False,'order_submission_authorized':False},'ORIGINAL_OWNER_PARSE_EQUAL')
    return spec

def _macro(data,base,binding,route,spec):
    mid=route['parent_model_run_id'];macro=record(data,base+'hcsn-search-macro-'+mid+'.json')
    wanted={'tool':'search_flights',**{k:spec[k] for k in ('from','to','departure_date','adults','trip','cabin')}}
    fields(macro,{'schema':'hepta.hcsn-search-proposal.v1','task_id':binding['task_id'],
      'owner_sha256':binding['owner_sha256'],'target_sha256':binding['target_sha256'],'display_id':binding['display_id'],
      'model_run_id':mid,'checkpoint_sha256':CHECKPOINT,'edit_epoch':1,'backend':'hcsn_gles31',
      'high_level_tool':'search_flights','literal_parameters_from_complete_owner':True,
      'language_model_generated_text':False,'typed_tool_proposal':wanted,'grants_input_authority':False,
      'external_model_used':False,'old_llm_used':False},'EXACT_HCSN_SEARCH_MACRO')
    typed=record(data,base+'typed-search-proposal.json')
    need(same(typed,{**macro,'original_parameters_equal':True,'app_query_executed':False,'business_completed':False}),'PUBLISHED_TYPED_OWNER_PROPOSAL')
    return macro,data['files'][base+'hcsn-search-macro-'+mid+'.json']['sha256']


def _prepared_route_begin(event,binding,route,state,actions,decisions,forwards,commits,ocr_count,
                          route_returns,route_rejections,recovery_pending,spec,observe):
    """Validate evidence of read-before-selection; this grants no input authority."""
    fields(event,{'kind':'routing_prepared_before_model','complete_preparation_before_model':True,
      'new_proposal_only':True,'same_live_proof_objects':True,'serialized_evidence_grants_authority':False,
      'numeric_state_committed':False,'input_replayed':False,'proof_deadline_extended':False,
      'preparation_deadline_extended':False,'numeric_state_sha256':float_hash(state),
      'action_attempts':actions,'consumed_attempts':actions,'typed_numeric_decisions_before':decisions,
      'actual_gpu_forward_calls_before':forwards,'verified_effects_before':commits+ocr_count,
      'model_rounds_before':decisions,'routed_inputs_before':len(route_returns)+len(route_rejections)},
      'PREPARED_ROUTE_ORIGINAL_PREFIX')
    need(match(UUID,event.get('preparation_id')),'PREPARED_ROUTE_ID')
    anchor=observe(event.get('source_observation_id'));source=observe(event.get('observation_id'))
    need(anchor['observation_id']!=source['observation_id']
         and event.get('source_graph_sha256')==anchor['graph_sha256']
         and event.get('graph_sha256')==source['graph_sha256'],'PREPARED_ROUTE_ORIGINAL_FRAMES')
    for k in ('window_id','task_id_android','display_id','window_set_sha256'):
        need(same(anchor.get(k),source.get(k)) and same(event.get(k),source.get(k)),
             'PREPARED_ROUTE_SAME_OWNED_'+k)
    a,z=anchor['window_after'],source['window_after']
    for k in ('generation','target_identity_sha256','display_id','window_id','task_id',
              'parent_task_id','task_token_id','user_id','user_serial','full_uid'):
        need(same(a.get(k),z.get(k)),'PREPARED_ROUTE_ANCHOR_SCOPE_'+k)
    before,after=source['window_before'],source['window_after']
    for k in ('generation','target_identity_sha256','display_id','window_id','task_id',
              'parent_task_id','task_token_id','user_id','user_serial','full_uid'):
        need(same(before.get(k),after.get(k)),'PREPARED_ROUTE_BRACKET_SCOPE_'+k)
    fields(event,{'before_proof_sha256':before['proof_sha256'],'after_proof_sha256':after['proof_sha256'],
      'proof_observed_elapsed_ms':after['observed_elapsed_ms'],
      'proof_expires_elapsed_ms':after['expires_elapsed_ms'],
      'before_proof_expires_elapsed_ms':before['expires_elapsed_ms'],
      'original_work_deadline_elapsed_ms':binding['original_work_deadline_elapsed_ms'],
      'original_lease_deadline_elapsed_ms':binding['original_work_deadline_elapsed_ms']+30000},
      'PREPARED_ROUTE_ORIGINAL_PROOFS')
    for k in ('preparation_started_elapsed_ms','preparation_deadline_elapsed_ms','input_deadline_elapsed_ms',
              'original_work_deadline_elapsed_ms','original_lease_deadline_elapsed_ms'):
        need(integer(event.get(k)) and event[k]>=0,'PREPARED_ROUTE_CLOCK_'+k)
    start=event['preparation_started_elapsed_ms'];end=event['preparation_deadline_elapsed_ms']
    limits=[start+16000,anchor['started_elapsed_ms']+90000,binding['original_work_deadline_elapsed_ms'],
            event['original_lease_deadline_elapsed_ms'],route.get('routing_deadline_elapsed_ms')]
    need(all(integer(v) for v in limits),'PREPARED_ROUTE_CLOCK_LIMITS')
    if recovery_pending is not None:
        previous,previous_plan,rejected,original_read_deadline=recovery_pending
        need(anchor['observation_id']==previous['observation_id']
             and source['started_elapsed_ms']>=rejected['finished_elapsed_ms'],
             'PREPARED_ROUTE_SINGLE_RECOVERY_SOURCE')
        limits.append(original_read_deadline)
    need(end==min(limits) and start>=anchor['finished_elapsed_ms']
         and start<=source['started_elapsed_ms']<=source['finished_elapsed_ms']<end
         and end-start<=16000,'PREPARED_ROUTE_ORIGINAL_16S_SCOPE')
    for w in (before,after):
        need(integer(w.get('observed_elapsed_ms')) and integer(w.get('expires_elapsed_ms'))
             and source['started_elapsed_ms']<=w['observed_elapsed_ms']<=source['finished_elapsed_ms']
             and 0<w['expires_elapsed_ms']-w['observed_elapsed_ms']<=10000,
             'PREPARED_ROUTE_REAL_PROOF_CLOCK')
    input_deadline=min(end,before['expires_elapsed_ms'],after['expires_elapsed_ms'])
    need(event['input_deadline_elapsed_ms']==input_deadline
         and source['finished_elapsed_ms']<input_deadline,'PREPARED_ROUTE_NO_PROOF_RENEWAL')
    prior=event.get('prior_role');current=event.get('prepared_role')
    _role(prior,anchor,spec);_role(current,source,spec)
    for k in ('role','phase','field','literal','node_label'):
        need(same(prior.get(k),current.get(k)),'PREPARED_ROUTE_FINITE_ROLE_'+k)
    need(prior.get('role') in ROLES,'PREPARED_ROUTE_ACTION_ROLE')
    return {'event':event,'source':source,'anchor':anchor,'plan':current,'selection':None}


def _prepared_route_selected(event,preparation,pending,block,data,base,binding,route,macro_sha):
    need(preparation is not None and preparation['selection'] is None and pending is not None
         and len(block)==2 and block[0] is pending and block[-1].get('role')=='OBSERVE',
         'PREPARED_ROUTE_ONE_NEW_NUMERIC_SELECTION')
    first=preparation['event'];source=preparation['source']
    expected={k:v for k,v in first.items() if k not in ('kind','prior_role','prepared_role')}
    fields(event,dict(expected,kind='prepared_route_proposal_selected'),'PREPARED_ROUTE_IMMUTABLE_CAPSULE')
    need(set(event)==set(expected)|{'kind','model_run_id','numeric_proposal_sha256','selection_deadline_elapsed_ms'},
         'PREPARED_ROUTE_SELECTION_FIELDS')
    mid=event.get('model_run_id');need(exact_id(mid) and digest(event.get('numeric_proposal_sha256')),'PREPARED_ROUTE_SELECTION_ID')
    packet=record(data,base+'hcsn-flight-route-proposal-'+mid+'.json',event['numeric_proposal_sha256'])
    fields(packet,{'schema':'hepta.hcsn-flight-routing-proposal.v1','model_run_id':mid,
      'parent_model_run_id':route['parent_model_run_id'],'parent_model_receipt_sha256':macro_sha,
      'checkpoint_sha256':CHECKPOINT,'edit_epoch':1,'observation_id':source['observation_id'],
      'graph_sha256':source['graph_sha256'],'language_model_generated_text':False,
      'parameters_are_original_owner_literals':True,'grants_action_authority':False,
      'external_model_used':False,'old_llm_used':False},'PREPARED_ROUTE_ORIGINAL_PACKET')
    fields(packet,{k:binding[k] for k in ('task_id','generation','owner_sha256','target_sha256','display_id','runtime_generation')},
      'PREPARED_ROUTE_PACKET_SCOPE')
    need(same(packet.get('actual_numeric_selection'),pending) and same(packet.get('role_contract'),preparation['plan'])
         and pending.get('observation_id')==source['observation_id']
         and pending.get('graph_sha256')==source['graph_sha256'],'PREPARED_ROUTE_CURRENT_SELECTED_FRAME')
    expected_deadline=min(source['finished_elapsed_ms']+1500,binding['original_work_deadline_elapsed_ms'],
                          route['routing_deadline_elapsed_ms'],first['input_deadline_elapsed_ms'])
    need(event.get('selection_deadline_elapsed_ms')==expected_deadline
         and all(v.get('original_deadline_elapsed_ms')==expected_deadline for v in block),
         'PREPARED_ROUTE_ORIGINAL_1500MS_SELECTION')
    preparation['selection']=event
    return preparation

def _prepared_route_dispatch(preparation,packet,source,fresh,claim,returned,binding,unclaimed=False):
    capsule=fresh.get('hcsn_flight_prepared_route')
    if preparation is None:
        need(capsule is None,'PREPARED_ROUTE_EVIDENCE_REQUIRED_FOR_REUSED_PROOF')
        return
    need(preparation['selection'] is not None,'PREPARED_ROUTE_SELECTION_BEFORE_INPUT')
    first=preparation['event'];selected=preparation['selection']
    need(source['observation_id']==preparation['source']['observation_id']
         and packet.get('model_run_id')==selected['model_run_id'],
         'PREPARED_ROUTE_SAME_INPUT_PACKET')
    expected={k:v for k,v in first.items() if k not in ('kind','prior_role','prepared_role')}
    need(type(capsule) is dict and set(capsule)==set(expected)|{'phase'},'PREPARED_ROUTE_CAPTURE_FIELDS')
    fields(capsule,dict(expected,phase='new_complete_ax_under_original_live_preparation'),
           'PREPARED_ROUTE_CAPTURE_ORIGINAL_CAPSULE')
    need(same(source.get('window_before'),fresh.get('window_before'))
         and same(source.get('window_after'),fresh.get('window_after'))
         and fresh.get('graph_consistency')=='latest_complete_owned_ax_snapshot'
         and fresh.get('observation_alone_grants_input') is False,
         'PREPARED_ROUTE_SAME_ORIGINAL_PROOF_BYTES')
    f=returned.get('final_input_read');need(type(f) is dict,'PREPARED_ROUTE_FINAL_READ')
    need(f.get('original_preparation_deadline_elapsed_ms')==first['input_deadline_elapsed_ms']
         and integer(f.get('read_deadline_elapsed_ms'))
         and f['read_deadline_elapsed_ms']<=first['input_deadline_elapsed_ms']
         and integer(f.get('finished_elapsed_ms'))
         and f['finished_elapsed_ms']<first['input_deadline_elapsed_ms'],
         'PREPARED_ROUTE_FINAL_READ_WITHIN_ORIGINAL_CLOCKS')
    if unclaimed:
        fields(returned,{'dispatch_attempted':False,'accepted':None,'error':'GENERAL_APP_NODE_REFRESH_STALE'},
               'PREPARED_ROUTE_UNCLAIMED_IS_NOT_INPUT')
    else:
        need(f['finished_elapsed_ms']<selected['selection_deadline_elapsed_ms'],
             'PREPARED_ROUTE_SELECTED_INPUT_STILL_CURRENT')


def _search_policy(data,base,binding,terminal,route,policy,macro,macro_sha,spec,observe):
    events=policy['events'];state=[.5]*64;pending=None;dispatched=None;latest_read=None
    decisions=0;commits=0;route_returns=[];route_commits=[];last_typed=None;finished=False;macro_seen=False
    route_rejections=[];recovery_pending=None
    route_prepared=None;prepared_ids=set();numeric_seen=0;last_numeric_block=[]
    i=0;states={0:float_hash(state)};actions=0;ocr_count=0
    while i<len(events):
        e=events[i];kind=e.get('kind')
        if kind=='actual_hcsn_numeric_candidate':
            block=[]
            while i<len(events) and events[i].get('kind')=='actual_hcsn_numeric_candidate':
                block.append(events[i]);i+=1
                if block[-1].get('role')=='OBSERVE':break
            numeric_seen+=len(block);last_numeric_block=block
            selected=_selected_block(block,state,observe,terminal.get('error'),terminal.get('max_model_rounds'),actions,commits+ocr_count)
            if selected is None:
                need(i==len(events),'ABSTENTION_IS_TERMINAL');states[i]=float_hash(state);continue
            if route_prepared is not None:
                need(selected.get('role')==ROLES[route_prepared['plan']['role']]
                     and selected.get('observation_id')==route_prepared['source']['observation_id']
                     and selected.get('node_id')==route_prepared['plan']['node_id'],
                     'PREPARED_ROUTE_NEXT_NUMERIC_BRANCH')
            decisions+=1
            if not macro_seen:
                need(same(selected,macro['actual_numeric_selection']),'MACRO_NUMERIC_EVENT_JOIN');macro_seen=True
                states[i]=float_hash(state)
                continue
            need(pending is None,'NO_REPLACING_UNVERIFIED_BRANCH')
            if recovery_pending is not None:
                previous,previous_plan,rejected,deadline=recovery_pending
                current=observe(selected.get('observation_id'))
                _preclaim_fresh_selection(previous,current,previous_plan,rejected,deadline,
                                         selected,block,binding,spec)
                recovery_pending=None
            if selected['role']=='FINISH':
                need(terminal.get('goal_verified') is True and policy.get('terminal_goal_verified') is True
                     and commits>=2,'FINISH_REQUIRES_INDEPENDENT_GOAL')
                state=selected['next_state'];finished=True
            else:pending=selected
            states[i]=float_hash(state)
            continue
        i+=1
        if kind=='routing_prepared_before_model':
            need(macro_seen and pending is None and dispatched is None and route_prepared is None
                 and not finished and e.get('preparation_id') not in prepared_ids,'ONE_UNSELECTED_ROUTE_PREPARATION')
            route_prepared=_prepared_route_begin(e,binding,route,state,actions,decisions,numeric_seen,
                commits,ocr_count,route_returns,route_rejections,recovery_pending,spec,observe)
            prepared_ids.add(e['preparation_id'])
        elif kind=='prepared_route_proposal_selected':
            need(dispatched is None and pending is not None and pending.get('role','').startswith('FLIGHT_ROUTE_'),
                 'PREPARED_ROUTE_PENDING_NUMERIC_BRANCH')
            route_prepared=_prepared_route_selected(e,route_prepared,pending,last_numeric_block,
                                                    data,base,binding,route,macro_sha)
        elif kind=='routed_original_dispatch_returned':
            need(pending is not None and dispatched is None and pending['role'].startswith('FLIGHT_ROUTE_'),'ROUTE_PENDING_BRANCH')
            mid=e.get('model_run_id');need(exact_id(mid),'ROUTE_RUN')
            p=base+'hcsn-flight-route-proposal-'+mid+'.json';packet=record(data,p,e.get('numeric_proposal_sha256'))
            fields(packet,{'parent_model_run_id':route['parent_model_run_id'],'parent_model_receipt_sha256':macro_sha},'ROUTE_PARENT_MACRO')
            source,plan,returned=_route_dispatch(data,base,binding,packet,pending,e.get('receipt'),spec,observe,
                                                  preparation=route_prepared)
            route_prepared=None
            need(e.get('numeric_state_committed') is False,'DISPATCH_IS_NOT_EFFECT')
            dispatched=(mid,source,plan,returned);latest_read=None;route_returns.append(dispatched);actions+=1
        elif kind=='original_routing_preclaim_rejection_discarded':
            need(pending is not None and pending.get('role')=='FLIGHT_ROUTE_ENTRY'
                 and dispatched is None and not route_returns and not route_rejections
                 and actions==0 and commits==0 and decisions==2 and recovery_pending is None,
                 'PRECLAIM_FIRST_UNDISPATCHED_PREFORM_ONLY')
            mid=e.get('model_run_id');need(exact_id(mid),'PRECLAIM_RUN_ID')
            packet=record(data,base+'hcsn-flight-route-proposal-'+mid+'.json',e.get('numeric_proposal_sha256'))
            fields(packet,{'parent_model_run_id':route['parent_model_run_id'],
              'parent_model_receipt_sha256':macro_sha},'PRECLAIM_PARENT_MACRO')
            aid=e.get('attempt_id');need(match(UUID,aid),'PRECLAIM_ATTEMPT_ID')
            returned=record(data,base+'attempt-'+aid+'.result.json',e.get('result_sha256'))
            source,plan,rejected=_route_dispatch(data,base,binding,packet,pending,returned,spec,observe,
                                                preclaim_event=e,routing_deadline=route.get('routing_deadline_elapsed_ms'),
                                                preparation=route_prepared)
            route_prepared=None
            recovery_pending=(source,plan,rejected,e['original_read_deadline_elapsed_ms'])
            route_rejections.append((mid,aid));pending=None
        elif kind=='routed_fresh_effect_read':
            need(dispatched is not None and same(e.get('expected'),dispatched[2])
                 and type(e.get('actual_effect_verified')) is bool and e.get('numeric_state_committed') is False,'ROUTE_FRESH_READ_EVENT')
            cur=observe(e.get('observation_id'));need(cur['graph_sha256']==e.get('graph_sha256'),'ROUTE_READ_GRAPH')
            _owned_fresh(dispatched[1],cur,dispatched[3]['finished_elapsed_ms'],binding)
            latest_read=(cur,e['actual_effect_verified'])
        elif kind=='routed_actual_effect_commit':
            need(pending is not None and dispatched is not None and latest_read is not None and latest_read[1]
                 and e.get('model_run_id')==dispatched[0] and e.get('numeric_state_committed') is True,'EFFECT_BEFORE_COMMIT')
            actual_sha=data['files'][base+'attempt-'+dispatched[3]['attempt_id']+'.result.json']['sha256']
            need(e.get('accepted_receipt_sha256')==actual_sha,'COMMIT_ACCEPTED_ORIGINAL_HASH')
            _route_effect(dispatched[2],dispatched[1],latest_read[0],e.get('proof'),spec)
            state=pending['next_state'];need(e.get('state_sha256')==float_hash(state),'COMMITTED_BRANCH_HASH')
            route_commits.append(dispatched[0]);commits+=1
            if dispatched[2]['role']=='TYPE_CITY':last_typed=(dispatched[2],dispatched[1],latest_read[0],e['proof'])
            pending=None;dispatched=None;latest_read=None
        elif kind=='city_result_read_only_wait':
            need(pending is None and last_typed is not None and e.get('numeric_state_committed') is False
                 and e.get('input_replayed') is False and type(e.get('unique_original_offered_city')) is bool,'READ_ONLY_CITY_WAIT')
            cur=observe(e.get('observation_id'));need(cur['graph_sha256']==e.get('graph_sha256'),'WAIT_GRAPH')
            _owned_fresh(last_typed[2],cur,last_typed[2]['finished_elapsed_ms'],binding)
            ns=_nodes(cur);q=_resource(ns,'et_input')
            p=dict(last_typed[3],observation_id=cur['observation_id'],graph_sha256=cur['graph_sha256'],query_node_id=q['id'])
            _route_effect(last_typed[0],last_typed[1],cur,p,spec)
            if e['unique_original_offered_city']:
                key=last_typed[0]['field']
                matches=[n for n in ns.values() if n.get('text')==spec[key] and n['id'] in cur.get('click_nodes',[])
                  and n.get('editable') is False and n.get('visible') is True and n.get('enabled') is True
                  and 16 in n['actions'] and cur.get('action_policy',{}).get(n['id'])=='ordinary_local_navigation']
                need(len(matches)==1,'WAIT_UNIQUE_ACTUAL_CITY')
        elif kind=='original_calendar_preclaim_rejection_discarded':
            need(pending is not None and pending['role']=='FLIGHT_DATE_TOOL' and dispatched is None
                 and e.get('observation_id')==pending['observation_id'] and e.get('numeric_state_committed') is False
                 and e.get('replay_permission_from_this_policy') is False,'SEALED_UNCLAIMED_BRANCH_DISCARD')
            pending=None
        elif kind=='independent_effect_readback':
            need(pending is not None and dispatched is None and pending['role'] in ('FLIGHT_DATE_TOOL','FLIGHT_QUERY')
                 and e.get('numeric_state_committed') is True,'ORIGINAL_TOOL_EFFECT')
            cur=observe(e.get('observation_id'));need(cur['graph_sha256']==e.get('graph_sha256'),'TOOL_EFFECT_GRAPH')
            if pending['role']=='FLIGHT_DATE_TOOL':
                tool=terminal.get('calendar_date_tool');need(type(tool) is dict and tool.get('date_selected_and_read_back') is True,'ORIGINAL_DATE_READBACK')
                need(same(e.get('proof'),{k:v for k,v in tool.items() if k!='hcsn_policy'})
                     and cur['observation_id']==tool.get('readback_observation_id'),'DATE_EFFECT_SNAPSHOT')
                aid=tool.get('actual_open_attempt_id');_original.require_form(cur,tool.get('form'),spec,True)
            else:
                tool=terminal.get('flight_query_tool_workflow');need(type(tool) is dict and tool.get('independent_result_verified') is True,'ORIGINAL_QUERY_RESULT')
                need(same(e.get('proof'),cur.get('flight_result')) and cur.get('goal_verified') is True,'QUERY_RESULT_EFFECT')
                aid=tool.get('query_attempt_id')
            need(match(UUID,aid),'TOOL_ACCEPTED_ATTEMPT')
            p=base+'attempt-'+aid+'.result.json';r=record(data,p,e.get('accepted_receipt_sha256'))
            fields(r,{'model_run_id':route['parent_model_run_id'],'model_receipt_sha256':macro_sha,
              'actor_kind':'tool_workflow','model_issued':False,'accepted':True,'dispatch_attempted':True,
              'physical_input':False,'observation_id':pending['observation_id'],
              'source_graph_sha256':pending['graph_sha256'],'proposed_node_id':pending['node_id']},'SAME_ORIGINAL_TOOL_DISPATCH')
            _owned_fresh(observe(pending['observation_id']),cur,r['finished_elapsed_ms'],binding)
            state=pending['next_state'];need(e.get('state_sha256')==float_hash(state),'TOOL_EFFECT_STATE_COMMIT')
            actions+=2 if pending['role']=='FLIGHT_DATE_TOOL' else 1
            commits+=1;pending=None
        elif kind=='original_local_ocr_date_selection_substep':
            fields(e,{'model_issued_coordinates':False,'fake_clickable_date_node':False,
              'controlled_by_existing_calendar_grant':True},'LOCAL_OCR_NOT_MODEL_NODE')
            need(i>=2 and events[i-2].get('kind')=='independent_effect_readback'
                 and events[i-2].get('proof',{}).get('date_selected_and_read_back') is True,'OCR_AFTER_DATE_EFFECT')
            ocr_count+=1
        else:need(False,'UNKNOWN_POLICY_EVENT_'+str(kind))
        states[i]=float_hash(state)
    need(macro_seen and policy.get('phase_decisions')==decisions and policy.get('state_sha256')==float_hash(state),'POLICY_DECISIONS_AND_FINAL_STATE')
    ocr=sum(e.get('kind')=='original_local_ocr_date_selection_substep' for e in events)
    need(ocr<=1 and policy.get('independently_verified_inputs')==commits+ocr,'ACTUAL_VERIFIED_INPUT_COUNT')
    need(len(route_returns)<=9 and len(route_rejections)<=1
         and len(route_returns)+len(route_rejections)==route.get('routing_dispatch_calls')<=9
         and len({r[0] for r in route_returns+route_rejections})==len(route_returns)+len(route_rejections),
         'ONE_USE_ROUTING_DISPATCHES')
    keys=[r[2]['role']+':'+(r[2]['phase'] if r[2]['role']=='PRE_FORM' else r[2]['field']) for r in route_returns]
    need(len(set(keys))==len(keys),'ROUTED_SEMANTIC_ACTION_NOT_REPLAYED')
    if route.get('route_form_verified') is True:
        need(len(route_commits)==len(route_returns) and recovery_pending is None and route_prepared is None
             and route.get('pending_numeric_branch') is False and route.get('error') is None,'ALL_ROUTE_INPUT_EFFECTS_VERIFIED')
        form=route.get('form');need(type(form) is dict,'ROUTING_FINAL_FORM')
        actual=observe(form.get('observation_id'));need(form.get('graph_sha256')==actual['graph_sha256'],'ROUTE_FINAL_GRAPH')
        fields(form,{'displayed_date':_structural_form(actual,spec,True)['departure_date']['text']},'ACTUAL_ROUTING_DISPLAYED_DATE')
        fields(form,{'from':spec['from'],'to':spec['to'],'adults':'1成人','children':'0儿童','infants':'0婴儿',
          'trip':'单程','cabin':'经济舱','date_verified':False,'business_goal_verified':False},'ROUTING_COMPLETE_FORM_VALUES')
    if terminal.get('goal_verified') is True:
        need(finished and pending is None and dispatched is None and recovery_pending is None and route_prepared is None
             and policy.get('terminal_goal_verified') is True,'NO_PENDING_INPUT_AT_FINISH')
    snapshots=[route['hcsn_policy']]
    for key in ('calendar_date_tool','flight_query_tool_workflow'):
        v=terminal.get(key)
        if type(v) is dict and type(v.get('hcsn_policy')) is dict:snapshots.append(v['hcsn_policy'])
    for snapshot in snapshots:
        need(states.get(len(snapshot['events']))==snapshot.get('state_sha256'),'IMMUTABLE_PREFIX_STATE')
    return {'decisions':decisions,'committed_input_effects':commits,'calendar_internal_substeps':ocr,
      'route_inputs':len(route_returns),'route_commits':len(route_commits),
      'discarded_preclaim_attempts':len(route_rejections),'finished':finished,'state_sha256':float_hash(state)}

def _origin(origin,binding,mid,macro_sha,raw_sha):
    fields(origin,{'schema':'hepta.general-search-origin-evidence.v1','provider':'hcsn_gles31_numeric_policy',
      'task_id':binding['task_id'],'owner_sha256':binding['owner_sha256'],'model_run_id':mid,
      'model_receipt_sha256':macro_sha,'raw_text_sha256':raw_sha,'calendar_claimed':True,
      'serialized_record_grants_authority':False,'model_observed_image':False,
      'model_observed_features':True,'language_model_generated_parameters':False},'DISTINCT_HCSN_ORIGINAL_ORIGIN')

def _business(data,state,identity,owner,terminal,binding,route,macro,macro_sha,spec,observe,policy_proof):
    """Full original date/query/cards proof, with a distinct HCSN origin join."""
    fields(terminal,{'goal_verified':True,'tool_workflow_complete':True,'error':None,
      'notally_tool_workflow':None,'product_search_tool_workflow':None,'calculator_tool_workflow':None},'ORIGINAL_BUSINESS_TERMINAL')
    need(data.get('active_present') is False and data.get('active_absence_bracketed') is True,'BRACKETED_ACTIVE_ABSENCE')
    install=_original.exact_target(identity['target_wire'],identity)
    grant=terminal.get('calendar_read_grant');need(type(grant) is dict and exact_id(grant.get('grant_id')),'ORIGINAL_CALENDAR_GRANT')
    for k in ('task_id','generation','owner_sha256','target_sha256','authorization_sha256','display_id',
              'runtime_generation','runtime_config_sha256','owner_uid','target_uid','original_work_deadline_elapsed_ms'):
        need(same(grant.get(k),binding[k]),'GRANT_ORIGINAL_'+k)
    fields(grant,{'owner':state['instruction'],'parent_model_run_id':route['parent_model_run_id'],
      'model_receipt_sha256':macro_sha,'requested_date':spec['departure_date'],'maximum_input_attempts':2,
      'screenshot_purpose':'local_calendar_ocr_only','model_observed_image':False,
      'native_authority_created':False,'deserialization_can_recreate_grant':False},'CALENDAR_SAME_PARENT')
    need(integer(grant.get('task_id_android')) and grant['task_id_android']>0
      and grant.get('initial_action_attempts')==policy_proof['route_inputs']
      and grant.get('initial_model_rounds')==1+policy_proof['route_inputs']+policy_proof['discarded_preclaim_attempts']
      and grant.get('first_history_step')==policy_proof['route_inputs']+1,'CALENDAR_AFTER_ROUTING_COUNTS')
    base='files/general-app-v1/'+binding['task_id']+'/';prefix=base+'calendar-tool-'+grant['grant_id']+'-'
    plan=record(data,prefix+'plan.json');_original.grant_snapshot(plan.get('grant'),grant,None,None)
    fields(plan,{'schema':'hepta.general-calendar-tool-plan.v1','model_decisions':1,'model_coordinates_used':False,
      'maximum_input_attempts':2,'model_observed_image':False,'external_model_used':False,
      'ordinary_session_loop_integration_enabled':True},'ORIGINAL_CALENDAR_PLAN')
    raw=plan.get('original_model_output');need(type(raw) is str and digest(grant.get('raw_proposal_sha256'))
      and sha(raw)==grant['raw_proposal_sha256'] and same(strict(raw),macro['typed_tool_proposal']),'OWNER_PARAMETERS_NOT_LLM_TEXT')
    _origin(grant.get('model_origin'),binding,route['parent_model_run_id'],macro_sha,sha(raw))
    chain=_original.calendar_chain(data,state,identity,grant,terminal,spec)
    route_form=observe(route['form']['observation_id'])
    need(chain['start']['started_elapsed_ms']>=route_form['finished_elapsed_ms'],'CALENDAR_AFTER_FRESH_ROUTE')
    tool=terminal.get('flight_query_tool_workflow')
    need(type(tool) is dict and tool.get('schema')=='hepta.general-flight-query-tool.v2','REAL_QUERY_TOOL')
    fields(tool,{'query_dispatched_once':True,'independent_result_verified':True,'error':None,'input_attempts':1,
      'new_model_rounds':0,'automatic_retry':False,'replay_allowed':False,'business_goal_from_accepted_click':False,
      'physical_input_count':0,'original_login_return_pending':False,'login_return_source_observation_id':None},'QUERY_REQUIRES_FRESH_RESULT')
    child=tool.get('child');need(type(child) is dict and exact_id(child.get('workflow_id')),'QUERY_CHILD')
    source=observe(child.get('source_observation_id'));query=terminal.get('result_proof',{}).get('query_proof')
    need(type(query) is dict,'REAL_QUERY_PROOF')
    form=_original.require_form(source,query.get('form'),spec,True)
    need(source['started_elapsed_ms']>=chain['after']['finished_elapsed_ms'] and source['observation_id']!=chain['after']['observation_id']
      and same(_original.business_values(query['form']),_original.business_values(chain['readback']['form'])),'UNCHANGED_FRESH_QUERY_FORM')
    fields(query,{'form_observation':source['observation_id'],'form_graph_sha256':source['graph_sha256'],
      'departure_date':spec['departure_date'],'query_input_route':'actual_ax_click','model_reason_used_as_query_proof':False},'ACTUAL_FORM_QUERY_JOIN')
    for k in ('task_id','generation','owner_sha256','target_sha256','authorization_sha256','display_id'):
        need(same(child.get(k),binding[k]),'QUERY_CHILD_SCOPE_'+k)
    fields(child,{'package':PACKAGE,'window_id':source['window_id'],'task_id_android':grant['task_id_android'],
      'parent_model_run_id':route['parent_model_run_id'],'model_receipt_sha256':macro_sha,'raw_text_sha256':sha(raw),
      'source_observation_id':source['observation_id'],'source_graph_sha256':source['graph_sha256'],
      'source_window_set_sha256':source['window_set_sha256'],'source_started_elapsed_ms':source['started_elapsed_ms'],
      'source_finished_elapsed_ms':source['finished_elapsed_ms'],'query_node_id':form['query_control']['id'],
      'query_node_path':form['query_control']['path'],'query_node_label':'查询机票',
      'initial_action_attempts':policy_proof['route_inputs']+2,'initial_model_rounds':policy_proof['route_inputs']+1+policy_proof['discarded_preclaim_attempts'],
      'original_work_deadline_elapsed_ms':binding['original_work_deadline_elapsed_ms'],
      'actor_kind':'local_flight_query_tool','model_issued':False,'replay_allowed':False,
      'input_authority_from_serialized_record':False},'ORIGINAL_QUERY_CHILD_VALUES')
    _origin(child.get('model_origin'),binding,route['parent_model_run_id'],macro_sha,sha(raw))
    projection=_original.calendar_open_projection(source,spec)
    fields(child.get('complete_form'),{'fields':source['flight_result']['form'],'query_node_id':form['query_control']['id'],
      'query_node_path':form['query_control']['path'],'root_id':projection['form_root_node_id'],
      'root_path':projection['form_root_path'],'source_observation_id':source['observation_id'],
      'source_graph_sha256':source['graph_sha256'],'source_window_set_sha256':source['window_set_sha256']},'ORIGINAL_QUERY_FORM_PROJECTION')
    _usable(form['query_control'],source)
    fields(source['flight_result'],{'form_parameters_match':True,'full_form_date_proven':True,
      'proved_form_date':spec['departure_date']},'FULL_DATE_BEFORE_QUERY')
    need(integer(child.get('began_elapsed_ms')) and integer(child.get('original_read_deadline_elapsed_ms'))
      and source['finished_elapsed_ms']<=child['began_elapsed_ms']<child['original_read_deadline_elapsed_ms']
      ==min(binding['original_work_deadline_elapsed_ms'],child['began_elapsed_ms']+45000),'QUERY_ORIGINAL_DEADLINE')
    prefix=base+'flight-query-'+child['workflow_id']+'-'
    need(same(record(data,prefix+'terminal.json'),tool),'ORIGINAL_QUERY_TERMINAL_BYTES')
    qp=record(data,prefix+'plan.json')
    fields(qp,{'schema':'hepta.general-flight-query-plan.v1','child':child,'maximum_input_attempts':1,
      'maximum_result_reads':12,'maximum_duration_ms':45000,'model_observed_image':False,
      'model_coordinates_used':False,'automatic_retry':False,'original_model_output':raw,
      'parameters':macro['typed_tool_proposal']},'ORIGINAL_QUERY_PLAN')
    aid=query.get('actual_query_attempt_id');need(match(UUID,aid) and aid not in (grant['open_attempt_id'],grant['date_attempt_id']),'DISTINCT_QUERY_ATTEMPT')
    claim,returned,fresh=_original.accepted_attempt(data,base,grant,aid,query.get('actual_query_receipt_sha256'),source,route['parent_model_run_id'],False,False)
    fields(returned,{'actor_kind':'tool_workflow','model_issued':False,'parent_model_run_id':route['parent_model_run_id'],
      'model_receipt_sha256':macro_sha,'model_observed_image':False,'replay_allowed':False,
      'proposed_node_id':form['query_control']['id'],'source_graph_sha256':source['graph_sha256'],
      'source_window_set_sha256':source['window_set_sha256'],'target_continuity':'same_live_ax_identity_and_subtree'},'QUERY_ORIGINAL_ACTOR')
    need(same(returned.get('tool_workflow'),child) and same(returned.get('window_ownership'),fresh['window_after'])
      and same(tool.get('query_effect'),returned) and tool.get('query_attempt_id')==aid
      and tool.get('query_receipt_sha256')==query['actual_query_receipt_sha256'] and 'input_route' not in returned,'QUERY_ACTUAL_CHILD_RETURN')
    prepared=_original.require_form(fresh,fresh['flight_result']['form'],spec,True)
    need(returned.get('node_id')==prepared['query_control']['id'] and returned.get('node_path')==prepared['query_control']['path']
      and same(_original.business_values(fresh['flight_result']['form']),_original.business_values(query['form'])),'PREPARED_QUERY_FORM_CONTINUITY')
    context=returned.get('flight_input_context');_original.same_scope(context,grant)
    last=returned['final_input_read']
    fields(context,{'schema':'hepta.general-flight-input-context.v1','source_observation_id':source['observation_id'],
      'prepared_observation_id':fresh['observation_id'],'source_graph_sha256':source['graph_sha256'],
      'prepared_graph_sha256':fresh['graph_sha256'],'final_graph_sha256':last['graph_sha256'],
      'window_set_sha256':source['window_set_sha256'],'display_id':binding['display_id'],'window_id':source['window_id'],
      'task_id_android':grant['task_id_android'],'action':'click','source_node_id':form['query_control']['id'],
      'source_node_path':form['query_control']['path'],'prepared_node_id':returned['node_id'],'prepared_node_path':returned['node_path'],
      'final_node_id':last['current_node_id'],'final_node_path':last['current_node_path'],
      'business_values':_original.business_values(query['form']),'grants_action_authority':False,
      'serialized_evidence_is_authority':False,'query_submitted_or_verified':False},'ACTUAL_SOURCE_PREPARED_FINAL_QUERY_CONTEXT')
    semantic=sha(_original.nested_wire(data,base+'attempt-'+aid+'.result.json','flight_input_context','business_values'))
    need(all(context.get(k)==semantic for k in ('source_semantic_sha256','prepared_semantic_sha256','final_semantic_sha256')),'QUERY_SEMANTIC_WIRE_HASH')
    need(integer(context.get('prepared_elapsed_ms')) and integer(context.get('finished_elapsed_ms'))
      and fresh['finished_elapsed_ms']<=context['prepared_elapsed_ms']<=last['started_elapsed_ms']<=last['finished_elapsed_ms']
      <=context['finished_elapsed_ms']<=returned['finished_elapsed_ms']==query.get('query_returned_elapsed_ms'),'QUERY_FINAL_READ_ORDER')
    reads=tool.get('result_reads');need(type(reads) is list and 1<=len(reads)<=12,'BOUNDED_CURRENT_RESULTS')
    seen={source['observation_id'],fresh['observation_id']};previous=returned['finished_elapsed_ms'];result_read=None
    for index,item in enumerate(reads):
        need(type(item) is dict and exact_id(item.get('observation_id')) and item['observation_id'] not in seen,'DISTINCT_RESULT_READ')
        oid=item['observation_id'];seen.add(oid);cur=observe(oid)
        need(data['files'][base+'observation-'+oid+'.json']['sha256']==item.get('observation_sha256'),'RESULT_ORIGINAL_BYTES')
        fields(cur,{k:item[k] for k in ('observation_id','started_elapsed_ms','finished_elapsed_ms','graph_sha256','window_set_sha256')},'RESULT_CURRENT_IDENTITY')
        need(previous<=cur['started_elapsed_ms']<=cur['finished_elapsed_ms']<child['original_read_deadline_elapsed_ms']
          and item.get('verified') is (index==len(reads)-1),'RESULT_READ_ORDER_AND_STOP')
        fields(cur['flight_result'],{'verified':item['verified'],'reason':item['reason'],'query_proof':query},'SAME_ORIGINAL_QUERY_RESULT')
        if item['verified']:_original.current_cards(cur,cur['flight_result'],spec,grant,query)
        previous=cur['finished_elapsed_ms'];result_read=cur
    need(integer(tool.get('finished_elapsed_ms')) and previous<=tool['finished_elapsed_ms']<child['original_read_deadline_elapsed_ms']
      and same(tool.get('result_proof'),result_read['flight_result']),'QUERY_TOOL_RESULT_JOIN')
    final=observe(terminal.get('last_observation_id'))
    need(final['observation_id'] not in seen and final['started_elapsed_ms']>=tool['finished_elapsed_ms']
      and data['files'][base+'observation-'+final['observation_id']+'.json']['sha256']==terminal.get('last_observation_sha256'),'INDEPENDENT_FINAL_RESULT_READ')
    nested={k:v for k,v in chain['readback'].items() if k not in ('flight_year_proof_sha256','hcsn_policy')}
    nested['existing_flight_progress_year_proof_updated']=False
    need(same(query.get('year_proof'),{'kind':'actual_local_calendar_selection_and_fresh_form','calendar_readback':nested,
      'proved_form_date':spec['departure_date'],'year_from_owner_or_model':False}),'YEAR_FROM_ACTUAL_CALENDAR_NOT_OWNER')
    need(chain['readback']['flight_year_proof_sha256']==sha(_original.nested_wire(data,
      base+'observation-'+final['observation_id']+'.json','flight_result','query_proof','year_proof')),'ORIGINAL_YEAR_PROOF_BYTES')
    cards=_original.current_cards(final,terminal.get('result_proof'),spec,grant,query)
    need(terminal.get('action_attempts')==policy_proof['route_inputs']+3
      and terminal.get('model_rounds')==policy_proof['route_inputs']+1+policy_proof['discarded_preclaim_attempts']
      and integer(terminal.get('max_model_rounds')) and terminal['action_attempts']<=terminal['max_model_rounds'],'ORIGINAL_COUNTS_NOT_REWRITTEN')
    steps=terminal.get('steps');need(type(steps) is list and len(steps)<=64,'ACTUAL_SESSION_STEPS')
    date_rows=[r for r in steps if type(r) is dict and r.get('calendar_grant') is not None]
    query_rows=[r for r in steps if type(r) is dict and r.get('flight_query_tool') is not None]
    need(len(date_rows)==len(query_rows)==1,'ONE_CALENDAR_ONE_QUERY')
    fields(date_rows[0],{'step':grant['first_history_step'],'maximum_history_slots':2,'actor_kind':'tool_workflow',
      'model_issued':False,'calendar_date_tool':terminal['calendar_date_tool'],'calendar_grant':grant},'DATE_ORIGINAL_SESSION_JOIN')
    fields(query_rows[0],{'step':policy_proof['route_inputs']+3,'actor_kind':'tool_workflow','model_issued':False,
      'model_run_id':route['parent_model_run_id'],'observation_id':source['observation_id'],
      'flight_query_tool':tool,'effect':returned},'QUERY_ORIGINAL_SESSION_JOIN')
    return {'current_visible_cards':cards,'target_installation':install,'from':spec['from'],'to':spec['to'],
      'date':spec['departure_date'],'query_attempt_id':aid,'phone_local_calendar_evidence_joined':True,
      'availability_or_checkout_price_verified':False,'all_result_pages_exhausted':False}

def validate(data,state,identity,owner,terminal,control):
    """Return verified=True only for independently proved full flight results.

    Legitimate incomplete workflows return an explicit partial proof. Malformed,
    cross-task, stale, altered or unverifiable evidence raises ValueError.
    """
    need(_original is not None,'PURE_BUSINESS_HELPERS_CONFIGURED')
    fields(control,{'cleanup_known':True,'active':False,'target_verified':True},'ORIGINAL_INDEPENDENT_CONTROL')
    binding=_binding(data,state,identity,owner,terminal);task=binding['task_id']
    route,cleanup,policy=_parts(terminal,task);base='files/general-app-v1/'+task+'/'
    paths=paths_for(terminal,task,data)
    need(type(state.get('hcsn_flight_evidence_paths')) is list and set(paths).issubset(state['hcsn_flight_evidence_paths']),'COLLECTOR_FIXED_POINT_BOUND')
    need(sum(data.get('files',{}).get(p,{}).get('bytes',0) for p in paths)<=MAX_LINKED_BYTES,'TOTAL_ORIGINAL_BYTES_BOUND')
    need(same(record(data,base+'hcsn-flight-routing.json'),route),'ROUTING_TERMINAL_RAW_SNAPSHOT')
    spec=_owner_spec(state['instruction']);macro,macro_sha=_macro(data,base,binding,route,spec)
    def observe(oid):
        value=observation(data,base,oid,binding,_original)
        if value.get('ctrip_ad_dismiss') is not None:_ad_installation(value,identity)
        return value
    numeric_events=[e for e in policy['events'] if e.get('kind')=='actual_hcsn_numeric_candidate']
    gpu=numeric_gpu_chain(data,terminal,binding,numeric_events,observe)
    policy_proof=_search_policy(data,base,binding,terminal,route,policy,macro,macro_sha,spec,observe)
    success=terminal.get('goal_verified') is True
    business=_business(data,state,identity,owner,terminal,binding,route,macro,macro_sha,spec,observe,policy_proof) if success else None
    if not success:
        need(terminal.get('tool_workflow_complete') is False and policy.get('terminal_goal_verified') is False,'PARTIAL_IS_NOT_COMPLETION')
    return {'schema':'hepta.controller-hcsn-flight-proof.v1','verified':success,'status':'verified' if success else 'partial',
      'task_id':task,'owner_sha256':binding['owner_sha256'],'generation':binding['generation'],'display_id':binding['display_id'],
      'routing_verified':route.get('route_form_verified') is True,'gpu_verified':True,'gpu':gpu,'numeric_policy':policy_proof,
      'business':business,'partial_reason':None if success else terminal.get('error') or 'independent_flight_result_not_verified',
      'old_llm_used':False,'external_model_used':False,'grants_input_authority':False,'cleanup_rewritten':False,
      'business_counts_rewritten':False,'original_cleanup_independently_verified':True,
      'linked_original_files':[{'path':p,'sha256':data['files'][p]['sha256'],'bytes':data['files'][p]['bytes']}
        for p in paths if p in data.get('files',{})]}
