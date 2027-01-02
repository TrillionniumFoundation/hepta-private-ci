#!/usr/bin/python3
"""ROOT-only single-profile numerical probe. No App/UI inputs or fallback."""
import argparse,decimal,fcntl,hashlib,json,os,pathlib,re,shlex,stat,subprocess,time,traceback,uuid
ROOT=pathlib.Path('/home/qq/hepta-razr-final-e20-20261229/leased-qnn-r5-device-root-r1')
F=pathlib.Path('/home/qq/hepta-razr-final-e20-20261229/leased-qnn-fp16-math-r5-r1')
LOCK=pathlib.Path('/home/qq/.local/state/hepta/razr-operation.lock')
ADB=['/usr/lib/android-sdk/platform-tools/adb','-H','127.0.0.1','-P','5037','-s','ZY22LS7WZT']
BOOT='bb5a93d4-42c9-4b5c-98fa-b56646967ade'
PKG='org.trillionnium.hepta.local'
APK_SHA='3a71ceb450a332d3d2e381af97978630397846346abbdba9c7f3c2f4de708d01'
CONFIG_SHA='de7fae87a15164f7372e50b5c05525bdac961ff4cb8395a28a9342a5cda9843e'
def need(ok,message):
 if not ok:raise RuntimeError(message)
