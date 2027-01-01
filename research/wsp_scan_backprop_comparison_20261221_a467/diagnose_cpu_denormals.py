"""Fixed input timing/gradient diagnostic; no optimizer and no test arrays."""
from pathlib import Path
import hashlib,json,os,sys,time
for name in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[name]='1'
root=Path('/home/agent/.cache/wsp-scan-bp-run-a467-v1/wsp_scan_bp_work')
sys.dont_write_bytecode=True
sys.path.insert(0,str(root/'upstream'))
import numpy as np
import torch
from weightcode.baselines.instance_io import load_instance
from weightcode.baselines.fit import seqgrad as SG
from weightcode.common.identity import params_sha256
instance=load_instance(root/'downloads/hf/weights/instances/ncc5c260f')
assert instance.params_sha256=='9cee872c639d5d419cf759c9cff80ec86462b5533fdb64252220efd0a93126bc'
assert params_sha256(instance.evidence)=='9806cdd3425e394089f2083f147c6a3957e97e54fac2923dee346838f3504255'
x=torch.from_numpy(np.concatenate([instance.evidence['x_prim'],instance.evidence['x_old']]))
y=torch.from_numpy(np.concatenate([instance.evidence['y_prim'],instance.evidence['y_old']]))
torch.set_num_threads(2);torch.set_num_interop_threads(1)
rows=[];gradients=[]
for flush in (False,True):
    supported=torch.set_flush_denormal(flush)
    model=SG.rebuild(instance.params)
    start=time.monotonic();cpu=time.process_time()
    loss=SG.token_loss(model,x,y); loss.backward()
    elapsed=time.monotonic()-start;used=time.process_time()-cpu
    g=np.concatenate([p.grad.detach().numpy().ravel().copy() for p in model.parameters()])
    gradients.append(g)
    row={'flush_denormal':flush,'supported':supported,'wall_seconds':elapsed,'cpu_seconds':used,
         'loss':float(loss.detach()),'gradient_max_abs':float(np.max(np.abs(g))),
         'gradient_nonzero':int(np.count_nonzero(g)), 'gradient_sha256':hashlib.sha256(g.tobytes()).hexdigest()}
    rows.append(row);print(json.dumps(row),flush=True)
delta=np.asarray(gradients[0],dtype=np.float64)-np.asarray(gradients[1],dtype=np.float64)
result={'schema':'scan-fixed-input-cpu-denormal-diagnostic-v1','completed':True,'rows':rows,
        'max_abs_gradient_difference':float(np.max(np.abs(delta))),
        'l2_gradient_difference':float(np.linalg.norm(delta)),'gradient_arrays_differ':not np.array_equal(gradients[0],gradients[1]),
        'model_forward_calls':2,'forward_rows':130,'backward_calls':2,'optimizer_steps':0,
        'test_arrays_read':False,'candidate_selection':False,'running_baseline_modified':False}
out=Path('/home/agent/.cache/wsp-scan-bp-run-a467-v1/DENORMAL_DIAGNOSTIC.json')
with out.open('xb') as stream:stream.write((json.dumps(result,indent=2,sort_keys=True)+'\n').encode())
print(json.dumps(result),flush=True)
