#!/usr/bin/env python3
"""Pure HOST C20 assembly and metadata-boundary checks. No phone objects."""
import ast
import copy
import json
from types import SimpleNamespace


def load_bytes(raw, name):
    module=SimpleNamespace(__name__=name,__file__=name)
    exec(compile(raw,name,'exec'),module.__dict__)
    return module


def defs(raw):
    return {n.name:n for n in ast.parse(raw).body
            if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef))}


def dump(node):return ast.dump(node,include_attributes=False)


def admitted_fixture(m,runtime,config,raw_suffix=b''):
    """Explicit synthetic immutable StartAttempt records; no device claim."""
    raw=json.dumps(runtime,separators=(',',':')).encode()+raw_suffix
    instruction='SYNTHETIC_HOST_ONLY_NPU_NOTES_METADATA_CHECK'
    generation='12345678-1234-1234-1234-123456789abc'
    task=dict(uid=m.UID,user_id=0,component=m.MAIN_COMPONENT,display_id=22,
              generation=generation,phone_boot=generation,task_id=33)
    settings=dict(mode='general',current_runtime=copy.deepcopy(runtime),
        files={'runtime':dict(bytes=len(raw),sha256=m.digest(raw))},
        general_automatic=False,selected_entry={'target_sha256':'b'*64},task_budget={'budget_id':'b'*32})
    state=dict(start_refusal_protocol=m.PROTOCOL,selection_mode='general',
        version_code=m.PRODUCT_VERSION,version_name=m.PRODUCT_NAME,session_id='synthetic-c20',
        host_boot=generation,phone_boot=generation,apk_sha256='a'*64,instruction=instruction,
        instruction_sha256=m.digest(instruction.encode()),generation=generation,display_id=22,task=task,
        bound_display_readback={'display_unique_id':'synthetic-unique','display_name':'synthetic-owned'},
        controller_entry_mode=m.MAIN_VD_MODE,target_user=10,start_attempted=True,
        general_start_dispatch_attempted=True,start_settings=settings,start_refusal_binding=None,
        general_pre_start_task_ids=[],general_task_id=None,business_task_id=None,
        start_attempted_at_host_monotonic=1.5)
    expected={k:copy.deepcopy(state[k]) for k in ('session_id','host_boot','phone_boot','apk_sha256',
        'version_code','version_name','instruction_sha256','generation','display_id','controller_entry_mode')}
    expected.update(schema=m.PROTOCOL+'.expectation',captured_before_start=True,controller_task=task,
        display_unique_id='synthetic-unique',display_name='synthetic-owned',preexisting_attempts=[],
        runtime=copy.deepcopy(runtime),runtime_source_sha256=m.digest(raw),runtime_source_bytes=len(raw),
        app_process={'pid':12345},selection={'automatic':False,'target_sha256':'b'*64,'budget':settings['task_budget']},
        phone_elapsed={'lower_ms':999,'upper_ms':1000},captured_host_monotonic=1.0)
    controller=dict(component=m.MAIN_COMPONENT,task_id=33,display_id=22,validated=True,
        generation=generation,display_name='synthetic-owned',host_display_unique_id_reference='synthetic-unique',
        unique_id_observed_by_app=False)
    binding=dict(source='user_button',selection_mode='selected',selected_target_sha256='b'*64,
        budget_id='b'*32,budget_saved=True,app_uid=m.UID,app_pid=12345,process_instance=generation,
        package=m.PKG,version_code=m.PRODUCT_VERSION,version_name=m.PRODUCT_NAME,last_update_time=1234,
        boot_count=1,runtime_generation_id='c'*32,configuration_source_known=True,configuration_file_present=True,
        configuration_bytes=len(raw),configuration_sha256=m.digest(raw),runtime_configuration=copy.deepcopy(config),
        controller=controller)
    request=dict(schema=m.PRODUCER_SCHEMA,attempt_id='d'*32,instruction_present=True,
        instruction_sha256=state['instruction_sha256'],started_elapsed_ms=1010,started_wall_ms=1234,
        binding=binding,business_task_created=False,input_authority=False,cleanup_authority=False)
    request_raw=json.dumps(request,separators=(',',':')).encode()
    outcome=dict(schema=m.PRODUCER_SCHEMA+'.decision',attempt_id='d'*32,request_sha256=m.digest(request_raw),
        request=request,stage='SESSION_ADMISSION',outcome='ADMITTED',
        publication_semantics='write_ahead_decision_not_caller_acknowledgement',decided_elapsed_ms=1020,
        decided_wall_ms=1244,admitted_task_id='e'*32,business_completion_claimed=False,model_inference_claimed=False,
        input_authority=False,cleanup_authority=False,automatic_retry=False)
    handoff=dict(outcome,stage='SESSION_HANDOFF',outcome='HANDOFF_STARTED',decided_elapsed_ms=1015,admitted_task_id=None)
    return dict(request=request,outcome=outcome,handoff=handoff,expected=expected,state=state,inventory=['d'*32])


