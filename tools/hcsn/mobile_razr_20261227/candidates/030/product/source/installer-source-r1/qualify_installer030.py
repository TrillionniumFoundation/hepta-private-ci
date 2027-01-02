#!/usr/bin/env python3
"""HOST-only pure contract negatives and fake-latch checks; never invokes Runner.run."""
import ast,copy,hashlib,json,tempfile,types
from pathlib import Path
ROOT=Path(__file__).resolve().parent
source=ROOT/'prepare_install_binding030.py';raw=source.read_bytes()
p=types.ModuleType('binding_preparation_for_qualifier');p.__file__=str(source);exec(compile(raw,str(source),'exec'),p.__dict__)
i,b,c=p.construct();checks=[];refusals=[]
def check(ok,name):
 if not ok:raise AssertionError(name)
 checks.append(name)
identity=i.require_upgrade_metadata(b,c['parent'],c['signing'],c['signed'],c['build'])
check(identity=={'serial':b['serial'],'boot_id':b['boot_id']},'actual030 metadata accepted')
check(i.require_parent_install(b,c['parent'],c['installed'],identity)['historical_installed029_verified'] is True,'actual029 installation accepted')
check(i.require_current_release(b,identity,c['released'],c['state'],c['quiet'])['original_business_goal_verified'] is False,'actual readonly no-Start release remains no business success')
check(i.require_gpu_runtime(i.pinned(i.RUNTIME_SNAPSHOT))==i.GPU_RUNTIME,'actual GPU config accepted')
base={'binding':b,**c,'identity':identity}
def negative(name,callback,changes):
 x={k:copy.deepcopy(v) for k,v in base.items()}
 for path,value in changes:
  keys=path.split('.');obj=x
  for key in keys[:-1]:obj=obj[int(key)] if isinstance(obj,list) else obj[key]
  obj[int(keys[-1]) if isinstance(obj,list) else keys[-1]]=value
 try:callback(x)
 except (RuntimeError,KeyError,TypeError,ValueError) as e:refusals.append({'name':name,'type':type(e).__name__})
 else:raise AssertionError('expected refusal: '+name)
 checks.append(name)
def metadata(x):return i.require_upgrade_metadata(x['binding'],x['parent'],x['signing'],x['signed'],x['build'])
def release(x):return i.require_current_release(x['binding'],x['identity'],x['released'],x['state'],x['quiet'])
def installed(x):return i.require_parent_install(x['binding'],x['parent'],x['installed'],x['identity'])
metadata_cases=[
 ('extra binding key','binding.unrecognized',True),('binding schema','binding.schema','old'),
 ('old parent source','parent.installer.sha256','0'*64),('old parent APK','parent.signed_apk.sha256','0'*64),
 ('device boot mismatch','binding.boot_id','0'*36),('certificate mismatch','binding.certificate_sha256','0'*64),
 ('guard dependency changed','binding.dependencies.ui_common.py','wrong'),
 ('runtime snapshot changed','binding.runtime_config.sha256','0'*64),
 ('signing evidence changed','binding.evidence.actual030_build.sha256','0'*64),
 ('wrong signed package','binding.signed_apk.sha256','0'*64),('signing version','signing.version_code',568766029),
 ('signing UI relabel','signing.package_scope','UI_GUIDANCE_ONLY'),('signing source restoration','signing.source_restoration_claimed',True),
 ('signing repeated','signed.signer_invocations',2),('signing failed','signed.passed',False),
 ('signing automatic retry','signed.automatic_retry',True),('build UI schema','build.schema','hepta.028.ui-only-apk-build.v1'),
 ('build native API','build.minimum_android_api',30),('build inherited phone pass','build.business_phone_qualified',True),
 ('build Main not preserved','build.main028_class_preserved',False),('build lost prepared overlay','build.prepared_input_overlay_count',7),
 ('unsigned linkage','signing.unsigned_apk.sha256','0'*64)]
