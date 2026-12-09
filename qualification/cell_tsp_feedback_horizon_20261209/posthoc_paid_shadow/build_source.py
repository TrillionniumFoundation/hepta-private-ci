"""Bundle the frozen two counterfactual suffixes without executing their kernel."""
import base64,gzip,hashlib,json
from pathlib import Path

D=Path(__file__).resolve().parent
names=['PLAN.json','shadow.py','task.py','wide.py','inner.cpp','native_edit.py','metric.py','metric-science.json.gz']
pins={'PLAN.json':'9f4190a05b1f4769863edbf7c3112c6cbd6524e3fc8a31e008f3c82998f5fcef','shadow.py':'c1bd86658810217d273123acb4352ba01bb0daecf5663de6b8d83e9f76e65bcb','task.py':'3e735aa10361d990a82a7a7e0b6fc2c9e446e983037dfccf30e29f42267e7e1f','wide.py':'45aacaed5511736917ec48781a2e6c6707c839462450d41b2216f5c37c775564','inner.cpp':'6550652909df51f0d305879fee8fdb130b7bc05b7d4ec8761c0023a6dc5e86ef','native_edit.py':'9f153533ab7a8f5f40d025d20aaab23b52042d30d4b949c35651e6f59ec29f93','metric.py':'e5fd80f2654633d85180a212b7fc495cd2cbf6ad9d0371c26adaa8ed0c561b2e','metric-science.json.gz':'93aacfa7c1ce2d17ed30d8695d098f21644fe9dd51143d38fb45e629725c5482'}
T=r'''import base64,gzip,hashlib,json,os,resource,shutil,subprocess,sys,tempfile,time,traceback
from pathlib import Path
PAYLOAD=__PAYLOAD__
SHA=__SHA__
def main():
 out=Path.cwd();beg=time.perf_counter()
 log=dict(ok=False,payload_sha=SHA,python=sys.version,commands=[])
 with tempfile.TemporaryDirectory(dir=out) as folder:
  d=Path(folder);env=os.environ.copy();env['TMPDIR']=str(d)
  try:
   pack=base64.b64decode(PAYLOAD,validate=True);assert hashlib.sha256(pack).hexdigest()==SHA
   for n,v in json.loads(gzip.decompress(pack)).items():
    assert Path(n).name==n;(d/n).write_bytes(base64.b64decode(v,validate=True))
   for cmd in [['g++','-O2','-shared','-fPIC','-std=c++17','-Wall','-Wextra','-Werror','inner.cpp','-o','inner.so'],[sys.executable,'shadow.py']]:
    t=time.monotonic();c=resource.getrusage(resource.RUSAGE_CHILDREN);p=subprocess.run(cmd,cwd=d,env=env,capture_output=True,timeout=90)
    e=resource.getrusage(resource.RUSAGE_CHILDREN);rec=dict(cmd=cmd,returncode=p.returncode,wall_s=time.monotonic()-t,child_cpu_s=e.ru_stime+e.ru_utime-c.ru_stime-c.ru_utime,stdout=p.stdout.decode(errors='replace'),stderr=p.stderr.decode(errors='replace'))
    log['commands'].append(rec);print(json.dumps(rec),flush=True)
    if (d/'shadow-result.json').exists():shutil.copyfile(d/'shadow-result.json',out/'shadow-result.json')
    assert p.returncode==0
   raw=(out/'shadow-result.json').read_bytes();assert len(raw)<131072 and json.loads(raw)['ok'];log['ok']=True
  except BaseException:log['failure']=traceback.format_exc();print(log['failure'],flush=True)
 if not (out/'shadow-result.json').exists():(out/'shadow-result.json').write_text(json.dumps(log))
 raw=(out/'shadow-result.json').read_bytes();log.update(bytes=len(raw),result_sha=hashlib.sha256(raw).hexdigest(),wall_s=time.perf_counter()-beg)
 (out/'shadow-runtime.json').write_text(json.dumps(log,sort_keys=True));print(json.dumps({k:v for k,v in log.items() if k!='commands'}),flush=True)
 return 0 if log['ok'] else 1
if __name__=='__main__':sys.exit(main())
'''
def build():
 payload={}
 for n in names:
  b=(D/n).read_bytes();assert hashlib.sha256(b).hexdigest()==pins[n];payload[n]=base64.b64encode(b).decode()
 raw=gzip.compress(json.dumps(payload,sort_keys=True,separators=(',',':')).encode(),mtime=0)
 src=T.replace('__PAYLOAD__',repr(base64.b64encode(raw).decode())).replace('__SHA__',repr(hashlib.sha256(raw).hexdigest()))
 (D/'cloud-shadow.py').write_text(src)
 print(len(src),hashlib.sha256(src.encode()).hexdigest(),hashlib.sha256(raw).hexdigest())
if __name__=='__main__':build()