def run(assembler,parent,sources,overlay):
    a=assembler;checks=[]
    def ok(name,value):
        a.need(value,'qualification: '+name);checks.append({'name':name,'passed':True})
    def reject(name,fn,contains=None):
        try:fn()
        except (ValueError,RuntimeError,KeyError,TypeError) as exc:
            if contains is not None:a.need(contains in str(exc),'wrong negative boundary: '+name+': '+str(exc))
            checks.append({'name':name,'passed':True,'rejection':str(exc)})
        else:raise AssertionError('accepted forbidden case: '+name)

    ok('complete C19 plus two NPU modules',len(sources)==41 and set(sources)==set(parent['sources'])|a.OVERLAY_NAMES)
    ok('deterministic source generation',sources==a.prepare_sources(parent,a.PREVIEW_SHA,a.sha(a.regular(a.HERE/'OVERLAY-PINS.json'))))
    links=a.verify_source_links(sources);ok('source pin graph resolves',len(links)>0)
    for target in ('hcsn_npu_business_receipts.py','ordinary_hcsn_jd_workflow.py'):
        broken=dict(sources);broken['source/'+target]+=b'\n'
        reject('changed dependency pin: '+target,lambda broken=broken:a.verify_source_links(broken),'pin differs')
    reject('wrong frozen overlay digest',lambda:a.overlay_manifest('f'*64),'reviewed overlay manifest changed')
    preserved=[]
    for name,pin in parent['sources'].items():
        original=a.pinned(a.HERE/'parent-source'/name,pin).decode()
        if name in a.OVERLAY_NAMES:original=a.pinned(a.HERE/'overlays'/name,overlay['sources'][name]).decode()
        normalized=original.replace(parent['root'],str(a.TARGET))
        if name=='source/ordinary_start_refusal.py':
            normalized=a.assignment(normalized,'PRODUCT_VERSION',a.VERSION)
            normalized=a.assignment(normalized,'PRODUCT_NAME',a.VERSION_NAME)
            domain='PRODUCT_VERSION in (568766007,568766008,568766009,568766010,568766011,568766012,568766013,568766014,568766016,568766017,568766018,568766019)'
            normalized=normalized.replace(domain,domain[:-1]+',568766020)')
        else:normalized=normalized.replace('0.568766019.0-hcsn-gles-bg',a.VERSION_NAME).replace('568766019','568766020')
        before,after=defs(normalized),defs(sources[name])
        for symbol,node in before.items():
            if name=='source/ordinary_start_refusal.py' and symbol=='require_hcsn_configuration':
                candidate=copy.deepcopy(after[symbol]);branch=candidate.body.pop(0)
                ok('NPU metadata mapping only prepends explicit branch',isinstance(branch,ast.If) and dump(candidate)==dump(node))
            elif name=='source/ordinary_task_driver.py' and symbol=='hcsn_terminal_read_limit':
                candidate=copy.deepcopy(after[symbol]);branch=candidate.body.pop(0)
                ok('NPU Notes bound only prepends explicit domain',isinstance(branch,ast.If) and dump(candidate)==dump(node))
            elif name=='CREATE_AND_REVIEW.py' and symbol=='main':
                ok('create wrapper changes exact profile choices only',dump(after[symbol])==dump(defs(a.create_wrapper_patch(normalized))[symbol]))
            else:
                a.need(symbol in after and dump(node)==dump(after[symbol]),'inherited function changed: '+name+':'+symbol)
                preserved.append(name+':'+symbol)
        ok('inherited runtime definitions: '+name,True)
    frozen=a.pinned(a.HERE/'overlays/source/ordinary_task_driver.py',overlay['sources']['source/ordinary_task_driver.py'])
    olddefs=defs(frozen);newdefs=defs(sources['source/ordinary_task_driver.py'])
    ok('all other frozen NPU driver functions unchanged',
       {k:dump(v) for k,v in olddefs.items() if k!='hcsn_terminal_read_limit'}==
       {k:dump(v) for k,v in newdefs.items() if k!='hcsn_terminal_read_limit'})
    functions=('hcsn_jd_selected','hcsn_flight_selected','hcsn_terminal_read_limit')
    def terminal_env(nodes):
        env={'hcsn_jd_api':lambda:SimpleNamespace(MAX_RECORD_BYTES=4194304),
             'hcsn_flight_api':lambda:SimpleNamespace(MAX_RECORD_BYTES=4194304)}
        code=ast.Module(body=[copy.deepcopy(nodes[n]) for n in functions],type_ignores=[])
        exec(compile(ast.fix_missing_locations(code),'<actual-terminal-bound>','exec'),env)
        return env['hcsn_terminal_read_limit']
    oldlimit,newlimit=terminal_env(olddefs),terminal_env(newdefs)
    npu=dict(selection_mode='general',expected_profile=a.NPU_PROFILE,expected_compute='npu',
             target_user=10,target_package='com.philkes.notallyx')
    ok('old NPU terminal bound rejects a 329411-byte Notes result',oldlimit(npu)<329411)
    ok('new exact NPU Notes bound shares original 4MiB transport ceiling',newlimit(npu)==4194304)
    for key,value in [('selection_mode','automatic'),('expected_profile','legacy-model'),
        ('expected_compute','gpu'),('target_user',0),('target_user','10'),
        ('target_package','com.jingdong.app.mall'),('target_package','ctrip.android.view')]:
        changed=dict(npu);changed[key]=value
        ok('NPU terminal domain excludes '+key+':'+str(value),newlimit(changed)==oldlimit(changed)==262144)
    for package in ('com.philkes.notallyx','com.jingdong.app.mall','ctrip.android.view','unrelated.package'):
        gpu=dict(npu,expected_profile=a.GPU_PROFILE,expected_compute='gpu',target_package=package)
        ok('old GPU terminal bound preserved '+package,newlimit(gpu)==oldlimit(gpu))
    ok('NPU upper bound remains finite',4194305>newlimit(npu))
    for name in a.OVERLAY_NAMES-{'source/ordinary_task_driver.py'}:
        ok('frozen independent consumer bytes: '+name,sources[name]==a.pinned(a.HERE/'overlays'/name,overlay['sources'][name]))
    core=load_bytes(sources['source/hcsn_npu_business_receipts.py'],'synthetic_host_c20_core')
    start=load_bytes(sources['source/ordinary_start_refusal.py'],'synthetic_host_c20_start')
    old=load_bytes(a.pinned(a.HERE/'parent-source/source/ordinary_start_refusal.py',parent['sources']['source/ordinary_start_refusal.py']),
                   'synthetic_host_c19_start')
    ok('exact closed NPU runtime matches frozen consumer',start.NPU_HCSN_SOURCE==core.NPU_RUNTIME)
    ok('GPU runtime unchanged',start.HCSN_SOURCE==old.HCSN_SOURCE==core.GPU_RUNTIME)
    ok('NPU producer minimum matches actual ModelProfile',start.NPU_HCSN_PRODUCER_CONFIGURATION['minimum_available_bytes']==256*1024*1024)
    reject('old GPU-only mapping demonstrably rejects NPU',
        lambda:old.require_hcsn_configuration(start.NPU_HCSN_PRODUCER_CONFIGURATION,start.NPU_HCSN_SOURCE),'exact HCSN source schema')
    ok('GPU metadata behavior unchanged',start.require_hcsn_configuration(start.HCSN_PRODUCER_CONFIGURATION,start.HCSN_SOURCE)==
       old.require_hcsn_configuration(old.HCSN_PRODUCER_CONFIGURATION,old.HCSN_SOURCE))
    result=start.require_hcsn_configuration(start.NPU_HCSN_PRODUCER_CONFIGURATION,start.NPU_HCSN_SOURCE)
    ok('NPU metadata claims no inference or artifact evidence',result['npu_inference_verified'] is False
       and result['gpu_inference_verified'] is False and result['embedded_weight_bytes_verified'] is False)
    for category,original in [('runtime',start.NPU_HCSN_SOURCE),('producer',start.NPU_HCSN_PRODUCER_CONFIGURATION)]:
        for key in original:
            changed=copy.deepcopy(original);changed.pop(key)
            cfg,rt=(changed,start.NPU_HCSN_SOURCE) if category=='producer' else (start.NPU_HCSN_PRODUCER_CONFIGURATION,changed)
            reject(category+' missing '+key,lambda cfg=cfg,rt=rt:start.require_hcsn_configuration(cfg,rt))
            changed=copy.deepcopy(original);value=changed[key]
            changed[key]=str(value) if type(value) is not str else value+'-wrong'
            cfg,rt=(changed,start.NPU_HCSN_SOURCE) if category=='producer' else (start.NPU_HCSN_PRODUCER_CONFIGURATION,changed)
            reject(category+' mismatched '+key,lambda cfg=cfg,rt=rt:start.require_hcsn_configuration(cfg,rt))
    for category in ('runtime','producer'):
        cfg,rt=copy.deepcopy(start.NPU_HCSN_PRODUCER_CONFIGURATION),copy.deepcopy(start.NPU_HCSN_SOURCE)
        (cfg if category=='producer' else rt)['unreviewed']=True
        reject(category+' unknown field',lambda:start.require_hcsn_configuration(cfg,rt))
    cfg=dict(start.NPU_HCSN_PRODUCER_CONFIGURATION,minimum_available_bytes=67108864)
    reject('GPU memory floor cannot stand in for NPU floor',lambda:start.require_hcsn_configuration(cfg,start.NPU_HCSN_SOURCE))

    def joined(fixture):
        request_raw=json.dumps(fixture['request'],separators=(',',':')).encode()
        outcome=copy.deepcopy(fixture['outcome']);outcome['request']=copy.deepcopy(fixture['request'])
        outcome['request_sha256']=start.digest(request_raw);outcome_raw=json.dumps(outcome,separators=(',',':')).encode()
        handoff=copy.deepcopy(fixture['handoff']);handoff['request']=copy.deepcopy(fixture['request'])
        handoff['request_sha256']=start.digest(request_raw);handoff_raw=json.dumps(handoff,separators=(',',':')).encode()
        locator=start.validate_admitted_locator(request_raw,outcome_raw,fixture['expected'],fixture['state'],fixture['inventory'])
        start.validate_admitted_handoff(handoff_raw,request_raw,outcome_raw)
        task={'task_id':'e'*32,'runtime_generation':'c'*32};start.admitted_record_join(locator,'e'*32,task,task,task)
        return locator
    for name,rt,cfg,suffix in [('GPU original bytes',start.HCSN_SOURCE,start.HCSN_PRODUCER_CONFIGURATION,b''),
        ('GPU newline bytes',start.HCSN_SOURCE,start.HCSN_PRODUCER_CONFIGURATION,b'\n'),
        ('NPU actual-schema synthetic',start.NPU_HCSN_SOURCE,start.NPU_HCSN_PRODUCER_CONFIGURATION,b'')]:
        loc=joined(admitted_fixture(start,rt,cfg,suffix))
        ok('complete request handoff admitted task join: '+name,loc['record_use']=='read_locator_only'
           and all(loc[k] is False for k in ('input_authorized','cleanup_authorized','business_success_claimed',
                                           'model_inference_claimed','automatic_retry','original_lease_extended')))
    base=admitted_fixture(start,start.NPU_HCSN_SOURCE,start.NPU_HCSN_PRODUCER_CONFIGURATION)
    mutations=[('changed UID',('request','binding','app_uid'),10482),('changed PID',('request','binding','app_pid'),12346),
        ('old product',('request','binding','version_code'),568766019),
        ('wrong native SHA',('expected','runtime','native_library_sha256'),'0'*64),
        ('wrong raw runtime SHA',('request','binding','configuration_sha256'),'0'*64),
        ('wrong raw runtime length',('request','binding','configuration_bytes'),1),
        ('physical display',('request','binding','controller','display_id'),0),
        ('changed controller generation',('request','binding','controller','generation'),'87654321-1234-1234-1234-123456789abc'),
        ('late original dispatch',('state','start_attempted_at_host_monotonic'),901.0),
        ('late admission',('outcome','decided_elapsed_ms'),902000),('handoff after outcome',('handoff','decided_elapsed_ms'),1021),
        ('handoff claims input',('handoff','input_authority'),True),('admission claims success',('outcome','business_completion_claimed'),True),
        ('original start not dispatched',('state','general_start_dispatch_attempted'),False),
        ('reused prior task',('state','general_pre_start_task_ids'),['e'*32]),
        ('ambiguous current attempt inventory',('inventory',),['d'*32,'f'*32])]
    for name,path,value in mutations:
        f=copy.deepcopy(base);owner=f
        for key in path[:-1]:owner=owner[key]
        owner[path[-1]]=value;reject('original admitted guard: '+name,lambda f=f:joined(f))
    return finish(a,parent,sources,checks,preserved,links,ok,reject)