# Dotted dependency filenames are intentionally replaced at their enclosing map.
metadata_cases=[r for r in metadata_cases if r[0]!='guard dependency changed']
for name,path,value in metadata_cases:negative(name,metadata,[(path,value)])
changed=copy.deepcopy(b['dependencies']);changed['ui_common.py']['sha256']='0'*64
negative('guard dependency changed',metadata,[('binding.dependencies',changed)])
changed=copy.deepcopy(b['tools']);changed['adb']['sha256']='0'*64
negative('ADB tool changed',metadata,[('binding.tools',changed)])
release_cases=[
 ('release failed','released.passed',False),('release owner not absent','state.status','RELEASE_PENDING'),
 ('release wrong UID','released.installed_current.uid',1000),('release wrong APK','released.installed_current.apk_sha256','0'*64),
 ('release wrong schema','released.schema','old'),('release boot mismatch','state.phone_boot','0'*36),
 ('no-Start scope changed','state.start_attempted',True),('business Start fabricated','state.business_start_observed',True),
 ('business task fabricated','state.business_task_id','other'),('owner session changed','state.session_id','other'),
 ('owner generation changed','state.generation','other'),('instruction changed','state.instruction_sha256','0'*64),
 ('readonly source changed','state.readonly_entry_sha256','0'*64),('readonly target changed','state.target_package','other'),
 ('readonly target user changed','state.target_user',0),('readonly profile changed','state.expected_profile','gpu'),
 ('readonly compute changed','state.expected_compute','gpu'),('readonly inference authority fabricated','state.model_inference_authorized',True),
 ('readonly target authority fabricated','state.target_app_input_authorized',True),('Hepta UI input fabricated','state.hepta_ui_inputs',1),
 ('new inspection fabricated','state.used_inspections',['other']),('physical change latched','state.physical_change_latched',True),
 ('business record fabricated','released.business',{}),('outer app cleanup claimed','released.app_cleanup_claimed',True),
 ('business goal fabricated','released.business_goal_verified',True),('release inference authority fabricated','released.model_inference_authorized',True),
 ('target input fabricated','released.target_app_inputs',1),('physical input authority fabricated','released.physical_input_authorized',True),
 ('other tasks modified','released.other_tasks_modified',True),('release retry','released.automatic_retry',True),
 ('release extended deadline','released.operation_lock_wait.original_deadline_extended',True),
 ('release retried commands','released.operation_lock_wait.phone_commands_retried',True),
 ('quiescence wrong generation','quiet.generation','other'),('quiescence wrong display','quiet.display_id',1),
 ('quiescence deadline extended','quiet.deadline_extended',True),('quiescence request repeated','quiet.request_repeated',True),
 ('display still present','quiet.samples.2.display_absent',False),('task still present','quiet.samples.2.task_and_recents_absent',False),
 ('helper still present','quiet.samples.2.helper_process_absent',False)]
for name,path,value in release_cases:negative(name,release,[(path,value)])
negative('two absence samples required',release,[('quiet.samples',[copy.deepcopy(c['quiet']['samples'][0])])])
for name,path,value in [
 ('parent install failed','installed.passed',False),('parent not installed','installed.installed',False),
 ('parent install not attempted','installed.install_attempted',False),('parent preflight only','installed.mode','preflight-only'),
 ('parent installed hash wrong','installed.identity_after.sha256','0'*64),('parent preferences changed','installed.other_preferences_preserved',False),
 ('parent touched UI','installed.android_inputs',1),('parent launched Activity','installed.activity_launches',1),
 ('parent runtime migrated','installed.runtime_migrated',True),('parent package data cleared','installed.package_data_cleared',True)]:
 negative(name,installed,[(path,value)])
for name,key,value in [('runtime CPU','compute','cpu'),('old LLM runtime','model_profile','hepta-lfm'),
 ('wrong checkpoint','checkpoint_sha256','0'*64),('wrong worker count','worker_threads',2),
 ('bool worker count','worker_threads',True),('extra runtime key','unknown',0)]:
 value_map=copy.deepcopy(i.GPU_RUNTIME);value_map[key]=value
 try:i.require_gpu_runtime(i.encode(value_map))
 except RuntimeError as e:refusals.append({'name':name,'type':type(e).__name__});checks.append(name)
 else:raise AssertionError('expected refusal: '+name)
