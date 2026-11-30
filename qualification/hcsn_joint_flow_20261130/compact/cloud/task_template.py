"""GPU/CPU replay of actual COCO local edit heads and gradients at the original keys."""
import base64
import hashlib
import io
import json
from pathlib import Path
from time import perf_counter
import numpy as np
import torch

def graph(x,w,b,c,r,delta,curve,kind):
    base=torch.nn.functional.linear(x,w,b)
    if kind=='parent': return base
    u=(1-((x[:,None,:]-c)**2).sum(-1)/(r*r)).clamp(0,1)
    if kind=='square': return base+u.square()@delta
    i=(u*len(curve)).long().clamp(max=len(curve)-1)
    dx=u*.4-i.to(x.dtype)*(.4/len(curve))
    a,b_,c_,d=curve[i].unbind(-1)
    v=(((a*dx+b_)*dx+c_)*dx+d).clamp(0,1)
    return base+v@delta


def main():
    if not torch.cuda.is_available() or 'T4' not in torch.cuda.get_device_name(0):
        raise RuntimeError('registered device is an NVIDIA T4')
    torch.set_num_threads(1)
    torch.backends.cuda.matmul.allow_tf32=False
    packed=base64.b64decode('__PACKED_B64__')
    digest=hashlib.sha256(packed).hexdigest()
    assert digest=='__PACKED_SHA__'
    data=np.load(io.BytesIO(packed))
    rows={}
    for seed in (17,41,73):
        rows[seed]={}
        fields=[f'key_{seed}',f'W_{seed}',f'b_{seed}',f'centers_{seed}',f'radii_{seed}',f'deltas_{seed}','curve']
        reference={}
        for label,dev,dtype in [('cpu64','cpu',torch.float64),('gpu32','cuda',torch.float32),('gpu16','cuda',torch.float16)]:
            x,w,b,c,r,delta,curve=[torch.as_tensor(data[t],dtype=dtype,device=dev) for t in fields]
            result={}
            for kind in ('parent','equity','square'):
                x=x.detach().requires_grad_()
                args=(w,b,c,r,delta,curve,kind)
                y=graph(x,*args)
                # Fixed task-independent cotangent, exercising all state dimensions.
                cot=torch.linspace(-.5,.5,y.shape[1],device=dev,dtype=dtype)
                grad=torch.autograd.grad((y*cot).sum(),x)[0]
                yy,gg=[z.detach().double().cpu().numpy() for z in (y,grad)]
                if label=='cpu64':reference[kind]=(yy,gg)
                y0,g0=reference[kind]
                block={}
                if dev=='cuda':
                    with torch.no_grad():
                        for n in (80,1280):
                            xx=x.detach().repeat(n//len(x),1)
                            for _ in range(5):graph(xx,*args)
                            torch.cuda.synchronize()
                            samples=[]
                            for _ in range(9):
                                t=perf_counter()
                                for _ in range(12):graph(xx,*args)
                                torch.cuda.synchronize()
                                samples.append((perf_counter()-t)/12)
                            block[str(n)]=float(np.median(samples))
                parent=graph(x,w,b,c,r,delta,curve,'parent').detach()
                result[kind]=dict(finite=bool(np.isfinite(yy).all() and np.isfinite(gg).all()),
                    max_vs_cpu64_forward=float(np.max(abs(yy-y0))),
                    max_vs_cpu64_vjp=float(np.max(abs(gg-g0))),
                    protected_train_raw_bit_equal=bool(torch.equal(parent[:32],y[:32])),
                    forward_seconds=block)
            rows[seed][label]=result
    result=dict(device=torch.cuda.get_device_name(0),torch_version=str(torch.__version__),
        cuda_version=str(torch.version.cuda),data_sha256=digest,rows=rows)
    Path('result.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print('Completed GPU forward and input VJPs', result['device'], flush=True)
if __name__=='__main__':main()
