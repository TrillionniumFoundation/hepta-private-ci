"""Independent directional derivative checks against the released native PyTorch cell."""
import json
from pathlib import Path
import sys

import numpy as np
import torch
from sensitivity import archive, step, initial

sys.path.insert(0,str(archive.resolve())+'/stage')
from literal_fv import FinancialChannelFVNetwork
from hepta_spiking.network import PopulationState


def check(w,full):
    net=FinancialChannelFVNetwork(1,1,1,layers=1,atoms=12,risk_channel='american_put' if full else 'off',dtype=torch.float64)
    cell=net.cells[0]
    with torch.no_grad():
        cell.input_projection.weight.fill_(1);cell.input_projection.bias.zero_();cell.recurrent.weight.fill_(w)
    def native(z,x):
        p=z[:12].reshape(1,1,-1)
        state=PopulationState(p,1-p.sum(-1),z[12:13].view(1,1),z[13:14].view(1,1),z[14:15].view(1,1))
        r=cell.step(x.view(1,1),state)
        return torch.cat([r.active.flatten(),r.log_boundary.flatten(),r.equity.flatten(),r.credit_loss.flatten()])
    rng=np.random.default_rng(9286);z=initial(full);worst={k:0. for k in ('forward','VJP','JVP')}
    for t in range(90):
        x=-.85 if t<30 else .65 if t<48 else 0.
        if t in (0,18,47,48,70,89):
            d=rng.normal(size=(1,15));dx=rng.normal(size=1)
            # The zero-risk implementation writes its quote identically to zero.
            # The released generic step still accepts a manually injected old quote.
            if not full:d[0,-1]=0.
            probe=torch.tensor(rng.normal(size=15));tz=torch.tensor(z,requires_grad=True);tx=torch.tensor(x,requires_grad=True)
            target,direction=step(z,x,w,full,d,dx)
            out=native(tz,tx);gz,gx=torch.autograd.grad(out@probe,(tz,tx));vjp=float(gz@torch.tensor(d[0])+gx*dx[0]);ref=float(probe@torch.tensor(direction[0]))
            _,jvp=torch.autograd.functional.jvp(native,(tz,tx),(torch.tensor(d[0]),torch.tensor(dx[0])))
            worst['forward']=max(worst['forward'],float(np.max(np.abs(target-out.detach().numpy()))));worst['VJP']=max(worst['VJP'],abs(vjp-ref));worst['JVP']=max(worst['JVP'],float(np.max(abs(direction[0]-jvp.detach().numpy()))))
        z=step(z,x,w,full)
    return worst


if __name__=='__main__':
    torch.set_num_threads(1);torch.set_default_dtype(torch.float64)
    r={f'{w}-{full}':check(w,full) for w in (.1,6.) for full in (True,False)}
    print(json.dumps(r,indent=2)); assert max(v for s in r.values() for v in s.values())<1e-8
