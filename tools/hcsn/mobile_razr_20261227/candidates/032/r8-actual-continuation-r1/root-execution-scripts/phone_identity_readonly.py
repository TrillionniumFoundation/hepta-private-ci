import os,sys,json,hashlib,stat,time,subprocess,fcntl,re,traceback
from pathlib import Path
R=Path('/home/qq/hepta-razr-d1b5e200-r8-phone-identity-r1')
L=Path('/home/qq/.local/state/hepta/razr-operation.lock')
ADB='/usr/lib/android-sdk/platform-tools/adb'
EXPECTED_HOST='3109d6b9-26d5-41de-bdd4-cc4d33db41b0'
SERIAL='ZY22LS7WZT'
def boot():return Path('/proc/sys/kernel/random/boot_id').read_text().strip()
def put(p,b):
 fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 with os.fdopen(fd,'wb')as f:f.write(b);f.flush();os.fsync(f.fileno())
assert os.geteuid()==1000 and boot()==EXPECTED_HOST
s=L.lstat();assert stat.S_ISREG(s.st_mode) and (s.st_dev,s.st_ino,s.st_uid,s.st_gid,s.st_nlink,stat.S_IMODE(s.st_mode))==(66306,55364314,1000,1000,1,0o600)
fd=os.open(L,os.O_RDWR|os.O_NOFOLLOW);locked=False
R.mkdir(mode=0o700,exist_ok=False)
v={'schema':'hepta.razr.r8.phone-identity-readonly.v1','host_boot':EXPECTED_HOST,'hardware_serial':SERIAL,'phone_calls':0,'adb_commands':0,'ui_inputs':0,'physical_inputs':0,'app_launches':0,'signals':0,'original_jobs_replayed':False,'grants_action_authority':False,'cleanup_known':False,'commands':[],'complete':False}
def run(label,argv,phone=False):
 assert boot()==EXPECTED_HOST
 began=time.monotonic();p=subprocess.run(argv,capture_output=True,timeout=6)
 assert len(p.stdout)<=2*1024*1024 and len(p.stderr)<=65536
 put(R/(label+'.stdout'),p.stdout);put(R/(label+'.stderr'),p.stderr)
 v['commands'].append({'label':label,'argv':argv,'returncode':p.returncode,'began':began,'finished':time.monotonic(),'stdout_bytes':len(p.stdout),'stdout_sha256':hashlib.sha256(p.stdout).hexdigest(),'stderr_bytes':len(p.stderr),'stderr_sha256':hashlib.sha256(p.stderr).hexdigest()})
 v['adb_commands']+=1
 if phone:v['phone_calls']+=1
 assert p.returncode==0,label+' failed'
 return p.stdout.decode('utf-8','strict')
try:
 deadline=time.monotonic()+5
 while True:
  try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB);locked=True;break
  except BlockingIOError:
   if time.monotonic()>=deadline:raise RuntimeError('original operation lock busy')
   time.sleep(0.05)
 s2=os.fstat(fd);assert (s2.st_dev,s2.st_ino)==(66306,55364314)
 put(R/'INTENT.json',(json.dumps(v,sort_keys=True)+'\n').encode())
 base=[ADB,'-H','127.0.0.1','-P','5037']
 devices=run('devices',base+['devices','-l'])
 rows=[x.split() for x in devices.splitlines() if x.strip()]
 found=[x[0] for x in rows if len(x)>1 and x[1]=='device' and x[0] in (SERIAL,'192.168.0.3:45001')]
 assert found,'known authorized razr transport unavailable'
 selected=SERIAL if SERIAL in found else '192.168.0.3:45001';v['transport']=selected
 prefix=base+['-s',selected,'shell','-T']
 observed_serial=run('serial',prefix+['getprop','ro.serialno'],True).strip();assert observed_serial==SERIAL
 pb=run('phone-boot',prefix+['cat','/proc/sys/kernel/random/boot_id'],True).strip();v['phone_boot']=pb;v['original_phone_boot_matches']=pb=='bb5a93d4-42c9-4b5c-98fa-b56646967ade'
 pkg=run('hepta-package',prefix+['dumpsys','package','org.trillionnium.hepta.local'],True)
 v['version_codes']=sorted(set(re.findall(r'versionCode=([0-9]+)',pkg)));v['code_paths']=sorted(set(re.findall(r'codePath=([^\r\n]+)',pkg)))
 ps=run('original-process-observation',prefix+['ps','-A','-o','UID,PID,PPID,ARGS'],True)
 rows=[]
 for line in ps.splitlines()[1:]:
  cols=line.split(None,3)
  if len(cols)==4 and cols[1].isdigit() and (int(cols[1]) in (16335,16343,16344,23086) or 'a267aa8b-6379-4a5f-a24a-a63fdb6e71cd' in cols[3] or 'd67be830b9f74c21b53f85d96575b074' in cols[3]):rows.append(line)
 v['selected_process_rows']=rows;v['complete']=True
except BaseException as e:v['error']=type(e).__name__+': '+str(e);v['traceback']=traceback.format_exc()
finally:
 if locked:fcntl.flock(fd,fcntl.LOCK_UN)
 os.close(fd)
 put(R/'RESULT.json',(json.dumps(v,sort_keys=True,indent=2)+'\n').encode())
print(json.dumps({k:x for k,x in v.items() if k not in ('commands','traceback')},sort_keys=True));sys.exit(0 if v['complete'] else 1)
