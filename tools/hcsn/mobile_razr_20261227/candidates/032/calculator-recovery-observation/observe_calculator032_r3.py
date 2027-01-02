#!/usr/bin/env python3
"""One observation of the original Calculator032 owner. No recovery or input authority."""
import argparse,base64,fcntl,hashlib,json,os,re,stat,sys,time,traceback,types,uuid
from pathlib import Path
ROOT=Path(__file__).resolve().parent
CANONICAL=Path('/home/qq/hepta-razr-d1b5e200-controller032-readonly-r1/calculator-recovery-preflight-r3')
ENTRY=CANONICAL.parent/'source-r2/readonly_controller032.py'
SESSION=CANONICAL.parent/'source-r2/sessions/readonly032-calculator-r1'
ANCHOR=SESSION/'entry-1798858690369040363-capture/after-capture-explicit-readonly'
FAILED=CANONICAL.parent/'operator-recovery-pilot-r1'
TASK='d67be830b9f74c21b53f85d96575b074'
GEN='a267aa8b-6379-4a5f-a24a-a63fdb6e71cd'
BOOT='bb5a93d4-42c9-4b5c-98fa-b56646967ade'
SERIAL='ZY22LS7WZT'
ENTRY_PIN=(48547,'ca580fd76e7dbb996833292fb8793bb24a8ce35febc64ea08e7371dda612e61f')
STATE_PIN=(34263,'ec3440f26973b95af93bebc7b364c4e3e34518b511ff3805f87047bad264d1d5')
JOURNAL_PIN=(10450,'04c6347fbd4125260fb81a18b3aca5f615bf63263025608d8734ab44f7c9644b')
TERMINAL_PIN=(732,'836185a75618d65b986059b8806beef6e6827f8b661a8b6385649b5428acae8f')
PILOT_PIN=(1415,'b5f5765eb14f7c00eae8f9e5e935e44cf802289bf191d2b0ddbcd93be8d29958')
CAPTURE_PIN=(1500,'520a70fdf68e3b2207ef766c4de4df034d6e971d7b4c0c20082e8fc9318f38e9')
ROLES=('windows-before','window-details','windows','activities','displays','recents','power-inventory','power','processes')
FIELDS=('stat-before','cmdline-before','status-before','wchan','status-after','cmdline-after','stat-after')
SCHEMA='hepta.calculator032.original-task-readonly-preflight-continuation.v1'
PARENT=CANONICAL.parent/'calculator-recovery-preflight-r1'
PARENT_RESULT=PARENT/'observation-1798859873275475837/RESULT.json'
PARENT_PIN=(4661,'cb324c467cca54e600eebf68a0aa0e5ac47e7bfc0d75f0f67b693b5664d6bc1f')
PARENT_INTENT_PIN=(1410,'322c98fcecdda0eb80e1d2828d93d2eb732f54c6fc3ae9cd33f0a803bbb82763')
def need(v,s):
 if not v:raise RuntimeError('CALCULATOR032_PREFLIGHT: '+s)
def sha(b):return hashlib.sha256(b).hexdigest()
def pin(b):return len(b),sha(b)
def raw(path,expected=None,maximum=24*1024*1024):
 p=Path(path);a=p.lstat()
 need(p.is_absolute() and p.resolve()==p and stat.S_ISREG(a.st_mode) and a.st_nlink==1 and a.st_size<=maximum,'REGULAR_BOUNDED_FILE')
 b=p.read_bytes();z=p.lstat()
 need((a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)==(z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns,z.st_ctime_ns),'UNCHANGED_FILE')
 need(expected is None or pin(b)==expected,'EXACT_FILE_PIN');return b
def parse(b):
 def pairs(rows):
  d={}
  for k,v in rows:need(k not in d,'DUPLICATE_JSON');d[k]=v
  return d
 value=json.loads(b,object_pairs_hook=pairs,parse_constant=lambda x:need(False,'NONFINITE_JSON'))
 need(type(value)is dict,'JSON_OBJECT');return value
