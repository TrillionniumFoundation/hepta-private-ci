"""Same-runtime synthetic qualification before any real model work or update."""
import hashlib
import os
from pathlib import Path
import platform
import time
import traceback
import numpy as np
import matched_core as c
from torch_baseline import projected_adam
from execution_io import dump

def qualify(path):
    import torch
    assert not path.exists();begin=time.process_time();wall=time.perf_counter()
    record={'qualified':False,'failure':None,'domains':[],'real_model_calls':0,'real_updates':0,'synthetic_Torch_updates':0,
            'synthetic_NumPy_updates':0,'active':None,'torch':torch.__version__,'numpy':np.__version__,'python':platform.python_version(),
            'threads':torch.get_num_threads(),'affinity':sorted(os.sched_getaffinity(0)),
            'source_SHA256':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in [Path(__file__),Path(c.__file__),Path(__file__).with_name('torch_baseline.py')]}}
    try:
        assert torch.get_num_threads()==1 and len(os.sched_getaffinity(0))==1
        H=np.array([[1.,2.,0.],[0.,1.,3.],[2.,-1.,0.],[1.,0.,1.]])
        T=np.array([[1.,2.],[3.,-1.],[2.,1.],[1.,4.]])
        W=np.array([[.3,.2,-.7],[-.5,.25,.6]],dtype=np.float32)
        stats=c.exact_statistics(H,T);R=c.shared_radius(W,stats,1)['radius']
        for rows in [(0,1),(1,)]:
            probe=np.arange(len(rows)*3,dtype=np.float64).reshape(len(rows),3)*.013-.02
            D=torch.tensor(probe,dtype=torch.float64,requires_grad=True);G=torch.tensor(stats['G']);N=torch.tensor(stats['N'][list(rows)])
            loss=.5*(D*(D@G)).sum()-(D*N).sum()+float(stats['C_exact'])
            actual=torch.autograd.grad(loss,D)[0].detach().numpy();explicit=probe@stats['G']-stats['N'][list(rows)]
            raw=((torch.tensor(H)@D.T-torch.tensor(T[:,list(rows)]))**2).sum()/(2*len(H))
            rawgrad=torch.autograd.grad(raw,D)[0].detach().numpy()
            error=max(float(np.abs(actual-explicit).max()),float(np.abs(actual-rawgrad).max()))
            assert error<=2.**-38*max(1.,float(np.abs(explicit).max()))
            expected,na=c.numpy_adam_reference(stats,rows,R,16);record['synthetic_NumPy_updates']+=na['updates']
            def progress(event):
                record['active']={'rows':list(rows),**event};dump(path.with_name('TORCH_QUALIFICATION_PROGRESS.json'),record)
            value,audit=projected_adam(stats,rows,R,progress=progress,steps=16)
            record['synthetic_Torch_updates']+=audit['actual_updates']
            difference=float(np.linalg.norm(value-expected))
            assert audit['actual_updates']==16 and difference<=2.**-30*R,'ADAM_REFERENCE'
            record['domains'].append({'rows':list(rows),'gradient_max_error':error,'Adam_difference':difference,'R':R,'fit':audit})
        record['qualified']=True;record['active']=None
    except BaseException as e:
        record['failure']={'type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc(),'inflight_rule':'intent without completion allows at most one uncertain active update'};raise
    finally:
        record.update(CPU_seconds=time.process_time()-begin,wall_seconds=time.perf_counter()-wall);dump(path,record)
    return record
