"""Four original synthetic HOST fixture functions.
The consumer regression loads these functions into its explicit test namespace.
No actual phone observations or operation receipts are embedded here.
"""
def sha(v):return hashlib.sha256(v if isinstance(v,bytes) else v.encode()).hexdigest()

def wire(schema):
    def t(v):b=v.encode('ascii');return len(b).to_bytes(2,'big',signed=True)+b
    def i(v,n):return v.to_bytes(n,'big',signed=True)
    raw=t(schema)+i(10,4)+i(7,8)+i(0,4)+t('android.os.usertype.profile.MANAGED')+i(1012345,4)
    raw+=t(M.PACKAGE)+t(M.PACKAGE+'/.SyntheticFixture')+i(M.JD.VERSION,8)+i(1,4)
    raw+=t('base')+t(M.JD.APK)+i(1,4)+t(M.JD.SIGNER)
    import base64
    return base64.urlsafe_b64encode(raw).rstrip(b'=').decode(),sha(raw)

def fixture(schema='hepta.explicit-profile-target.v2',work=30000):
    task='a'*32;gen='00000000-0000-4000-8000-000000000001';gpu='b'*32
    original='c'*32;fresh='d'*32;runtime='e'*32
    text='在京东搜索“手机”，只查看结果。';wtext,tsha=wire(schema)
    target={'schema':schema,'user':10,'serial':7,'parent_user':0,
      'user_type':'android.os.usertype.profile.MANAGED','uid':1012345,'package':M.PACKAGE,
      'component':M.PACKAGE+'/.SyntheticFixture','version_code':M.JD.VERSION,
      'apk_hashes':{'base':M.JD.APK},'signer_sha256':[M.JD.SIGNER],'wire_bytes_sha256':tsha}
    b={'task_id':task,'owner_sha256':sha(text),'generation':gen,'display_id':951,
      'target_sha256':tsha,'target_uid':target['uid'],'authorization_sha256':sha('synthetic authorization'),
      'runtime_generation':runtime,'runtime_config_sha256':sha('synthetic runtime'),
      'package':M.PACKAGE,'owner_uid':10481,'original_work_deadline_elapsed_ms':work}
    base='files/general-app-v1/'+task+'/';gbase='files/hcsn-model-runs-v1/'+gpu+'/'
    window={'schema':'hepta.profile-window-ownership.v1','generation':gen,
      'target_identity_sha256':tsha,'display_id':951,'window_id':41,'task_id':2100,
      'parent_task_id':2099,'user_id':10,'user_serial':7,'full_uid':target['uid'],
      'task_token_id':'00000000-0000-4000-8000-000000000002','proof_sha256':sha('synthetic proof'),
      'expires_elapsed_ms':work+2000,'serialized_token_is_authority':False,'grants_action_authority':False}
    row={'id':'n0','path':'0','parent':'','window':41,'text':'','description':'','hint':'搜索',
      'resource':'synthetic/query','class':'android.widget.EditText','visible':True,'enabled':True,
      'password':False,'editable':True,'clickable':False,'scrollable':False,'showing_hint_text':True,
      'actions':[2097152],'bounds':[0,0,20,20],'children':0}
    def observation(oid,start,finish):
        v={k:b[k] for k in ('task_id','owner_sha256','generation','authorization_sha256','target_sha256','display_id')}
        v.update(schema='hepta.general-app-observation.v1',observation_id=oid,package=M.PACKAGE,
          complete=True,physical_input_count=0,observation_alone_grants_input=False,
          graph_sha256=sha('synthetic graph '+oid),window_set_sha256=sha('synthetic one window'),
          window_id=41,task_id_android=2100,started_elapsed_ms=start,finished_elapsed_ms=finish,
          window_set=[{'id':41,'display':951,'task':2100,'type':1,'package':M.PACKAGE,
                       'root_refreshed':True,'root_window':41}],window_before=copy.deepcopy(window),
          window_after=copy.deepcopy(window),nodes=[copy.deepcopy(row)],editable_nodes=['n0'],click_nodes=[])
        auth={k:v[k] for k in ('task_id','generation','owner_sha256','authorization_sha256','target_sha256',
          'display_id','window_id','task_id_android','graph_sha256','window_set_sha256')}
        auth.update(schema='hepta.ordinary-authentication-surface-restriction.v1',authentication_page=False,
          package=M.PACKAGE,profile_user_id=10,full_uid=target['uid'],grants_action_authority=False)
        v['ordinary_authentication_surface_restriction']=auth;return v
    old=observation(original,1000,1100);new=observation(fresh,1250,1400)
    recovery={k:b[k] for k in ('task_id','owner_sha256','generation','target_sha256','display_id')}
    recovery.update(schema='hepta.hcsn-jd-initial-read-recovery.v1',typed_failure='GENERAL_APP_ROOT_REFRESH_STALE',
      original_observation_id=original,original_graph_sha256=old['graph_sha256'],
      original_window_set_sha256=old['window_set_sha256'],original_window_ownership=copy.deepcopy(window),
      original_capture_deadline_elapsed_ms=min(work,17000),maximum_recoveries=1,started_elapsed_ms=1200,
      complete=True,fresh_observation_id=fresh,fresh_graph_sha256=new['graph_sha256'],finished_elapsed_ms=1450,
      live_gate_unchanged=True,gpu_open_before_recovery=False,actual_gpu_forward_calls_before_recovery=0,
      numeric_decisions_before_recovery=0,numeric_state_committed=False,input_replayed=False,
      serialized_evidence_grants_authority=False)
    request={'schema':'hepta.jd-readonly-search-request.v1','owner':text,'owner_sha256':sha(text),
      'package':M.PACKAGE,'kind':'search','query_literal':'手机','query_sha256':sha('手机'),
      'query_start_utf16':6,'query_end_utf16':8,'detail_required':False,'query_executed':False,
      'business_verified':False,'grants_action_authority':False,'grants_tool_authority':False,
      'contract_sha256':sha('synthetic contract')}
    events=[]
    for role,head in (('TYPE_QUERY',22),('OBSERVE',20)):
        x=[0]*32
        for k in (0,3,5,14,15,16,head,25,29,31):x[k]=1
        if role=='TYPE_QUERY':
            for k in (8,9,10,17):x[k]=1
            x[27]=.25
        x[26]=.5
        events.append({'kind':'actual_hcsn_numeric_candidate','model_run_id':'f'*32,'task_id':task,
          'observation_id':fresh,'graph_sha256':new['graph_sha256'],'role':role,
          'node_id':'n0' if role=='TYPE_QUERY' else None,'checkpoint_sha256':C.CHECKPOINT,'edit_epoch':1,
          'features':x,'parent_state':[.5]*64,'next_state':[.5]*64,'heads':[0]*28,
          'selected_head_index':head,'abstain_head_index':27,'score':0,'elapsed_nanos':1000,
          'original_deadline_elapsed_ms':2000,'same_parent_state_for_all_candidates':True,
          'grants_input_authority':False})
    workflow={k:b[k] for k in ('task_id','owner_sha256','generation','display_id','target_sha256','runtime_generation','runtime_config_sha256')}
    workflow.update(schema=M.SCHEMA,checkpoint_sha256=C.CHECKPOINT,edit_epoch=1,
      checkpoint_provenance='locally-authored-and-weight-edited; no upstream pretrained checkpoint',
      pending_branch_committed=False,goal_verified=False,business_success_claimed=False,
      requires_result_surface_qualification=True,input_permission_from_original_dispatch=True,
      main_display_input=False,language_model_generated_parameters=False,general_language_model_claimed=False,
      external_model_used=False,old_llm_used=False,events=events,actual_gpu_forward_calls=2,
      typed_numeric_decisions=0,verified_input_effects=0,state_sha256=C.float_hash([.5]*64),
      numeric_branch_pending=False,owner_request=request,result_candidate=None,status='failed',
      error='SYNTHETIC_NUMERIC_ABSTENTION_NOT_DEVICE_EVIDENCE',initial_read_recovery=recovery)
    def gpu_identity():
        return {'schema':'hepta.hcsn-model-evidence.v1','task_id':task,'worker_generation':gpu,
          'runtime_generation':runtime,'runtime_config_sha256':b['runtime_config_sha256'],
          'model_profile':C.PROFILE,'model_sha256':C.CHECKPOINT,'edit_epoch':1,
          'architecture':C.ARCHITECTURE,'feature_abi':C.FEATURE_ABI,'input_features':32,'state_values':64,
          'output_heads':28,'compute':'gpu','backend':'Adreno-GLES31',
          'checkpoint_provenance':'locally-authored-and-weight-edited; no upstream pretrained checkpoint',
          'cpu_fallback':False,'npu_claimed':False,'process_started':False,'created_android_window':False,
          'grants_action_authority':False,'owner_sha256':b['owner_sha256'],'display_id':951,
          'display_lease_sha256':C.lease_hash(b),'background_generation':gen,'package_name':M.PACKAGE,
          'original_task_deadline_elapsed_ms':work,'owner_thread_id':31}
    def numeric(x):
        v={'features':x,'state_before':[.5]*64,'state_after':[.5]*64,'heads':[0]*28}
        for k,h in (('features','input_sha256'),('state_before','state_before_sha256'),
          ('state_after','state_after_sha256'),('heads','heads_sha256')):v[h]=C.float_hash(v[k])
        return v
    ready=gpu_identity();ready.update(stage='ready_after_actual_gpu_probe',gl_vendor='Qualcomm',
      gl_renderer='Adreno (TM) 830',transition_shader_sha256=C.TRANSITION_SHADER,head_shader_sha256=C.HEAD_SHADER,
      probe_state_committed=False,gl_major=3,gl_minor=1,probe=numeric([0]*31+[1]),
      began_elapsed_ms=1500,ready_elapsed_ms=1600,request_deadline_elapsed_ms=2000)
    forward=[]
    for i,e in enumerate(events,1):
        f=gpu_identity();f.update(stage='gpu_forward_completed',sequence=i,state_committed_by_this_provider=False,
          numeric=numeric(e['features']),began_elapsed_ms=1630+i*20,completed_elapsed_ms=1640+i*20,
          request_deadline_elapsed_ms=2000);forward.append(f)
    clean=gpu_identity();clean.update(stage='gpu_cleanup_completed',gl_initialization_attempted=True,
      gl_ready_observed=True,gl_cleanup_known=True,forward_count=2,model_slot_release_permitted_by_cleanup=True,
      process_exit_observed=False,ended_elapsed_ms=1700)
    terminal={k:b[k] for k in ('task_id','owner_sha256','generation','target_sha256','runtime_generation')}
    terminal.update(schema='hepta.general-app-task-terminal.v1',model_profile=C.PROFILE,physical_input_count=0,
      external_model_used=False,model_reported_complete=False,goal_verified=False,tool_workflow_complete=False,
      cleanup_known=True,model_rounds=0,action_attempts=0,max_model_rounds=4,last_observation_id=fresh,
      hcsn_jd_query_workflow=workflow,steps=[{'actor_kind':'hcsn_numeric_typed_workflow',
      'workflow':workflow,'business_success_claimed':False}],model_cleanup={'task_id':task,'generation':gpu,
      'cleanup_known':True,'receipt_valid':True,'process_started':False,'process_exit_observed':False,
      'exit_code':None,'receipt_sha256':None})
    state={'expected_profile':C.PROFILE,'expected_compute':'gpu','selection_mode':'general',
      'target_package':M.PACKAGE,'target_user':10,'start_attempted':True,'general_task_id':task,
      'instruction':text,'instruction_sha256':sha(text),'start_settings':{'files':{'runtime':{'sha256':b['runtime_config_sha256']}}}}
    identity={'generation':gen,'display_id':951,'target_wire':wtext,'target':target,
      'raw_journal':{'authorization_sha256':b['authorization_sha256'],'expires_elapsed_ms':work+30000}}
    owner={'owner':text,'model_profile':C.PROFILE,'compute':'gpu','runtime_generation':runtime,
      'runtime_config_sha256':b['runtime_config_sha256']}
    return {'data':{'runtime':copy.deepcopy(C.RUNTIME),'files':{}},'state':state,'identity':identity,'owner':owner,
      'terminal':terminal,'control':{'cleanup_known':True,'active':False,'target_verified':True},
      'base':base,'gbase':gbase,'workflow':workflow,'original':old,'fresh':new,'ready':ready,
      'forwards':forward,'clean':clean,'fixture_scope':'synthetic contract with numerical abstention; no phone run'}

def record(v):
    s=json.dumps(v,ensure_ascii=False,separators=(',',':'),allow_nan=False)
    return {'original_utf8':s,'bytes':len(s.encode()),'sha256':sha(s),'value':copy.deepcopy(v)}
