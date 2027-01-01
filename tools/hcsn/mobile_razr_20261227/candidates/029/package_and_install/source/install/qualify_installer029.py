#!/usr/bin/env python3
"""HOST-only pure contract negatives and fake-latch checks; never invokes Runner.run."""
import ast,copy,hashlib,json,tempfile,types
from pathlib import Path
ROOT=Path(__file__).resolve().parent
source=ROOT/'prepare_install_binding029.py';raw=source.read_bytes()
p=types.ModuleType('binding_preparation_for_qualifier');p.__file__=str(source);exec(compile(raw,str(source),'exec'),p.__dict__)
i,b,c=p.construct();checks=[];refusals=[]
def check(ok,name):
 if not ok:raise AssertionError(name)
 checks.append(name)
identity=i.require_upgrade_metadata(b,c['parent'],c['signing'],c['signed'],c['build'])
check(identity=={'serial':b['serial'],'boot_id':b['boot_id']},'actual029 metadata accepted')
check(i.require_parent_install(b,c['parent'],c['installed'],identity)['historical_installed028_verified'] is True,'actual028 installation accepted')
check(i.require_current_release(b,identity,c['released'],c['state'],c['quiet'])['original_business_goal_verified'] is False,'original E1 failed business cleanup retained')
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
 ('signing evidence changed','binding.evidence.actual029_build.sha256','0'*64),
 ('wrong signed package','binding.signed_apk.sha256','0'*64),('signing version','signing.version_code',568766028),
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
 ('release boot mismatch','state.phone_boot','0'*36),('Start history erased','state.start_attempted',False),
 ('task identity changed','state.general_task_id','other'),('GPU profile changed','state.expected_profile','lfm'),
 ('cleanup unknown','released.business.cleanup_known',False),('business still active','released.business.active',True),
 ('nonterminal business','released.business.phase','running'),('failed goal relabeled passed','released.business.goal_verified',True),
 ('original error erased','released.business.error',None),('task owner changed','released.business.owner_sha256','0'*64),
 ('outer claimed app cleanup','released.app_cleanup_claimed',True),('Start input history erased','state.hepta_ui_inputs',0),
 ('main input','released.main_screen_inputs',1),('cover input','released.cover_screen_inputs',1),
 ('business input at release','released.business_app_inputs',1),('release retry','released.automatic_retry',True),
 ('release reconstructed history','released.old_history_reconstructed',True),('release extended deadline','released.operation_lock_wait.original_deadline_extended',True),
 ('quiescence wrong generation','quiet.generation','other'),('quiescence deadline extended','quiet.deadline_extended',True),
 ('quiescence request repeated','quiet.request_repeated',True),('display still present','quiet.samples.1.display_absent',False),
 ('task still present','quiet.samples.1.task_and_recents_absent',False),('helper still present','quiet.samples.1.helper_process_absent',False)]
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
with tempfile.TemporaryDirectory(prefix='hepta029-installer-latch-fixture-') as directory:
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
original=(ROOT/'original_install028.py').read_text();candidate=i.read(p.SOURCE).decode()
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
check(new['Runner.run']==old['Runner.run'].replace('568766028','__NEW029__').replace('568766027','568766028').replace('__NEW029__','568766029'),'Runner flow only changes version identity')
check(new['Runner.lock_check']==old['Runner.lock_check'].replace('def lock_check(self):\n','def lock_check(self):\n        require_native_cleanup_known()\n'),'lock gate adds exactly first-line latch predicate')
check(new['main']==old['main'],'atomic intent and one install entry unchanged')
report={'schema':'hepta.029.installer-host-negative-qualification.v1','passed':True,'source':i.reference(p.SOURCE),
 'checks':len(checks),'expected_refusals':len(refusals),'check_names':checks,'refusals':refusals,
 'source_transform':i.reference(ROOT/'INSTALLER-TRANSFORM.json'),'actual_parent_binding':i.PARENT_INSTALL_BINDING,
 'actual_parent_install':i.PARENT_INSTALL_RESULT,'actual_release_state':i.RELEASE_STATE,
 'original_guard_helpers_preserved':27,'native_latch_fixture_only':True,'phone_operations':0,
 'runner_run_invoked':False,'current_phone_idle_verified':False,'actual_signature_checked_by_subsequent_host_prepare':False}
result=i.write_new(ROOT/'QUALIFICATION.json',report)
print(json.dumps({'passed':True,'checks':len(checks),'expected_refusals':len(refusals),'result':result,'phone_operations':0}))
