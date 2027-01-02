"""Shared HOST evidence and the original pinned read-only phone census."""
from pathlib import Path
import hashlib,json,os,re,shlex,stat,subprocess,time,types
from wireless_transport import guarded_shell
PKG='org.trillionnium.hepta.local'
TEST='org.trillionnium.hepta.npuqualification'
COMPONENT=TEST+'/'+TEST+'.NumericQualification'
LOCK_IDENTITY={'st_dev':66306,'st_ino':55364314,'st_uid':1000,'st_gid':1000,'st_nlink':1}
def need(ok,message):
 if not ok:raise RuntimeError(message)
def absent(path):
 try:Path(path).lstat()
 except FileNotFoundError:return True
 return False
def sha(raw):return hashlib.sha256(raw).hexdigest()
def encoded(value):return (json.dumps(value,ensure_ascii=False,indent=2,sort_keys=True)+'\n').encode()
def put(path,raw):
 with Path(path).open('xb')as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
def pin(path):
 path=Path(path);before=path.lstat()
 need(path.is_absolute()and path.resolve()==path and stat.S_ISREG(before.st_mode)and before.st_nlink==1,'canonical regular evidence required')
 raw=path.read_bytes();after=path.lstat()
 need(all(getattr(before,k)==getattr(after,k)for k in ['st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns']),'evidence changed during read')
 return {'path':str(path),'bytes':len(raw),'sha256':sha(raw)}
def checked(ref):
 need(type(ref)is dict and set(ref)=={'path','bytes','sha256'}and pin(ref['path'])==ref,'exact original artifact reference required')
 return Path(ref['path']).read_bytes()