def finish(a,parent,sources,checks,preserved,links,ok,reject):
    # Evaluate only the actual wrapper predicate. No main, subprocess, Phone,
    # configuration write, selector, or input path is executed.
    main=defs(sources['CREATE_AND_REVIEW.py'])['main']
    calls=[n for n in main.body if isinstance(n,ast.Expr) and isinstance(n.value,ast.Call)
           and isinstance(n.value.func,ast.Name) and n.value.func.id=='need']
    fn=compile(ast.Expression(calls[0].value.args[0]),'<actual-wrapper-profile-predicate>','eval')
    for profile,compute,target,note,accepted in [
        (a.GPU_PROFILE,'gpu','com.jingdong.app.mall',None,True),
        (a.NPU_PROFILE,'npu','com.philkes.notallyx',None,True),
        (a.NPU_PROFILE,'npu','com.jingdong.app.mall',None,False),
        (a.NPU_PROFILE,'npu','ctrip.android.view',None,False),
        (a.NPU_PROFILE,'gpu','com.philkes.notallyx',None,False),
        (a.GPU_PROFILE,'npu','com.philkes.notallyx',None,False),
        ('legacy-model','gpu','com.philkes.notallyx',None,False),
        (a.NPU_PROFILE,'npu','com.philkes.notallyx','selector.json',False)]:
        args=SimpleNamespace(expected_profile=profile,expected_compute=compute,target_package=target,note_target_set=note)
        ok('actual create profile boundary '+str(len(checks)),eval(fn,{'__builtins__':{}},{'a':args}) is accepted)

    # Synthetic receipt predicates never published as release records.
    sign_ref={'path':'/synthetic/RESULT.json','bytes':1,'sha256':'1'*64}
    apk_ref={'path':'/synthetic/final.apk','bytes':1,'sha256':'2'*64}
    input_ref={'path':'/synthetic/INPUT.json','bytes':1,'sha256':'3'*64}
    signed=dict(schema='hepta.hcsn.signed-apk.v1',passed=True,signed=True,signer_invocations=1,
        certificate_sha256=a.CERT,original_payload_unchanged=True,no_internet_permission=True,
        automatic_retry=False,actual_signed_apk=apk_ref,input_sha256=input_ref['sha256'])
    signing=dict(schema='hepta.hcsn.android-signing-input.v1',application_id='org.trillionnium.hepta.local',
        version_code=a.VERSION,version_name=a.VERSION_NAME,certificate_sha256=a.CERT,qualification_ready=True)
    ib=dict(schema='hepta.hcsn.package-upgrade-binding.v1',certificate_sha256=a.CERT,
        signature_result=sign_ref,signed_apk=apk_ref,serial='SYNTHETIC',boot_id='12345678-1234-1234-1234-123456789abc')
    identity=dict(serial=ib['serial'],boot_id=ib['boot_id'],sha256=apk_ref['sha256'],version_code=a.VERSION,
        version_name=a.VERSION_NAME,apk_path='/data/app/synthetic/base.apk')
    installed=dict(schema='hepta.hcsn.package-upgrade-result.v1',passed=True,installed=True,
        install_attempted=True,preflight_passed=True,mode='install-once',install_outcome='PACKAGE_IDENTITY_OBSERVED',
        automatic_retry=False,package_data_cleared=False,runtime_config_preserved=True,
        runtime_migration_attempted=False,runtime_migrated=False,android_inputs=0,activity_launches=0,
        task_deletions=0,old_model_files_deleted=0,signed_apk=apk_ref,
        identity_before=dict(identity,version_code=568766019),identity_after=identity)
    records=[signed,signing,installed,ib]
    def validated(rows):return a.validate_release_records(*rows,sign_ref,apk_ref,input_ref)
    ok('synthetic complete signature-install predicate',validated(records)==identity)
    for index,key,value in [(0,'passed',False),(0,'signer_invocations',True),(0,'input_sha256','f'*64),
        (0,'certificate_sha256','f'*64),(0,'original_payload_unchanged',False),(0,'no_internet_permission',False),
        (1,'version_code',568766019),(1,'version_name','0.568766020.0-hcsn-gles-bg'),(1,'qualification_ready',False),
        (2,'mode','check-only'),(2,'mode','preflight-only'),(2,'installed',False),(2,'install_attempted',False),
        (2,'install_outcome','UNKNOWN'),(2,'automatic_retry',True),(2,'android_inputs',True),
        (2,'runtime_config_preserved',False),(2,'runtime_migration_attempted',True),(2,'runtime_migrated',True),
        (2,'package_data_cleared',True),(3,'signature_result',dict(sign_ref,sha256='f'*64))]:
        changed=copy.deepcopy(records);changed[index][key]=value
        reject('release refuses '+str(index)+':'+key+':'+str(value),lambda changed=changed:validated(changed))
    for key,value in [('sha256','f'*64),('version_code',568766019),('serial','WRONG'),('boot_id','f'*32),('apk_path','/tmp/base.apk')]:
        changed=copy.deepcopy(records);changed[2]['identity_after'][key]=value
        reject('install identity '+key,lambda changed=changed:validated(changed))
    for original in (a.HERE/'assemble_controller020.py',a.HERE/'qualify_preparation.py'):
        tree=ast.parse(a.regular(original))
        ok('HOST-only preparer imports '+original.name,not any(isinstance(n,ast.Import) and
            any(x.name.split('.')[0] in ('subprocess','socket','paramiko') for x in n.names) for n in ast.walk(tree)))
    ok('target controller has not been created',not a.TARGET.exists())
    return dict(check_count=len(checks),checks=checks,preserved_runtime_definitions=preserved,source_links=links,
        fixtures='SYNTHETIC_HOST_ONLY_METADATA_AND_SOURCE_BOUNDARIES_NO_PHONE',
        original_GPU_only_helper_negative_executed=True,actual_NPU_business_device_qualified=False,
        actual_product_binding_created=False)
