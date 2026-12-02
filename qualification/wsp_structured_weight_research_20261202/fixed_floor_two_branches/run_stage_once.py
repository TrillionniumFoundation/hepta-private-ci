"""External one-shot owner for one of two declared witness branches."""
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

ap=argparse.ArgumentParser();ap.add_argument('mode',choices=('produce','validate'));ap.add_argument('--protocol',required=True);ap.add_argument('--protocol-sha256',required=True);a=ap.parse_args()
raw=Path(a.protocol).read_bytes();assert hashlib.sha256(raw).hexdigest()==a.protocol_sha256
p=json.loads(raw);assert p['review_status']=='APPROVED_FIXED_METHOD' and p['branch'] in ('score_safe','bellman_safe')
for k in ('source','owner_source','base_module'):
 s=p[k];b=Path(s['path']).read_bytes();assert len(b)==s['bytes'] and hashlib.sha256(b).hexdigest()==s['sha256']
assert p['owner_source']['path']==str(Path(__file__).absolute())
paths=p['execution_paths'][p['branch']][a.mode];out=Path(paths['owner_output']);out.mkdir(parents=True,exist_ok=False);child_out=Path(paths['child_output']);assert not child_out.exists()
limits=p['budgets'][a.mode];assert limits=={'cpu_seconds':15 if a.mode=='produce' else 20,'wall_seconds':60}
env=dict(os.environ)
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):env[k]='1'
started,self_cpu=time.monotonic(),time.process_time();before=resource.getrusage(resource.RUSAGE_CHILDREN);process=None;expired=False
try:
 with (out/'STDOUT.raw').open('xb') as stdout,(out/'STDERR.raw').open('xb') as stderr:
  process=subprocess.Popen([sys.executable,p['source']['path'],a.mode,'--protocol',a.protocol,'--protocol-sha256',a.protocol_sha256],env=env,cwd=out,start_new_session=True,stdout=stdout,stderr=stderr)
  try:process.wait(timeout=60)
  except subprocess.TimeoutExpired:
   expired=True;os.killpg(process.pid,signal.SIGKILL);process.wait(timeout=5)
finally:
 if process is not None and process.poll() is None:os.killpg(process.pid,signal.SIGKILL);process.wait(timeout=5)
 after=resource.getrusage(resource.RUSAGE_CHILDREN);child_cpu=after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime
 receipt=child_out/'RESULT.json';result={};parse_error=None
 if receipt.exists():
  try:result=json.loads(receipt.read_bytes())
  except Exception as e:parse_error=type(e).__name__+': '+str(e)
 failure=(child_out/'FAILURE.json').exists();owner_cpu=time.process_time()-self_cpu;wall=time.monotonic()-started
 allowed={'ONE_FIXED_QP_PROPOSAL_REQUIRES_EXACT_VALIDATION','EXCLUDED_IDENTICAL_OLD_M_EXACTLY_RECHECKED_NO_QP','DUPLICATE_SCORE_SAFE_EXACT_SYSTEM_NO_INDEPENDENT_QP'} if a.mode=='produce' else {'PASS_ALL16_ROOT_FIXED_B_GLOBAL_OPTIMUM_CURRENT_FLOOR_PRESERVED'}
 complete=process is not None and process.returncode==0 and not expired and parse_error is None and not failure and result.get('status') in allowed and result.get('branch')==p['branch'] and child_cpu+owner_cpu<=limits['cpu_seconds'] and wall<=60
 x={'branch':p['branch'],'mode':a.mode,'source':p['source'],'base_module':p['base_module'],'protocol_sha256':a.protocol_sha256,'status':'COMPLETE_STAGE_WITHIN_BUDGET' if complete else 'FAILED_OR_INCOMPLETE_NO_RETRY','result_status':result.get('status'),'parse_error':parse_error,'failure_file_exists':failure,'exit_code':process.returncode if process else None,'external_timeout':expired,'child_reaped':process is not None and process.poll() is not None,'waited_child_CPU_seconds':child_cpu,'owner_CPU_seconds':owner_cpu,'combined_CPU_seconds':child_cpu+owner_cpu,'wall_seconds':wall,'child_maxrss_KiB':after.ru_maxrss,'no_automatic_restart':True,'cost_scope':'complete waited child plus owner through receipt construction, before final owner write'}
 if receipt.exists():
  rb=receipt.read_bytes();x['child_result']={'path':str(receipt),'bytes':len(rb),'sha256':hashlib.sha256(rb).hexdigest()}
 with (out/'EXTERNAL_COST.json').open('x') as f:json.dump(x,f,sort_keys=True,separators=(',',':'),allow_nan=False);f.write('\n');f.flush();os.fsync(f.fileno())
 print(json.dumps(x,sort_keys=True),flush=True)
sys.exit(0 if complete else 1)
