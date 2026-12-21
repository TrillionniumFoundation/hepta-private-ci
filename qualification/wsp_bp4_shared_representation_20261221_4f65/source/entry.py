"""Resource-constrained worker entry; no model, array or optimizer imports."""
import json, os, resource, sys, time, traceback
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from value_io import need, checked_file, canonical
from contract import KEY, validate_protocol
from durability import sync_directory
from runtime_guard import runtime_denials_and_inventory

def main():
 start=time.process_time();wall=time.monotonic();worker_invoked=False;p=None;result=None;pin=None
 try:
  path=Path(sys.argv[1]).resolve();pin=dict(path=str(path),bytes=int(sys.argv[2]),sha256=sys.argv[3])
  p=json.loads(checked_file(pin));validate_protocol(p)
  need(str(Path(sys.executable).resolve())==p['Python_binary']['path'],'frozen Python executable')
  checked_file(p['Python_binary'])
  for source in p['source_pins'].values():checked_file(source)
  for source in p['all_input_pins']+p['control_dependency_pins']:checked_file(source)
  lim=p['limits'];expected={resource.RLIMIT_CPU:tuple(lim['CPU_soft_hard_seconds']),
    resource.RLIMIT_AS:(lim['address_space_bytes'],)*2,resource.RLIMIT_FSIZE:(lim['file_bytes'],)*2,
    resource.RLIMIT_NOFILE:(64,64),resource.RLIMIT_CORE:(0,0)}
  need(all(resource.getrlimit(k)==v for k,v in expected.items()),'frozen child process limits')
  need(os.sched_getaffinity(0)==set(lim['CPU_affinity']) and os.getpriority(os.PRIO_PROCESS,0)==15,'one declared CPU/nice15')
  guard,denied=runtime_denials_and_inventory()
  def forbid_numerical_import(event,args):
   if event=='import' and args and str(args[0]).split('.')[0] in ('numpy','torch','scipy','clarabel'):
    denied.append('forbidden numerical library:'+str(args[0]));raise PermissionError('pure saved-value diagnostic')
  sys.addaudithook(forbid_numerical_import)
  from worker_once import run
  worker_invoked=True;result=run(p,pin,guard,denied);ok=result['scientific_completed']
  terminal=dict(status='WORKER_RETURNED',worker_invoked=True,scientific_completed=ok,
    worker_counts=result['counts'],entry_process_cpu_total_seconds=time.process_time(),
    entry_cpu_increment_seconds=time.process_time()-start,entry_wall_seconds=time.monotonic()-wall)
 except BaseException as error:
  ok=False;terminal=dict(status='ENTRY_FAILURE',worker_invoked=worker_invoked,error=repr(error),
    traceback=traceback.format_exc(),scientific_completed=False,scientific_calls_known_zero=not worker_invoked,
    entry_process_cpu_total_seconds=time.process_time(),entry_wall_seconds=time.monotonic()-wall)
 terminal.update(schema='wsp.bp4-representation.worker-entry.v1',scientific_key=KEY,protocol=pin)
 if type(p) is dict:
  target=Path(p['execution_root'])/'ENTRY_RESULT.json'
  with target.open('xb') as f:f.write(canonical(terminal)+b'\n');f.flush();os.fsync(f.fileno())
  sync_directory(target.parent)
 print(json.dumps(dict(status=terminal['status'],scientific_completed=ok,worker_invoked=worker_invoked)),flush=True)
 return 0 if ok else 1
if __name__=='__main__':raise SystemExit(main())