original_latch=i.NPU_UNKNOWN_CLEANUP
with tempfile.TemporaryDirectory(prefix='hepta030-installer-latch-fixture-') as directory:
 root=Path(directory);latch=root/'unknown.json';i.NPU_UNKNOWN_CLEANUP=latch
 try:
  i.require_native_cleanup_known();check(True,'absent isolated fixture latch accepted')
  def blocked(name):
   try:i.require_native_cleanup_known()
   except RuntimeError as e:
    check('INSTRUMENTATION_UNKNOWN_CLEANUP' in str(e),name);refusals.append({'name':name,'type':type(e).__name__})
   else:raise AssertionError('expected latch refusal '+name)
  latch.write_text('{}');blocked('existing latch file refused')
  runner=object.__new__(i.Runner);runner.fd=None
  try:runner.lock_check()
  except RuntimeError as e:check(str(e)=='INSTRUMENTATION_UNKNOWN_CLEANUP_REQUIRES_ORIGINAL_OWNER_RESOLUTION','latch evaluated before original lock gate')
  else:raise AssertionError('latch must block before any phone command')
  latch.unlink();latch.mkdir();blocked('latch directory refused');latch.rmdir()
  latch.symlink_to(root/'absent');blocked('broken latch symlink refused');latch.unlink()
  target=root/'target';target.write_text('{}');latch.symlink_to(target);blocked('existing target latch symlink refused');latch.unlink()
  try:runner.lock_check()
  except RuntimeError as e:check(str(e)=='original operation lock required','absent latch does not bypass original lock')
  else:raise AssertionError('original operation lock must remain mandatory')
 finally:i.NPU_UNKNOWN_CLEANUP=original_latch
transform=json.loads((ROOT/'INSTALLER-TRANSFORM.json').read_bytes())
check(transform['passed'] is True and transform['candidate']['sha256']==p.SOURCE_SHA,'exact derived source manifest')
original=i.pinned(c['parent']['installer']).decode();candidate=i.read(p.SOURCE).decode()
def sections(text):
 out={}
 for n in ast.parse(text).body:
  if isinstance(n,ast.FunctionDef):out[n.name]=ast.get_source_segment(text,n)
  elif isinstance(n,ast.ClassDef):
   for m in n.body:
    if isinstance(m,ast.FunctionDef):out[n.name+'.'+m.name]=ast.get_source_segment(text,m)
 return out
old,new=sections(original),sections(candidate)
for name,digest in transform['unchanged_function_source_sha256'].items():
 check(old[name]==new[name] and hashlib.sha256(new[name].encode()).hexdigest()==digest,'inherited exact helper: '+name)
expected=old['Runner.run'].replace('568766029','__NEW030__').replace('568766028','568766029').replace('__NEW030__','568766030')
expected=expected.replace("        self.r['preflight_passed']=True;self.progress()","        self.r['accessibility_binding_before']=self.accessibility_connected('binding-preinstall',settings)\n        self.r['preflight_passed']=True;self.progress()")
expected=expected.replace("        self.no_runtime_pending('pending-after')","        self.no_runtime_pending('pending-after')\n        self.r['accessibility_binding_after']=self.accessibility_connected('binding-after-install',settings)")
expected=expected.replace('accessibility_settings_preserved=True,runtime_config_preserved=True,','accessibility_settings_preserved=True,runtime_config_preserved=True,accessibility_binding_verified=True,')
check(new['Runner.run']==expected,'Runner flow only changes versions plus two readonly live binding checks')
check(new['Runner.lock_check']==old['Runner.lock_check'],'native latch and original lock gate unchanged')
check(new['main']==old['main'],'atomic intent and one install entry unchanged')
api=i.module(i.ACCESSIBILITY_MODULE,'actual030_binding_parser_qualification')
manager=i.pinned(i.ACCESSIBILITY_MANAGER_FIXTURE).decode();service=i.pinned(i.ACCESSIBILITY_SERVICE_FIXTURE).decode()
settings={'0:enabled_accessibility_services':c['restore']['settings_after'],'0:accessibility_enabled':'1'}
positive=api.require_connected(manager,service,settings)
check(positive['passed'] is True and positive['activity_service']['process_id']==30323 and positive['settings_only_evidence_accepted'] is False,'actual root-restored manager + active binder accepted')
historical=i.require_accessibility_restoration(b)
check(historical['current_phone_binding_verified'] is False and historical['fresh_preinstall_and_postinstall_binding_required'] is True,'historic a11y evidence is not fresh installation authority')
def a11y_case(name,m=manager,a=service,v=None):
 try:api.require_connected(m,a,settings if v is None else v)
 except RuntimeError as e:
  check(str(e).startswith('A11Y_'),name);refusals.append({'name':name,'type':type(e).__name__})
 else:raise AssertionError('expected a11y refusal: '+name)
