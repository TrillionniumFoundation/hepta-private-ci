"""Run the original HCSN for the real Git source panel; no target labels are supplied."""
from pathlib import Path
import hashlib
import json
import os
import sys
import time
import numpy as np

base = Path.cwd()
provider = Path('/home/qian-qi/hepta-portable-frozen-hcsn-numeric-provider-20261209-v1/provider')
sys.path.insert(0,str(provider))
from frozen_hcsn import FrozenDynamics

def digest(b): return hashlib.sha256(b).hexdigest()
inp=base/'HCSN-DRIVES.npz'
assert digest(inp.read_bytes())=='b8609f41992a45f50038e3cf1cb26a88ec91930877621734da05f51f3f86658c'
assert all(os.environ.get(k)=='1' for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'))
args=np.load(inp,allow_pickle=False)
names=('full','reset','reversed')
assert set(args.files)==set(names)
model=FrozenDynamics(provider)
start=time.monotonic_ns()
cpu=time.process_time_ns()
outputs={};report={}
for name in names:
    drives=args[name]
    assert drives.shape==(369,8,4,5) and drives.dtype==np.float64 and np.isfinite(drives).all()
    values=[]
    with (base/(name+'-EVENTS.jsonl')).open('x') as log:
        for i,x in enumerate(drives):
            state,rec=model.transform(x)
            assert rec['first_tick']==40 and rec['last_tick']==48 and rec['steps']==8 and rec['reads']==1
            assert digest(np.asarray(state,dtype='<f8').tobytes())==rec['state_sha256']
            values.append(state.copy());log.write(json.dumps(dict(index=i,**rec),sort_keys=True)+'\n')
    outputs[name]=np.stack(values);report[name]=dict(shape=list(outputs[name].shape),states=len(values),ticks=8*len(values),digest=digest(outputs[name].astype('<f8').tobytes()))
    with (base/(name+'-STATES.npy')).open('xb') as f:np.save(f,outputs[name],allow_pickle=False)
    print('ARM',name,json.dumps(report[name]),flush=True)
out=dict(input=digest(inp.read_bytes()),provider=digest((provider/'frozen_hcsn.py').read_bytes()),arms=report,wall_ns=time.monotonic_ns()-start,cpu_ns=time.process_time_ns()-cpu,
        identical_full_reset_rows=int(np.all(outputs['full']==outputs['reset'],axis=(1,2)).sum()),identical_full_reverse_rows=int(np.all(outputs['full']==outputs['reversed'],axis=(1,2)).sum()),
        training_targets_opened=0,confirmation_targets_opened=0,external_effects=0)
(base/'TRANSFORMS.json').open('x').write(json.dumps(out,sort_keys=True,indent=2)+'\n');print('DONE',json.dumps(out,sort_keys=True),flush=True)

