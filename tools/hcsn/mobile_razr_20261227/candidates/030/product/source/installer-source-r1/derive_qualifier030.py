"""Create HOST-only negative qualification for actual030 installer sources."""
import ast,hashlib
from pathlib import Path
HERE=Path(__file__).resolve().parent
old=HERE.parent/'product029/qualify_installer029.py'
raw=old.read_bytes()
assert len(raw)==10703 and hashlib.sha256(raw).hexdigest()=='2f2cfdd6156ac0fc902935f7f0c889ef8bedee6f03ed62ff0a20e7b888d37f41'
s=raw.decode().replace('prepare_install_binding029.py','prepare_install_binding030.py')
s=s.replace("'actual029 metadata accepted'","'actual030 metadata accepted'")
s=s.replace("['historical_installed028_verified'] is True,'actual028 installation accepted'","['historical_installed029_verified'] is True,'actual029 installation accepted'")
s=s.replace("'original E1 failed business cleanup retained'","'actual readonly no-Start release remains no business success'")
s=s.replace('binding.evidence.actual029_build','binding.evidence.actual030_build')
s=s.replace("'signing.version_code',568766028","'signing.version_code',568766029")
a=s.index('release_cases=[');z=s.index('for name,path,value in release_cases:',a)
s=s[:a]+'''release_cases=[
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
'''+s[z:]
s=s.replace("prefix='hepta029-installer-latch-fixture-'","prefix='hepta030-installer-latch-fixture-'")
s=s.replace("original=(ROOT/'original_install028.py').read_text();candidate=i.read(p.SOURCE).decode()","original=i.pinned(c['parent']['installer']).decode();candidate=i.read(p.SOURCE).decode()")
start=s.index("check(new['Runner.run']==");end=s.index("check(new['main']==",start)
s=s[:start]+'''expected=old['Runner.run'].replace('568766029','__NEW030__').replace('568766028','568766029').replace('__NEW030__','568766030')
expected=expected.replace("        self.r['preflight_passed']=True;self.progress()","        self.r['accessibility_binding_before']=self.accessibility_connected('binding-preinstall',settings)\\n        self.r['preflight_passed']=True;self.progress()")
expected=expected.replace("        self.no_runtime_pending('pending-after')","        self.no_runtime_pending('pending-after')\\n        self.r['accessibility_binding_after']=self.accessibility_connected('binding-after-install',settings)")
expected=expected.replace('accessibility_settings_preserved=True,runtime_config_preserved=True,','accessibility_settings_preserved=True,runtime_config_preserved=True,accessibility_binding_verified=True,')
check(new['Runner.run']==expected,'Runner flow only changes versions plus two readonly live binding checks')
check(new['Runner.lock_check']==old['Runner.lock_check'],'native latch and original lock gate unchanged')
'''+s[end:]
marker="report={'schema':"
at=s.index(marker)
s=s[:at]+(HERE/'qualify_accessibility030.py.inc').read_text()+'\n'+s[at:]
s=s.replace('hepta.029.installer-host-negative-qualification.v1','hepta.030.installer-host-negative-qualification.v1')
s=s.replace("'original_guard_helpers_preserved':27","'original_guard_helpers_preserved':29")
s=s.replace("'runner_run_invoked':False,","'runner_run_invoked':False,'accessibility_fixture_positive_and_negative_qualified':True,")
ast.parse(s)
(HERE/'qualify_installer030.py').write_text(s)
print({'file':'qualify_installer030.py','bytes':len(s.encode()),'sha256':hashlib.sha256(s.encode()).hexdigest()})