def encoded(v):return (json.dumps(v,ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode()
def sha(b):return hashlib.sha256(b).hexdigest()
def pin(p):
 p=pathlib.Path(p);a=p.lstat();need(p.resolve()==p and stat.S_ISREG(a.st_mode) and a.st_nlink==1,'canonical input')
 b=p.read_bytes();c=p.lstat()
 need((a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)==(c.st_dev,c.st_ino,c.st_size,c.st_mtime_ns,c.st_ctime_ns),'input changed')
 return dict(path=str(p),bytes=len(b),sha256=sha(b))
def put(p,b):
 if not isinstance(b,bytes):b=encoded(b)
 fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 with os.fdopen(fd,'wb') as f:f.write(b);f.flush();os.fsync(f.fileno())
 return pin(p)
class Run:
 def __init__(self,profile,name):
  need(profile in ('FP32_IO_FP16_MATH','FP16_IO_FP16_MATH') and re.fullmatch('[a-z0-9-]{1,40}',name),'explicit profile and attempt')
  self.o=ROOT/name;self.o.mkdir(mode=0o700);self.profile=profile;self.fd=None;self.index=0
  self.nonce=uuid.uuid4().hex;self.remote='/data/local/tmp/hepta-leased-qnn-r5-'+self.nonce
  self.r=dict(schema='hepta.leased-qnn.root-device-attempt.v1',profile=profile,attempt=name,nonce=self.nonce,remote=self.remote,
   original_phone_boot=BOOT,automatic_retry=False,precision_fallback=False,cpu_dense_fallback=False,app_inputs=0,main_screen_inputs=0,cover_screen_inputs=0,
   virtual_displays_created=0,installs=0,external_model_requests=0,native_launch_attempted=False,native_exit_observed=False,
   original_process_absent=False,outputs_collected=False,owned_remote_cleanup_verified=False,hardware_numerics_passed=False,commands=[],started_host_ns=time.time_ns())
 def progress(self):
  p=self.o/'PROGRESS.tmp'
  with p.open('wb') as f:f.write(encoded(self.r));f.flush();os.fsync(f.fileno())
  os.replace(p,self.o/'PROGRESS.json')
 def lock_check(self):
  need(self.fd is not None,'lock missing');a=LOCK.lstat();b=os.fstat(self.fd)
  shape=lambda s:(s.st_dev,s.st_ino,s.st_uid,s.st_gid,stat.S_IMODE(s.st_mode),s.st_nlink)
  need(LOCK.resolve()==LOCK and stat.S_ISREG(a.st_mode) and shape(a)==shape(b)==(66306,55364314,1000,1000,0o600,1),'lock identity')
  fcntl.flock(self.fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
 def command(self,label,args,allowed=(0,),timeout=60):
  self.lock_check();self.index+=1
  need(re.fullmatch('[a-z0-9.-]+',label) is not None,'label')
  argv=ADB+args;began=time.monotonic();stem='%03d-%s'%(self.index,label)
  q=subprocess.run(argv,stdin=subprocess.DEVNULL,capture_output=True,timeout=timeout)
  so=put(self.o/(stem+'.stdout'),q.stdout);se=put(self.o/(stem+'.stderr'),q.stderr)
  self.r['commands'].append(dict(label=label,argv=argv,returncode=q.returncode,stdout=so,stderr=se,host_seconds=time.monotonic()-began));self.progress()
  need(q.returncode in allowed,'command failed: '+label)
  return q.stdout,q.returncode
 def shell(self,label,args,allowed=(0,),timeout=60):return self.command(label,['shell',shlex.join(args)],allowed,timeout)
 def boot(self,label):
  v,_=self.shell(label,['cat','/proc/sys/kernel/random/boot_id']);need(v.decode().strip()==BOOT,'phone boot changed')
 def application(self,label):
  raw,_=self.shell(label+'-apk-path',['pm','path','--user','0',PKG]);line=raw.decode().strip()
  need(line.startswith('package:/data/app/') and '\n' not in line and line.endswith('/base.apk'),'APK path')
  path=line[8:];need(re.fullmatch(r'/data/app/[A-Za-z0-9_~=+./-]+/base\.apk',path) is not None,'APK path grammar')
  raw,_=self.shell(label+'-apk-sha',['sha256sum',path]);digest=raw.decode().split()[0];need(digest==APK_SHA,'installed APK changed')
  result={'apk_path':path,'apk_sha256':digest,'users':{}}
  for user,uid in [(0,10481),(10,1010481)]:
   runas=['run-as',PKG]+(['--user',str(user)] if user else [])
   raw,_=self.shell(label+'-uid-'+str(user),runas+['id','-u']);need(raw.decode().strip()==str(uid),'application UID')
   raw,rc=self.shell(label+'-config-'+str(user),runas+['cat','files/model/runtime-config.json'],allowed=(0,1))
   if user==0:need(rc==0 and len(raw)==365 and sha(raw)==CONFIG_SHA,'owner runtime configuration changed')
   item={'uid':uid,'runtime_config_rc':rc,'runtime_config_sha256':sha(raw),'runtime_config_bytes':len(raw)}
   for setting in ['enabled_accessibility_services','accessibility_enabled']:
    raw,_=self.shell(label+'-'+str(user)+'-'+setting.replace('_','-'),['settings','--user',str(user),'get','secure',setting])
    item[setting+'_sha256']=sha(raw)
   result['users'][str(user)]=item
  return result
 def remote_hash(self,label,path,expected):
  v,_=self.shell(label,['sha256sum',path]);need(v.decode().split()[0]==expected,'remote content mismatch '+path)
 def stage(self):
  checks=[(ROOT/'ROOT-PREPARE.json',1062,'6700669075a14b36322d5e5183fa0c0ff69187c21d27198597a1cacc2a29ed22'),(ROOT/'ROOT-INDEPENDENT-REVIEW.json',5505,'98911dfc980536afaac1a03a0a9dfcdfadc385b87b9d61417d8339cf7093eebf'),(F/'HANDOFF.json',5197,'a518963a62047142651770c8a762e10b1de5cfe528e57f71900011a5b9f478d0'),(ROOT/'sdk-runtime/RESULT.json',3451,'8e0ba6ab222182b218de4066afe497a92281939bb6909f8fcb7e9f029b6d81d7')]
  for p,n,h in checks:
   actual=pin(p);need(actual['bytes']==n and actual['sha256']==h,'preparation pin '+str(p))
  handoff=json.loads((F/'HANDOFF.json').read_bytes());sdk=json.loads((ROOT/'sdk-runtime/RESULT.json').read_bytes())
  self.r['input_manifest_pins']=[pin(p) for p,_,_ in checks]
  self.inputs=[]
  for row in handoff['stage_only_these_numeric_inputs']:
   self.inputs.append((row,pathlib.Path(row['path']).name))
  for row in sdk['files']:
   if row['path'].endswith('.so'):self.inputs.append((row,str(pathlib.Path(row['path']).relative_to(ROOT/'sdk-runtime'))))
  need(len(self.inputs)==9 and len(set(x[1] for x in self.inputs))==9,'nine exact staged inputs')
  for row,rel in self.inputs:
   actual=pin(row['path']);need(actual['bytes']==row['bytes'] and actual['sha256']==row['sha256'],'input pin '+row['path'])
   need(re.fullmatch('[A-Za-z0-9_.-]+(/[A-Za-z0-9_.-]+)?',rel) is not None,'relative input path')
  self.fd=os.open(LOCK,os.O_RDONLY|os.O_NOFOLLOW);self.lock_check()
  v,_=self.command('transport',['get-state']);need(v.decode().strip()=='device','transport')
  self.boot('boot-before')
  v,_=self.shell('shell-uid',['id','-u']);need(v.decode().strip()=='2000','original shell UID');self.r['original_shell_uid']=2000
  self.r['application_before']=self.application('before')
  v,_=self.shell('free-data',['df','-k','/data']);need(int(v.decode().strip().splitlines()[-1].split()[3])>=512*1024,'free data space')
  self.shell('display-before',['dumpsys','display']);self.shell('activities-before',['dumpsys','activity','activities'])
  self.shell('create-owned-root',['mkdir','-m','700',self.remote])
  for rel in ['native','dsp']:self.shell('create-'+rel,['mkdir','-m','700',self.remote+'/'+rel])
  self.staged={}
  marker={'schema':'hepta.root-numeric-owner.v1','nonce':self.nonce,'boot':BOOT,'remote':self.remote,'driver':pin(pathlib.Path(__file__).resolve()),'profile':self.profile}
  m=put(self.o/'OWNERSHIP.json',marker);self.inputs.append((m,'OWNERSHIP.json'))
  for i,(row,rel) in enumerate(self.inputs):
   remote=self.remote+'/'+rel
   self.command('push-'+str(i),['push',row['path'],remote],timeout=120)
   self.shell('chmod-'+str(i),['chmod','700' if rel=='leased_qnn_numeric_probe' else '600',remote])
   self.remote_hash('verify-'+str(i),remote,row['sha256']);self.staged[remote]=row['sha256']
  self.r['staged_inputs']=[dict(row,remote=self.remote+'/'+rel) for row,rel in self.inputs];self.progress()
 def launch(self):
  self.boot('boot-before-launch')
  raw,_=self.shell('original-clock',['cat','/proc/uptime'])
  clock_ns=int(decimal.Decimal(raw.decode().split()[0])*1000000000)
  self.deadline=clock_ns+180000000000
  exe=self.remote+'/leased_qnn_numeric_probe'
  self.exe_sha=next(row['sha256'] for row,rel in self.inputs if rel=='leased_qnn_numeric_probe')
  argv=[exe,'--profile',self.profile,'--native-dir',self.remote+'/native','--dsp-dir',self.remote+'/dsp','--fixture',self.remote+'/sequences-f64.bin','--phone-reference',self.remote+'/phone-reference-f64.bin','--deadline-boottime-ns',str(self.deadline),'--nonce',self.nonce,'--self-sha256',self.exe_sha,'--output-dir',self.remote+'/result']
  script=('set -eu\n'+
   '[ "$(cat /proc/sys/kernel/random/boot_id)" = '+shlex.quote(BOOT)+' ]\n'+
   '[ "$(getprop ro.serialno)" = ZY22LS7WZT ]\n'+
   '[ ! -e '+shlex.quote(self.remote+'/LAUNCH.pid')+' ]\n'+
   'printf "%s\\n" "$$" > '+shlex.quote(self.remote+'/LAUNCH.pid')+'\n'+
   'cat /proc/$$/stat > '+shlex.quote(self.remote+'/LAUNCH.stat')+'\n'+
   'exec '+shlex.join(['/system/bin/env','LD_LIBRARY_PATH='+self.remote+'/native']+argv)+'\n').encode()
  ref=put(self.o/'run_once.sh',script);remote=self.remote+'/run_once.sh'
  self.command('push-run-once',['push',ref['path'],remote]);self.shell('chmod-run-once',['chmod','600',remote]);self.remote_hash('verify-run-once',remote,ref['sha256']);self.staged[remote]=ref['sha256']
  self.r.update(original_deadline_ns=self.deadline,original_clock_ns=clock_ns,native_argv=argv,native_launch_attempted=True)
  self.progress();self.lock_check()
  so=self.o/'NATIVE.stdout';se=self.o/'NATIVE.stderr';hoststart=time.monotonic_ns()
  with so.open('xb') as out,se.open('xb') as err:
   process=subprocess.Popen(ADB+['shell',shlex.join(['/system/bin/sh',remote])],stdin=subprocess.DEVNULL,stdout=out,stderr=err)
   self.r['host_adb_pid']=process.pid;self.progress()
   rc=process.wait()
  self.r.update(native_exit_observed=True,native_returncode=rc,host_native_elapsed_ns=time.monotonic_ns()-hoststart,native_stdout=pin(so),native_stderr=pin(se));self.progress()
  self.boot('boot-after-exit')
  raw,_=self.shell('original-pid',['cat',self.remote+'/LAUNCH.pid']);self.pid=int(raw.decode().strip());need(self.pid>1,'original PID')
  raw,_=self.shell('original-start-stat',['cat',self.remote+'/LAUNCH.stat'])
  fields=raw.decode().rsplit(')',1)[1].strip().split();self.start_ticks=int(fields[19])
  self.r.update(original_pid=self.pid,original_start_ticks=self.start_ticks)
  for k in (1,2):
   raw,_=self.shell('process-absent-'+str(k),['sh','-c','[ ! -e /proc/'+str(self.pid)+' ] && printf ABSENT'])
   need(raw==b'ABSENT','original process still present')
  self.r['original_process_absent']=True
  raw,_=self.shell('clock-after-exit',['cat','/proc/uptime'])
  exitlow=int(decimal.Decimal(raw.decode().split()[0])*1000000000)
  self.r.update(exit_observation_clock_lower_ns=exitlow,exit_observation_clock_upper_ns=exitlow+10000000,actual_exit_observed_before_deadline=exitlow+10000000<self.deadline);self.progress()
 def collect(self):
  self.outputs={};self.output_remote=[]
  raw,_=self.shell('no-output-symlinks',['find',self.remote,'-type','l']);need(not raw.strip(),'unexpected remote symlink')
  for name in ['OPEN.json','TRAJECTORY.jsonl','RESULT.json']:
   remote=self.remote+'/result/'+name
   raw,rc=self.shell('output-present-'+name.lower().replace('_','-'),['sh','-c','if [ -f '+shlex.quote(remote)+' ] && [ ! -L '+shlex.quote(remote)+' ]; then sha256sum '+shlex.quote(remote)+'; else exit 44; fi'],allowed=(0,44))
   if rc==44:continue
   digest=raw.decode().split()[0];local=self.o/name
   self.command('pull-'+name.lower().replace('_','-'),['pull',remote,str(local)],timeout=120)
   got=pin(local);need(got['sha256']==digest,'pulled original output changed')
   self.outputs[name]=got;self.output_remote.append(remote)
  self.r['outputs']=self.outputs;self.r['outputs_collected']=True
  if 'RESULT.json' in self.outputs:
   result=json.loads((self.o/'RESULT.json').read_bytes())
   need(result['nonce']==self.nonce and result['pid']==self.pid and result['start_ticks']==self.start_ticks and result['uid']==2000,'native process binding')
   need(result['original_deadline_ns']==self.deadline and result['self_sha256']==self.exe_sha,'native deadline/executable binding')
   need(result['requested_profile']==(3216 if self.profile=='FP32_IO_FP16_MATH' else 1616),'native profile binding')
   self.r['native_result']=result
   self.r['hardware_numerics_passed']=bool(self.r['native_returncode']==0 and result['passed'] and result['numerical_gate_passed'] and result['events_completed']==1344 and result['hardware_execute_receipts']==14784 and result['dense_calls_succeeded']==14784 and result['cleanup_known'] and self.r['actual_exit_observed_before_deadline'])
  self.r['application_after']=self.application('after');self.r['application_and_accessibility_unchanged']=self.r['application_before']==self.r['application_after']
  self.shell('display-after',['dumpsys','display']);self.shell('activities-after',['dumpsys','activity','activities']);self.progress()
 def cleanup(self):
  need(self.r['native_exit_observed'] and self.r['original_process_absent'] and self.r['outputs_collected'],'cleanup prerequisites')
  self.boot('boot-before-cleanup')
  for i,(path,digest) in enumerate(self.staged.items()):self.remote_hash('cleanup-hash-'+str(i),path,digest)
  for i,name in enumerate(self.outputs):self.remote_hash('cleanup-output-'+str(i),self.remote+'/result/'+name,self.outputs[name]['sha256'])
  expected=set(self.staged)|set(self.output_remote)|{self.remote+'/LAUNCH.pid',self.remote+'/LAUNCH.stat'}
  raw,_=self.shell('cleanup-file-inventory',['find',self.remote,'-type','f']);actual=set(raw.decode().splitlines());need(actual==expected,'owned file inventory changed')
  raw,_=self.shell('cleanup-symlink-inventory',['find',self.remote,'-type','l']);need(not raw.strip(),'cleanup symlink')
  raw,_=self.shell('cleanup-dir-inventory',['find',self.remote,'-type','d']);dirs=set(raw.decode().splitlines())
  need(dirs in ({self.remote,self.remote+'/native',self.remote+'/dsp'},{self.remote,self.remote+'/native',self.remote+'/dsp',self.remote+'/result'}),'owned directory inventory changed')
  self.shell('remove-owned-files',['rm','--']+sorted(expected))
  for i,path in enumerate(sorted(dirs,key=lambda x:(-len(x),x))):self.shell('remove-owned-dir-'+str(i),['rmdir',path])
  raw,_=self.shell('owned-root-absent',['sh','-c','[ ! -e '+shlex.quote(self.remote)+' ] && printf ABSENT']);need(raw==b'ABSENT','owned remote remains')
  self.r.update(owned_remote_cleanup_verified=True,owned_remote_files_removed=len(expected),owned_remote_input_bytes=sum(row['bytes'] for row,_ in self.inputs));self.progress()
 def run(self):
  try:
   self.stage();self.launch();self.collect();self.cleanup()
   self.r['workflow_collected']=True
  except Exception as exc:
   self.r.update(workflow_collected=False,error=type(exc).__name__+': '+str(exc),traceback=traceback.format_exc())
  finally:
   self.r['finished_host_ns']=time.time_ns()
   result=put(self.o/'ROOT-RESULT.json',self.r)
   if self.fd is not None:os.close(self.fd);self.fd=None
   print(json.dumps({'result':result,'profile':self.profile,'workflow_collected':self.r.get('workflow_collected',False),'native_exit_observed':self.r['native_exit_observed'],'hardware_numerics_passed':self.r['hardware_numerics_passed'],'owned_remote_cleanup_verified':self.r['owned_remote_cleanup_verified'],'error':self.r.get('error')}),flush=True)
  return 0 if self.r.get('workflow_collected') else 1
if __name__=='__main__':
 parser=argparse.ArgumentParser();parser.add_argument('--profile',required=True,choices=['FP32_IO_FP16_MATH','FP16_IO_FP16_MATH']);parser.add_argument('--attempt',required=True)
 args=parser.parse_args();raise SystemExit(Run(args.profile,args.attempt).run())
