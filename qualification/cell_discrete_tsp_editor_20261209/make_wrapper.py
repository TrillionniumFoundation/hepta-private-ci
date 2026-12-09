"""Make one self-contained HeptaRuntime source per frozen phase."""
import base64
import gzip
import hashlib
import json
from pathlib import Path
import sys

root=Path(__file__).resolve().parent
phase=sys.argv[1]
assert phase in ('development','confirmation')
names=['PLAN.json','native_edit.py','task.py','inner.cpp',phase+'.py','practical.py','tiny_check.py']
if phase=='confirmation':names+=['deploy.json']
bundle={n:base64.b64encode((root/n).read_bytes()).decode() for n in names}
content=gzip.compress(json.dumps(bundle,sort_keys=True,separators=(',',':')).encode(),mtime=0)
payload=base64.b64encode(content).decode()
wrapped=F"""import base64,gzip,hashlib,json,os,shutil,subprocess,sys,tempfile,time,traceback
from pathlib import Path
PAYLOAD={payload!r}
SHA={hashlib.sha256(content).hexdigest()!r}
PHASE={phase!r}
def main():
 out=Path.cwd(); start=time.monotonic(); results={{'phase':PHASE,'source_packet_sha':SHA,'python':sys.version,'commands':[],'ok':False}}
 data='tsp-'+PHASE+'.json.gz'
 with tempfile.TemporaryDirectory() as tmp:
  d=Path(tmp)
  try:
   src=base64.b64decode(PAYLOAD);assert hashlib.sha256(src).hexdigest()==SHA
   for n,v in json.loads(gzip.decompress(src)).items():
    assert Path(n).name==n;(d/n).write_bytes(base64.b64decode(v))
   cmds=[['g++','-O2','-shared','-fPIC','-std=c++17','-Wall','-Wextra','-Werror','inner.cpp','-o','inner.so']]
   if PHASE=='development':cmds.append([sys.executable,'tiny_check.py'])
   cmds.append([sys.executable,PHASE+'.py'])
   for cmd in cmds:
    a=time.monotonic();p=subprocess.run(cmd,cwd=d,capture_output=True,text=True,timeout=210)
    results['commands'].append(dict(cmd=cmd,exit=p.returncode,wall_s=time.monotonic()-a,stdout=p.stdout[-2000:],stderr=p.stderr[-4000:]))
    if p.returncode:raise RuntimeError('failed '+cmd[-1])
   packet=(d/data).read_bytes();assert len(packet)<=524288
   (out/data).write_bytes(packet);results['packet_sha']=hashlib.sha256(packet).hexdigest();results['bytes']=len(packet);results['ok']=True
  except BaseException:results['failure']=traceback.format_exc()
  if not (out/data).is_file():(out/data).write_bytes(gzip.compress(json.dumps(results).encode(),mtime=0))
 results['wall_s']=time.monotonic()-start
 (out/('tsp-'+PHASE+'-runtime.json')).write_text(json.dumps(results,sort_keys=True))
 print(json.dumps(results),flush=True)
 return 0 if results['ok'] else 1
if __name__=='__main__':sys.exit(main())
"""
name=root/('cloud-'+phase+'.py');name.write_text(wrapped)
print(len(wrapped),hashlib.sha256(name.read_bytes()).hexdigest())
