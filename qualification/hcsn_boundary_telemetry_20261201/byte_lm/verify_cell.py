"""Check compiled paths and reverse passes against independent hard-event Torch unrolling."""
import argparse
import json
from pathlib import Path
import sys
import numpy as np
import torch
from language import ARMS, ByteModel, FusedCell, load_fused
from compensated import advance, observe
from models import Surrogate


def audit(lib):
    load_fused(lib)
    torch.set_num_threads(1)
    torch.manual_seed(41419)
    out=[]
    for dtype in (torch.float64,torch.float32):
        for mode in (0,1,2):
            d=torch.empty(5,64,11,dtype=dtype).uniform_(.151,1.849).requires_grad_(True)
            cot=torch.randn_like(d)
            y=FusedCell.apply(d,mode)
            grad,=torch.autograd.grad((y*cot).sum(),d)
            v=torch.zeros_like(d[:,0]);trace=torch.zeros_like(v);answers=[]
            hits=0
            for x in d.unbind(1):
                tentative=x+(v-x)*np.exp(-.2)
                if mode==0:
                    hits+=int((tentative>=.5).sum())
                    v,trace=advance(v,trace,x,1);answers.append(observe(v,trace,'phase'))
                elif mode==1:
                    trace=trace*np.exp(-.2)+2*(-np.expm1(-.2))*x;answers.append(trace)
                else:
                    s=Surrogate.apply(tentative-.5);v=tentative*(1-s);trace=np.exp(-.2)*trace+s
                    hits+=int(s.sum());answers.append(trace)
            ref=torch.stack(answers,1)
            ref_grad,=torch.autograd.grad((ref*cot).sum(),d)
            fwd=float((y-ref).abs().max().detach());back=float((grad-ref_grad).abs().max())
            assert fwd<(1e-9 if dtype==torch.float64 else 1.e-4)
            assert back<(2e-8 if dtype==torch.float64 else .002)
            out.append(dict(dtype=str(dtype),mode=mode,max_forward_diff=fwd,max_vjp_diff=back,hits=hits))
    # Numerical finite differences on a scalar path, away from branch-switch equalities.
    torch.manual_seed(7603)
    d=torch.empty(1,24,3,dtype=torch.float64).uniform_(.65,1.65).requires_grad_(True)
    w=torch.randn_like(d)
    f=lambda v:(FusedCell.apply(v,0)*w).sum()
    g,=torch.autograd.grad(f(d),d)
    n=torch.randn_like(d);n=n/n.norm();eps=1e-6
    numerical=float((f(d+eps*n)-f(d-eps*n)).detach()/(2*eps))
    analytic=float((g*n).sum());assert abs(numerical-analytic)<1e-7
    # Prefix invariance ensures every logit uses only bytes already observed.
    causal={}
    for arm in ARMS:
        net=ByteModel(arm).eval();x=torch.randint(0,256,(2,32))
        with torch.no_grad():
            base=net(x)
            x[:,12:]=(x[:,12:]+13)%256
            diff=float((base[:,:12]-net(x)[:,:12]).abs().max())
        assert diff<2e-6;causal[arm]=diff
    return dict(vjp=out,finite_difference_error=abs(numerical-analytic),causality_max=causal)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('lib',type=Path);a=p.parse_args()
    print(json.dumps(audit(a.lib),indent=2))