class Phone:
 def __init__(self,cfg,out,fd,result):self.cfg=cfg;self.out=out;self.fd=fd;self.result=result;self.last_pid=None
 def lock_check(self):
  a=Path(self.cfg['lock']['path']).lstat();b=os.fstat(self.fd);p=self.cfg['lock']
  need(all(p[k]==v for k,v in LOCK_IDENTITY.items()),'original session lock pins required')
  need(all(getattr(a,k)==getattr(b,k)==p[k]for k in ['st_dev','st_ino','st_uid','st_gid','st_nlink']),'original operation lock identity differs')
  need(stat.S_ISREG(a.st_mode)and stat.S_IMODE(a.st_mode)==0o600,'original operation lock mode differs')
 def admit_call(self,label,args):
  need(absent(Path(self.cfg['root'])/'INSTRUMENTATION-UNKNOWN-CLEANUP.json'),'global UNKNOWN-CLEANUP blocks further phone operations')
 def call(self,label,args,timeout=30,allowed=(0,)):
  self.lock_check();self.admit_call(label,args)
  need(re.fullmatch('[a-z0-9-]+',label)is not None,'bounded command label required')
  argv=guarded_shell(self.cfg,args)
  intent={'argv':argv,'started_host_monotonic':time.monotonic()};put(self.out/(label+'.intent.json'),encoded(intent))
  with(self.out/(label+'.stdout')).open('xb')as stdout,(self.out/(label+'.stderr')).open('xb')as stderr:
   child=subprocess.Popen(argv,stdin=subprocess.DEVNULL,stdout=stdout,stderr=stderr,start_new_session=True);self.last_pid=child.pid
   try:child.wait(timeout=timeout)
   except subprocess.TimeoutExpired:
    self.result['commands'].append({'label':label,'timed_out':True,'adb_transport_pid':child.pid,**intent})
    # Preserve the original live transport. No local/phone kill or retry.
    raise
   stdout.flush();stderr.flush();os.fsync(stdout.fileno());os.fsync(stderr.fileno())
  self.result['commands'].append({'label':label,'returncode':child.returncode,'adb_transport_pid':child.pid,
   'elapsed_seconds':time.monotonic()-intent['started_host_monotonic'],'stdout':pin(self.out/(label+'.stdout')),'stderr':pin(self.out/(label+'.stderr'))})
  need(allowed is None or child.returncode in allowed,'phone command failed: '+label)
  return (self.out/(label+'.stdout')).read_bytes(),child.returncode
 def runas(self,label,args,**kw):return self.call(label,['run-as',PKG]+args,**kw)
 def package(self,pkg,label,expected):
  raw,_=self.call(label+'-path',['pm','path','--user','0',pkg]);text=raw.decode().strip()
  need(re.fullmatch(r'package:/data/app/[A-Za-z0-9_~=+./-]+/base\.apk',text)is not None,'single installed APK required')
  raw,_=self.call(label+'-sha',['sha256sum',text[8:]]);need(raw.decode().split()==[expected,text[8:]],'installed APK changed')
 def load_observers(self):
  raw=checked(self.cfg['controller']);module=types.ModuleType('hepta_numeric_pinned_readonly_observers');module.__file__=self.cfg['controller']['path']
  exec(compile(raw,module.__file__,'exec'),module.__dict__);module.load_protocol();self.driver=module;self.guard=checked(self.cfg['guard'])
 def census(self,label,baseline=None):
  folder=self.out/label;folder.mkdir(mode=0o700);m=self.driver
  ns={'__name__':'pinned_numeric_readonly_domains','PKG':PKG,'USERS':{0:10481,10:1010481},
   'PREFERENCES':('files/model/runtime-config.json','shared_prefs/background-ui-choice-v1.xml','shared_prefs/background-auto-targets-v1.xml','shared_prefs/general-app-ui-v1.xml'),
   'hashlib':hashlib,'json':json,'pathlib':__import__('pathlib'),'re':re,'shlex':shlex,'time':time,'out':folder,
   'r':{'physical_baseline':baseline},'observation':m.p,'power_parser':m.p.physical_power,'digest':lambda p:pin(p)['sha256'],
   'original':{'main_worker_census':m.main_worker_census,'require_idle':m.require_idle,'general_json':m.general_json}}
  exec(compile(self.guard,self.cfg['guard']['path'],'exec'),ns)
  fixed={('pm','list','packages','-U',PKG),('pm','list','packages','--user','0','-U',PKG),('pm','list','packages','--user','10','-U',PKG),
   ('dumpsys','window','displays'),('dumpsys','window','windows'),('dumpsys','activity','activities'),('dumpsys','display'),('dumpsys','activity','recents'),('dumpsys','power'),('ps','-A','-o','UID,PID,PPID,ARGS'),('ps','-A','-o','UID,PID,NAME')}
  def call(suffix,args,required=True):
   need(re.fullmatch('domain(?:-[a-z0-9]+)*',suffix)is not None,'fixed census labels required')
   script=(len(args)==5 and args[:4]==['run-as',PKG,'sh','-c'])or(len(args)==7 and args[:6]==['run-as',PKG,'--user','10','sh','-c'])
   need((script and required is False)or(args==['sh','-c',ns['SERVICES_COMMAND']]and required is True)or(tuple(args)in fixed and required is True),'non-readonly census command refused')
   raw,rc=self.call(label+'-'+suffix,args,timeout=20,allowed=(0,)if required else(0,40));put(folder/(suffix+'.stdout'),raw)
   return raw.decode('utf-8','strict').strip(),rc
  ns['call']=call;ns['scoped_users']('domain');ref=ns['readonly_census']('domain');data=json.loads(checked(ref));preferences={}
  for user in [0,10]:
   for index,path in enumerate(ns['PREFERENCES']):
    raw=ns['optional_private'](user,path,'domain-prefs-'+str(user)+'-'+str(index));preferences[str(user)+':'+path]=None if raw is None else sha(raw)
   argv=['run-as',PKG]+(['--user','10']if user else[])
   self.call(label+'-pending-'+str(user),argv+['sh','-c','if [ -e files/runtime-settings/pending.json ] || [ -L files/runtime-settings/pending.json ]; then exit 44; fi'])
  self.result[label]={'census':ref,'preferences':preferences};return data['physical'],preferences
