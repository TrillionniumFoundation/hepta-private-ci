import ast,copy,hashlib,importlib.util,json,pathlib,sys,types
ROOT=pathlib.Path(__file__).resolve().parent
def load(name,path):
 spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
op=load('candidate',ROOT/'calculator032_emergency_candidate.py')
wm=load('wm',ROOT/'effective_destroy_gate032.py')
checks=[];refusals=[]
def check(name,fn):
 fn();checks.append(name)
EXPECTED_REFUSALS={
 "unknown-both-builds-before-capability-load": [
  "RuntimeError",
  "CALCULATOR032_EMERGENCY_HOST_ARM_AND_GETTER_BUILDS_STILL_UNKNOWN"
 ],
 "unknown-getter-build-before-capability-load": [
  "RuntimeError",
  "CALCULATOR032_EMERGENCY_HOST_ARM_AND_GETTER_BUILDS_STILL_UNKNOWN"
 ],
 "mode-effective_remove_content_mode-1": [
  "RuntimeError",
  "CALCULATOR032_WM_PROOF: WM_DESTROY_TWO_NOT_DISPLAYINFO_ONE"
 ],
 "mode-wm_destroy_constant-1": [
  "RuntimeError",
  "CALCULATOR032_WM_PROOF: WM_DESTROY_TWO_NOT_DISPLAYINFO_ONE"
 ],
 "mode-wm_destroy_constant-True": [
  "RuntimeError",
  "CALCULATOR032_WM_PROOF: WM_DESTROY_TWO_NOT_DISPLAYINFO_ONE"
 ],
 "mode-release_proof-True": [
  "RuntimeError",
  "CALCULATOR032_WM_PROOF: READONLY_SUCCESS"
 ],
 "mode-effective_query_returned-False": [
  "RuntimeError",
  "CALCULATOR032_WM_PROOF: ACTUAL_GETTER_RETURNED"
 ],
 "mode-signal_actions-1": [
  "RuntimeError",
  "CALCULATOR032_WM_PROOF: NO_MUTATION_signal_actions"
 ],
 "mode-finished_elapsed_ms-1000004000": [
  "RuntimeError",
  "CALCULATOR032_WM_PROOF: ABSOLUTE_CLOCK"
 ],
 "identity-boot_id": [
  "RuntimeError",
  "CALCULATOR032_WM_PROOF: HARDWARE_BOOT"
 ],
 "identity-serial": [
  "RuntimeError",
  "CALCULATOR032_WM_PROOF: HARDWARE_BOOT"
 ],
 "identity-uid": [
  "RuntimeError",
  "CALCULATOR032_WM_PROOF: GETTER_IDENTITY"
 ],
 "identity-pid": [
  "RuntimeError",
  "CALCULATOR032_WM_PROOF: GETTER_IDENTITY"
 ],
 "VD-uniqueId": [
  "RuntimeError",
  "CALCULATOR032_WM_PROOF: EXACT_DISPLAY_ORDER_IDENTITY"
 ],
 "VD-displayId": [
  "RuntimeError",
  "CALCULATOR032_WM_PROOF: EXACT_DISPLAY_ORDER_IDENTITY"
 ],
 "VD-ownerUid": [
  "RuntimeError",
  "CALCULATOR032_WM_PROOF: ORIGINAL_VD1059"
 ],
 "VD-removeMode": [
  "RuntimeError",
  "CALCULATOR032_WM_PROOF: ORIGINAL_VD1059"
 ],
 "duplicate-JSON-mode": [
  "RuntimeError",
  "CALCULATOR032_WM_PROOF: DUPLICATE_JSON"
 ],
 "root-token": [
  "RuntimeError",
  "CALCULATOR032_EMERGENCY_EXACT_ORIGINAL_ROOT"
 ],
 "leaf-activity-token": [
  "RuntimeError",
  "CALCULATOR032_EMERGENCY_EXACT_ORIGINAL_LEAF_ACTIVITY"
 ],
 "wrong-target-UID": [
  "RuntimeError",
  "CALCULATOR032_EMERGENCY_CURRENT_COMPLETE_ORIGINAL_TARGET_RECENT"
 ],
 "missing-target-recents": [
  "RuntimeError",
  "CALCULATOR032_EMERGENCY_CURRENT_COMPLETE_ORIGINAL_TARGET_RECENT"
 ],
 "target-on-physical": [
  "RuntimeError",
  "CALCULATOR032_EMERGENCY_ONLY_ORIGINAL_ROOT_LEAF_ON_INNER_VD"
 ],
 "outer-display-present": [
  "RuntimeError",
  "CALCULATOR032_EMERGENCY_FULL_DISPLAY_INVENTORY_AND_BOTH_OUTERS_ABSENT"
 ],
 "foreign-inner-task": [
  "RuntimeError",
  "CALCULATOR032_EMERGENCY_ONLY_ORIGINAL_ROOT_LEAF_ON_INNER_VD"
 ],
 "old-owner-still-present-after": [
  "RuntimeError",
  "CALCULATOR032_EMERGENCY_CURRENT_ORIGINAL_PROCESS_SET"
 ],
 "old-target-still-present-after": [
  "RuntimeError",
  "CALCULATOR032_EMERGENCY_FULL_DISPLAY_INVENTORY_AND_BOTH_OUTERS_ABSENT"
 ],
 "oversize-native-artifact": [
  "RuntimeError",
  "CALCULATOR032_EMERGENCY_BOUNDED_FIXED_NATIVE_ARTIFACT"
 ],
 "native-archive-cannot-claim-cleanup": [
  "RuntimeError",
  "CALCULATOR032_EMERGENCY_ARCHIVE_NO_AUTHORITY_cleanup_known"
 ]
}
refusal_details=[]
def refuse(name,fn):
 expected=EXPECTED_REFUSALS[name]
 try:fn()
 except Exception as exc:
  observed=[type(exc).__name__,str(exc)]
  if observed!=expected:raise AssertionError('unexpected refusal '+name+': '+repr(observed)+' expected '+repr(expected))from exc
  refusals.append(name);refusal_details.append({'name':name,'exception':observed[0],'message':observed[1]});return
 raise AssertionError('accepted '+name)
