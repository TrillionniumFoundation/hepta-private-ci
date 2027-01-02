#!/usr/bin/env python3
"""Fixed post-expiry N1 reads; no component/input/write/cleanup/owner renewal.
Only the root operator executes --execute-readonly. Private paths and every
file utility's pathname are excluded from process argv by stdin and fd 3.
"""
import argparse,base64,copy,fcntl,hashlib,json,os,re,shlex,stat,subprocess,sys,time,types
from pathlib import Path
sys.dont_write_bytecode=True
ROOT=Path('/home/qq/hepta-razr-7981e29f-unified034-r1')
OUT=ROOT/'n1-readonly-diagnostic-r3'
DRIVER=ROOT/'controller-business034-r1/notes-r1/controller/ordinary_task_driver034_notes_wireless.py'
DRIVER_SHA='2fab1ed197ecdaec174f2a2216d4f31c34c28ffe3fb21f13675e03134aca4cc2'
SESSION=DRIVER.parent/'sessions/acceptance034-notes-business-r1'
RECOVERY=SESSION/'entry-1798898666391759969-tap/RESULT.json'
RECOVERY_SHA='ce32144c341f86f6755b153985baa2378847b67fc299bc64a0b9d2e17535d674'
TASK='172b8cd90b3f45079a4ee307a19b426f'
GEN='07ad343b-5470-4d4c-93b7-46497d3f92bf'
MODEL_GEN='eaf4f0a4ba4a47a5b08dcc2bf7929cd6'
APK='d44366f7868c5c4689ac108cf4c5f6eaa2a4e0eca3d92bcf8f7205ccae63094f'
HOST_BOOT='3109d6b9-26d5-41de-bdd4-cc4d33db41b0'
PHONE_BOOT='bb5a93d4-42c9-4b5c-98fa-b56646967ade'
PKG='org.trillionnium.hepta.local'
SERIAL='ZY22LS7WZT'
LOCK=Path('/home/qq/.local/state/hepta/razr-operation.lock')
ADB=['/usr/lib/android-sdk/platform-tools/adb','-H','127.0.0.1','-P','5037','-s','192.168.0.3:45001']
GUARD='[ "$(getprop ro.serialno)" = '+SERIAL+' ] || exit 97; [ "$(cat /proc/sys/kernel/random/boot_id)" = '+PHONE_BOOT+' ] || exit 98; '
BASE='files/general-app-v1/'+TASK+'/'
ROUTING='files/general-app-routing-v1/'+TASK+'/'
READS=[('active-journal','files/general-app.active.v1.json',196608)]
READS += [(n,BASE+n,c) for n,c in [('RESULT.json',4194304),('RESOURCE-RESULT.json',196608),('task-owner.json',196608),('final-journal.json',196608),('DISPLAY-CLOSE.json',196608),('BROKER-DRAIN.json',196608),('CREATE-FAILURE.json',196608),('broker-output.txt',2097152),('broker-output-stream.txt',2097152)]]
READS += [('routing-'+n,ROUTING+n,c) for n,c in [('REQUEST.json',65536),('RESULT.json',196608)]]
READS += [('LEASED-HTP-CLEANUP.json','files/hcsn-model-runs-v1/'+MODEL_GEN+'/LEASED-HTP-CLEANUP.json',65536)]
CENSUS=[('ps',['ps','-A','-o','PID,PPID,UID,NAME,ARGS']),('display',['dumpsys','display']),('activities',['dumpsys','activity','activities']),('recents',['dumpsys','activity','recents'])]

