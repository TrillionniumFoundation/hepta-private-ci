"""One externally waited dual-certificate owner; no optimization here."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time

ap=argparse.ArgumentParser();ap.add_argument('--protocol',required=True);ap.add_argument('--protocol-sha256',required=True);a=ap.parse_args()
raw=Path(a.protocol).read_bytes();assert hashlib.sha256(raw).hexdigest()==a.protocol_sha256
p=json.loads(raw);assert p['review_status']=='APPROVED_FIXED_METHOD'
for key in ('source','owner_source'):
 s=p[key];b=Path(s['path']).read_bytes();assert len(b)==s['bytes'] and hashlib.sha256(b).hexdigest()==s['sha256']
assert p['owner_source']['path']==str(Path(__file__).absolute())
out=Path(p['owner_output']);out.mkdir(parents=True,exist_ok=False);assert not Path(p['output']).exists()
env=dict(os.environ)
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):env[key]='1'
begin,own=time.monotonic(),time.process_time();before=resource.getrusage(resource.RUSAGE_CHILDREN);child=None;expired=False
try:
 with (out/'STDOUT.raw').open('xb') as stdout,(out/'STDERR.raw').open('xb') as stderr:
  child=subprocess.Popen([sys.executable,p['source']['path'],'--protocol',a.protocol,'--protocol-sha256',a.protocol_sha256,'--output',p['output']],env=env,cwd=out,start_new_session=True,stdout=stdout,stderr=stderr)
  try:child.wait(timeout=30)
  except subprocess.TimeoutExpired:
   expired=True;os.killpg(child.pid,signal.SIGKILL);child.wait(timeout=5)
finally:
 if child is not None and child.poll() is None:os.killpg(child.pid,signal.SIGKILL);child.wait(timeout=5)
 after=resource.getrusage(resource.RUSAGE_CHILDREN);child_cpu=after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime;owner_cpu=time.process_time()-own;wall=time.monotonic()-begin
 x={'source':p['source'],'protocol_sha256':a.protocol_sha256,'exit_code':child.returncode if child else None,'external_timeout':expired,'child_reaped':child is not None and child.poll() is not None,'waited_child_CPU_seconds':child_cpu,'owner_CPU_seconds':owner_cpu,'combined_CPU_seconds':child_cpu+owner_cpu,'wall_seconds':wall,'child_maxrss_KiB':after.ru_maxrss,'within_budget':child_cpu+owner_cpu<=20 and wall<=30,'no_automatic_retry':True,'cost_scope':'complete waited child and owner through summary construction, before owner receipt write'}
 with (out/'EXTERNAL_COST.json').open('x') as f:json.dump(x,f,sort_keys=True,separators=(',',':'));f.write('\n');f.flush();os.fsync(f.fileno())
 print(json.dumps(x),flush=True)
sys.exit(0 if child and child.returncode==0 and not expired and x['within_budget'] else 1)
