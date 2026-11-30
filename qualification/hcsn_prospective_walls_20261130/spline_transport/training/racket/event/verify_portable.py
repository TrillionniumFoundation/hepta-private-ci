"""Record device/kernel precision and higher derivatives independently of the task labels."""
import argparse
import json
from pathlib import Path
import time
import numpy as np
import torch
import port
from portable import FourUnitTensor

def main():
    p=argparse.ArgumentParser();p.add_argument('--device',default='cpu');p.add_argument('--result',type=Path,required=True)
    a=p.parse_args();dev=torch.device(a.device);torch.set_num_threads(1);torch.set_num_interop_threads(1)
    rand=np.random.default_rng(53219);raw_a=rand.uniform(.25,1.75,(1024,2));raw_b=rand.uniform(-.75,.75,(1024,2))
    records=[]
    for corr in (False,True):
        q,g=port.compute(raw_a,raw_b,corr)
        for dtype in (torch.float64,torch.float32):
            op=FourUnitTensor(dtype=dtype).to(dev)
            x=torch.tensor(raw_a,dtype=dtype,device=dev,requires_grad=True)
            b=torch.tensor(raw_b,dtype=dtype,device=dev,requires_grad=True)
            z=op(x,b,corr);gx,gb=torch.autograd.grad(z.sum(),(x,b),create_graph=True)
            zerr=float(abs(z.detach().cpu().numpy()-q).max())
            gerr=float(abs(torch.cat((gx,gb),1).detach().cpu().numpy()-g).max())
            lim=1e-10 if dtype==torch.float64 else 2e-5
            assert zerr<lim and gerr<lim
            gradgrad=None
            if dtype==torch.float64:
                xx=x[:3].detach().requires_grad_();bb=b[:3].detach().requires_grad_()
                gradgrad = torch.autograd.gradgradcheck(lambda ax,bx:op(ax,bx,corr),(xx,bb),eps=1e-5,atol=2e-8,rtol=3e-5)
                assert gradgrad
            xx=torch.tensor([[0.,.6],[-.1,.6]],dtype=dtype,device=dev,requires_grad=True)
            zz=op(xx,torch.zeros_like(xx),corr); gg=torch.autograd.grad(zz.sum(),xx)[0]
            assert bool(torch.all(gg==0) and torch.all(zz==1))
            records.append(dict(rho=-.5 if corr else 0,dtype=str(dtype),points=len(q),
                                  max_abs_value=zerr,max_abs_vjp_component=gerr,interior_gradgradcheck=gradgrad,
                                  absorbed_face_gradient_exact=True))
    a.result.write_text(json.dumps(dict(device=str(dev),torch=str(torch.__version__),records=records),indent=2)+'\n')
if __name__=='__main__':main()
