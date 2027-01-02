"""Wait and charge exactly one fixed finite necessary-OUTER coverage study."""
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
p=json.loads(raw);assert p['review_status']=='APPROVED_FIXED_METHOD' and p['budget']=={'cpu_seconds':30,'wall_seconds':45}
for k in ('source','owner_source'):
 spec=p[k];b=Path(spec['path']).read_bytes();assert len(b)==spec['bytes'] and hashlib.sha256(b).hexdigest()==spec['sha256']
assert p['owner_source']['path']==str(Path(__file__).absolute())
out=Path(p['owner_output']);out.mkdir(parents=True,exist_ok=False);child_out=Path(p['output']);assert not child_out.exists()
env=dict(os.environ)
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):env[k]='1'
started=time.monotonic();own=time.process_time();before=resource.getrusage(resource.RUSAGE_CHILDREN);process=None;expired=False
try:
 with (out/'STDOUT.raw').open('xb') as so,(out/'STDERR.raw').open('xb') as se:
  process=subprocess.Popen([sys.executable,p['source']['path'],'--protocol',a.protocol,'--protocol-sha256',a.protocol_sha256],env=env,cwd=out,start_new_session=True,stdout=so,stderr=se)
  try:process.wait(timeout=45)
  except subprocess.TimeoutExpired:expired=True;os.killpg(process.pid,signal.SIGKILL);process.wait(timeout=5)
finally:
 if process is not None and process.poll() is None:os.killpg(process.pid,signal.SIGKILL);process.wait(timeout=5)
 after=resource.getrusage(resource.RUSAGE_CHILDREN);child_cpu=after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime
 result={};parse_error=None;rp=child_out/'RESULT.json'
 if rp.exists():
  try:result=json.loads(rp.read_bytes())
  except Exception as error:parse_error=type(error).__name__+': '+str(error)
 failure=(child_out/'FAILURE.json').exists();owner_cpu=time.process_time()-own;wall=time.monotonic()-started
 allowed={'COMPLETE_FINITE_COVER_ALL_FLOOR_ORIGINAL_BALL_EXCLUDED','COMPLETE_FINITE_COVER_INCONCLUSIVE_NOT_FEASIBILITY'}
 complete=process is not None and process.returncode==0 and not expired and not failure and parse_error is None and result.get('status') in allowed and child_cpu+owner_cpu<=30 and wall<=45
 cost={'status':'COMPLETE_WITHIN_BUDGET' if complete else 'FAILED_OR_INCOMPLETE_NO_RETRY','exit_code':process.returncode if process else None,'external_timeout':expired,'child_reaped':process is not None and process.poll() is not None,'failure_file_exists':failure,'result_status':result.get('status'),'parse_error':parse_error,'source':p['source'],'protocol_sha256':a.protocol_sha256,'waited_child_CPU_seconds':child_cpu,'owner_CPU_seconds':owner_cpu,'combined_CPU_seconds':child_cpu+owner_cpu,'wall_seconds':wall,'child_maxrss_KiB':after.ru_maxrss,'cost_scope':'whole waited child plus owner through receipt construction before final owner write','no_automatic_restart':True}
 if rp.exists():
  rb=rp.read_bytes();cost['child_result']={'path':str(rp),'bytes':len(rb),'sha256':hashlib.sha256(rb).hexdigest()}
 with (out/'EXTERNAL_COST.json').open('x') as f:json.dump(cost,f,sort_keys=True,separators=(',',':'));f.write('\n');f.flush();os.fsync(f.fileno())
 print(json.dumps(cost,sort_keys=True),flush=True)
sys.exit(0 if complete else 1)
