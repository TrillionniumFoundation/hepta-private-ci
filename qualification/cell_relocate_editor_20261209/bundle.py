"""Build exact portable CPU sources for development or independently salted confirmation."""
import ast,base64,gzip,hashlib,json,sys
from pathlib import Path

D=Path(__file__).resolve().parent
COMMON=['PLAN.json','domain.py','operators.cpp','native_edit.py','source_8268_reader.py','source_8274_reader.py']
EXTRA={'development':['ARCHIVED_12.json','check_operators.py','development.py','verify.py'],
       'confirmation':['FROZEN.json','FROZEN.sha256','salt.hex','confirmation.py']}
T=r'''import base64,gzip,hashlib,json,os,resource,shutil,subprocess,sys,tempfile,time,traceback
from pathlib import Path
PHASE=__PHASE__
SHA=__SHA__
PAYLOAD=__DATA__
def main():
 out=Path.cwd();start=time.monotonic();dst=PHASE+'.json.gz';log={'phase':PHASE,'commands':[],'ok':False,'payload_sha256':SHA,'python':sys.version}
 with tempfile.TemporaryDirectory(dir=out) as f:
  d=Path(f);env=os.environ.copy();env['TMPDIR']=str(d)
  try:
   raw=base64.b64decode(PAYLOAD,validate=True);assert hashlib.sha256(raw).hexdigest()==SHA
   for name,body in json.loads(gzip.decompress(raw)).items():
    assert Path(name).name==name;(d/name).write_bytes(base64.b64decode(body,validate=True))
   print('verified frozen input',PHASE,SHA,flush=True)
   cmds=[['g++','-O2','-shared','-fPIC','-std=c++17','-Wall','-Wextra','-Werror','operators.cpp','-o','operators.so']]
   if PHASE=='development':cmds.append([sys.executable,'check_operators.py'])
   cmds.append([sys.executable,PHASE+'.py'])
   if PHASE=='development':cmds.append([sys.executable,'verify.py','dev'])
   for cmd in cmds:
    t=time.monotonic();a=resource.getrusage(resource.RUSAGE_CHILDREN)
    p=subprocess.run(cmd,cwd=d,env=env,capture_output=True,timeout=195)
    b=resource.getrusage(resource.RUSAGE_CHILDREN)
    rec=dict(cmd=cmd,returncode=p.returncode,wall_s=time.monotonic()-t,child_cpu_s=b.ru_stime+b.ru_utime-a.ru_stime-a.ru_utime,stdout=p.stdout.decode(errors='replace'),stderr=p.stderr.decode(errors='replace'))
    log['commands'].append(rec);print(json.dumps(rec),flush=True)
    if (d/'operator-check.json').is_file():log['operator_check']=json.loads((d/'operator-check.json').read_bytes())
    if (d/dst).is_file():shutil.copyfile(d/dst,out/dst)
    if p.returncode:raise RuntimeError('nonzero command '+str(cmd))
   packet=(out/dst).read_bytes();assert len(packet)<524288 and json.loads(gzip.decompress(packet))['ok'];log['ok']=True
  except subprocess.TimeoutExpired as e:
   log['failure']=traceback.format_exc();log['timeout_prefix']={'stdout':(e.stdout or b'').decode(errors='replace'),'stderr':(e.stderr or b'').decode(errors='replace')};print(log['failure'],flush=True)
  except BaseException:log['failure']=traceback.format_exc();print(log['failure'],flush=True)
  if not (out/dst).is_file():(out/dst).write_bytes(gzip.compress(json.dumps(log).encode(),mtime=0))
 raw=(out/dst).read_bytes();log.update(bytes=len(raw),packet_sha256=hashlib.sha256(raw).hexdigest(),wall_s=time.monotonic()-start)
 (out/(PHASE+'-runtime.json')).write_text(json.dumps(log,sort_keys=True))
 print(json.dumps({k:v for k,v in log.items() if k not in ('commands','operator_check')}),flush=True)
 return 0 if log['ok'] else 1
if __name__=='__main__':sys.exit(main())
'''

def make(phase):
 assert phase in EXTRA
 frozen=json.loads((D/'PRE_EXECUTION.json').read_bytes())['files'];data={}
 for n in COMMON+EXTRA[phase]:
  b=(D/n).read_bytes()
  if n in frozen:assert hashlib.sha256(b).hexdigest()==frozen[n]['sha256']
  if n.endswith('.py'):ast.parse(b)
  data[n]=base64.b64encode(b).decode()
 if phase=='confirmation':
  p=json.loads((D/'PLAN.json').read_bytes());assert hashlib.sha256(bytes.fromhex((D/'salt.hex').read_text().strip())).hexdigest()==p['salt_commit']
  f=json.loads((D/'FROZEN.json').read_bytes());assert hashlib.sha256(json.dumps(f,sort_keys=True,separators=(',',':')).encode()).hexdigest()==(D/'FROZEN.sha256').read_text().strip()
 raw=gzip.compress(json.dumps(data,sort_keys=True,separators=(',',':')).encode(),mtime=0)
 s=T.replace('__PHASE__',repr(phase)).replace('__SHA__',repr(hashlib.sha256(raw).hexdigest())).replace('__DATA__',repr(base64.b64encode(raw).decode()))
 assert len(s.encode())<262144;ast.parse(s)
 (D/('cloud-'+phase+'.py')).write_text(s)
 print(len(s),hashlib.sha256(s.encode()).hexdigest(),hashlib.sha256(raw).hexdigest())
if __name__=='__main__':make(sys.argv[1])
