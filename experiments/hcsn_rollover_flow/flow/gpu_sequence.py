"""Independent Torch autograd comparison for dual-contact BPTT on GPU."""
import time
import json
from pathlib import Path
import torch
import numpy as np
from flow.kernel import BASE, SCALE, LOOK, CENTER, DT, EPS, flow, vjp, terms

if __name__=='__main__':
    assert torch.cuda.is_available()
    torch.backends.cuda.matmul.allow_tf32 = False
    device='cuda'
    torch.manual_seed(217)
    T = torch.tensor(LOOK,dtype=torch.float32,device=device)
    def layer(u,mode):
        s=torch.zeros_like(u[:,0])
        h=s+float(terms(np.zeros((1,)),'hx',1.5)[1][0])
        out=[]
        for z in u.unbind(dim=1):
            if mode=='hx':
                j=(s+CENTER+8)*SCALE
                ix=j.long()
                a,b,c,e,f,g,h1,h2=T[ix].unbind(-1)
                dx=j-ix
                k=a+dx*(b+dx*(c+dx*e))
                r=1.5*(f+dx*(g+dx*(h1+dx*h2)))
                s,h=s+DT*(-k*s-r+h+z),h+DT*EPS*(r-h)
                out.append(s)
            elif mode=='tanh':
                s=torch.tanh(.8*s+z)
                out.append(s)
            else:
                v=.8*s+z
                t=torch.sigmoid(6*(v-.3))
                spike=(v>.3).float()+t-t.detach()
                s=v-.3*spike
                out.append(spike)
        return torch.stack(out,1)

    def measure(u,g,mode):
        def group():
            u.grad=None
            out=layer(u,mode)
            out.backward(g)
        for _ in range(2):
            group()
        torch.cuda.synchronize()
        u.grad=None
        base=torch.cuda.memory_allocated()
        torch.cuda.reset_peak_memory_stats()
        ms=[]
        for _ in range(5):
            t=time.perf_counter()
            group()
            torch.cuda.synchronize()
            ms.append(round((time.perf_counter()-t)*1e3,4))
        return {'ms':ms,'peak_bytes':torch.cuda.max_memory_allocated()-base}

    record=dict(device=torch.cuda.get_device_name(),torch=str(torch.__version__),checks=[],timing=[])
    for length in (12,48,192,768):
        u=(.18*torch.randn(32,length,64,device=device)).requires_grad_(True)
        g=torch.randn_like(u)
        subset=u[:4,:,:8].detach().contiguous().requires_grad_(True)
        back=g[:4,:,:8].contiguous()
        out=layer(subset,'hx')
        out.backward(back)
        a,tape=flow(subset.detach().cpu().numpy().astype('d'),'hx',1.5,True)
        b=vjp(back.cpu().numpy().astype('d'),tape)
        def err(v,w):
            val=v.detach().cpu().numpy()
            return float(np.linalg.norm(val-w)/np.linalg.norm(w))
        record['checks'].append([length,err(out,a),err(subset.grad,b),float(np.abs(a).max())])
        for mode in ('hx','tanh','lif'):
            record['timing'].append([length,mode,measure(u,g,mode)])
        Path('result.json').write_text(json.dumps(record,allow_nan=False))
