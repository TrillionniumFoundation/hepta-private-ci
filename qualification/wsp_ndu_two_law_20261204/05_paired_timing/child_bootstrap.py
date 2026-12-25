
import sys,os,json,time,platform,hashlib,runpy
from pathlib import Path
start=time.perf_counter();cpu=time.process_time()
script=Path(sys.argv[1]);argv=json.loads(sys.argv[2]);metadata=Path(sys.argv[3])
import numpy,scipy
from threadpoolctl import threadpool_info
before=threadpool_info()
assert len(os.sched_getaffinity(0))==1
assert all(p.get('num_threads')==1 for p in before)
record={'python':sys.version,'numpy':numpy.__version__,'scipy':scipy.__version__,
 'platform':platform.platform(),'cpu_affinity':sorted(os.sched_getaffinity(0)),
 'thread_environment':{k:os.environ[k] for k in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','BLIS_NUM_THREADS','VECLIB_MAXIMUM_THREADS']},
 'threadpools_before':before,'script_sha256':hashlib.sha256(script.read_bytes()).hexdigest(),
 'argv':[str(script)]+argv}
metadata.write_text(json.dumps(record,indent=2,sort_keys=True)+'\n')
sys.argv=[str(script)]+argv
try:
 runpy.run_path(str(script),run_name='__main__')
finally:
 record.update(threadpools_after=threadpool_info(),bootstrap_wall_seconds=time.perf_counter()-start,bootstrap_cpu_seconds=time.process_time()-cpu)
 metadata.write_text(json.dumps(record,indent=2,sort_keys=True)+'\n')
