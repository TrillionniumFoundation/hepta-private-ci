"""Check the vectorized Torch propagation and discrete VJP against the admitted source."""
import argparse
import json
from pathlib import Path

import numpy as np
import torch
from lazy_check import load_model
from saved import check
from switch import phase


def compare(model):
    from carry_torch import carry
    rng = np.random.default_rng(611)
    engine, body = model[0].engine, model[1]
    m = dict(forward=0., input=0., gradient=0., gradients=0, trials=0)
    for steps in (1,4):
        for i in range(6):
            h = torch.tensor(rng.uniform(-1,1,(3,16)),requires_grad=True)
            u = torch.tensor(rng.uniform(-1,1,(3,1)),requires_grad=True)
            dx = torch.tensor(rng.normal(size=(3,16)))
            t = {k:v.detach().clone().requires_grad_() for k,v in body.items()}
            if i:
                with torch.no_grad():
                    for k,v in t.items():
                        v.copy_(torch.tensor(rng.uniform(-1 if "U_" in k else -3,
                                                         1 if "U_" in k else 3,v.shape)))
            pred = phase(torch,h,t['bias_0'],t['U_1'],t['bias_1'],u,t['U_0'],steps)
            ref = (carry(engine,-.2+.1*h.reshape(3,2,4,2),u,t,steps=steps).reshape(3,16)+.2)/.1
            m['forward'] = max(m['forward'],(pred-ref).detach().abs().max().item())
            vals = (h,u,*t.values())
            g1,g2 = (torch.autograd.grad(y,vals,dx) for y in (pred,ref))
            for j,(x,y) in enumerate(zip(g1,g2,strict=True)):
                k = 'input' if j<2 else 'gradient'
                m[k] = max(m[k],(x-y).abs().max().item())
                m['gradients'] += x.numel()
            m['trials'] += 1
    check(max(m["forward"],m["input"],m["gradient"])<1e-9,"phase mismatch")
    return m


if __name__=="__main__":
    p = argparse.ArgumentParser()
    for n in ("case","out","result"):
        p.add_argument(n,type=Path)
    p.add_argument('--original',type=Path)
    a = p.parse_args()
    a.out.mkdir(mode=0o700)
    model,_,guard = load_model(a.case,a.out,a.original)
    m = compare(model)
    guard()
    with a.result.open('x') as f:
        print(json.dumps(m,sort_keys=True,indent=2,allow_nan=False),file=f)
    print(m)