def need(v):
 if not v:raise AssertionError('fixture expectation')
# All fixtures below are HOST-only simulated inputs, never phone authority.
savedraw=op.raw;savedpins=(op.NATIVE_BUILD_PIN,op.GETTER_BUILD_PIN);read_calls=[]
need(all(x is not None for x in savedpins))
def forbidden_read(*a,**k):read_calls.append((a,k));raise AssertionError('capability read attempted')
op.raw=forbidden_read;op.NATIVE_BUILD_PIN=None;op.GETTER_BUILD_PIN=None
refuse('unknown-both-builds-before-capability-load',op.load);need(read_calls==[])
op.NATIVE_BUILD_PIN=(1,'0'*64)
refuse('unknown-getter-build-before-capability-load',op.load);need(read_calls==[])
op.NATIVE_BUILD_PIN,op.GETTER_BUILD_PIN=savedpins;op.raw=savedraw
before=[{'displayId':0,'displayGroupId':0,'type':1,'uniqueId':'local:4630947043778501779','name':'HOST fixture main','ownerUid':0,'ownerPackageName':'','flags':0,'removeMode':0},
 {'displayId':1,'displayGroupId':1,'type':1,'uniqueId':'local:4630947043778501780','name':'HOST fixture cover','ownerUid':0,'ownerPackageName':'','flags':0,'removeMode':0},
 {'displayId':1059,'displayGroupId':2,'type':5,'uniqueId':op.UNIQUE,'name':'hepta-bg-'+op.GEN,'ownerUid':0,'ownerPackageName':'com.android.shell','flags':7040,'removeMode':1}]
ident={'serial':op.SERIAL,'boot_id':op.BOOT,'uid':0,'pid':20001,'tid':20001,'start_ticks':99999999}
dex={'path':'/HOST_FIXTURE/probe.dex','bytes':100,'sha256':'a'*64}
v={'schema':wm.SCHEMA if hasattr(wm,'SCHEMA') else 'hepta.calculator032.vd1059-effective-remove-mode-readonly.v1',
 'passed':True,'release_proof':False,'phase':'same_identity_effective_destroy_observed',
 'effective_query_attempted':True,'effective_query_returned':True,'settings_writes':0,'task_actions':0,
 'signal_actions':0,'virtual_displays_created':0,'exit_code_requested':0,'wm_destroy_constant':2,'wm_move_to_primary_constant':1,
 'effective_remove_content_mode':2,'dex_path':wm.DEX,'dex_bytes':100,'dex_sha256':'a'*64,
 'started_elapsed_ms':1000000001,'finished_elapsed_ms':1000000010,'deadline_elapsed_ms':1000004000,
 'identity_before':ident,'identity_after':copy.deepcopy(ident),'displays_before':before,'displays_after':copy.deepcopy(before)}
