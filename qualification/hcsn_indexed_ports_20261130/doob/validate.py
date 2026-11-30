"""Directional finite differences through a transmitted actual contract boundary."""
import json
from pathlib import Path
import sys

import torch
from torch_cell import TwoLayerBoundaryPort,count_tail,dual_drift,prices


def run(device):
    torch.set_default_dtype(torch.float64)
    def t(x):
        return torch.tensor(x,device=device,dtype=torch.float64)
    x=t(.35);eta=t(3.);eta.requires_grad_()
    noise,tmax,reset,dead=[t(v) for v in [.45,1.,.24,.08]]
    probabilities=[]
    for n in [1,2,3]:
        value=count_tail(x,eta,noise,tmax,reset,dead,n)
        derivative=torch.autograd.grad(value,eta)[0].item()
        probabilities.append([value.item(),derivative])
    eps=1.e-5
    model=TwoLayerBoundaryPort().to(device=device,dtype=torch.float64)
    a=t([.18,.35,.25,.61]);a.requires_grad_()
    v=t([.37,.30,.55,.41]);weights=t([.8,-.4,1.2,.3])
    def target():
        wall,activity=model(a,v)
        return (activity*weights).sum()
    gs=torch.autograd.grad(target(),[a]+list(model.parameters()))
    checks={}
    for (name,parameter),g in zip([('sender_margin',a)]+list(model.named_parameters()),gs):
        vec=torch.ones_like(parameter) if parameter.ndim==0 else t([.27,-.51,.48,.66])
        with torch.no_grad():
            orig=parameter.detach().clone()
            parameter.copy_(orig+eps*vec);p=target().item()
            parameter.copy_(orig-eps*vec);m=target().item()
            parameter.copy_(orig)
        exact=(g*vec).sum().item()
        checks[name]={'autograd':exact,'central_difference':(p-m)/(2*eps),'abs_difference':abs(exact-(p-m)/(2*eps))}
    assert max(s['abs_difference'] for s in checks.values())<1.e-8
    test=torch.linspace(.01,1.2,32,device=device,requires_grad=True)
    e,p=prices(test,t(1.))
    d=torch.autograd.grad((e+eta*p).sum(),test)[0]
    error=(noise.square()*d/(e+2+eta*p)-dual_drift(test,eta,noise)).abs().max().item()
    assert error<1.e-12
    return {'device':str(device),'gradient_of_prices_drift_error':error,'tails_and_eta_derivatives':probabilities,
            'transmitted_log_wall':model(a,v)[0].detach().cpu().tolist(),'end_to_end_checks':checks}


if __name__=='__main__':
    devices=['cpu']+(['cuda'] if torch.cuda.is_available() else [])
    results={'torch':str(torch.__version__),'gpu':torch.cuda.get_device_name(0) if 'cuda' in devices else None,
             'devices':[run(device) for device in devices]}
    Path(sys.argv[1]).write_text(json.dumps(results,indent=2)+'\n')
    print(json.dumps(results),flush=True)