def once(text,before,after):
 check(before in text,'fixture mutation exists: '+before[:50]);return text.replace(before,after,1)
a11y_case('settings disabled',v={**settings,'0:accessibility_enabled':'0'})
a11y_case('Hepta absent from enabled settings',v={**settings,'0:enabled_accessibility_services':'com.motorola.actioncore/.screenhelper.TalkBackService'})
negative_context=i.decode(i.read(ROOT.parent/'installer-inputs-r1/INPUT-CONTEXT.json'))
a11y_case('actual disconnected manager fixture rejected',m=i.pinned(negative_context['files']['manager_disconnected']).decode())
a11y_case('manager foreground user changed',m=once(manager,'currentUserId=0','currentUserId=10'))
a11y_case('manager bound label absent',m=once(manager,'label=Hepta 手机助手,','label=Other service,'))
comp='{org.trillionnium.hepta.local/org.trillionnium.hepta.local.HeptaAccessibilityService}'
a11y_case('Hepta pending binding is not connected',m=once(manager,'Binding services:{}','Binding services:{'+comp+'}'))
a11y_case('Hepta crashed is not connected',m=once(manager,'Crashed services:{}','Crashed services:{'+comp+'}'))
a11y_case('manager enabled set differs',m=once(manager,', '+comp,''))
a11y_case('old historical ConnectionRecord list cannot prove active service',a=service[service.index('  Connection bindings to services:'):])
a11y_case('wrong active user',a=once(service,'  User 0 active services:','  User 10 active services:'))
a11y_case('wrong component',a=service.replace('.HeptaAccessibilityService','.OtherService'))
a11y_case('wrong service UID',a=once(service,'/u0a481}','/u0a482}'))
a11y_case('wrong bind permission',a=once(service,'permission=android.permission.BIND_ACCESSIBILITY_SERVICE','permission=android.permission.INTERNET'))
a11y_case('wrong caller package',a=once(service,' c:android}',' c:other}'))
a11y_case('wrong system calling UID',a=once(service,'recentCallingUid=1000','recentCallingUid=10481'))
a11y_case('requested but no received binder',a=once(service,'received=true','received=false'))
a11y_case('binder not bound',a=once(service,'hasBound=true','hasBound=false'))
a11y_case('null binder',a=once(service,'binder=android.os.BinderProxy@c589f78','binder=null'))
a11y_case('wrong binding client',a=once(service,':system/1000}',':other/1000}'))
a11y_case('null active process',a=once(service,'app=ProcessRecord{c91d11d 30323:org.trillionnium.hepta.local/u0a481}','app=null'))
newpid=api.require_connected(manager,service.replace('30323:org.trillionnium.hepta.local/u0a481','30324:org.trillionnium.hepta.local/u0a481'),settings)
check(newpid['activity_service']['process_id']==30324,'new connected process PID accepted after package update')
for name,key in [('a11y parser changed','accessibility_binding_gate'),('root restore receipt changed','accessibility_restoration')]:
 wrong=copy.deepcopy(b);wrong[key]['sha256']='0'*64
 try:i.require_accessibility_restoration(wrong)
 except RuntimeError as e:checks.append(name);refusals.append({'name':name,'type':type(e).__name__})
 else:raise AssertionError('changed restoration source accepted')

report={'schema':'hepta.030.installer-host-negative-qualification.v1','passed':True,'source':i.reference(p.SOURCE),
 'checks':len(checks),'expected_refusals':len(refusals),'check_names':checks,'refusals':refusals,
 'source_transform':i.reference(ROOT/'INSTALLER-TRANSFORM.json'),'actual_parent_binding':i.PARENT_INSTALL_BINDING,
 'actual_parent_install':i.PARENT_INSTALL_RESULT,'actual_release_state':i.RELEASE_STATE,
 'original_guard_helpers_preserved':29,'native_latch_fixture_only':True,'phone_operations':0,
 'runner_run_invoked':False,'accessibility_fixture_positive_and_negative_qualified':True,'current_phone_idle_verified':False,'actual_signature_checked_by_subsequent_host_prepare':False}
result=i.write_new(ROOT/'QUALIFICATION.json',report)
print(json.dumps({'passed':True,'checks':len(checks),'expected_refusals':len(refusals),'result':result,'phone_operations':0}))
