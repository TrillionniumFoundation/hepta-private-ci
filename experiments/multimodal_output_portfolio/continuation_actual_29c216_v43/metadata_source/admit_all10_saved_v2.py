"""Read ten existing R archives through the unchanged frozen CONTROL entry point."""
import hashlib,json,os,resource,signal,stat,subprocess,sys,time,traceback
from pathlib import Path
ROOT=Path('/home/qian-qi/HeptaRuntimeTasks/ndu-desktop-replay-admission-29c21622-v2')
SOURCE=Path('/home/qian-qi/HeptaRuntimeTasks/ndu-desktop-projection-29c21622-v6/source/CONTROL.py')
START=time.monotonic()
def need(c,m):
 if not c:raise ValueError(m)
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def safe(p):
 need(p.is_absolute() and p.resolve()==p and not any(x.is_symlink() for x in (p,*p.parents)),'Exact paths without symlinks')
def put(p,b):
 safe(p);p.parent.mkdir(parents=True,exist_ok=True,mode=0o700);safe(p.parent)
 fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 try:
  at=0
  while at<len(b):at+=os.write(fd,b[at:at+65536])
  os.fsync(fd)
 finally:os.close(fd)
 need(p.read_bytes()==b,'Full created byte readback')
 return {'path':str(p),**pin(b)}
def read(p,cap=8<<20):
 safe(p);s=p.lstat();need(stat.S_ISREG(s.st_mode) and s.st_nlink==1 and s.st_size<=cap,'Bounded regular original')
 with p.open('rb') as f:b=f.read(cap+1)
 t=p.lstat()
 need((s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)==(t.st_dev,t.st_ino,t.st_size,t.st_mtime_ns,t.st_ctime_ns)
      and len(b)==s.st_size,'Stable full original EOF')
 return b
def alarm(*a):raise TimeoutError('Fixed metadata-only batch wall budget')
os.umask(0o077);resource.setrlimit(resource.RLIMIT_AS,(1<<30,1<<30))
resource.setrlimit(resource.RLIMIT_CPU,(1300,1350));resource.setrlimit(resource.RLIMIT_FSIZE,(16<<20,16<<20))
resource.setrlimit(resource.RLIMIT_CORE,(0,0));signal.signal(signal.SIGALRM,alarm);signal.alarm(1450)
result={'schema':'ndu.root.ten-replay-actual-byte-admission.actual.v2','passed':False,'rows':[],
        'scientific_calls':0,'candidate_calls':0,'child_H_jobs_claimed':False}
claimed=False
try:
 raw=sys.stdin.buffer.read((1<<20)+1);need(len(raw)<=1<<20 and pin(raw)['sha256']==sys.argv[1],'Frozen formal packet')
 d=json.loads(raw);need(d['schema']=='ndu.root.ten-replay-actual-byte-admission.v2' and d['root']==str(ROOT),'Exact packet root')
 need(len(d['files'])==40 and len(d['plans'])==10 and not d['scientific_reexecution'],'Fixed ten existing R units')
 safe(ROOT);need(not ROOT.exists(),'Create-only metadata evidence');ROOT.mkdir(mode=0o700);claimed=True
 put(ROOT/'INPUT.original.json',raw)
 for f in d['files']:
  p=Path(f['path']);need(ROOT in p.parents,'All metadata beneath one new evidence root')
  b=f['text'].encode();need(pin(b)=={k:f[k] for k in ('bytes','sha256')},'Full metadata identity');put(p,b)
 for plan in d['plans']:
  r=plan['request_template'];u,col=plan['unit'],plan['column'];base=ROOT/('R_'+u+'_'+col)
  need(r['executable']=='/usr/bin/python3' and r['host']=='desktop' and r['args'][:4]==['-I','-B','-u',str(SOURCE)]
       and r['args'][4:6]==['--action','admit'] and r['timeout_seconds']==120,'Only frozen metadata admission child')
  put(base/'CONTROL_REQUEST.template.json',canon(r));out=base/'CONTROL_STDOUT.original';err=base/'CONTROL_STDERR.original'
  begin=time.monotonic();child=None;failure=None
  with out.open('xb') as so,err.open('xb') as se:
   try:
    child=subprocess.Popen([r['executable'],*r['args']],cwd=r['cwd'],stdin=subprocess.DEVNULL,stdout=so,stderr=se,start_new_session=True)
    rc=child.wait(timeout=120)
   except BaseException as exc:
    failure={'type':type(exc).__name__,'message':str(exc)}
    if child is not None:
     try:os.killpg(child.pid,signal.SIGKILL)
     except ProcessLookupError:pass
     child.wait()
    rc=child.returncode if child is not None else None
   so.flush();os.fsync(so.fileno());se.flush();os.fsync(se.fileno())
  stdout,stderr=read(out),read(err);terminal=None;actual=None
  if not failure:
   terminal=json.loads(stdout);rp=Path(plan['result_path'])
   body=read(rp);need(terminal['result']=={'path':str(rp),**pin(body)},'Complete actual child result identity')
   actual=json.loads(body);put(base/'CONTROL_RESULT.original.json',body)
  row={'unit':u,'column':col,'returncode':rc,'wall_seconds':time.monotonic()-begin,'failure':failure,
       'stdout':{'path':str(out),**pin(stdout)},'stderr':{'path':str(err),**pin(stderr)},'terminal':terminal,
       'passed':rc==0 and not stderr and not failure and actual.get('passed') is True}
  if actual and actual.get('admission'):
   a=actual['admission'];row['admitted_archive_members']=len(a['full_archive_members'])
   row['admitted_science_job']=a['normal_job'];row['model_recomputed_by_reader']=a['model_or_gradient_recomputed_by_this_reader']
   row['independent_typed_replay_claimed']=a['independent_typed_replay_claimed']
  result['rows'].append(row);put(base/'SUBPROCESS_RESULT.original.json',canon(row))
 result['passed']=all(x['passed'] for x in result['rows']) and len(result['rows'])==10
except BaseException as exc:result['error']={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}
result['wall_seconds']=time.monotonic()-START
if claimed:
 saved=put(ROOT/'RESULT.json',canon(result));print(json.dumps({'passed':result['passed'],'result':saved,'scientific_calls':0}),flush=True)
else:print(json.dumps(result),flush=True)
sys.exit(0 if result['passed'] else 1)

