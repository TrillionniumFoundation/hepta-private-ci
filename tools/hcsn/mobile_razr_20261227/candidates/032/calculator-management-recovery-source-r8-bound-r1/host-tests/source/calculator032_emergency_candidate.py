"""Fixed Calculator032 original-owner recovery candidate.
Root alone may execute it after the two actual HOST build pins are bound.
The original normal/retained failures and session are immutable. No UI, model,
ordinary cleanup RPC, lease renewal, numeric kill, or wrapper signal is exposed.
"""
import argparse,ast,base64,copy,fcntl,hashlib,json,os,re,shlex,stat,sys,time,traceback,types,uuid
from pathlib import Path
ROOT=Path(__file__).resolve().parent
CANONICAL=Path('/home/qq/hepta-razr-d1b5e200-r8-calculator032-management-r1/operator-r1')
NATIVE_ROOT=Path('/home/qq/hepta-razr-d1b5e200-r8-calculator032-native-r1')
GETTER_BUILD=Path('/home/qq/hepta-razr-d1b5e200-r8-vd1059-getter-r1/build-r1/RESULT.json')
# Original HOST jobs remain UNKNOWN; this getter pin binds independent r8 job1a2d4ebb090-2493-5b.
# NATIVE_BUILD_PIN remains None until the independent r8 native build is actually qualified.
NATIVE_BUILD_PIN=(3338,'3cc7fdf00537b9538ec735d47e43731fe56769366e9fc430e7ba9d9870335c1c')
GETTER_BUILD_PIN=(8526,'e96ed8ebc3d171099df82710623ad60ed8f24f8a606747bd732fe98fa0f97dff')
PREF=Path('/home/qq/hepta-razr-d1b5e200-controller032-readonly-r1/calculator-recovery-preflight-r3/observe_calculator032_r3.py')
PREF_PIN=(16482,'55a8c4f78d00f1042c22eff182db41a0d9695a6bf2315fb0d47d2c58fcbe9634')
ORIGINAL_CAPTURE=PREF.parent.parent/'source-r2/sessions/readonly032-calculator-r1/entry-1798858690369040363-capture/after-capture-explicit-readonly'
FAILED=Path('/home/qq/hepta-razr-d1b5e200-controller032-cleanup-d67-r1/source-r3/control/entry-1798862407681399259-capture/after-capture-explicit-recovery032')
HISTORY_PROC=PREF.parent/'observation-1798860082961856524/wave1-parsed.json'
SERIAL='ZY22LS7WZT'
BOOT='bb5a93d4-42c9-4b5c-98fa-b56646967ade'
APK='7b12bdeb85afb65175d817ae82ad7d62e8986b5562f7be5f2f943a2102721905'
TASK='d67be830b9f74c21b53f85d96575b074'
GEN='a267aa8b-6379-4a5f-a24a-a63fdb6e71cd'
ONCE='24409aac7e32bf053600e2f3b9d66246fbda6eaaee865c3ec1ef3c25273955fb'
JOURNAL_SHA='04c6347fbd4125260fb81a18b3aca5f615bf63263025608d8734ab44f7c9644b'
TARGET='com.motorola.cn.calculator'
COMPONENT=TARGET+'/'+TARGET+'.Calculator'
UNIQUE='virtual:com.android.shell,0,hepta-bg-'+GEN+',1056'
REMOTE='/data/local/tmp/hepta-calculator032-retained1059-emergency-r1'
PROGRAM=REMOTE+'/owner'
ARCHIVE='files/explicit-readonly-v2/'+TASK+'/emergency-original-active-journal.r1.json'
SCHEMA='hepta.calculator032.fixed-original-owner-emergency-recovery.v1'
CHAIN={16335:(10481,25570,95352321),16343:(0,1907,95352322),16344:(0,16343,95352323)}
OUTER_PIDS={30011,23086}
OUTER_REMOTES=('/data/local/tmp/hepta-vdisplay-profile-c90dce3768f642f4ab4988eb0fdd0f90','/data/local/tmp/hepta-vdisplay-profile-8142deb778f3442aafc324bdfee55b03')
OWNED_IDS={1345,3875}
WM_PIN=(5359,'4aefae824da4aa354b389153a921c0e0c94add88b6cd9918a3f96d9a8fab9f39')

def exact(path,pin):
 need(type(pin)is tuple and len(pin)==2 and type(pin[0])is int and re.fullmatch('[0-9a-f]{64}',pin[1]),'REAL_QUALIFIED_BUILD_PIN_REQUIRED')
 data=raw(path,pin[1],256*1024*1024);need(len(data)==pin[0],'EXACT_BYTES');return data
def module(path,data,name):
 v=types.ModuleType(name);v.__file__=str(path);exec(compile(data,str(path),'exec'),v.__dict__);return v
def load():
 # Fail before any module with phone capabilities is loaded if builds are unknown.
 need(NATIVE_BUILD_PIN is not None and GETTER_BUILD_PIN is not None,'HOST_ARM_AND_GETTER_BUILDS_STILL_UNKNOWN')
 native=parse(exact(NATIVE_ROOT/'NATIVE-BUILD.json',NATIVE_BUILD_PIN))
 getter=parse(exact(GETTER_BUILD,GETTER_BUILD_PIN))
 need(native.get('schema')=='hepta.calculator032.fixed-retained-owner-native-build.v1'and native.get('passed')is True
  and native.get('fixed_target')==16344 and native.get('phone_executed')is False,'ACTUAL_FIXED_NATIVE_BUILD')
 need(native['source']['sha256']=='2ef87ea9e374d74521f94976a13257ebede6bf90167e1cd6ac30c211dcbbdf23'
  and native['header']['sha256']=='bd334ea684a26d7f5116b6e4b6b28ab5d8007bcc8dec17b48511f6d2cc703d23'
  and native['binary']['path']==str(NATIVE_ROOT/'owner'),'EXACT_NATIVE_SOURCE_AND_ORIGINAL_HEADER')
 for key in ('source','header','binary','compile','diff','original_process_frame','original_process_fields','original_journal','failed_original_recovery_once'):checkref(native[key])
 need(getter.get('schema')=='hepta.vd1059-readonly-getter-build.v1'and getter.get('passed')is True and getter.get('phone_calls')==0
  and getter.get('android_execution')is False,'ACTUAL_GETTER_BUILD')
 need([x['label']for x in getter['commands']]==['javac','compile-host-test','host-contracts','d8']
  and all(x['exit_code']==0 for x in getter['commands'])and getter['host_tests']['passed']is True
  and getter['host_tests']['phone_calls']==getter['host_tests']['binder_calls']==0,'ACTUAL_HOST_GETTER_QUALIFICATION')
 for key in ('sources','tools','class_files'):
  for r in getter[key]:need(len(raw(r['path'],r['sha256'],256*1024*1024))==r['bytes'],'GETTER_BUILD_REFERENCE')
 for c in getter['commands']:checkref(c['stdout']);checkref(c['stderr'])
 need(getter['artifact']['path']==str(GETTER_BUILD.parent/'probe.dex'),'EXACT_GETTER_DEX_PATH');checkref(getter['artifact'])
 o=module(PREF,exact(PREF,PREF_PIN),'original032_readonly_parser')
 w,b,state,journal=o.prepare()
 failure=parse(exact(FAILED/'cleanup-attempt.json',(1183,'7c2dc9e5bd8e072de81d29bb8a95265e1cde4f3c0f18ec112f080b7a332f6876')))
 need(failure['root_peer_authenticated']is True and failure['peer_pid']==16344
  and failure['request_replayed']is False and all(failure['response'][k]is True for k in ('claimed','entered','finished'))
  and failure['response']['failure']=='PHYSICAL_HISTORY_CANDIDATE_IDENTITY'
  and failure['response']['interval']is None,'ORIGINAL_RETAINED_CLEANUP_ALREADY_FAILED_ONCE')
 exact(FAILED/'RESULT.json',(479,'8fbee3031d891f0bf9686715d0c2ce7b8be3cfc0824eb7b533bd1d54c06c8662'))
 historic=parse(exact(HISTORY_PROC,(9748,'f576ed606989c497088d9d7664d3711463157d973fd9787d0c85bd23b602d070')))
 wm=module(ROOT/'effective_destroy_gate032.py',exact(ROOT/'effective_destroy_gate032.py',WM_PIN),'fixed032_effective_wm')
 # Retain the original 32768-byte typed-notification parser and its one resample.
 # In this isolated emergency scope only the exact original pending chain may remain.
 original=exact(w.BASE,(w.BASE_PIN['bytes'],w.BASE_PIN['sha256']))
 source=w.function_source(original,'complete_process_census')
 old="        need(not now['busy'], 'fresh whole census still has unknown/busy processes')"
 need(source.count(old)==1,'ONE_EXACT_PENDING_OWNER_ADMISSION_SITE')
 expected={r['pid']:r for r in historic['selected_ps_rows']}
 def pending_workers(value,phone):
  need(type(value.get('busy'))is list,'COMPLETE_WORKER_CLASSIFICATION')
  for row in value['busy']:
   e=expected.get(row.get('pid'))
   need(not getattr(phone,'original_signal_finished',False)and e is not None
    and (row.get('uid'),row.get('ppid'),row.get('argv'))==(e['uid'],e['ppid'],e['argv_text']),'NO_UNKNOWN_OR_POST_SIGNAL_BUSY_WORKER')
  need(all(r.get('classification')=='MAGISK_NOTIFY_DATA_ONLY'for r in value.get('ambient_apps',[])),'NO_UNKNOWN_AMBIENT_WORKER')
 b.fixed_original_pending_workers=pending_workers
 exec(compile(source.replace(old,'        fixed_original_pending_workers(now, phone)'),str(w.BASE)+'#original032-emergency-only','exec'),b.__dict__)
 b.FIXED_GUARD_PREFIX=w.GUARD_PREFIX
 return w,o,b,state,journal,native,getter,wm,historic

