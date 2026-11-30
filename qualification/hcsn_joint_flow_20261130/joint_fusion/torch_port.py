"""Differentiable within-window two-input event law on finite regular ranges."""
import json
from pathlib import Path
import torch

def joint_cells(margins, log_weights, horizon):
    """Positive non-equal log margins, standardized diffusion, three mixture logits."""
    a,b=margins.unbind(-1)
    t=torch.as_tensor(horizon,device=a.device,dtype=a.dtype)
    p=torch.erfc(a/torch.sqrt(2*t));q=torch.erfc(b/torch.sqrt(2*t))
    width=a+b
    k=torch.arange(1,100,2,device=a.device,dtype=a.dtype)
    s=(4/torch.pi)*(torch.sin(torch.pi*(b/width)[...,None]*k)*
        torch.exp(-t[...,None]/2*(torch.pi*k/width[...,None]).square())/k).sum(-1)
    port=torch.stack((p*q,torch.minimum(p,q),p+q-1+s),dim=-1)
    both=(port*torch.softmax(log_weights,dim=-1)).sum(-1)
    return torch.stack((1-p-q+both,p-both,q-both,both),dim=-1)

def verify():
    x=torch.tensor([.65,.9],dtype=torch.float64,requires_grad=True)
    w=torch.tensor([.1,.5,-.3],dtype=torch.float64,requires_grad=True)
    t=torch.tensor(.8,dtype=torch.float64,requires_grad=True)
    cost=torch.tensor([.6,-.25,.12,.73],dtype=torch.float64)
    def f(x,w,t):return joint_cells(x,w,t)@cost
    diff=[]; all_derivatives=[]
    result=f(x,w,t)
    for k,(v,grad) in enumerate(zip([x,w,t],torch.autograd.grad(result,[x,w,t]))):
        for i,element in enumerate(grad.flatten()):
            direction=torch.zeros_like(v);direction.flatten()[i]=1
            inputs=[z.detach() for z in [x,w,t]]
            inputs[k]=v.detach()+1e-5*direction;plus=float(f(*inputs))
            inputs[k]=v.detach()-1e-5*direction;minus=float(f(*inputs))
            fd=(plus-minus)/2e-5;diff.append(abs(float(element)-fd))
            all_derivatives.append(dict(variable=k,index=i,autograd=float(element),central=fd))
    assert max(diff)<1e-9
    Path(__file__).with_name('gradients.json').write_text(json.dumps(dict(prob=joint_cells(x,w,t).detach().tolist(),
        max_abs_error=max(diff),derivatives=all_derivatives),indent=2)+'\n')
if __name__=='__main__':verify()
