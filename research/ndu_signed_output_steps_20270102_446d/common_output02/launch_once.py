"""Create-once launch boundary; original streams survive a failed child."""
from pathlib import Path
import argparse,datetime,hashlib,json,os,signal,subprocess,sys,time
ROOT=Path(__file__).resolve().parent
p=argparse.ArgumentParser();p.add_argument('--mode',choices=['recovery','mixed'],required=True)
p.add_argument('--freeze-sha256',required=True);a=p.parse_args()
script,freeze,limit=('recover_aggregate_once.py','RECOVERY_FREEZE.json',30) if a.mode=='recovery' else ('run_mixed_output_once.py','MIXED_FREEZE.json',80)
assert hashlib.sha256((ROOT/freeze).read_bytes()).hexdigest()==a.freeze_sha256
assert not (ROOT/(a.mode+'_execution01')).exists(),'already started: reconcile before any further action'
out=ROOT/(a.mode+'_launcher01');out.mkdir(exist_ok=False)
cmd=[sys.executable,'-B',str(ROOT/script),'--freeze-sha256',a.freeze_sha256]
r={'schema':'hepta.m02.create-once-outer-launch.v2','mode':a.mode,'command':cmd,
   'started_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
   'outer_child_wall_limit_seconds':limit,'automatic_retry':False,'timed_out':False,
   'error':None,'child_result_present':False}
with (out/'STARTED.json').open('x') as f:json.dump(r,f,indent=2);f.write('\n')
t=time.perf_counter();proc=None
try:
 with (out/'stdout.bin').open('xb') as stdout,(out/'stderr.bin').open('xb') as stderr:
  proc=subprocess.Popen(cmd,cwd=ROOT,stdout=stdout,stderr=stderr,start_new_session=True)
  r['pid']=proc.pid
  try:r['exit_code']=proc.wait(timeout=limit)
  except subprocess.TimeoutExpired:
   r['timed_out']=True;os.killpg(proc.pid,signal.SIGKILL);r['exit_code']=proc.wait(timeout=10)
except BaseException as e:
 r['error']=type(e).__name__+': '+str(e)
 if proc is not None and proc.poll() is None:
  os.killpg(proc.pid,signal.SIGKILL);r['exit_code']=proc.wait(timeout=10)
 raise
finally:
 r['elapsed_seconds']=time.perf_counter()-t
 r['ended_utc']=datetime.datetime.now(datetime.timezone.utc).isoformat()
 r['streams']={}
 for n in ('stdout.bin','stderr.bin'):
  path=out/n
  if path.exists():
   b=path.read_bytes();r['streams'][n]={'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
 path=ROOT/(a.mode+'_execution01')/'RESULT.json';r['child_result_present']=path.is_file()
 if path.is_file():
  b=path.read_bytes();r['result_identity']={'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
  try:
   d=json.loads(b)
   if not isinstance(d,dict) or type(d.get('passed')) is not bool:raise ValueError('child result completion field')
   r['calculation_completed']=d['passed'];r['uniform_actual_gain_positive']=d.get('uniform_actual_gain_positive')
  except (ValueError,KeyError,TypeError) as e:
   r['child_result_parse_error']=type(e).__name__+': '+str(e);r['calculation_completed']=False
 r['process_completed']=r.get('exit_code')==0 and not r['timed_out'] and r.get('calculation_completed') is True
 with (out/'RESULT.json').open('x') as f:json.dump(r,f,indent=2);f.write('\n')
print(json.dumps(r,indent=2))
sys.exit(0 if r['process_completed'] else 1)