def need(ok,why):
 if not ok:raise RuntimeError('CALCULATOR032_EMERGENCY_'+why)

def sha(data):return hashlib.sha256(data).hexdigest()

def encoded(x):return (json.dumps(x,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()

def raw(p,digest=None,maximum=24*1024*1024):
 p=Path(p);a=p.lstat()
 need(p.is_absolute()and p.resolve()==p and stat.S_ISREG(a.st_mode)and a.st_nlink==1 and 0<=a.st_size<=maximum,'FILE_IDENTITY')
 b=p.read_bytes();z=p.lstat();need((a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns)==(z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns),'FILE_UNCHANGED')
 need(digest is None or sha(b)==digest,'FILE_HASH');return b

def parse(data):
 def pairs(rows):
  d={}
  for k,v in rows:need(k not in d,'DUPLICATE_JSON');d[k]=v
  return d
 x=json.loads(data,object_pairs_hook=pairs,parse_constant=lambda x:need(False,'FINITE_JSON'))
 need(type(x)is dict,'JSON_OBJECT');return x

def ref(p):
 b=raw(p);return {'path':str(p),'bytes':len(b),'sha256':sha(b)}

def checkref(r):
 need(type(r)is dict and set(r)=={'path','bytes','sha256'}and type(r['bytes'])is int,'REFERENCE')
 b=raw(Path(r['path']),r['sha256']);need(len(b)==r['bytes'],'REFERENCE_LENGTH');return b

def putnew(p,data):
 f=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 with os.fdopen(f,'wb')as h:h.write(data);h.flush();os.fsync(h.fileno())
 d=os.open(Path(p).parent,os.O_RDONLY|os.O_DIRECTORY)
 try:os.fsync(d)
 finally:os.close(d)

def root_call(phone,script,label,timeout=20):
 phone.scripts.add(script)
 try:return phone.command(['run-as','org.trillionnium.hepta.local','su','-c',script],label,timeout=timeout)
 finally:phone.scripts.discard(script)

def command_refs(out,label):
 paths=list((out/'commands').glob('*-'+label+'.json'));need(len(paths)==1,'ONE_NATIVE_COMMAND')
 p=paths[0];return {'command':ref(p),'stdout':ref(p.with_suffix('.stdout')),'stderr':ref(p.with_suffix('.stderr'))}

def result_refs(result):
 refs=[]
 def walk(v):
  if type(v)is dict:
   if set(v)=={'path','bytes','sha256'}:refs.append(v)
   else:
    for w in v.values():walk(w)
  elif type(v)is list:
   for w in v:walk(w)
 walk(result)
 for r in refs:checkref(r)
 return len(refs)

def replay_physical_projection(chunks,b,state):
 """Frozen main_snapshot replay into memory; no filesystem/phone/clock renewal."""
 calls=b._release_census_commands()[:7];saved={};cursor=0
 class RecordedReads:
  def __init__(self):self.state=copy.deepcopy(state)
  def command(self,argv,label):
   nonlocal cursor
   need(cursor<len(calls)and tuple(argv)==calls[cursor][1]and label=='offline-'+calls[cursor][0],'ONLY_ORIGINAL_ORDERED_PROJECTION_READ')
   value=chunks[cursor];cursor+=1;return 0,value
 def retain(path,value):
  need(str(path)not in saved,'NO_PROJECTION_OVERWRITE');saved[str(path)]=value
 phone=RecordedReads();out=Path('/__hepta_offline_memory_only__')
 value=b.p.main_snapshot(phone,out,types.SimpleNamespace(put=retain),'offline')
 need(cursor==7 and len(saved)==7 and list(saved.values())==chunks[:7],'COMPLETE_SEVEN_ORIGINAL_PHYSICAL_READS')
 b.p.require_no_escape(value)
 if state.get('physical_baseline'):b.p.require_main_unchanged(state['physical_baseline'],value)
 return value

def require_window_absence(b,data,display):
 value=b.explicit_readonly_api().window_state_absence(data,display,[])
 need(not re.search(rb'(?m)^\s*Minimum task size of display#'+str(display).encode()+rb'\s',data),'CURRENT_DISPLAYCONTENT_ABSENT')
 return value

def native_call(phone,native,mode,nonce,deadline,proof=None):
 script='set -eu; [ "$(id -u)" = 0 ] || exit 71; [ "$(sha256sum '+shlex.quote(PROGRAM)+' | cut -d " " -f 1)" = '+native['binary']['sha256']+' ] || exit 72; unset LD_PRELOAD LD_AUDIT LD_LIBRARY_PATH; exec '+shlex.join([PROGRAM,mode,nonce,str(deadline)]+([]if proof is None else[proof]))
 return root_call(phone,script,'fixed-original-owner-'+('signal'if proof is None else'archive'),10)

def verify_native_command(record,native,w,archive=False):
 cmd=parse(checkref(record['native_command']['command']))
 data=checkref(record['native_command']['stdout'])
 need(cmd['exit_code']==0 and cmd['automatic_retry']is False and checkref(record['native_command']['stderr'])==b'','ACTUAL_NATIVE_EXIT_ZERO')
 need(data==checkref(record['native_receipt']),'NATIVE_RECEIPT_IS_ORIGINAL_STDOUT')
 mode='--archive-original-journal-once'if archive else'--signal-original-broker-once'
 nonce=record['archive_nonce'if archive else'signal_nonce'];deadline=record['emergency_deadline_ms']
 args=[PROGRAM,mode,nonce,str(deadline)]+([record['archive_admission']['sha256']]if archive else[])
 script='set -eu; [ "$(id -u)" = 0 ] || exit 71; [ "$(sha256sum '+shlex.quote(PROGRAM)+' | cut -d " " -f 1)" = '+native['binary']['sha256']+' ] || exit 72; unset LD_PRELOAD LD_AUDIT LD_LIBRARY_PATH; exec '+shlex.join(args)
 expected=w.WIRELESS_ADB+['shell','-T',w.GUARD_PREFIX+'exec '+shlex.join(['run-as','org.trillionnium.hepta.local','su','-c',script])]
 need(cmd['argv']==expected,'ONLY_FIXED_NATIVE_COMMAND_ACTUALLY_DISPATCHED')

def pairs(phone,b,o,state,out,label,after=False,baseline=None):
 end=time.monotonic()+8;values=[];outside=None
 for wave in (1,2):
  name=label+'-'+str(wave);x,ps=b.release_absence_census(phone,out,name,end)
  current=validate_census(x,ps,o,state,after)
  if not after:require_original_windows(b,raw(out/(name+'-window-details.txt')),False)
  need(baseline is None or current==baseline,'UNRELATED_PHYSICAL_AND_TASKS_UNCHANGED')
  if outside is not None:need(current==outside,'TWO_WAVES_SAME_OUTSIDE_RESOURCES')
  outside=current
  if after:
   detail=raw(out/(name+'-window-details.txt'))
   for display in (1058,1059,1060):require_window_absence(b,detail,display)
  batch=parse(raw(out/(name+'-batch.json')))
  need(batch['command_count']==9 and batch['input_commands']==0 and batch['deadline_extended']is False
   and batch['started_host_monotonic']<batch['finished_host_monotonic']<batch['deadline_host_monotonic']==end,'ORIGINAL_CENSUS_WINDOW')
  roles=['windows-before','window-details','windows','activities','displays','recents','power-inventory','power','processes']
  files={role:ref(out/(name+'-'+role+'.txt'))for role in roles}
  need([v['bytes']for v in files.values()]==batch['output_bytes']and[v['sha256']for v in files.values()]==batch['output_sha256'],'COMPLETE_RAW_CENSUS_BYTES')
  commands=list((out/'commands').glob('*-'+name+'-batch.json'));need(len(commands)==1,'UNIQUE_CENSUS_COMMAND')
  command=commands[0];v=parse(raw(command));need(v['exit_code']==0 and v['automatic_retry']is False,'SUCCESSFUL_ORIGINAL_CENSUS')
  ns=re.findall(r'hepta_release_nonce=([0-9a-f]{32})',v['argv'][-1]);need(len(ns)==1,'CENSUS_NONCE')
  original=b._decode_release_census_batch(raw(command.with_suffix('.stdout')),ns[0])
  need(original==[checkref(v)for v in files.values()],'ORIGINAL_FRAMED_READS')
  values.append({'wave':wave,'parsed':ref(out/(name+'-parsed.json')),'batch':ref(out/(name+'-batch.json')),'command':ref(command),'stdout':ref(command.with_suffix('.stdout')),'stderr':ref(command.with_suffix('.stderr')),'raw':files})
  need(time.monotonic()<end,'ORIGINAL_8_SECOND_WINDOW')
  if wave==1:time.sleep(min(.2,max(0,end-time.monotonic())))
 return {'waves':values,'outside':outside,'last_finished_host_monotonic':time.monotonic(),'window_seconds':8,'deadline_extended':False}

def verify_pair_files(value,b,o,state,after,w):
 need(value['window_seconds']==8 and value['deadline_extended']is False and len(value['waves'])==2,'TWO_COMPLETE_ORIGINAL_WAVES')
 outside=None;common_deadline=None
 roles=['windows-before','window-details','windows','activities','displays','recents','power-inventory','power','processes']
 for i,wave in enumerate(value['waves'],1):
  need(wave['wave']==i and set(wave['raw'])==set(roles),'COMPLETE_RAW_ROLES')
  chunks=[checkref(wave['raw'][k])for k in roles]
  batch=parse(checkref(wave['batch']));command=parse(checkref(wave['command']))
  need(batch['command_count']==9 and batch['input_commands']==0 and batch['deadline_extended']is False
   and batch['started_host_monotonic']<batch['finished_host_monotonic']<batch['deadline_host_monotonic'],'REAL_ORIGINAL_CENSUS_DEADLINE')
  deadline=batch['deadline_host_monotonic'];need(0<deadline-batch['started_host_monotonic']<=8 and(common_deadline is None or deadline==common_deadline),'UNCHANGED_EIGHT_SECOND_CENSUS_WINDOW');common_deadline=deadline
  need([len(x)for x in chunks]==batch['output_bytes']and[sha(x)for x in chunks]==batch['output_sha256'],'COMPLETE_FRAMED_BYTES')
  need(command['exit_code']==0 and command['automatic_retry']is False and checkref(wave['stderr'])==b'','SUCCESSFUL_CENSUS_COMMAND')
  ns=re.findall(r'hepta_release_nonce=([0-9a-f]{32})',command['argv'][-1]);need(len(ns)==1,'CENSUS_NONCE')
  need(b._decode_release_census_batch(checkref(wave['stdout']),ns[0])==chunks,'EXACT_NINE_RAW_READS')
  script=b._release_census_script(ns[0],BOOT)
  need(command['argv']==w.WIRELESS_ADB+['shell','-T',w.GUARD_PREFIX+'exec '+shlex.join(['sh','-c',script])],'EXACT_ORIGINAL_CENSUS_ARGV')
  parsed=parse(checkref(wave['parsed']))
  power=b.p.physical_power.parse_snapshot(chunks[4].decode(),chunks[7].decode())
  tasks=b.p.outer_recent.projection(chunks[5],chunks[3],BOOT,b.p.strict_main_task_ids)
  need(encoded(parsed['power'])==encoded(power)and encoded(parsed['tasks'])==encoded(tasks),'REPARSED_POWER_AND_ALL_TASKS')
  physical=replay_physical_projection(chunks,b,state)
  need(encoded(physical)==encoded(parsed['physical']),'PHYSICAL_PROJECTION_FROM_ORIGINAL_SEVEN_READS')
  b.p.require_no_escape(physical);current=validate_census(parsed,chunks[8],o,state,after)
  if not after:require_original_windows(b,chunks[1],False)
  need(current==value['outside']and(outside is None or current==outside),'OUTSIDE_WAVES_IDENTICAL');outside=current
  if after:
   for display in(1058,1059,1060):require_window_absence(b,chunks[1],display)
 return outside

def unchanged_journal(data,meta):
 need(type(data)is bytes and len(data)==10450 and sha(data)==JOURNAL_SHA,'UNCHANGED_ORIGINAL_JOURNAL_BYTES')
 st=meta['stat'];need(st['uid']==10481 and st['device']==65086 and st['inode']==452078 and st['links']==1
  and st['bytes']==10450,'UNCHANGED_ORIGINAL_JOURNAL_INODE')
def read_journal(phone,b,o,out,label,optional=False,archive=False):
 api=b.explicit_readonly_api();ctx=b.explicit_readonly_context()
 if not archive:return api.read_private(phone,api.JOURNAL,out,label,ctx,optional=optional)
 script=api.private_script(ARCHIVE,196608);phone.scripts.add(script)
 try:rc,data=phone.command(['run-as',b.PKG,'sh','-c',script],'read-emergency-archive')
 finally:phone.scripts.discard(script)
 data,meta=api.parse_private(data,196608);putnew(out/label,data);return data,{'stat':meta,'file':ref(out/label)}
def verify_process_rows(rows,historic,after=False):
 if after:need(not rows,'ORIGINAL_PROCESS_CHAIN_ABSENT');return
 expected={r['pid']:r for r in historic['original_owner_observations']}
 need({r['pid']for r in rows}==set(CHAIN),'ONLY_ORIGINAL_COMPLETE_CHAIN')
 for r in rows:
  e=expected[r['pid']]
  for key in ('present','pid','ppid','start_ticks','uids','directory_identity','argv_sha256','argv_bytes','argv_count','generation_visible','broker_class_argument'):
   need(r.get(key)==e[key],'FULL_ORIGINAL_PROCESS_IDENTITY_'+key)
  need(r['state']in 'RSDTtKWIP','ORIGINAL_PROCESS_LIVE')
def processes(phone,b,o,journal,out,label,historic,after=False):
 _,ps=phone.command(['ps','-A','-o','UID,PID,PPID,ARGS'],label+'-ps');putnew(out/(label+'-ps.txt'),ps)
 workers=b.main_worker_census(ps.decode('utf-8','strict'),phone.state,require_owned_helper=False)
 need(workers['owned_helper']is None,'BOTH_OLD_CONTROL_HELPERS_ABSENT')
 b.fixed_original_pending_workers(workers,phone)
 all_rows=o.parse_ps(ps)
 chosen=[r for r in all_rows if r['pid']in CHAIN or r['pid']in OUTER_PIDS or GEN in r['argv_text']
  or TASK in r['argv_text']or any(remote in r['argv_text']for remote in OUTER_REMOTES)]
 pids=[r['pid']for r in chosen];nonce=uuid.uuid4().hex;script=o.proc_script(pids,nonce,b.FIXED_GUARD_PREFIX)
 _,data=root_call(phone,script,label+'-proc',15);putnew(out/(label+'-proc.txt'),data)
 rows=o.parse_proc(data,pids,nonce);verify_process_rows(rows,historic,after)
 return {'ps':ref(out/(label+'-ps.txt')),'proc':ref(out/(label+'-proc.txt')),'nonce':nonce,'rows':rows}
def census_processes(raw):
 need(type(raw)is bytes and 0<len(raw)<=8*1024*1024 and raw.endswith(b'\n'),'COMPLETE_CENSUS_PS')
 lines=raw.decode('utf-8','strict').splitlines();need(lines[0].split()==['PID','ARGS'],'CENSUS_PS_HEADER')
 rows=[];seen=set()
 for line in lines[1:]:
  bits=line.split(None,1);need(len(bits)==2 and re.fullmatch('[0-9]+',bits[0]),'CENSUS_PS_ROW')
  pid=int(bits[0]);need(0<pid<=4194303 and pid not in seen,'CENSUS_DISTINCT_PID');seen.add(pid)
  rows.append({'pid':pid,'argv':bits[1]})
 need(rows and len(rows)<=65536,'CENSUS_PS_BOUND');return rows
def validate_census(x,ps,o,state,after=False):
 d={int(k):v for k,v in x['power']['displays'].items()}
 need(set(d)==({0,1}if after else{0,1,1059}),'FULL_DISPLAY_INVENTORY_AND_BOTH_OUTERS_ABSENT')
 members={int(k):v for k,v in x['power']['members'].items()};groups={int(k)for k in x['power']['groups']}
 need(members==({0:[0],1:[1]}if after else{0:[0],1:[1],2:[1059]})and groups==set(members),'COMPLETE_GROUP_INVENTORY')
 for did,unique in[(0,'local:4630947043778501779'),(1,'local:4630947043778501780')]:
  need(d[did]['type']=='INTERNAL'and d[did]['display_id']==did and d[did]['unique_id']==unique,'ORIGINAL_PHYSICAL_HARDWARE')
 if not after:need(d[1059]['type']=='VIRTUAL'and d[1059]['group_id']==2 and d[1059]['unique_id']==UNIQUE,'EXACT_RETAINED_VD1059')
 rows=census_processes(ps)
 need(not any(r['pid']in OUTER_PIDS or any(z in r['argv']for z in OUTER_REMOTES)for r in rows),'BOTH_OUTER_HELPERS_CURRENTLY_ABSENT')
 chain=[r for r in rows if r['pid']in CHAIN or GEN in r['argv']or TASK in r['argv']]
 need((not chain)if after else({r['pid']for r in chain}==set(CHAIN)),'CURRENT_ORIGINAL_PROCESS_SET')
 tables=x['tasks'];live=tables['live_tasks']
 if not after:
  need({r['task_id']for r in live.values()if r['display_id']==1059}==OWNED_IDS,'ONLY_ORIGINAL_ROOT_LEAF_ON_INNER_VD')
  rec=tables['internal'].get('3875')
  need(rec is not None and rec['full_uid']==1010383 and rec['root_task_id']==1345 and rec['last_display_id']==1059
   and rec['base_component']==rec['activity_component']==COMPONENT,'CURRENT_COMPLETE_ORIGINAL_TARGET_RECENT')
  root=live.get('1345');leaf=live.get('3875')
  need(root is not None and leaf is not None and root['dump_task_token']=='d5a3fd8'and root['user_id']==0
   and root['parent_task_id']is None and root['activities']==[],'EXACT_ORIGINAL_ROOT')
  need(leaf['dump_task_token']=='d97d2d3'and leaf['user_id']==10 and leaf['parent_task_id']==1345
   and leaf['activities']==[{'dump_activity_token':'18811812','user_id':10,'component':COMPONENT,'task_id':3875}],'EXACT_ORIGINAL_LEAF_ACTIVITY')
 outside={}
 for section in ('live_tasks','internal','visible','hidden'):
  table=tables[section];need(type(table)is dict,'FULL_TASK_TABLE');kept={}
  for key,r in table.items():
   tid=r.get('task_id');need(tid not in(1344,1346)and r.get('display_id')not in(1058,1060)
    and r.get('last_display_id')not in(1058,1060),'BOTH_CONTROL_DOMAINS_ABSENT')
   if tid in OWNED_IDS:
    need(not after and r['dump_task_token']==('d5a3fd8'if tid==1345 else'd97d2d3'),'ONLY_CURRENT_ORIGINAL_TASKS_BEFORE_SIGNAL')
    if 'display_id'in r:need(r['display_id']==1059,'OWNED_LIVE_TASK_NOT_MOVED')
    if 'last_display_id'in r:need(r['last_display_id']==1059,'OWNED_RECENT_TASK_NOT_MOVED')
    if 'user_id'in r:need(r['user_id']==(0 if tid==1345 else 10),'ORIGINAL_TASK_USER')
    if tid==3875 and 'full_uid'in r:need(r['full_uid']==1010383 and r['root_task_id']==1345 and
      r['base_component']==r['activity_component']==COMPONENT,'EXACT_CURRENT_TARGET_RECENT')
    continue
   need(r.get('display_id')!=1059 and r.get('last_display_id')!=1059,'NO_OTHER_INNER_TASK')
   names=[r.get('base_component'),r.get('activity_component')]+[a.get('component')for a in r.get('activities',[])]
   need(not(r.get('user_id')==10 and (r.get('full_uid')==1010383 or
    any(type(n)is str and n.split('/')[0]==TARGET for n in names))),'TARGET_ONLY_AT_ORIGINAL_LEAF')
   kept[key]=r
  outside[section]=kept
 groups_by_id={int(k):v for k,v in x['power']['groups'].items()}
 physical_power={}
 for did in(0,1):
  gid=d[did]['group_id'];g=groups_by_id[gid]
  physical_power[str(did)]={'display':dict(d[did]),'group_members':list(members[gid]),
   'wakefulness':g['wakefulness'],'last_user_activity':g['last_user_activity'],
   'last_user_activity_no_change_lights':g['last_user_activity_no_change_lights']}
 return {'physical':x['physical']['physical_screens'],'physical_displays':{str(k):d[k]for k in(0,1)},
  'physical_power':physical_power,'tasks':outside}
def require_original_windows(b,data,after):
 if after:
  for did in(1058,1059,1060):require_window_absence(b,data,did)
  return
 text=data.decode('utf-8','strict')
 starts=list(re.finditer(r'(?m)^  Window #([0-9]+) Window\{[^\r\n]+\}:\s*$',text))
 need(starts and[int(m.group(1))for m in starts]==list(range(len(starts)))and'  mGlobalConfiguration='in text,'FULL_CURRENT_WINDOW_STATES')
 for i,m in enumerate(starts):
  end=starts[i+1].start()if i+1<len(starts)else text.index('  mGlobalConfiguration=',m.end())
  body=text[m.end():end];ids=re.findall(r'(?m)^\s+mDisplayId=([0-9]+)(?: taskId=([0-9]+))?\s+mSession=',body)
  need(len(ids)==1 and int(ids[0][0])not in(1058,1060),'NO_EXPIRED_CONTROL_WINDOW')
  if int(ids[0][0])==1059:need(ids[0][1]=='3875'and re.search(r'\bu10 '+re.escape(TARGET)+r'/',m.group(0)),'ONLY_ORIGINAL_CALCULATOR_WINDOW')

def private_namespace(b,state,directory):
 namespace={'__name__':'exact_pending_other_domains','PKG':b.PKG,'USERS':{0:10481,10:1010481},
  'PREFERENCES':('files/model/runtime-config.json','shared_prefs/background-ui-choice-v1.xml','shared_prefs/background-auto-targets-v1.xml','shared_prefs/general-app-ui-v1.xml'),
  'hashlib':hashlib,'json':json,'pathlib':__import__('pathlib'),'re':re,'shlex':shlex,'time':time,'out':directory,
  'r':{'physical_baseline':state['physical_baseline']},'observation':b.p,'power_parser':b.p.physical_power,
  'digest':lambda p:sha(raw(p)),'original':{'main_worker_census':b.main_worker_census,'require_idle':b.require_idle,'general_json':b.general_json}}
 guard=b.read_reference(b._PRECREATE_BUSY_GUARD)
 exec(compile(guard,b._PRECREATE_BUSY_GUARD['path'],'exec'),namespace)
 return namespace

def private_command(b,namespace,label,args,required):
 need(type(required)is bool and re.fullmatch(r'pending-domain(?:-[a-z0-9]+)*',label),'FIXED_PENDING_CENSUS_LABEL')
 fixed={('pm','list','packages','-U',b.PKG),('pm','list','packages','--user','0','-U',b.PKG),
  ('pm','list','packages','--user','10','-U',b.PKG),('ps','-A','-o','UID,PID,NAME')}
 cmd=args;script=None
 if len(args)==5 and args[:4]==['run-as',b.PKG,'sh','-c']:
  need(required is False,'PRIVATE_READ');script=args[4]
 elif len(args)==7 and args[:6]==['run-as',b.PKG,'--user','10','sh','-c']:
  need(required is False,'PROFILE_PRIVATE_READ');script=shlex.join(args);cmd=['sh','-c',script]
 elif args==['sh','-c',namespace['SERVICES_COMMAND']]:
  need(required is True,'COMPLETE_SERVICE_READ');script=args[2]
 else:need(tuple(args)in fixed and required is True,'ONLY_FIXED_OTHER_DOMAIN_READ')
 return cmd,script

def evaluate_private_domains(b,namespace,expect_active,call):
 namespace['call']=call;namespace['scoped_users']('pending-domain')
 def markers(stage):
  found={}
  for user in (0,10):
   for index,path in enumerate(namespace['MARKERS']):
    data=namespace['optional_private'](user,path,'pending-domain-'+stage+'-u'+str(user)+'-m'+str(index))
    if user==0 and path=='files/explicit-readonly.active.v2.json':
     if expect_active:
      need(data is not None and (len(data),sha(data))==(10450,JOURNAL_SHA),'EXACT_EXPECTED_PENDING_BARRIER')
      found[str(user)+':'+path]={'bytes':len(data),'sha256':sha(data),'not_idle':True}
     else:
      need(data is None,'ARCHIVED_ORIGINAL_ACTIVE_MUST_BE_ABSENT')
      found[str(user)+':'+path]={'missing':True}
    else:need(data is None,'FOREIGN_ACTIVE_OR_INTERRUPTION_MARKER')
   data=namespace['optional_private'](user,'files/control-session.json','pending-domain-'+stage+'-u'+str(user)+'-control')
   if data is not None:
    # The frozen original control parser owns this separate domain. The pending
    # Calculator journal is explicitly retained above, never declared idle.
    b.require_idle({'control':b.general_json(data),'markers':{}})
  return found
 first=markers('first')
 names,_=call('pending-domain-names',['ps','-A','-o','UID,PID,NAME'])
 rows=names.splitlines();need(rows and rows[0].split()==['UID','PID','NAME'],'COMPLETE_PROCESS_NAMES_HEADER')
 for line in rows[1:]:
  fields=line.split(None,2);need(len(fields)==3 and re.fullmatch(r'[1-9][0-9]*',fields[1]),'COMPLETE_PROCESS_NAME_ROW');name=fields[2]
  need(not(name.startswith('org.trillionnium.hepta.')and(':'in name or name.endswith('probe'))),'NO_MODEL_OR_PROBE_PROCESS')
 services=namespace['additional_busy_domain_census']('pending-domain');last=markers('last')
 need(first==last,'PENDING_MARKER_BRACKET')
 return {'markers_before':first,'markers_after':last,'supplemental_services':services}

def private_domains(b,phone,state,out,label,expect_active):
 phone.lock_check();directory=out/(label+'-busy-domains');directory.mkdir(mode=0o700)
 namespace=private_namespace(b,state,directory);started=time.monotonic();end=started+60;commands=[]
 def call(label,args,required=True):
  cmd,script=private_command(b,namespace,label,args,required)
  if script is not None:phone.scripts.add(script)
  try:
   left=end-time.monotonic();need(left>0,'BOUNDED_INDEPENDENT_EMERGENCY_ADMISSION_READ')
   code,data=phone.command(cmd,label,timeout=min(20,left),allowed=(0,)if required else(0,40))
  finally:
   if script is not None:phone.scripts.discard(script)
  need(time.monotonic()<end,'INDEPENDENT_ADMISSION_READ_NOT_EXTENDED')
  path=directory/(label+'.stdout');putnew(path,data)
  commands.append(dict(command_refs(out,label),label=label,required=required,raw_copy=ref(path)))
  return data.decode('utf-8','strict').strip(),code
 parsed=evaluate_private_domains(b,namespace,expect_active,call);phone.lock_check();finished=time.monotonic()
 need(finished<end,'COMPLETE_INDEPENDENT_ADMISSION_WINDOW')
 value={'schema':SCHEMA+'.other-domains',**parsed,'users':{0:10481,10:1010481},
  'guard_source':dict(b._PRECREATE_BUSY_GUARD),'commands':commands,
  'observation_window':{'started_host_monotonic':started,'finished_host_monotonic':finished,
    'deadline_host_monotonic':end,'seconds':60,'business_lease_extended':False},
  'old_task_declared_idle':False,'business_admission_restored':False,'original_lease_extended':False}
 value['raw_files']=[ref(path)for path in sorted(directory.iterdir())if path.is_file()]
 putnew(directory/'RESULT.json',encoded(value));value['result']=ref(directory/'RESULT.json');return value

def verify_private_domain(value,expect_active,b,state,w):
 need(value.get('schema')==SCHEMA+'.other-domains'and value.get('old_task_declared_idle')is False
  and value.get('business_admission_restored')is False and value.get('original_lease_extended')is False,'EXACT_OTHER_DOMAIN_SCOPE')
 key='0:files/explicit-readonly.active.v2.json'
 expected={key:({'bytes':10450,'sha256':JOURNAL_SHA,'not_idle':True}if expect_active else{'missing':True})}
 need(value.get('markers_before')==value.get('markers_after')==expected,'SAME_TWO_USER_MARKER_BRACKET')
 original=parse(checkref(value['result']));copy_value=dict(value);copy_value.pop('result')
 need(original==copy_value,'PRIVATE_DOMAIN_SUMMARY_IS_ORIGINAL_RESULT')
 need(value['guard_source']==b._PRECREATE_BUSY_GUARD,'SAME_FROZEN_OTHER_DOMAIN_PARSER')
 window=value['observation_window'];begin=window['started_host_monotonic'];end=window['deadline_host_monotonic'];finish=window['finished_host_monotonic']
 need(all(type(t)in(int,float)and t>=0 for t in(begin,end,finish))and begin<finish<end==begin+60
  and window['seconds']==60 and window['business_lease_extended']is False,'SEPARATE_BOUNDED_MANAGEMENT_READ')
 need(type(value.get('raw_files'))is list and type(value.get('commands'))is list and value['commands'],'COMPLETE_DOMAIN_RAW_REFS')
 raw_values={};raw_refs={};directory=str(Path(value['result']['path']).parent)
 for r in value['raw_files']:
  path=r['path'];need(str(Path(path).parent)==directory and path not in raw_values,'ONE_ORIGINAL_DOMAIN_RAW_FILE')
  raw_values[path]=checkref(r);raw_refs[path]=r
 class RecordedPath:
  def __init__(self,path):self.path=path
  def __truediv__(self,name):return RecordedPath(self.path+'/'+name)
  def __str__(self):return self.path
  def read_bytes(self):need(self.path in raw_values,'ONLY_CAPTURED_PRIVATE_BYTES');return raw_values[self.path]
 namespace=private_namespace(b,state,RecordedPath(directory));cursor=0;used=[];previous=begin
 def call(label,args,required=True):
  nonlocal cursor,previous
  cmd,_=private_command(b,namespace,label,args,required)
  need(cursor<len(value['commands']),'COMPLETE_ORDERED_DOMAIN_COMMANDS')
  record=value['commands'][cursor];cursor+=1
  need(record['label']==label and record['required']is required,'ORIGINAL_DOMAIN_COMMAND_ROLE')
  command=parse(checkref(record['command']));data=checkref(record['stdout']);checkref(record['stderr'])
  expected_argv=w.WIRELESS_ADB+['shell','-T',w.GUARD_PREFIX+'exec '+shlex.join(cmd)]
  need(command['argv']==expected_argv and command['automatic_retry']is False
   and command['exit_code']in((0,)if required else(0,40)),'EXACT_ORIGINAL_DOMAIN_ARGV_AND_EXIT')
  a=command['host_started_monotonic'];z=command['host_finished_monotonic']
  need(type(a)in(int,float)and type(z)in(int,float)and previous<=a<=z<finish,'ORIGINAL_DOMAIN_ORDERED_READ_CLOCKS');previous=z
  path=directory+'/'+label+'.stdout'
  need(path in raw_values and record['raw_copy']==raw_refs[path]and data==raw_values[path]and path not in used,'ORIGINAL_PRIVATE_BYTES_MATCH_COMMAND_STDOUT')
  used.append(path);return data.decode('utf-8','strict').strip(),command['exit_code']
 parsed=evaluate_private_domains(b,namespace,expect_active,call)
 need(cursor==len(value['commands'])and set(used)==set(raw_values),'NO_OMITTED_OR_EXTRA_DOMAIN_READ')
 need(all(encoded(parsed[k])==encoded(value[k])for k in parsed),'REPLAYED_MARKERS_CONTROLS_SERVICES_MATCH')
 result_refs(value)

def stage_scripts(native):
 binary=checkref(native['binary']);need(0<len(binary)<=131072,'BOUNDED_FIXED_NATIVE_ARTIFACT')
 chunks=[base64.b64encode(binary[i:i+3072]).decode()for i in range(0,len(binary),3072)]
 prefix='set -eu; [ "$(id -u)" = 0 ] || exit 71; '
 scripts=[prefix+'umask 077; mkdir '+shlex.quote(REMOTE)+'; set -C; : > '+shlex.quote(PROGRAM)]
 scripts +=[prefix+'[ ! -L '+shlex.quote(PROGRAM)+' ] || exit 72; printf %s '+shlex.quote(c)+' | base64 -d >> '+shlex.quote(PROGRAM)for c in chunks]
 scripts +=[prefix+'[ ! -L '+shlex.quote(PROGRAM)+' ] || exit 72; chmod 700 '+shlex.quote(PROGRAM)+'; sha256sum '+shlex.quote(PROGRAM)]
 need(all(len(x.encode())<8192 for x in scripts),'SHORT_STAGE_COMMANDS_WITH_ORIGINAL_32768_LIMIT')
 return scripts
def stage_native(phone,native,out):
 rows=[]
 for i,script in enumerate(stage_scripts(native)):
  label='stage-native-'+str(i);_,data=root_call(phone,script,label,20)
  if i==len(stage_scripts(native))-1:need(data==(native['binary']['sha256']+'  '+PROGRAM+'\n').encode(),'STAGED_NATIVE_SHA')
  else:need(data==b'','STAGE_NO_EXTRA_OUTPUT')
  rows.append(command_refs(out,label))
 return {'commands':rows,'native_binary':native['binary'],'short_individual_commands':True,'original_census_limit_changed':False}
def verify_stage(value,w,native):
 scripts=stage_scripts(native);need(value.get('native_binary')==native['binary']and len(value['commands'])==len(scripts),'EXACT_STAGE_CHAIN')
 for i,(record,script)in enumerate(zip(value['commands'],scripts)):
  c=parse(checkref(record['command']))
  expected=w.WIRELESS_ADB+['shell','-T',w.GUARD_PREFIX+'exec '+shlex.join(['run-as','org.trillionnium.hepta.local','su','-c',script])]
  need(c['argv']==expected and c['exit_code']==0 and c['automatic_retry']is False and checkref(record['stderr'])==b'','ACTUAL_SHORT_STAGE_ARGV')
  target=(native['binary']['sha256']+'  '+PROGRAM+'\n').encode()if i==len(scripts)-1 else b''
  need(checkref(record['stdout'])==target,'ACTUAL_STAGE_STDOUT')
def getter_stage_scripts(getter,wm):
 need(wm.DEX=='/data/local/tmp/hepta-vd1059-remove-mode-r1/probe.dex','ONLY_FIXED_GETTER_STAGE_PATH')
 binary=checkref(getter['artifact']);need(0<len(binary)<=131072,'BOUNDED_FIXED_GETTER_DEX')
 directory=str(Path(wm.DEX).parent);chunks=[base64.b64encode(binary[i:i+3072]).decode()for i in range(0,len(binary),3072)]
 prefix='set -eu; [ "$(id -u)" = 0 ] || exit 71; '
 scripts=[prefix+'umask 077; mkdir '+shlex.quote(directory)+'; set -C; : > '+shlex.quote(wm.DEX)]
 scripts +=[prefix+'[ ! -L '+shlex.quote(wm.DEX)+' ] || exit 72; printf %s '+shlex.quote(c)+' | base64 -d >> '+shlex.quote(wm.DEX)for c in chunks]
 scripts +=[prefix+'[ ! -L '+shlex.quote(wm.DEX)+' ] || exit 72; chmod 600 '+shlex.quote(wm.DEX)+'; sha256sum '+shlex.quote(wm.DEX)]
 need(all(len(x.encode())<8192 for x in scripts),'SHORT_GETTER_STAGE_WITH_UNCHANGED_NOTIFICATION_LIMIT')
 return scripts

def stage_getter(phone,getter,wm,out):
 scripts=getter_stage_scripts(getter,wm);rows=[]
 for i,script in enumerate(scripts):
  label='stage-getter-'+str(i);_,data=root_call(phone,script,label,20)
  expected=(getter['artifact']['sha256']+'  '+wm.DEX+'\n').encode()if i==len(scripts)-1 else b''
  need(data==expected,'STAGED_GETTER_EXACT_SHA_AND_OUTPUT');rows.append(command_refs(out,label))
 return {'commands':rows,'getter_artifact':getter['artifact'],'short_individual_commands':True,
  'original_census_limit_changed':False,'getter_executed':False}

def verify_getter_stage(value,w,getter,wm):
 scripts=getter_stage_scripts(getter,wm)
 need(value.get('getter_artifact')==getter['artifact']and len(value['commands'])==len(scripts)
  and value.get('getter_executed')is False,'EXACT_GETTER_STAGE_CHAIN')
 for i,(record,script)in enumerate(zip(value['commands'],scripts)):
  c=parse(checkref(record['command']))
  expected=w.WIRELESS_ADB+['shell','-T',w.GUARD_PREFIX+'exec '+shlex.join(['run-as','org.trillionnium.hepta.local','su','-c',script])]
  need(c['argv']==expected and c['exit_code']==0 and c['automatic_retry']is False and checkref(record['stderr'])==b'','ACTUAL_SHORT_GETTER_STAGE_ARGV')
  target=(getter['artifact']['sha256']+'  '+wm.DEX+'\n').encode()if i==len(scripts)-1 else b''
  need(checkref(record['stdout'])==target,'ACTUAL_GETTER_STAGE_STDOUT')

def read_mode(phone,w,wm,getter,clock,out):
 deadline=clock['elapsed_ms']+4000;script=wm.getter_script(getter['artifact']['sha256'],deadline)
 _,data=root_call(phone,script,'effective-wm-mode',5)
 putnew(out/'effective-wm-receipt.json',data)
 record=command_refs(out,'effective-wm-mode');record['receipt']=ref(out/'effective-wm-receipt.json')
 wm.verify_command(record,checkref,w.WIRELESS_ADB,w.GUARD_PREFIX,getter['artifact'],clock['elapsed_ms'],deadline)
 return record
def validate_native(v,nonce,deadline):
 need(v.get('schema')=='hepta.calculator032.retained-owner-native.v1'and v.get('passed')is True and v.get('phase')==1
  and v.get('nonce')==nonce and v.get('pid')==16344 and v.get('start_ticks')==95352323,'NATIVE_EXACT_RECEIPT')
 need(v.get('signal_attempted')is True and v.get('pidfd_used')is True and v.get('pidfd_exit_observed')is True
  and v.get('numeric_pid_signal')is False and v.get('group_signal')is False and v.get('wrapper_signals')==0
  and v.get('cleanup_known')is False,'NATIVE_HELD_PIDFD_ONLY')
 need(v.get('signal_errno')in(0,3)and v.get('signal_delivered')is(v['signal_errno']==0),'NATIVE_DELIVERY_NOT_RELEASE')
 a,z=v.get('started_elapsed_ms'),v.get('finished_elapsed_ms')
 need(type(a)is int and type(z)is int and 953613197<a<=z<deadline==v.get('deadline_elapsed_ms')and deadline-a<=5000,'NATIVE_ABSOLUTE_BUDGET')
def verify_process_evidence(value,o,historic,after):
 rows=o.parse_ps(checkref(value['ps']))
 chosen=[r for r in rows if r['pid']in CHAIN or r['pid']in OUTER_PIDS or GEN in r['argv_text']
  or TASK in r['argv_text']or any(remote in r['argv_text']for remote in OUTER_REMOTES)]
 actual=o.parse_proc(checkref(value['proc']),[r['pid']for r in chosen],value['nonce'])
 need(actual==value['rows'],'PROC_SUMMARY_EQUALS_ORIGINAL_FIELDS');verify_process_rows(actual,historic,after)
def verify_scope(value):
 need(value.get('task_id')==TASK and value.get('generation')==GEN and value.get('once_id')==ONCE
  and value.get('hardware_serial')==SERIAL and value.get('phone_boot')==BOOT and value.get('apk_sha256')==APK
  and value.get('old_owner_pid')==16344 and value.get('old_owner_start_ticks')==95352323
  and value.get('inner_display_id')==1059,'EXACT_ORIGINAL_SCOPE')
 for key in('UI_inputs','cleanup_requests_dispatched','wrapper_signals'):need(type(value.get(key))is int and value[key]==0,'NO_ACTION_'+key)
 for key in('session_state_written','old_failures_rewritten','npu_latch_touched','business_goal_verified','automatic_retry'):
  need(value.get(key)is False,'NO_BORROWED_AUTHORITY_'+key)
def verify_signal_evidence(value,w,o,b,state,native,getter,wm,historic):
 verify_scope(value)
 verify_private_domain(value['other_domains_before'],True,b,state,w);verify_private_domain(value['other_domains_after'],True,b,state,w)
 need(value.get('schema')==SCHEMA+'.signal'and value.get('passed')is True and value.get('resources_released')is True
  and value.get('cleanup_known')is False and value.get('journal_retired')is False,'SIGNAL_AND_RESOURCE_PROOF_ONLY')
 need(value['source']==ref(Path(__file__))and value['native_build']==ref(NATIVE_ROOT/'NATIVE-BUILD.json')
  and value['getter_build']==ref(GETTER_BUILD),'SAME_FROZEN_EXECUTOR_BUILDS')
 verify_stage(value['stage'],w,native)
 verify_getter_stage(value['getter_stage'],w,getter,wm)
 wm.verify_command(value['effective_mode'],checkref,w.WIRELESS_ADB,w.GUARD_PREFIX,getter['artifact'],
  value['dispatch_clock']['elapsed_ms'],value['dispatch_clock']['elapsed_ms']+4000)
 need(value['emergency_deadline_ms']==value['dispatch_clock']['elapsed_ms']+5000
  and value['final_census_age_seconds']>=0 and value['final_census_age_seconds']<=1.5,'ORIGINAL_FINAL_CENSUS_1500MS')
 validate_native(value['native'],value['signal_nonce'],value['emergency_deadline_ms'])
 need(value['native']==parse(checkref(value['native_receipt'])),'NATIVE_RECEIPT_IS_ACTUAL_STDOUT')
 verify_native_command(value,native,w)
 verify_process_evidence(value['before_processes'],o,historic,False)
 verify_process_evidence(value['after_processes'],o,historic,True)
 verify_pair_files(value['before'],b,o,state,False,w);verify_pair_files(value['after'],b,o,state,True,w)
 need(value['before']['outside']==value['after']['outside'],'EXACT_UNRELATED_RESOURCE_PRESERVATION')
 unchanged_journal(checkref(value['active_before']['file']),value['active_before'])
 unchanged_journal(checkref(value['active_after']['file']),value['active_after'])
 need(value['installed_before']==value['installed_after']and value['installed_before']['apk_sha256']==APK,'SAME_INSTALLED032')
 result_refs(value)

def run(mode):
 need(ROOT==CANONICAL and ROOT.resolve()==ROOT,'CANONICAL_FIXED_OPERATION')
 w,o,b,state,journal,native,getter,wm,historic=load()
 prior=None
 if mode=='archive':
  prior=parse(raw(ROOT/'SIGNAL-RESULT.json'));verify_signal_evidence(prior,w,o,b,state,native,getter,wm,historic)
 out=ROOT/(mode+'-'+str(time.time_ns()));out.mkdir(mode=0o700)
 intent={'schema':SCHEMA+'.'+mode+'.intent','source':ref(Path(__file__)),'task_id':TASK,'generation':GEN,'once_id':ONCE,
  'native_build':ref(NATIVE_ROOT/'NATIVE-BUILD.json'),'getter_build':ref(GETTER_BUILD),'output':str(out),'automatic_retry':False,
  'original_state':ref(o.SESSION/'STATE.json'),'original_failed_retained_cleanup':ref(FAILED/'cleanup-attempt.json')}
 putnew(ROOT/(mode.upper()+'-INTENT.json'),encoded(intent))
 result={'schema':SCHEMA+'.'+mode,'passed':False,'resources_released':False,'cleanup_known':False,'journal_retired':False,
  'task_id':TASK,'generation':GEN,'once_id':ONCE,'hardware_serial':SERIAL,'phone_boot':BOOT,'apk_sha256':APK,
  'old_owner_pid':16344,'old_owner_start_ticks':95352323,'inner_display_id':1059,
  'UI_inputs':0,'cleanup_requests_dispatched':0,'wrapper_signals':0,'session_state_written':False,
  'old_failures_rewritten':False,'npu_latch_touched':False,'business_goal_verified':False,'automatic_retry':False,
  'source':ref(Path(__file__)),'native_build':ref(NATIVE_ROOT/'NATIVE-BUILD.json'),'getter_build':ref(GETTER_BUILD),
  'intent':ref(ROOT/(mode.upper()+'-INTENT.json')),'original_failed_retained_cleanup':ref(FAILED/'cleanup-attempt.json')}
 fd=None;locked=False
 try:
  a=b.LOCK.lstat();need(stat.S_ISREG(a.st_mode)and a.st_nlink==1 and a.st_uid==a.st_gid==1000 and stat.S_IMODE(a.st_mode)==0o600,'ORIGINAL_LOCK')
  fd=os.open(b.LOCK,os.O_RDWR|os.O_NOFOLLOW);end=time.monotonic()+b.OPERATION_LOCK_WAIT_SECONDS
  result['operation_lock_wait']={};b.acquire_operation_lock(fd,a,end,result['operation_lock_wait']);locked=True
  b.operation_lock_identity(fd,a)
  exact(o.SESSION/'STATE.json',o.STATE_PIN)
  original_phone=b.Phone
  class FixedEmergencyPhone(original_phone):
   def allow(self,cmd):
    need(cmd and cmd[0]in('getprop','cat','head','dumpsys','ps','sha256sum','pm','cmd','sh','run-as'),'NO_UI_OR_NEW_APP')
    return super().allow(cmd)
  phone=FixedEmergencyPhone(out,fd,copy.deepcopy(state))
  phone.original_signal_finished=mode=='archive'
  result['installed_before']=phone.installed();need(result['installed_before']['apk_sha256']==APK,'EXACT032_INSTALLED')
  data,meta=read_journal(phone,b,o,out,'active-before.json');unchanged_journal(data,meta);result['active_before']=meta
  if mode=='signal':
   result['getter_stage_attempted']=True;result['getter_stage']=stage_getter(phone,getter,wm,out)
   result['stage_attempted']=True;result['stage']=stage_native(phone,native,out)
  else:result['signal_result']=ref(ROOT/'SIGNAL-RESULT.json')
  result['other_domains_before']=private_domains(b,phone,state,out,'before',True)
  result['before_processes']=processes(phone,b,o,journal,out,'before',historic,mode=='archive')
  result['before']=pairs(phone,b,o,state,out,'before',mode=='archive',None if prior is None else prior['after']['outside'])
  api=b.explicit_readonly_api();ctx=b.explicit_readonly_context()
  clock=api.device_clock(phone,out,'dispatch-clock',ctx)
  need(clock['boot_count']==86 and clock['elapsed_ms']>953613197,'SAME_BOOT_EXPIRED_ORIGINAL_LEASE')
  result['dispatch_clock']=clock
  if mode=='signal':result['effective_mode']=read_mode(phone,w,wm,getter,clock,out)
  age=time.monotonic()-result['before']['last_finished_host_monotonic']
  need(0<=age<=1.5,'FINAL_COMPLETE_CENSUS_1500MS')
  result['final_census_age_seconds']=age
  nonce=uuid.uuid4().hex;deadline=clock['elapsed_ms']+5000;result['emergency_deadline_ms']=deadline
  if mode=='signal':
   result['signal_nonce']=nonce;result['signal_dispatch_attempted']=True
   _,data=native_call(phone,native,'--signal-original-broker-once',nonce,deadline)
   putnew(out/'native-signal.json',data);v=parse(data);validate_native(v,nonce,deadline)
   result.update(native=v,native_receipt=ref(out/'native-signal.json'),native_command=command_refs(out,'fixed-original-owner-signal'))
   phone.original_signal_finished=True
  else:
   envelope={'schema':SCHEMA+'.archive-admission','task_id':TASK,'generation':GEN,'once_id':ONCE,
    'original_journal_sha256':JOURNAL_SHA,'signal_result':ref(ROOT/'SIGNAL-RESULT.json'),
    'current_absence':result['before'],'current_processes':result['before_processes'],
    'active_before':result['active_before'],'archive_nonce':nonce,'emergency_deadline_ms':deadline,'old_failures_rewritten':False}
   putnew(out/'ARCHIVE-ADMISSION.json',encoded(envelope));result['archive_admission']=ref(out/'ARCHIVE-ADMISSION.json')
   result['archive_nonce']=nonce;result['archive_dispatch_attempted']=True
   _,data=native_call(phone,native,'--archive-original-journal-once',nonce,deadline,result['archive_admission']['sha256'])
   putnew(out/'native-archive.json',data);v=parse(data)
   require_archive_receipt(v,nonce,result['archive_admission']['sha256'])
   result.update(native_archive=v,native_receipt=ref(out/'native-archive.json'),native_command=command_refs(out,'fixed-original-owner-archive'))
  result['after_processes']=processes(phone,b,o,journal,out,'after',historic,True)
  result['after']=pairs(phone,b,o,state,out,'after',True,result['before']['outside'])
  result['other_domains_after']=private_domains(b,phone,state,out,'after',mode!='archive')
  result['clock_after']=api.device_clock(phone,out,'after-clock',ctx);need(result['clock_after']['boot_count']==86,'SAME_BOOT_AFTER')
  data,meta=read_journal(phone,b,o,out,'active-after.json',optional=mode=='archive');result['active_after']=meta
  if mode=='signal':unchanged_journal(data,meta)
  else:
   need(data is None and meta.get('missing')is True and meta.get('exit_code')==40,'ACTIVE_ABSENT_AFTER_ARCHIVE')
   data,meta=read_journal(phone,b,o,out,'archived-original.json',archive=True)
   unchanged_journal(data,meta);result['archived_original']=meta
  result['installed_after']=phone.installed();need(result['installed_before']==result['installed_after'],'INSTALLED_PRODUCT_UNCHANGED')
  exact(o.SESSION/'STATE.json',o.STATE_PIN)
  result.update(passed=True,resources_released=True)
  if mode=='archive':result.update(cleanup_known=True,journal_retired=True)
 except BaseException as exc:result.update(error=type(exc).__name__+': '+str(exc),traceback=traceback.format_exc())
 finally:
  if fd is not None:
   if locked:fcntl.flock(fd,fcntl.LOCK_UN)
   os.close(fd)
  putnew(out/'RESULT.json',encoded(result));putnew(ROOT/(mode.upper()+'-RESULT.json'),encoded(result))
 print(json.dumps({'schema':SCHEMA+'.output','passed':result['passed'],'cleanup_known':result['cleanup_known'],'mode':mode,
  'result':ref(out/'RESULT.json'),'fixed_result':ref(ROOT/(mode.upper()+'-RESULT.json')),'error':result.get('error')},ensure_ascii=False))
 return 0 if result['passed']else 1
def require_archive_receipt(v,nonce,proof):
 need(v.get('schema')=='hepta.calculator032.retained-owner-native.v1'and v.get('passed')is True and v.get('phase')==2
  and v.get('nonce')==nonce and v.get('host_release_proof_sha256')==proof and v.get('original_journal_sha256')==JOURNAL_SHA,
  'EXACT_ARCHIVE_RECEIPT')
 for key in('atomic_archive','original_inode_preserved','active_absent'):need(v.get(key)is True,'ARCHIVE_'+key)
 for key in('cleanup_known','old_failures_rewritten','npu_latch_touched'):need(v.get(key)is False,'ARCHIVE_NO_AUTHORITY_'+key)
def verify_emergency_recovery032(reference):
 """Pure original-file verifier. Never creates a phone object or sends commands."""
 need(Path(reference['path'])==CANONICAL/'ARCHIVE-RESULT.json','ONLY_THIS_FINAL_ARCHIVE')
 w,o,b,state,journal,native,getter,wm,historic=load()
 value=parse(checkref(reference));verify_scope(value)
 verify_private_domain(value['other_domains_before'],True,b,state,w);verify_private_domain(value['other_domains_after'],False,b,state,w)
 need(value.get('schema')==SCHEMA+'.archive'and value.get('passed')is True and value.get('cleanup_known')is True
  and value.get('journal_retired')is True and value.get('resources_released')is True,'COMPLETE_ACTUAL_EMERGENCY')
 prior=parse(checkref(value['signal_result']));verify_signal_evidence(prior,w,o,b,state,native,getter,wm,historic)
 need(value['source']==prior['source']and value['native_build']==prior['native_build']and value['getter_build']==prior['getter_build'],'SAME_FIXED_EXECUTOR')
 verify_native_command(value,native,w,archive=True)
 verify_process_evidence(value['before_processes'],o,historic,True);verify_process_evidence(value['after_processes'],o,historic,True)
 verify_pair_files(value['before'],b,o,state,True,w);verify_pair_files(value['after'],b,o,state,True,w)
 need(value['before']['outside']==value['after']['outside']==prior['after']['outside'],'ALL_OUTSIDE_RESOURCES_PRESERVED')
 need(value['installed_before']==value['installed_after']==prior['installed_after'],'SAME_INSTALLED032')
 need(value['native_archive']==parse(checkref(value['native_receipt'])),'ACTUAL_ARCHIVE_STDOUT')
 require_archive_receipt(value['native_archive'],value['archive_nonce'],value['archive_admission']['sha256'])
 admission=parse(checkref(value['archive_admission']))
 need(admission['signal_result']==value['signal_result']and admission['current_absence']==value['before']
  and admission['current_processes']==value['before_processes']and admission['active_before']==value['active_before'],'ACTUAL_ARCHIVE_ADMISSION')
 unchanged_journal(checkref(value['active_before']['file']),value['active_before'])
 need(value['active_after'].get('missing')is True and value['active_after'].get('exit_code')==40,'CURRENT_ACTIVE_ABSENT')
 unchanged_journal(checkref(value['archived_original']['file']),value['archived_original'])
 count=result_refs(value)
 return {'schema':SCHEMA,'passed':True,'hardware_serial':SERIAL,'phone_boot':BOOT,'version_code':568766032,'apk_sha256':APK,
  'task_id':TASK,'generation':GEN,'once_id':ONCE,'old_owner_pid':16344,'old_owner_start_ticks':95352323,
  'inner_display_id':1059,'owned_root_task_id':1345,'owned_leaf_task_id':3875,
  'resources_released':True,'journal_retired':True,'cleanup_known':True,'ordinary_original_cleanup_succeeded':False,
  'old_failures_preserved':True,'npu_latch_touched':False,'business_goal_verified':False,'physical_inputs':0,
  'final_result':reference,'verified_file_references':count}
def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('mode',choices=['check-evidence','signal-original-once','archive-original-once','verify-proof']);args=p.parse_args()
 if args.mode=='check-evidence':
  load();print(json.dumps({'schema':SCHEMA+'.host-evidence','passed':True,'phone_calls':0,'actual_emergency_completed':False}));return 0
 if args.mode=='verify-proof':
  print(json.dumps(verify_emergency_recovery032(ref(ROOT/'ARCHIVE-RESULT.json')),ensure_ascii=False));return 0
 return run('signal'if args.mode=='signal-original-once'else'archive')
if __name__=='__main__':raise SystemExit(main())
