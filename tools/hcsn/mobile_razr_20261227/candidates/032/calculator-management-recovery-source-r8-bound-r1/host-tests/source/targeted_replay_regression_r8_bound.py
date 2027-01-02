"""Local simulated transport tests; no Phone, adb, native or Binder execution."""
import ast,copy,hashlib,importlib.util,json,pathlib,re,shlex,sys,time,types
ROOT=pathlib.Path(__file__).resolve().parent
PARENT=ROOT.parent
def load(name,path):
 spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
op=load('candidate_r2',ROOT/'calculator032_emergency_candidate.py')
wm=load('wm_r2',ROOT/'effective_destroy_gate032.py')
checks=[];refusals=[]
def need(v):
 if not v:raise AssertionError('fixture expectation')
def check(name,fn):fn();checks.append(name)
EXPECTED_REFUSALS={
 "missing-both-builds-refuses": [
  "RuntimeError",
  "CALCULATOR032_EMERGENCY_HOST_ARM_AND_GETTER_BUILDS_STILL_UNKNOWN"
 ],
 "missing-getter-build-refuses": [
  "RuntimeError",
  "CALCULATOR032_EMERGENCY_HOST_ARM_AND_GETTER_BUILDS_STILL_UNKNOWN"
 ],
 "foreign-user10-marker-rejected": [
  "RuntimeError",
  "CALCULATOR032_EMERGENCY_FOREIGN_ACTIVE_OR_INTERRUPTION_MARKER"
 ],
 "real-control-parser-rejects-running": [
  "RuntimeError",
  "CALCULATOR032_EMERGENCY_App is not truly idle with known cleanup"
 ],
 "duplicate-control-json-rejected": [
  "RuntimeError",
  "CALCULATOR032_EMERGENCY_duplicate GeneralApp JSON key"
 ],
 "actual-service-parser-rejects-model-service": [
  "AssertionError",
  "Contacts model foreground service or pending/restarting record is present"
 ],
 "scoped-users-parser-rejects-changed-uid": [
  "AssertionError",
  "explicit user UID differs"
 ],
 "wrong-wireless-selector-rejected": [
  "RuntimeError",
  "CALCULATOR032_EMERGENCY_EXACT_ORIGINAL_DOMAIN_ARGV_AND_EXIT"
 ],
 "missing-last-marker-command-rejected": [
  "RuntimeError",
  "CALCULATOR032_EMERGENCY_COMPLETE_ORDERED_DOMAIN_COMMANDS"
 ],
 "reordered-domain-command-rejected": [
  "RuntimeError",
  "CALCULATOR032_EMERGENCY_ORIGINAL_DOMAIN_COMMAND_ROLE"
 ],
 "service-summary-not-from-raw-rejected": [
  "RuntimeError",
  "CALCULATOR032_EMERGENCY_REPLAYED_MARKERS_CONTROLS_SERVICES_MATCH"
 ],
 "management-read-deadline-extension-rejected": [
  "RuntimeError",
  "CALCULATOR032_EMERGENCY_SEPARATE_BOUNDED_MANAGEMENT_READ"
 ],
 "physical-summary-cannot-replace-seven-raw-reads": [
  "RuntimeError",
  "CALCULATOR032_EMERGENCY_PHYSICAL_PROJECTION_FROM_ORIGINAL_SEVEN_READS"
 ],
 "census-argv-extra-command-rejected": [
  "RuntimeError",
  "CALCULATOR032_EMERGENCY_EXACT_ORIGINAL_CENSUS_ARGV"
 ],
 "wrong-raw-role-rejected": [
  "RuntimeError",
  "CALCULATOR032_EMERGENCY_COMPLETE_FRAMED_BYTES"
 ],
 "physical-user-activity-change-not-equal": [
  "AssertionError",
  "fixture expectation"
 ],
 "getter-stage-final-hash-required": [
  "RuntimeError",
  "CALCULATOR032_EMERGENCY_EXACT_GETTER_STAGE_CHAIN"
 ],
 "getter-stage-no-existing-dir-fallback": [
  "RuntimeError",
  "CALCULATOR032_EMERGENCY_ACTUAL_SHORT_GETTER_STAGE_ARGV"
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
def dump(p,v):p.write_bytes(op.encoded(v));return op.ref(p)
def save(p,v):p.write_bytes(v);return op.ref(p)
def actual_functions(path,pin,names,ns):
 raw=path.read_bytes();need((len(raw),hashlib.sha256(raw).hexdigest())==pin)
 tree=ast.parse(raw);selected=[n for n in tree.body if isinstance(n,ast.FunctionDef)and n.name in names]
 need({n.name for n in selected}==set(names))
 exec(compile(ast.Module(body=selected,type_ignores=[]),str(path),'exec'),ns)
 return ns

# A refusal must occur before any capability file is read, not merely throw.
savedraw=op.raw;savedpins=(op.NATIVE_BUILD_PIN,op.GETTER_BUILD_PIN);read_calls=[]
need(all(x is not None for x in savedpins))
op.NATIVE_BUILD_PIN=None;op.GETTER_BUILD_PIN=None
def forbidden_read(*a,**k):read_calls.append((a,k));raise AssertionError('capability read attempted')
op.raw=forbidden_read
refuse('missing-both-builds-refuses',op.load)
check('missing-both-builds-read-count-zero',lambda:need(read_calls==[]))
op.NATIVE_BUILD_PIN=(1,'0'*64)
refuse('missing-getter-build-refuses',op.load)
check('missing-getter-build-read-count-zero',lambda:need(read_calls==[]))
op.NATIVE_BUILD_PIN,op.GETTER_BUILD_PIN=savedpins;op.raw=savedraw

protocol=PARENT/'restored-parser';sys.path.insert(0,str(protocol))
fresh=load('frozen_fresh',protocol/'fresh_observation.py')
need(hashlib.sha256((protocol/'fresh_observation.py').read_bytes()).hexdigest()=='47918730fb16a8c35abadb24a10e43229ab5caf0b163f77e0118345f34e138e5')
base_path=PARENT/'frozen-actual032/ordinary_task_driver032_functional.py'
base_ns={'need':op.need,'json':json,'re':re,'shlex':shlex,'SERIAL':op.SERIAL}
actual_functions(base_path,(438214,'7b3c3492db0511e944f1040745c71e294a091797abb6877905fdd485ee5b7f51'),
 ['require_idle','general_json','_release_census_commands','_release_census_script','_decode_release_census_batch'],base_ns)
guard_path=PARENT/'frozen-actual032/CURRENT_DOMAIN_GUARD.py'
guard=guard_path.read_bytes();need((len(guard),op.sha(guard))==(29368,'fba419256355db3b1d76796ae233bf35f7c4a871f945e247f5df1a73bd6ec502'))
guardref={'path':str(guard_path),'bytes':len(guard),'sha256':op.sha(guard)}
b=types.SimpleNamespace(**{k:base_ns[k]for k in('require_idle','general_json','_release_census_commands','_release_census_script','_decode_release_census_batch')})
b.PKG='org.trillionnium.hepta.local';b.p=fresh;b._PRECREATE_BUSY_GUARD=guardref
b.read_reference=lambda r:(need(r==guardref),guard)[1]
b.main_worker_census=lambda *a,**k:(_ for _ in()).throw(AssertionError('not part of this simulated private-domain test'))
window_ns={'need':op.need,'re':re,'sha':op.sha}
actual_functions(PARENT/'frozen-actual032/ordinary_explicit_readonly.py',
 (98293,'0372346dcae938940c3fc1a146074f75d62a25a738a7e7feccc0eb824ecb1fc3'),['window_state_absence'],window_ns)
b.explicit_readonly_api=lambda:types.SimpleNamespace(window_state_absence=window_ns['window_state_absence'])
w=types.SimpleNamespace(WIRELESS_ADB=['/HOST_SIMULATED/adb','-s','192.168.0.3:45001'],
 GUARD_PREFIX='[ "$(getprop ro.serialno)" = ZY22LS7WZT ] || exit 97; [ "$(cat /proc/sys/kernel/random/boot_id)" = bb5a93d4-42c9-4b5c-98fa-b56646967ade ] || exit 98; ')
fixtures=ROOT/'replay-fixtures-r3';fixtures.mkdir(exist_ok=False)
state={'physical_baseline':None,'phone_boot':op.BOOT}

class FakeReadPhone:
 def __init__(self,out,active):self.out=out;self.n=0;self.active=active;self.scripts=set();(out/'commands').mkdir(parents=True)
 def lock_check(self):return None
 def command(self,cmd,label,timeout=20,allowed=(0,)):
  started=time.monotonic();self.n+=1
  if label=='pending-domain-users':code,data=0,('package:'+b.PKG+' uid:10481,1010481\n').encode()
  elif label.startswith('pending-domain-user-'):
   uid=10481 if label.endswith('-0')else 1010481;code,data=0,('package:'+b.PKG+' uid:'+str(uid)+'\n').encode()
  elif label=='pending-domain-names':code,data=0,b'UID PID NAME\nroot 1 init\nu0_a481 10000 org.trillionnium.hepta.local\n'
  elif label=='pending-domain-additional-services':code,data=0,b'HEPTA_ADDITIONAL_BUSY_SERVICES_V1_BEGIN\nACTIVITY MANAGER SERVICES (dumpsys activity services)\n  (nothing)\n\nHEPTA_ADDITIONAL_BUSY_SERVICES_V1_END:0\n'
  elif label.endswith('-control'):code,data=0,op.encoded({'running':False,'pending':False,'blocked':False,'cleanup_known':True})
  elif label.endswith('-u0-m0')and self.active:code,data=0,b'x'*10450
  else:code,data=40,b''
  need(code in allowed)
  stem=self.out/'commands'/('%04d-'%self.n+label)
  save(stem.with_suffix('.stdout'),data);save(stem.with_suffix('.stderr'),b'')
  dump(stem.with_suffix('.json'),{'argv':w.WIRELESS_ADB+['shell','-T',w.GUARD_PREFIX+'exec '+shlex.join(cmd)],
    'exit_code':code,'automatic_retry':False,'host_started_monotonic':started,'host_finished_monotonic':time.monotonic()})
  return code,data

saved_journal=op.JOURNAL_SHA;op.JOURNAL_SHA=op.sha(b'x'*10450)
domain_out=fixtures/'domains';phone=FakeReadPhone(domain_out,True)
v=op.parse(op.encoded(op.private_domains(b,phone,state,domain_out,'before',True)))
check('actual-guard-full-private-bracket-replay',lambda:op.verify_private_domain(v,True,b,state,w))
post_out=fixtures/'post-domains';postphone=FakeReadPhone(post_out,False)
post=op.parse(op.encoded(op.private_domains(b,postphone,state,post_out,'after',False)))
check('actual-guard-archived-active-absence-replay',lambda:op.verify_private_domain(post,False,b,state,w))

# Each corrupted fixture has a self-consistent rewritten summary/hash: refusal
# must come from the original command bytes and frozen parser, not a stale hash.
counter=0
def commit_value(x):
 global counter
 counter+=1;p=pathlib.Path(x['result']['path']).parent/('SIMULATED-RESULT-'+str(counter)+'.json')
 val=copy.deepcopy(x);val.pop('result');x['result']=dump(p,val);return x
def change_read(x,label,data,rc=0,argv=None):
 global counter
 counter+=1;row=next(c for c in x['commands']if c['label']==label)
 base=fixtures/('corrupt-'+str(counter));base.mkdir()
 c=op.parse(op.checkref(row['command']));c['exit_code']=rc
 if argv is not None:c['argv']=argv
 row['command']=dump(base/'command.json',c);row['stdout']=save(base/'stdout.bin',data)
 # Keep the original required raw-copy pathname, with a new exact bytes/hash.
 raw_path=pathlib.Path(row['raw_copy']['path']);old_bytes=raw_path.read_bytes();raw_path.write_bytes(data)
 rr=op.ref(raw_path);row['raw_copy']=rr
 x['raw_files']=[rr if r['path']==str(raw_path)else r for r in x['raw_files']]
 return raw_path,old_bytes
def bad_read(name,label,data,rc=0,argv=None):
 x=copy.deepcopy(v);p,original=change_read(x,label,data,rc,argv)
 try:refuse(name,lambda:op.verify_private_domain(commit_value(x),True,b,state,w))
 finally:p.write_bytes(original)
bad_read('foreign-user10-marker-rejected','pending-domain-last-u10-m1',b'{}')
bad_read('real-control-parser-rejects-running','pending-domain-first-u0-control',op.encoded({'running':True,'pending':False,'blocked':False,'cleanup_known':True}))
bad_read('duplicate-control-json-rejected','pending-domain-last-u10-control',b'{"running":false,"running":false,"pending":false,"blocked":false,"cleanup_known":true}')
bad_read('actual-service-parser-rejects-model-service','pending-domain-additional-services',
 b'HEPTA_ADDITIONAL_BUSY_SERVICES_V1_BEGIN\nACTIVITY MANAGER SERVICES (dumpsys activity services)\n  * ServiceRecord{abcd u0 org.trillionnium.hepta.local/.ContactsModelReadService}\n\nHEPTA_ADDITIONAL_BUSY_SERVICES_V1_END:0\n')
bad_read('scoped-users-parser-rejects-changed-uid','pending-domain-user-10',('package:'+b.PKG+' uid:10481\n').encode())
first=v['commands'][0];wrong=op.parse(op.checkref(first['command']))['argv'];wrong[2]='192.168.0.99:45001'
bad_read('wrong-wireless-selector-rejected',first['label'],op.checkref(first['stdout']),argv=wrong)
x=copy.deepcopy(v);x['commands']=x['commands'][:-1]
refuse('missing-last-marker-command-rejected',lambda:op.verify_private_domain(commit_value(x),True,b,state,w))
x=copy.deepcopy(v);x['commands'][0],x['commands'][1]=x['commands'][1],x['commands'][0]
refuse('reordered-domain-command-rejected',lambda:op.verify_private_domain(commit_value(x),True,b,state,w))
x=copy.deepcopy(v);x['supplemental_services']['contacts_foreground_service_record_absent']=False
refuse('service-summary-not-from-raw-rejected',lambda:op.verify_private_domain(commit_value(x),True,b,state,w))
x=copy.deepcopy(v);x['observation_window']['deadline_host_monotonic']+=1
refuse('management-read-deadline-extension-rejected',lambda:op.verify_private_domain(commit_value(x),True,b,state,w))
op.JOURNAL_SHA=saved_journal

# All nine census reads are synthetic Android-shaped text, parsed by the
# unchanged production parsers. The comparison function itself is not stubbed.
common='Display #0 (activities from top to bottom):\n  * Task{111 #1 A=0:fixture U=0}\nDisplay #1 (activities from top to bottom):\n  * Task{222 #152 A=0:fixture.cover U=0}\n'
owned='Display #1059 (activities from top to bottom):\n  * Task{d5a3fd8 #1345 U=0}\n    * Task{d97d2d3 #3875 A=1010383:com.motorola.cn.calculator U=10}\n      * Hist #0: ActivityRecord{18811812 u10 com.motorola.cn.calculator/.Calculator t3875}\n'
head='ACTIVITY MANAGER RECENT TASKS (dumpsys activity recents)\nmRecentsUid=1000\nmRecentsComponent=fixture/.Home\nmFreezeTaskListReordering=false\nmFreezeTaskListReorderingPendingTimeout=false\n  Recent tasks:\n'
def recent(i,tid,token,user,uid,root,did,comp):
 intent='null'if comp=='null'else'{act=android.intent.action.MAIN cmp='+comp+' flg=0x10000000}'
 return '  * Recent #'+str(i)+': Task{'+token+' #'+str(tid)+' U='+str(user)+'}\n    userId='+str(user)+' effectiveUid='+str(uid)+' fixture=true\n    taskId='+str(tid)+' rootTaskId='+str(root)+'\n    mActivityComponent='+comp+'\n    intent='+intent+'\n    lastDisplayId='+str(did)+'\n'
def raw_census(after):
 ids=[0,1]if after else[0,1,1059]
 wins='WINDOW MANAGER DISPLAY CONTENTS (dumpsys window displays)\n'+''.join('  Display: mDisplayId='+str(i)+'\n    mCurrentFocus=null\n    mFocusedApp=null\n'for i in ids)
 details='WINDOW MANAGER WINDOWS (dumpsys window windows)\n'
 for num,did in enumerate(ids):
  name='u10 com.motorola.cn.calculator/.Calculator'if did==1059 else'u0 fixture/.Home'
  task=3875 if did==1059 else(1 if did==0 else 152)
  details+='  Window #'+str(num)+' Window{abcd'+str(num)+' '+name+'}:\n    mDisplayId='+str(did)+' taskId='+str(task)+' mSession=Session{fixture}\n'
 details+='  mGlobalConfiguration=fixture\n'
 activities='ACTIVITY MANAGER ACTIVITIES (dumpsys activity activities)\n'+common+(''if after else owned)+'\nActivityTaskSupervisor state:\n'
 recents=head+(''if after else recent(0,3875,'d97d2d3',10,1010383,1345,1059,op.COMPONENT))+recent(0 if after else 1,1,'111',0,0,1,0,'null')
 displays='DISPLAY MANAGER (dumpsys display)\nLogicalDisplayMapper:\n  Logical Displays: size='+str(len(ids))+'\n'
 for did in ids:
  group=did if did in(0,1)else 2;unique=('local:4630947043778501779'if did==0 else'local:4630947043778501780')if did<2 else op.UNIQUE
  displays+='  Display '+str(did)+':\n    mDisplayId='+str(did)+'\n    mDisplayGroupId='+str(group)+'\n    mIsEnabled=true\n    mBaseDisplayInfo=DisplayInfo{fixture, displayId '+str(did)+', displayGroupId '+str(group)+', state ON, committedState ON, type '+('INTERNAL'if did<2 else'VIRTUAL')+', uniqueId "'+unique+'", fixture}\n'
 displays+='  Display Groups: size='+str(len(ids))+'\n'
 power='POWER MANAGER (dumpsys power)\nDisplay Group User Activity:\n'
 for did in ids:
  group=did if did<2 else 2
  displays+='  Group '+str(group)+':\n    Size=1\n    mDisplays=[\n    mDisplayId='+str(did)+'\n    mDisplayGroupId='+str(group)+'\n    ]\n    Display '+str(did)+' fixture\n'
  power+='  displayGroupId='+str(group)+'\n    wakefulness=Awake\n    lastUserActivityTime=100 (fixture)\n    lastUserActivityTimeNoChangeLights=100 (fixture)\n    mWakeLockSummary=0x0\n'
 displays+='  DeviceStateToLayoutMap:\n';power+='Suspend Blockers:\n'
 ps='PID ARGS\n1 init\n'+(''if after else'16335 su\n16343 sh\n16344 app_process\n')
 return [x.encode()for x in(wins,details,wins,activities,displays,recents,power,power,ps)]
def make_pair(name,after):
 directory=fixtures/name;directory.mkdir();chunks=raw_census(after);waves=[];outside=None
 roles=[x[0]for x in b._release_census_commands()]
 for wave in(1,2):
  nonce=str(wave)*32;base=directory/('wave'+str(wave));base.mkdir()
  files={role:save(base/(role+'.txt'),chunk)for role,chunk in zip(roles,chunks)}
  physical=op.replay_physical_projection(chunks,b,state)
  parsed={'physical':physical,'power':fresh.physical_power.parse_snapshot(chunks[4].decode(),chunks[7].decode()),
   'tasks':fresh.projection(chunks[5],chunks[3],op.BOOT,fresh.strict_main_task_ids)}
  outside=op.validate_census(parsed,chunks[8],None,state,after)
  marker=('HEPTA_RELEASE_CENSUS_'+nonce).encode();frame=b''
  for i,raw in enumerate(chunks):frame+=marker+b':'+str(i).encode()+b':begin\n'+raw+b'\n'+marker+b':'+str(i).encode()+b':end:0\n'
  frame+=marker+b':complete\n'
  batch={'command_count':9,'input_commands':0,'deadline_extended':False,'started_host_monotonic':1000+wave,
   'finished_host_monotonic':1000+wave+.5,'deadline_host_monotonic':1008,
   'output_bytes':[len(x)for x in chunks],'output_sha256':[op.sha(x)for x in chunks]}
  command={'argv':w.WIRELESS_ADB+['shell','-T',w.GUARD_PREFIX+'exec '+shlex.join(['sh','-c',b._release_census_script(nonce,op.BOOT)])],
   'exit_code':0,'automatic_retry':False,'host_started_monotonic':1000+wave,'host_finished_monotonic':1000+wave+.4}
  waves.append({'wave':wave,'parsed':dump(base/'parsed.json',parsed),'batch':dump(base/'batch.json',batch),
   'command':dump(base/'command.json',command),'stdout':save(base/'stdout.txt',frame),'stderr':save(base/'stderr.txt',b''),'raw':files})
 return {'window_seconds':8,'deadline_extended':False,'waves':waves,'outside':outside,'last_finished_host_monotonic':1003}
pre_pair=make_pair('pre-pair',False);post_pair=make_pair('post-pair',True)
check('nine-original-reads-replay-live-pair',lambda:op.verify_pair_files(pre_pair,b,None,state,False,w))
check('nine-original-reads-replay-absent-pair',lambda:op.verify_pair_files(post_pair,b,None,state,True,w))
check('physical-state-and-unrelated-tasks-preserved',lambda:need(pre_pair['outside']==post_pair['outside']))
x=copy.deepcopy(pre_pair);v0=op.parse(op.checkref(x['waves'][0]['parsed']));v0['physical']['physical_screens']['physical']['0']['window']['focus']='forged';x['waves'][0]['parsed']=dump(fixtures/'forged-physical-summary.json',v0)
refuse('physical-summary-cannot-replace-seven-raw-reads',lambda:op.verify_pair_files(x,b,None,state,False,w))
x=copy.deepcopy(pre_pair);c=op.parse(op.checkref(x['waves'][0]['command']));c['argv'][-1]+='\ntrue';x['waves'][0]['command']=dump(fixtures/'forged-census-argv.json',c)
refuse('census-argv-extra-command-rejected',lambda:op.verify_pair_files(x,b,None,state,False,w))
x=copy.deepcopy(pre_pair);x['waves'][1]['raw']['power']=x['waves'][1]['raw']['windows']
refuse('wrong-raw-role-rejected',lambda:op.verify_pair_files(x,b,None,state,False,w))
x=copy.deepcopy(post_pair['outside']);x['physical_power']['0']['last_user_activity']+=1
refuse('physical-user-activity-change-not-equal',lambda:need(x==pre_pair['outside']))

# Getter staging is included and every short command is reverified from bytes.
dexpath=fixtures/'SIMULATED_NOT_EXECUTABLE_probe.dex';artifact=save(dexpath,b'HOST_FAKE_DEX_DO_NOT_EXECUTE'*200)
getter={'artifact':artifact}
scripts=op.getter_stage_scripts(getter,wm)
check('getter-stage-short-commands-single-exclusive-directory',lambda:need(max(len(s.encode())for s in scripts)<8192 and sum('mkdir 'in s for s in scripts)==1 and'set -C'in scripts[0]))
stage_dir=fixtures/'getter-stage';stage_dir.mkdir();records=[]
for i,script in enumerate(scripts):
 stem=stage_dir/str(i);command={'argv':w.WIRELESS_ADB+['shell','-T',w.GUARD_PREFIX+'exec '+shlex.join(['run-as',b.PKG,'su','-c',script])],'exit_code':0,'automatic_retry':False}
 records.append({'command':dump(stem.with_suffix('.json'),command),'stdout':save(stem.with_suffix('.stdout'),(artifact['sha256']+'  '+wm.DEX+'\n').encode()if i==len(scripts)-1 else b''),'stderr':save(stem.with_suffix('.stderr'),b'')})
stage={'commands':records,'getter_artifact':artifact,'getter_executed':False}
check('complete-getter-stage-raw-command-proof',lambda:op.verify_getter_stage(stage,w,getter,wm))
x=copy.deepcopy(stage);x['commands']=x['commands'][:-1]
refuse('getter-stage-final-hash-required',lambda:op.verify_getter_stage(x,w,getter,wm))
x=copy.deepcopy(stage);c=op.parse(op.checkref(x['commands'][0]['command']));c['argv'][-1]=c['argv'][-1].replace('mkdir ','mkdir -p ',1);x['commands'][0]['command']=dump(fixtures/'stage-reuse-dir.json',c)
refuse('getter-stage-no-existing-dir-fallback',lambda:op.verify_getter_stage(x,w,getter,wm))
report={'schema':'hepta.calculator032.management-recovery-targeted-replay-regression.v1','passed':True,
 'positive_checks':len(checks),'expected_refusals':len(refusals),'checks':checks,'refusals':refusals,
 'source':op.ref(ROOT/'calculator032_emergency_candidate.py'),'frozen_guard':guardref,
 'fixtures':'SIMULATED_HOST_READS_NOT_PHONE_AUTHORITY','synthetic_journal_digest_only_during_fixture':True,
 'production_build_pins_bound':True,'fixture_build_pins_restored':(op.NATIVE_BUILD_PIN,op.GETTER_BUILD_PIN)==savedpins,'pin_gate_capability_read_count':len(read_calls),'strict_refusal_details':refusal_details,'phone_calls':0,'adb_calls':0,'h_calls':0,'native_executed':False,
 'getter_executed':False,'arm_build_status':'NOT_EXECUTED_BY_THIS_SUITE','getter_dex_build_status':'NOT_EXECUTED_BY_THIS_SUITE','phone_qualified':False}
dump(ROOT/'TARGETED-REGRESSION.json',report);print(json.dumps(report,indent=2))