def need(ok,code):
 if not ok:raise ValueError(code)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def encoded(v):return (json.dumps(v,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
def ref(p):
 raw=p.read_bytes();return {'path':str(p),'bytes':len(raw),'sha256':sha(raw)}
def pinned(p,digest):
 s=p.lstat();need(p.is_absolute() and p.resolve()==p and stat.S_ISREG(s.st_mode) and s.st_nlink==1,'CANONICAL_INPUT')
 raw=p.read_bytes();need(sha(raw)==digest and len(raw)==s.st_size,'INPUT_PIN');return raw
def put(p,raw):
 with p.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
def mutex(fd=None):
 s=LOCK.lstat();need(stat.S_ISREG(s.st_mode) and s.st_nlink==1 and s.st_uid==s.st_gid==1000 and stat.S_IMODE(s.st_mode)==0o600 and (s.st_dev,s.st_ino)==(66306,55364314),'ORIGINAL_MUTEX')
 if fd is not None:
  v=os.fstat(fd);need((s.st_dev,s.st_ino,s.st_mode,s.st_uid,s.st_gid,s.st_nlink)==(v.st_dev,v.st_ino,v.st_mode,v.st_uid,v.st_gid,v.st_nlink),'MUTEX_REPLACED')
 need(Path('/proc/sys/kernel/random/boot_id').read_text().strip()==HOST_BOOT,'HOST_BOOT')
def prepare():
 raw=pinned(DRIVER,DRIVER_SHA);b=types.ModuleType('actual034_original_diagnostic_guards');b.__file__=str(DRIVER);exec(compile(raw,str(DRIVER),'exec'),b.__dict__)
 v=json.loads(pinned(RECOVERY,RECOVERY_SHA));sr=v['state'];state=json.loads(pinned(Path(sr['path']),sr['sha256']))
 j=v['app_observation']['general']['files']['files/general-app.active.v1.json']['value']
 need(j['task_id']==TASK and j['generation']==GEN and j['model_cleanup']['generation']==MODEL_GEN,'ORIGINAL_N1_IDENTITY')
 need(state['general_task_id']==TASK and state['apk_sha256']==APK and state['version_code']==568766034 and state['host_boot']==HOST_BOOT and state['phone_boot']==PHONE_BOOT,'FROZEN_034_SESSION')
 q=b.general_recovery_quiet_record(state);need(q['completed'] is True and q['duration_seconds']==30.0,'ORIGINAL_QUIET')
 need(time.monotonic()>=state['host_started_monotonic']+900,'POST_EXPIRY_DIAGNOSTIC_ONLY')
 need(b.ADB==ADB and b.LOCK==LOCK and b.SERIAL==SERIAL,'ORIGINAL_TRANSPORT')
 b.require_instrumentation_cleanup_known();mutex()
 return b,state,{'recovery':ref(RECOVERY),'state':sr,'driver':ref(DRIVER),'quiet':q,'source':ref(Path(__file__))}

def private_script():
 s=r'''set -eu
[ "$(id -u)" = 10481 ] || exit 99
printf 'HEPTA_N1_READONLY_V1\n'
read_one() {
 idx="$1"; rel="$2"; cap="$3"
 if [ ! -e "$rel" ] && [ ! -L "$rel" ]; then printf 'ABSENT|%s\n' "$idx"; return; fi
 [ -f "$rel" ] && [ ! -L "$rel" ] || exit 41
 exec 3<"$rel"
 resolved="$(readlink /proc/self/fd/0 <&3)"
 case "$resolved" in
  "/data/user/0/org.trillionnium.hepta.local/$rel"|"/data/data/org.trillionnium.hepta.local/$rel") ;;
  *) exit 42 ;;
 esac
 metadata="$(stat -L -c '%d:%i:%h:%s:%u:%g:%f:%Y' /proc/self/fd/0 <&3)"
 links="$(stat -L -c '%h' /proc/self/fd/0 <&3)"
 size="$(stat -L -c '%s' /proc/self/fd/0 <&3)"
 [ "$links" = 1 ] && [ "$size" -le "$cap" ] || exit 43
 before="$(sha256sum /proc/self/fd/0 <&3)"; digest="${before%% *}"
 printf 'PRESENT|%s|%s|%s\n' "$idx" "$size" "$digest"
 base64 /proc/self/fd/0 <&3
 printf '\nEND|%s\n' "$idx"
 [ "$before" = "$(sha256sum /proc/self/fd/0 <&3)" ] || exit 44
 [ "$metadata" = "$(stat -L -c '%d:%i:%h:%s:%u:%g:%f:%Y' /proc/self/fd/0 <&3)" ] || exit 45
 exec 3<&-
}
'''
 for i,(_,p,c) in enumerate(READS):s+='read_one '+str(i)+' '+shlex.quote(p)+' '+str(c)+'\n'
 s+="printf 'DONE|"+str(len(READS))+"\\n'\n"
 return s.encode()

def parse_frames(raw):
 need(len(raw)<=25165824,'BOUNDED_STREAM');lines=raw.splitlines()
 need(lines and lines.pop(0)==b'HEPTA_N1_READONLY_V1','STREAM_HEADER');out=[]
 for i,(name,path,cap) in enumerate(READS):
  need(lines,'TRUNCATED_STREAM');line=lines.pop(0)
  if line==('ABSENT|'+str(i)).encode():out.append({'name':name,'relative_path':path,'present':False});continue
  m=re.fullmatch(rb'PRESENT\|([0-9]+)\|([0-9]+)\|([0-9a-f]{64})',line)
  need(m is not None and int(m[1])==i and int(m[2])<=cap,'ORDERED_BOUNDED_RECORD')
  chunks=[];end=('END|'+str(i)).encode()
  while lines and lines[0]!=end:
   line=lines.pop(0);need(line==b'' or re.fullmatch(rb'[A-Za-z0-9+/=]+',line),'BASE64_LINES');chunks.append(line)
  need(lines and lines.pop(0)==end,'RECORD_END')
  data=base64.b64decode(b''.join(chunks),validate=True)
  need(len(data)==int(m[2]) and sha(data)==m[3].decode(),'RAW_DIGEST_SIZE')
  out.append({'name':name,'relative_path':path,'present':True,'bytes':len(data),'sha256':sha(data),'raw':data})
 need(lines==[('DONE|'+str(len(READS))).encode()],'STREAM_COMPLETE');return out

def allowed(cmd):
 fixed=[['cat','/proc/sys/kernel/random/boot_id'],['pm','path',PKG],['dumpsys','package',PKG],['run-as',PKG,'id','-u']]+[x[1] for x in CENSUS]
 return cmd in fixed or (len(cmd)==2 and cmd[0]=='sha256sum' and re.fullmatch(r'/data/app/[^\r\n]+/base\.apk',cmd[1]) is not None)

class Reader:
 def __init__(self,b,state,fd,out,report):self.b,self.state,self.fd,self.out,self.report,self.seq=b,copy.deepcopy(state),fd,out,report,0
 def check(self):mutex(self.fd);self.b.Phone.lock_check(self)
 def run(self,argv,label,stdin=None):
  self.check();need(argv[:len(ADB)]==ADB and not any(t in a for t in (TASK,GEN,MODEL_GEN) for a in argv),'NONCE_FREE_FIXED_ARGV')
  self.seq+=1;prefix='%02d-%s'%(self.seq,label);record={'argv':argv,'label':label,'exit_code':None,'read_only':True,'task_nonce_in_argv':False};self.report['commands'].append(record)
  if stdin is not None:p=self.out/(prefix+'.stdin.sh');put(p,stdin);record['stdin']=ref(p)
  try:r=subprocess.run(argv,input=stdin,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=30)
  except subprocess.TimeoutExpired as e:
   for k,v in [('stdout',e.stdout or b''),('stderr',e.stderr or b'')]:p=self.out/(prefix+'.'+k);put(p,v);record[k]=ref(p)
   record['timed_out']=True;raise
  for k,v in [('stdout',r.stdout),('stderr',r.stderr)]:p=self.out/(prefix+'.'+k);put(p,v);record[k]=ref(p)
  record['exit_code']=r.returncode;self.check();need(r.returncode==0,'READ_COMMAND_FAILED_'+label)
  need(len(r.stdout)<=25165824 and len(r.stderr)<=1048576,'OUTPUT_CAP');return r.returncode,r.stdout
 def command(self,cmd,label):
  need(allowed(cmd),'ONLY_READ_COMMANDS');return self.run(ADB+['shell','-T',GUARD+'exec '+shlex.join(cmd)],label)
 def installed(self):return self.b.Phone.installed(self)

def check_only():
 _,_,inputs=prepare();script=private_script();argv=ADB+['shell','-T',GUARD+'exec run-as '+PKG+' sh']
 need(TASK.encode() in script and MODEL_GEN.encode() in script and not any(TASK in x or MODEL_GEN in x for x in argv),'FIXED_STDIN_SCOPE')
 need(b'base64 /proc/self/fd/0' in script and b'sha256sum /proc/self/fd/0' in script,'FD_ONLY_FILE_TOOL_ARGV')
 absent=b'HEPTA_N1_READONLY_V1\n'+b''.join(('ABSENT|%d\n'%i).encode() for i in range(len(READS)))+('DONE|%d\n'%len(READS)).encode()
 need(all(x['present'] is False for x in parse_frames(absent)),'EXACT_ABSENCE')
 raw=b'{"HOST_PARSER_FIXTURE_ONLY":true}\n'
 first=b'PRESENT|0|'+str(len(raw)).encode()+b'|'+sha(raw).encode()+b'\n'+base64.b64encode(raw)+b'\nEND|0'
 sample=absent.replace(b'ABSENT|0',first,1);need(parse_frames(sample)[0]['raw']==raw,'RAW_REPLAY')
 refused=[]
 for name,bad in [('truncated',sample[:-6]),('changed_digest',sample.replace(sha(raw).encode(),b'0'*64,1)),('wrong_index',sample.replace(b'PRESENT|0|',b'PRESENT|1|',1))]:
  try:parse_frames(bad)
  except ValueError:refused.append(name)
  else:raise ValueError('BAD_STREAM_ACCEPTED_'+name)
 need(not allowed(['am','start','x']) and not allowed(['settings','put','secure','x','y']) and not allowed(['rm','x']),'NO_DEVICE_MUTATORS')
 return {'schema':'hepta.actual034.n1-readonly-diagnostic-host-check.v1','passed':True,'source':ref(Path(__file__)),'inputs':inputs,'stdin_sha256':sha(script),'private_argv':argv,'read_plan':[{'name':n,'relative_path':p,'maximum':c} for n,p,c in READS],'negative_stream_refusals':refused,'phone_operations':0,'subprocesses':0,'runtime_authority_granted':False,'owner_renewal':False,'business_or_cleanup_success_claimed':False}

def execute():
 checked=json.loads((OUT/'HOST-CHECK.json').read_bytes());need(checked['passed'] is True and checked['source']==ref(Path(__file__)),'CHECKED_EXACT_SOURCE')
 b,state,inputs=prepare();out=OUT/'run-r1';out.mkdir(exist_ok=False)
 report={'schema':'hepta.actual034.n1-post-expiry-readonly-diagnostic.v1','passed':False,'inputs':inputs,'commands':[],'files':[],'phone_file_writes':0,'physical_inputs':0,'components_started':0,'owner_renewal':False,'new_owner_created':False,'runtime_authority_granted':False,'business_success_claimed':False,'cleanup_success_claimed':False,'original_failure_rewritten':False,'automatic_retry':False,'operation_lock_acquired':False}
 fd=None
 try:
  mutex();fd=os.open(LOCK,os.O_RDWR|os.O_NOFOLLOW);until=time.monotonic()+5.0
  while True:
   try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB);break
   except BlockingIOError:need(time.monotonic()<until,'MUTEX_BUSY_NO_PHONE_CALLS');time.sleep(0.05)
  report['operation_lock_acquired']=True;p=Reader(b,state,fd,out,report);p.check()
  report['installed_before']=p.installed()
  for name,cmd in CENSUS:p.command(cmd,'before-'+name)
  _,stream=p.run(ADB+['shell','-T',GUARD+'exec run-as '+PKG+' sh'],'fixed-private-files',private_script())
  for i,row in enumerate(parse_frames(stream)):
   item=dict(row)
   if item['present']:
    payload=item.pop('raw');dest=out/('%02d-'%i+item['name']);put(dest,payload);item['host_copy']=ref(dest)
   report['files'].append(item)
  for name,cmd in CENSUS:p.command(cmd,'after-'+name)
  report['installed_after']=p.installed();need(report['installed_before']==report['installed_after'],'INSTALLED_CHANGED_DURING_READ');p.check();report['passed']=True
 except Exception as e:report['error']=type(e).__name__+': '+str(e)
 finally:
  if fd is not None:
   if report['operation_lock_acquired']:fcntl.flock(fd,fcntl.LOCK_UN)
   os.close(fd)
  report['phone_read_commands']=len(report['commands']);put(out/'RESULT.json',encoded(report))
 return report,out/'RESULT.json'

def main():
 p=argparse.ArgumentParser(description=__doc__);g=p.add_mutually_exclusive_group(required=True);g.add_argument('--check-only',action='store_true');g.add_argument('--execute-readonly',action='store_true');a=p.parse_args();OUT.mkdir(exist_ok=True)
 if a.check_only:
  result=check_only();path=OUT/'HOST-CHECK.json';put(path,encoded(result))
 else:result,path=execute()
 print(json.dumps({'passed':result['passed'],'result':ref(path),'phone_read_commands':result.get('phone_read_commands',0),'phone_file_writes':0,'owner_renewal':False}));return 0 if result['passed'] else 1
if __name__=='__main__':raise SystemExit(main())
