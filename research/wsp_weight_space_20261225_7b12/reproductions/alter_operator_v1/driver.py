from __future__ import annotations
import contextlib, io, json, runpy, sys, time, resource
from pathlib import Path

base=Path(__file__).resolve().parent
sys.path.insert(0,str(base/'upstream'))
start=time.monotonic();cpu=time.process_time()
out=io.StringIO();err=io.StringIO();code=0
with contextlib.redirect_stdout(out),contextlib.redirect_stderr(err):
    try: runpy.run_path(str(base/'upstream/examples/minimal_ridge.py'),run_name='__main__')
    except SystemExit as ex: code=int(ex.code or 0)
official_cpu=time.process_time()-cpu;official_wall=time.monotonic()-start
import numpy as np
import scipy
from wsp_cl.operators import ridge_map
A=np.eye(2); B=np.eye(2); key='fixed.layer'
Cn={key:np.diag([1.,0.])};Cg={key:np.eye(2)}
edited,_=ridge_map({key:(A,B)},Cn,Cg,1.,mu=1.)
rank=int(np.linalg.matrix_rank(edited[key][1]@edited[key][0]))
assert rank==1 and np.array_equal(edited[key][1],B)
singular='unexpected_success'
try: ridge_map({key:(A,B)},Cn,{key:np.zeros((2,2))},1.)
except np.linalg.LinAlgError: singular='LinAlgError'
assert singular=='LinAlgError'
result={'official_exit_code':code,'official_stdout':out.getvalue(),'official_stderr':err.getvalue(),
        'official_cpu_seconds':official_cpu,'official_wall_seconds':official_wall,
        'boundary_checks':{'rank_before':2,'rank_after':rank,'B_equal':True,'zero_guard_default_mu_singular':singular},
        'python':sys.version,'numpy':np.__version__,'scipy':scipy.__version__,
        'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        'model_forward_calls':0,'gradient_update_steps':0,'checkpoint_reads':0}
print(json.dumps(result,sort_keys=True))
raise SystemExit(code)