def encode(v):return (json.dumps(v,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
def put(path,data):
 fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 with os.fdopen(fd,'wb')as f:f.write(data);f.flush();os.fsync(f.fileno())
 fd=os.open(Path(path).parent,os.O_RDONLY|os.O_DIRECTORY)
 try:os.fsync(fd)
 finally:os.close(fd)
def ref(path):
 b=raw(path);return {'path':str(path),'bytes':len(b),'sha256':sha(b)}
def prepare():
 need(ROOT==CANONICAL,'CANONICAL_SOURCE_DOMAIN')
 raw(PARENT/'observe_calculator032_r2.py',(15157,'c178e0a26030702095711908cc3b844d0e2fe5f116c228fb343cfb88cfd8dbb4'))
 previous=parse(raw(PARENT_RESULT,PARENT_PIN));old_intent=parse(raw(PARENT/'OBSERVATION-INTENT.json',PARENT_INTENT_PIN))
 need(previous.get('error')=='RuntimeError: deadline is not this original fresh helper creation'
  and previous.get('waves')==[] and previous.get('observation_complete')is False
  and previous.get('task_id')==TASK and previous.get('generation')==GEN
  and previous.get('clock_before',{}).get('boot_count')==86
  and all(previous.get(k)==0 for k in ('device_mutations','ui_inputs','recovery_requests','signals'))
  and old_intent.get('out')==str(PARENT_RESULT.parent),'EXACT_PRE_CENSUS_R2_FAILURE')
 content=raw(ENTRY,ENTRY_PIN);m=types.ModuleType('frozen_readonly032_preflight');m.__file__=str(ENTRY)
 exec(compile(content,str(ENTRY),'exec'),m.__dict__)
 policy=m.read_policy();b=m.load_base(policy,ENTRY_PIN[1]);b.htp316_require_build();b.load_protocol()
 state=parse(raw(SESSION/'STATE.json',STATE_PIN));b.readonly_check(state)
 journal=parse(raw(ANCHOR/'active-before.json',JOURNAL_PIN))
 terminal=parse(raw(ANCHOR/'RESULT.json',TERMINAL_PIN))
 failed=parse(raw(FAILED/'RESULT.json',PILOT_PIN));capture=parse(raw(FAILED/'01-fresh-recovery-capture.stdout',CAPTURE_PIN))
 intent=state['explicit_readonly_attempt'];bound=intent['bound']
 need(state['phone_boot']==BOOT and state['hardware_serial']==SERIAL and state['version_code']==568766032,'ORIGINAL_PRODUCT_BOOT')
 need(state['host_started_monotonic']==65940.91998988 and state['display_id']==1058 and state['task']['task_id']==1344,'ORIGINAL_OUTER')
 need(state.get('released')is False and not state.get('readonly_controls'),'NO_PRIOR_RECOVERY_OR_RELEASE')
 need(intent['once_id']=='24409aac7e32bf053600e2f3b9d66246fbda6eaaee865c3ec1ef3c25273955fb' and intent['dispatch_attempted']is True,'ORIGINAL_OPEN_ONCE')
 need(bound['task_id']==TASK and bound['generation']==GEN and bound['display_id']==1059,'ORIGINAL_INNER')
 need(journal['task_id']==TASK and journal['generation']==GEN and journal['boot_count']==86 and journal['display_id']==1059
  and journal['created_elapsed_ms']==953523197 and journal['expires_elapsed_ms']==953613197
  and journal['state']=='CLEANUP_UNKNOWN' and journal['launch_attempted']is True,'ORIGINAL_PENDING_JOURNAL')
 need(terminal['task_id']==TASK and terminal['generation']==GEN and terminal['cleanup_known']is False,'ORIGINAL_FAILED_TERMINAL')
 need(failed['stage']=='before_fresh_capture' and failed['passed']is False
  and capture['command']=='capture' and capture['passed']is False and capture['operation_lock_acquired']is False
  and capture['operation_lock_wait']=={} and capture['error']=='RuntimeError: bounded operation lock wait expired','FAILED_PILOT_BEFORE_PHONE')
 return m,b,state,journal
def parse_ps(data):
 need(0<len(data)<=8*1024*1024 and data.endswith(b'\n'),'COMPLETE_PROCESS_LIST')
 lines=data.decode('utf-8','strict').splitlines();need(lines and lines[0].split()==['UID','PID','PPID','ARGS'],'PS_HEADER')
 rows=[];seen=set()
 for line in lines[1:]:
  v=line.split(None,3);need(len(v)==4 and all(re.fullmatch('[0-9]+',x)for x in v[:3]),'COMPLETE_PS_ROW')
  uid,pid,ppid=map(int,v[:3]);need(0<pid<=4194303 and pid not in seen,'DISTINCT_PS_PID');seen.add(pid)
  rows.append({'uid':uid,'pid':pid,'ppid':ppid,'argv_text':v[3]})
 need(0<len(rows)<=65536,'BOUNDED_PS_ROWS');return rows
def proc_script(pids,nonce,guard):
 need(re.fullmatch('[0-9a-f]{32}',nonce) and len(pids)<=16 and len(set(pids))==len(pids)
  and all(type(p)is int and 0<p<=4194303 for p in pids),'BOUNDED_OBSERVED_PIDS')
 s=[guard+'true', 'printf "P032:'+nonce+':begin\\n"']
 for p in pids:
  path='/proc/'+str(p)
  s+=['if [ ! -d '+path+' ]; then printf "PID:'+str(p)+':absent\\n"; else',
      'printf "PID:'+str(p)+':present\\n"', 'stat -c "META-B:%d:%i:%u:%g" '+path+' || exit 91']
  for name in FIELDS:
   s+=['printf "FIELD:'+name+':begin\\n"', 'base64 '+path+'/'+name.split('-')[0]+' || exit 92',
       'printf "\\nFIELD:'+name+':end\\n"']
  s+=['stat -c "META-A:%d:%i:%u:%g" '+path+' || exit 93','fi']
 s+=[guard+'true','printf "P032:'+nonce+':complete\\n"']
 return '; '.join(s).replace('else;','else ').replace('fi;','fi;')
def stat_fields(data):
 text=data.decode('utf-8','strict').strip();left,sep,right=text.rpartition(') ')
 need(sep and re.match(r'^[0-9]+ \(',left),'PROC_STAT_FORM')
 words=right.split();need(len(words)>=20,'PROC_STAT_FIELDS')
 return {'pid':int(left.split(' ',1)[0]),'ppid':int(words[1]),'state':words[0],'start_ticks':int(words[19])}
def parse_proc(data,pids,nonce):
 need(len(data)<=12*1024*1024 and data.endswith(b'\n'),'COMPLETE_PROC_FRAME')
 lines=data.decode('ascii','strict').splitlines();i=0
 def take():
  nonlocal i
  need(i<len(lines),'TRUNCATED_PROC_FRAME');v=lines[i];i+=1;return v
 need(take()=='P032:'+nonce+':begin','PROC_BEGIN');answer=[]
 for pid in pids:
  tag=take()
  if tag=='PID:'+str(pid)+':absent':answer.append({'pid':pid,'present':False});continue
  need(tag=='PID:'+str(pid)+':present','PROC_ORDER');before=take()
  need(re.fullmatch(r'META-B:[0-9]+:[0-9]+:[0-9]+:[0-9]+',before),'PROC_DIRECTORY')
  fields={}
  for name in FIELDS:
   need(take()=='FIELD:'+name+':begin','PROC_FIELD_BEGIN');parts=[]
   while True:
    line=take()
    if line=='FIELD:'+name+':end':break
    need(re.fullmatch('[A-Za-z0-9+/=]*',line),'PROC_BASE64');parts.append(line)
   value=base64.b64decode(''.join(parts),validate=True)
   need(len(value)<= (2*1024*1024 if name.startswith('cmdline')else 65536),'BOUNDED_PROC_FIELD');fields[name]=value
  need(take()=='META-A:'+before[7:],'STABLE_PROC_DIRECTORY')
  a=stat_fields(fields['stat-before']);z=stat_fields(fields['stat-after'])
  need(all(a[k]==z[k]for k in ('pid','ppid','start_ticks'))and a['pid']==pid,'PROC_SAME_GENERATION')
  need(fields['cmdline-before']==fields['cmdline-after'] and fields['cmdline-before'].endswith(b'\0'),'PROC_SAME_COMPLETE_ARGV')
  u=[]
  for name in ('status-before','status-after'):
   found=re.findall(rb'^Uid:[ \t]+([0-9]+)[ \t]+([0-9]+)[ \t]+([0-9]+)[ \t]+([0-9]+)[ \t]*$',fields[name],re.M)
   need(len(found)==1,'FOUR_UID_FIELDS');u.append([int(x)for x in found[0]])
  need(u[0]==u[1],'PROC_STABLE_UIDS')
  argv=fields['cmdline-before'].split(b'\0')[:-1]
  answer.append(dict(a,present=True,uids=u[0],directory_identity=before[7:],argv_sha256=sha(fields['cmdline-before']),
   argv_bytes=len(fields['cmdline-before']),argv_count=len(argv),generation_visible=GEN.encode()in fields['cmdline-before'],
   task_visible=TASK.encode()in fields['cmdline-before'],broker_class_argument=b'org.trillionnium.hepta.background.BackgroundDisplayBroker'in argv,
   wchan=fields['wchan'].decode('ascii','strict').strip(),field_pins={k:{'bytes':len(v),'sha256':sha(v)}for k,v in fields.items()}))
 need(take()=='P032:'+nonce+':complete' and i==len(lines),'PROC_END_NO_EXTRA');return answer
def processes(m,b,phone,state,out,label):
 code,data=phone.command(['ps','-A','-o','UID,PID,PPID,ARGS'],label+'-ps')
 need(code==0,'PS_SUCCESS');put(out/(label+'-ps.txt'),data);rows=parse_ps(data)
 chosen=[r for r in rows if GEN in r['argv_text'] or TASK in r['argv_text'] or state['remote']in r['argv_text']or r['pid']==state['pid']]
 need(len(chosen)<=16,'BOUNDED_ORIGINAL_PROCESS_CHAIN')
 pids=[r['pid']for r in chosen];nonce=uuid.uuid4().hex;script=proc_script(pids,nonce,m.GUARD_PREFIX)
 phone.scripts.add(script)
 try:code,proc=phone.command(['run-as',b.PKG,'su','-c',script],label+'-proc',timeout=20)
 finally:phone.scripts.discard(script)
 need(code==0,'PROC_SUCCESS');put(out/(label+'-proc.txt'),proc)
 result={'ps':ref(out/(label+'-ps.txt')),'proc':ref(out/(label+'-proc.txt')),'nonce':nonce,
  'selected_ps_rows':chosen,'original_owner_observations':parse_proc(proc,pids,nonce),'grants_action_authority':False}
 put(out/(label+'-parsed.json'),encode(result));return ref(out/(label+'-parsed.json'))
def census(b,phone,out,label):
 nonce=uuid.uuid4().hex;script=b._release_census_script(nonce,BOOT);began=time.monotonic();deadline=began+20
 phone.scripts.add(script)
 try:code,data=phone.command(['sh','-c',script],label+'-batch',timeout=20)
 finally:phone.scripts.discard(script)
 need(code==0,'CENSUS_SUCCESS');put(out/(label+'-raw.txt'),data)
 need(time.monotonic()<deadline,'INDEPENDENT_DIAGNOSTIC_READ_BUDGET_EXPIRED')
 chunks=b._decode_release_census_batch(data,nonce)
 need(len(chunks)==len(ROLES),'NINE_COMPLETE_READS');refs={}
 for name,chunk in zip(ROLES,chunks):
  path=out/(label+'-'+name+'.txt');put(path,chunk);refs[name]=ref(path)
 result={'raw':ref(out/(label+'-raw.txt')),'reads':refs,'nonce':nonce,'began_host_monotonic':began,
  'finished_host_monotonic':time.monotonic(),'read_deadline_host_monotonic':deadline,
  'purpose':'READONLY_DIAGNOSTIC_RAW_CENSUS','is_release_proof':False,'cleanup_known':False}
 put(out/(label+'-census.json'),encode(result));return ref(out/(label+'-census.json'))
def run():
 m,b,state,journal=prepare()
 marker=ROOT/'OBSERVATION-INTENT.json';need(not marker.exists()and not marker.is_symlink(),'ONE_OBSERVATION_DOMAIN')
 out=ROOT/('observation-'+str(time.time_ns()));out.mkdir(mode=0o700)
 result={'schema':SCHEMA,'task_id':TASK,'generation':GEN,'original_state':ref(SESSION/'STATE.json'),
  'continuation_of':ref(PARENT_RESULT),'original_observer_intent':ref(PARENT/'OBSERVATION-INTENT.json'),
  'observation_complete':False,'cleanup_known':False,'grants_action_authority':False,'device_mutations':0,
  'ui_inputs':0,'recovery_requests':0,'signals':0,'helper_created':False,'journal_retired':False,
  'old_session_modified':False,'old_lease_extended':False,'automatic_retry':False}
 fd=None;locked=False
 try:
  a=b.LOCK.lstat();need(stat.S_ISREG(a.st_mode)and a.st_nlink==1 and a.st_uid==a.st_gid==1000
   and stat.S_IMODE(a.st_mode)==0o600,'ORIGINAL_CANONICAL_LOCK')
  fd=os.open(b.LOCK,os.O_RDWR|os.O_NOFOLLOW);audit={}
  b.acquire_operation_lock(fd,a,time.monotonic()+b.OPERATION_LOCK_WAIT_SECONDS,audit);locked=True
  result['lock_wait']=audit
  # This fresh five-second lock budget authorizes only the following reads; it grants no helper lease.
  put(marker,encode(dict(result,source=ref(Path(__file__)),out=str(out))))
  put(out/'STATE-REVIEWED.json',raw(SESSION/'STATE.json',STATE_PIN))
  class DiagnosticPhone(b.Phone):
   def wire(self,argv,label,*args,**kw):
    need(len(argv)==3 and argv[:2]==['shell','-T']and argv[2].startswith(m.GUARD_PREFIX+'exec ')
     and not kw.get('input_ack_wait',False),'ONLY_GUARDED_READ_SHELL')
    return super().wire(argv,label,*args,**kw)
   def allow(self,command):
    need(command and command[0]not in ('input','am','mkdir','rm','mv','kill','pkill','setprop'),'NO_MUTATION_COMMAND')
    return super().allow(command)
  phone=DiagnosticPhone(out,fd,state);result['installed_before']=phone.installed()
  api=b.explicit_readonly_api();ctx=b.explicit_readonly_context()
  data,meta=api.read_private(phone,api.JOURNAL,out,'active-before.json',ctx)
  need(pin(data)==JOURNAL_PIN,'SAME_ORIGINAL_ACTIVE_JOURNAL');result['journal_before']=meta
  clock=api.device_clock(phone,out,'before',ctx)
  need(clock['boot_count']==86 and clock['elapsed_ms']>953613197+2000,'SAME_BOOT_EXPIRED_ORIGINAL_LEASE');result['clock_before']=clock
  result['waves']=[]
  for label in ('wave1','wave2'):
   wave={'census':census(b,phone,out,label)}
   result['waves'].append(wave);wave['processes']=processes(m,b,phone,state,out,label)
  data,meta=api.read_private(phone,api.JOURNAL,out,'active-after.json',ctx)
  need(pin(data)==JOURNAL_PIN,'JOURNAL_UNCHANGED_AFTER_READS');result['journal_after']=meta
  result['clock_after']=api.device_clock(phone,out,'after',ctx)
  need(result['clock_after']['boot_count']==86 and result['clock_after']['elapsed_ms']>=clock['elapsed_ms'],'SAME_BOOT_AFTER')
  result['installed_after']=phone.installed();raw(SESSION/'STATE.json',STATE_PIN)
  result['observation_complete']=True
 except BaseException as exc:
  result['error']=type(exc).__name__+': '+str(exc);result['traceback']=traceback.format_exc()
 finally:
  if fd is not None:
   if locked:fcntl.flock(fd,fcntl.LOCK_UN)
   os.close(fd)
  put(out/'RESULT.json',encode(result))
 print(json.dumps({'result':ref(out/'RESULT.json'),'observation_complete':result['observation_complete'],
  'cleanup_known':False,'device_mutations':0,'ui_inputs':0,'automatic_retry':False}))
 return 0 if result['observation_complete']else 1
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('mode',choices=('check-host','observe-original-once'))
 args=p.parse_args()
 if args.mode=='check-host':
  m,b,state,journal=prepare()
  print(json.dumps({'schema':SCHEMA+'.host-check','passed':True,'phone_calls':0,'source':ref(Path(__file__)),
   'original_state':ref(SESSION/'STATE.json'),'original_journal':ref(ANCHOR/'active-before.json'),
   'prior_failed_pilot':ref(FAILED/'RESULT.json'),'continuation_of':ref(PARENT_RESULT),
   'original_observer_intent':ref(PARENT/'OBSERVATION-INTENT.json'),'original_helper_deadline':state['host_started_monotonic']+900,
   'observation_intent_present':(ROOT/'OBSERVATION-INTENT.json').exists(),'cleanup_known':False}))
  return 0
 return run()
if __name__=='__main__':sys.exit(main())