check('effective-WM-two-and-stable-original-display',lambda:need(wm.verify_receipt(v,dex,1000000000,1000004000)['release_proof']is False))
for field,val in [('effective_remove_content_mode',1),('wm_destroy_constant',1),('wm_destroy_constant',True),('release_proof',True),('effective_query_returned',False),('signal_actions',1),('finished_elapsed_ms',1000004000)]:
 w=copy.deepcopy(v);w[field]=val;refuse('mode-'+field+'-'+str(val),lambda w=w:wm.verify_receipt(w,dex,1000000000,1000004000))
for field,val in [('boot_id','different'),('serial','different'),('uid',2000),('pid',16344)]:
 w=copy.deepcopy(v);w['identity_before'][field]=val;refuse('identity-'+field,lambda w=w:wm.verify_receipt(w,dex,1000000000,1000004000))
for field,val in [('uniqueId','other'),('displayId',1060),('ownerUid',10481),('removeMode',2)]:
 w=copy.deepcopy(v);w['displays_after'][2][field]=val;refuse('VD-'+field,lambda w=w:wm.verify_receipt(w,dex,1000000000,1000004000))
refuse('duplicate-JSON-mode',lambda:wm.closed_json(b'{"a":1,"a":2}'))
# Run the unchanged frozen032 task parser on explicitly constructed dump fixtures.
protocol=ROOT.parent/'restored-parser'
assert (protocol/'fresh_observation.py').is_file(),'restored frozen source unavailable'
sys.path.insert(0,str(protocol));fresh=load('actual_frozen_fresh_observation',protocol/'fresh_observation.py')
common='Display #0 (activities from top to bottom):\n  * Task{111 #1 A=0:fixture U=0}\nDisplay #1 (activities from top to bottom):\n  * Task{222 #152 A=0:fixture.cover U=0}\n'
owned='Display #1059 (activities from top to bottom):\n  * Task{d5a3fd8 #1345 U=0}\n    * Task{d97d2d3 #3875 A=1010383:com.motorola.cn.calculator U=10}\n      * Hist #0: ActivityRecord{18811812 u10 com.motorola.cn.calculator/.Calculator t3875}\n'
actpre=('ACTIVITY MANAGER ACTIVITIES (dumpsys activity activities)\n'+common+owned+'\nActivityTaskSupervisor state:\n').encode()
actpost=('ACTIVITY MANAGER ACTIVITIES (dumpsys activity activities)\n'+common+'\nActivityTaskSupervisor state:\n').encode()
head='ACTIVITY MANAGER RECENT TASKS (dumpsys activity recents)\nmRecentsUid=1000\nmRecentsComponent=fixture/.Home\nmFreezeTaskListReordering=false\nmFreezeTaskListReorderingPendingTimeout=false\n  Recent tasks:\n'
def recent(i,tid,token,user,uid,root,did,comp):
 return '  * Recent #'+str(i)+': Task{'+token+' #'+str(tid)+' U='+str(user)+'}\n    userId='+str(user)+' effectiveUid='+str(uid)+' fixture=true\n    taskId='+str(tid)+' rootTaskId='+str(root)+'\n    mActivityComponent='+comp+'\n    intent='+('null'if comp=='null'else'{act=android.intent.action.MAIN cmp='+comp+' flg=0x10000000}')+'\n    lastDisplayId='+str(did)+'\n'
recpre=(head+recent(0,3875,'d97d2d3',10,1010383,1345,1059,op.COMPONENT)+recent(1,1,'111',0,0,1,0,'null')).encode()
recpost=(head+recent(0,1,'111',0,0,1,0,'null')).encode()
pretable=fresh.projection(recpre,actpre,op.BOOT,fresh.strict_main_task_ids)
posttable=fresh.projection(recpost,actpost,op.BOOT,fresh.strict_main_task_ids)
def snap(tasks,after):
 ds={0:{'display_id':0,'group_id':0,'type':'INTERNAL','unique_id':'local:4630947043778501779'},
     1:{'display_id':1,'group_id':1,'type':'INTERNAL','unique_id':'local:4630947043778501780'}}
 members={0:[0],1:[1]}
 if not after:ds[1059]={'display_id':1059,'group_id':2,'type':'VIRTUAL','unique_id':op.UNIQUE};members[2]=[1059]
 return {'tasks':tasks,'power':{'displays':ds,'members':members,'groups':{k:{'wakefulness':'Awake','last_user_activity':100,'last_user_activity_no_change_lights':100}for k in members}},'physical':{'physical_screens':{'HOST_fixture_only':True}}}
