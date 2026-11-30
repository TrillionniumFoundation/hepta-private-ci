"""Adjoint and reset checks for the compact Torch cell with dual financial quotes."""
import argparse
import json
from pathlib import Path

import numpy as np
import torch

from compact_torch import CompactTransport
from resolution_physics import VAR
from resolution_lm import load_file


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--compact',required=True,type=Path)
    p.add_argument('--pricing',required=True,type=Path)
    p.add_argument('--output',required=True,type=Path)
    args=p.parse_args()
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    source=load_file('compact_quote_reference',args.pricing)
    price=source.Prices(source.Contract(r=.065,payout=.02,sigma=np.sqrt(VAR)))
    spacing=.005
    grid=np.arange(901)*spacing
    scale=price.equity(.8)
    table=np.array([price.equity(x)/scale for x in grid])
    mids=grid[:-1]+spacing/2
    actual=np.array([price.equity(x)/scale for x in mids])
    mid_err=abs(actual-(table[:-1]+table[1:])/2)
    model=CompactTransport(table,spacing,price.gamma)
    rec=json.loads(args.compact.read_text())['trajectories']
    paths={k:v for split in rec.values() for k,v in split.items()}
    names=list(paths)
    inputs=torch.tensor([paths[n]['z'] for n in names],dtype=torch.float64,requires_grad=True)
    weights=torch.tensor([.31,-.47,1.2],dtype=torch.float64)
    clock=torch.linspace(.3,1.3,16,dtype=torch.float64)
    def obj(q):
        return (q*weights*clock[None,:,None]).mean(1).sum(-1)
    quotes,states=model(inputs,True)
    expected=np.array([paths[n]['method']['moments']['events'] for n in names])
    diff=float(np.max(abs(expected-quotes[:,:,2].detach().numpy())))
    assert diff<1e-10
    mass_drift=float((states[:,:,0].sum(-1)+quotes[:,:,2]-1.).detach().abs().max())
    assert mass_drift<2e-11
    derivative,=torch.autograd.grad(obj(quotes).sum(),inputs)
    assert torch.isfinite(derivative).all()
    dirs=torch.tensor(np.random.default_rng(812702).normal(size=inputs.shape),dtype=torch.float64)
    dirs=dirs/torch.linalg.vector_norm(dirs,dim=1,keepdim=True)
    expected_d=(derivative*dirs).sum(-1).detach().numpy()
    def numerical(h):
        with torch.no_grad():
            d=(obj(model(inputs+h*dirs))-obj(model(inputs-h*dirs)))/(2*h)
        return d.numpy()
    estimates={h:numerical(h) for h in [1e-4,1e-5,1e-6]}
    grad_rows={}
    for i,n in enumerate(names):
        grad_rows[n]=dict(ad=expected_d[i],finite={str(h):float(vals[i]) for h,vals in estimates.items()},
                          l2=float(torch.linalg.vector_norm(derivative[i])))
    # Probe the actual quote curve at the moment nodes along all tested paths.
    with torch.no_grad():
        ws,xs=model.atoms(states.reshape(-1,3,5))
        used_x=xs[ws>1e-15].numpy()
        tested=np.linspace(0,len(used_x)-1,min(2048,len(used_x)),dtype=int)
        true=np.array([price.equity(x)/scale for x in used_x[tested]])
        point_err=float(np.max(abs(np.interp(used_x[tested],grid,table)-true)))
        tweaked=inputs.detach().clone()
        tweaked[:,8:]=torch.flip(tweaked[:,8:],dims=(1,))
        causal=float((model(tweaked)[:,:8]-quotes[:,:8]).abs().max())
        assert causal==0
        s0=model.reset_moments[None].clone()
        s1,j1=model.step(s0,torch.zeros(1,dtype=torch.float64),inputs[0,:1])
        s2,j2=model.step(s1,j1,inputs[0,1:2])
        noreset,j2_check=model.step(s1,torch.zeros_like(j1),inputs[0,1:2])
        reset_error=float((s2-noreset-j1[:,None,None]*s0).abs().max())
        assert reset_error<1e-14 and torch.equal(j2,j2_check)
        assert torch.allclose(model.quote(s1,j1).squeeze(),quotes[0,0],atol=1e-12)
    # Closed-loop objective through bounded controls; target generated independently.
    teacher=torch.tensor([[-.8,.6,-.25,1.1,-.42,.3,1.35,-.85]],dtype=torch.float64)
    target=model(teacher).detach()
    raw=torch.zeros_like(teacher).requires_grad_()
    optimizer=torch.optim.Adam([raw],lr=.07)
    history=[]
    for i in range(121):
        optimizer.zero_grad(set_to_none=True)
        pred=model(2*torch.tanh(raw))
        loss=(pred-target).square().mean()
        if i%20==0:
            history.append([i,loss.item()])
        if i<120:
            loss.backward()
            optimizer.step()
    out=dict(inputs=len(names),frames=16,device='CPU float64',torch=str(torch.__version__),
             numpy_flux_error=diff,mass_max_error=mass_drift,reset_error=reset_error,
             prefix_error=causal,equity_lookup_spacing=spacing,
             equity_slope_at_reset_left=float((table[50]-table[49])/spacing),
             equity_slope_at_reset_right=float((table[51]-table[50])/spacing),
             equity_midpoint_max_error=float(mid_err.max()),equity_tested_atom_error=point_err,
             min_max_used_atom=[float(used_x.min()),float(used_x.max())],
             directional_abs_max={str(h):float(np.max(abs(v-expected_d))) for h,v in estimates.items()},
             directional_abs_median={str(h):float(np.median(abs(v-expected_d))) for h,v in estimates.items()},
             gradient_directions=grad_rows,closed_loop_mse=history,
             trained_control=(2*torch.tanh(raw)).detach().numpy().tolist()[0])
    assert history[-1][1]<history[0][1]/100
    args.output.write_text(json.dumps(out,allow_nan=False,separators=(',',':'))+'\n')
    print({k:v for k,v in out.items() if k!='gradient_directions'})


if __name__=='__main__':
    main()
