"""One fixed upstream WeightLoop synthetic walkthrough and its 18 official checks."""
from pathlib import Path
import hashlib,json,os,resource,runpy,signal,sys,time,traceback,unittest,importlib.metadata
ROOT=Path(__file__).resolve().parent
SRC=ROOT/'source'
def digest(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def write(p,v):
 b=(json.dumps(v,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
 if len(b)>1024*1024:raise ValueError('result cap')
 with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
def main():
 os.umask(0o077);start=time.monotonic();cpu=time.process_time()
 resource.setrlimit(resource.RLIMIT_CPU,(30,35));resource.setrlimit(resource.RLIMIT_AS,(1024**3,1024**3))
 resource.setrlimit(resource.RLIMIT_FSIZE,(2*1024**2,2*1024**2));resource.setrlimit(resource.RLIMIT_NOFILE,(128,128))
 os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
 if os.nice(0)<15:os.nice(15-os.nice(0))
 signal.alarm(40)
 protocol_raw=(ROOT/'PROTOCOL_FROZEN.json').read_bytes();protocol=json.loads(protocol_raw)
 assert digest(Path(__file__).read_bytes())==protocol['runner']
 manifest=json.loads((ROOT/'SOURCE_MANIFEST.json').read_bytes())
 assert digest((ROOT/'SOURCE_MANIFEST.json').read_bytes())==protocol['source_manifest']
 for item in manifest['files']:assert digest((SRC/item['path']).read_bytes())=={k:item[k] for k in ('bytes','sha256')}
 assert importlib.metadata.version('numpy')=='2.3.5' and importlib.metadata.version('scipy')=='1.17.0'
 control=ROOT/'execution';control.mkdir(mode=0o700,exist_ok=False)
 write(control/'START.json',{'protocol':digest(protocol_raw),'python':sys.version,'source_commit':manifest['commit'],'affinity':sorted(os.sched_getaffinity(0)),'nice':os.nice(0),'limits':{str(k):resource.getrlimit(k) for k in (resource.RLIMIT_CPU,resource.RLIMIT_AS,resource.RLIMIT_FSIZE,resource.RLIMIT_NOFILE)},'external_wall_timeout_seconds':45,'scope':'upstream planted synthetic demo and official tests only'})
 result={'completed':False,'steps':[],'source_commit':manifest['commit'],'protocol':digest(protocol_raw),'production_changes':0,'Pocket4_or_Hepta_data_reads':0,'external_LLM_calls':0}
 error=None
 try:
  sys.path.insert(0,str(SRC));os.chdir(SRC)
  ts=time.monotonic();cs=time.process_time()
  sys.argv=[str(SRC/'examples/feedback_demo.py'),'--output',str(control/'demo')]
  runpy.run_path(sys.argv[0],run_name='__main__')
  result['steps'].append({'name':'official_synthetic_demo','CPU_seconds':time.process_time()-cs,'wall_seconds':time.monotonic()-ts,'report':json.loads((control/'demo/report.json').read_bytes())})
  ts=time.monotonic();cs=time.process_time()
  suite=unittest.TestLoader().discover(str(SRC/'tests'),pattern='test_*.py')
  tested=unittest.TextTestRunner(stream=sys.stderr,verbosity=2).run(suite)
  result['steps'].append({'name':'official_tests','CPU_seconds':time.process_time()-cs,'wall_seconds':time.monotonic()-ts,'testsRun':tested.testsRun,'failures':len(tested.failures),'errors':len(tested.errors),'skipped':len(tested.skipped),'successful':tested.wasSuccessful(),'toy_static_Adam_recipe_steps_in_one_test':80})
  assert tested.testsRun==18 and tested.wasSuccessful() and len(tested.skipped)==0
  assert result['steps'][0]['report']['native_reload_max_error']==0
  for item in manifest['files']:assert digest((SRC/item['path']).read_bytes())=={k:item[k] for k in ('bytes','sha256')}
  result['completed']=True
 except BaseException as exc:
  error={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}
 finally:
  result.update(error=error,CPU_seconds_before_RESULT=time.process_time()-cpu,wall_seconds_before_RESULT=time.monotonic()-start,max_rss_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,timing_scope='result clocks before writing RESULT; terminal stdout includes fsync')
  write(control/'RESULT.json',result)
  fd=os.open(control,os.O_RDONLY|os.O_DIRECTORY);os.fsync(fd);os.close(fd)
  print(json.dumps({'completed':result['completed'],'result':digest((control/'RESULT.json').read_bytes()),'CPU_seconds_after_result_fsync':time.process_time()-cpu,'wall_seconds_after_result_fsync':time.monotonic()-start,'model_scope':'synthetic 128-unit toy only; no production checkpoint or full native science reproduction'}),flush=True)
  signal.alarm(0)
 if not result['completed']:return 1
 return 0
if __name__=='__main__':raise SystemExit(main())