pre=snap(pretable,False);post=snap(posttable,True)
pspre=b'PID ARGS\n1 init\n16335 su\n16343 sh\n16344 app_process\n';pspost=b'PID ARGS\n1 init\n'
check('real-frozen-task-parser-pre-live-pair',lambda:op.validate_census(pre,pspre,None,{},False))
check('real-frozen-task-parser-post-absence',lambda:op.validate_census(post,pspost,None,{},True))
check('exact-outside-projection-preserved',lambda:need(op.validate_census(pre,pspre,None,{},False)==op.validate_census(post,pspost,None,{},True)))
for name,mut in [
 ('root-token',lambda x:x['tasks']['live_tasks']['1345'].update(dump_task_token='bad')),
 ('leaf-activity-token',lambda x:x['tasks']['live_tasks']['3875']['activities'][0].update(dump_activity_token='bad')),
 ('wrong-target-UID',lambda x:x['tasks']['internal']['3875'].update(full_uid=10383)),
 ('missing-target-recents',lambda x:x['tasks']['internal'].pop('3875')),
 ('target-on-physical',lambda x:x['tasks']['live_tasks']['3875'].update(display_id=0)),
 ('outer-display-present',lambda x:x['power']['displays'].update({1060:{'type':'VIRTUAL'}})),
 ('foreign-inner-task',lambda x:x['tasks']['live_tasks'].update({'999':{'task_id':999,'display_id':1059}}))]:
 x=copy.deepcopy(pre);mut(x);refuse(name,lambda x=x:op.validate_census(x,pspre,None,{},False))
refuse('old-owner-still-present-after',lambda:op.validate_census(post,pspre,None,{},True))
refuse('old-target-still-present-after',lambda:op.validate_census(pre,pspost,None,{},True))
# Short native staging fixes the previous actual32768-byte notification failure.
saved=op.checkref;op.checkref=lambda r:b'x'*29256
scripts=op.stage_scripts({'binary':{'sha256':'a'*64}})
check('all-native-stage-argv-under8192',lambda:need(max(len(s.encode())for s in scripts)<8192))
check('single-exclusive-new-staging-directory',lambda:need(sum('mkdir 'in s for s in scripts)==1 and 'set -C' in scripts[0]))
op.checkref=lambda r:b'x'*131073
refuse('oversize-native-artifact',lambda:op.stage_scripts({'binary':{'sha256':'a'*64}}))
op.checkref=saved
# Existing proof remains incapable of claiming success without the independent archive.
refuse('native-archive-cannot-claim-cleanup',lambda:op.require_archive_receipt({'schema':'hepta.calculator032.retained-owner-native.v1','passed':True,'phase':2,'nonce':'n','host_release_proof_sha256':'p','original_journal_sha256':op.JOURNAL_SHA,'atomic_archive':True,'original_inode_preserved':True,'active_absent':True,'cleanup_known':True,'old_failures_rewritten':False,'npu_latch_touched':False},'n','p'))
report={'schema':'hepta.calculator032.management-recovery-offline-regression.v1','passed':True,'positive_checks':len(checks),'expected_refusals':len(refusals),'checks':checks,'refusals':refusals,'fixtures':'SIMULATED_HOST_INPUTS_NO_PHONE_AUTHORITY','frozen_task_parser_used_unmodified':True,'frozen_task_parser_sha256':hashlib.sha256((protocol/'fresh_observation.py').read_bytes()).hexdigest(),'phone_calls':0,'native_executed':False,'wrapper_build_pins_bound':True,'fixture_build_pins_restored':(op.NATIVE_BUILD_PIN,op.GETTER_BUILD_PIN)==savedpins,'pin_gate_capability_read_count':len(read_calls),'strict_refusal_details':refusal_details,'production_arm_build_status':'NOT_EXECUTED_BY_THIS_SUITE','getter_dex_build_status':'NOT_EXECUTED_BY_THIS_SUITE','phone_qualified':False}
(ROOT/'OFFLINE-REGRESSION.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
