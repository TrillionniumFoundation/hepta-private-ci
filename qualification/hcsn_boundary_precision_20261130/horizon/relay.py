"""A strictly continuous terminal-wall relay and a one-register causal memory extension."""
import json
from pathlib import Path
import torch

HERE=Path(__file__).resolve().parent


def run():
    torch.set_num_threads(1)
    t=json.loads((HERE.parent/"margin_spectrum"/"tables.json").read_text())
    table=(torch.tensor(t["full"],dtype=torch.float64)-t["center"])/t["scale"]
    bits=(torch.arange(64)[:,None]>>torch.arange(5,-1,-1))&1

    def quoted(u):
        # Five fair drives; an affine subfamily of the trained paper's finite six-tick receiver.
        q=.2+.6*u
        kernel=torch.where(bits[:,-1].bool(),q[...,None],1-q[...,None])/32
        return kernel@table

    origin=quoted(torch.tensor(0.,dtype=torch.float64))
    gain=quoted(torch.tensor(1.,dtype=torch.float64))-origin
    def relay(u):
        return (quoted(u)-origin)/gain
    gen=torch.Generator().manual_seed(37991)
    x=torch.rand(10,128,dtype=torch.float64,generator=gen,requires_grad=True)
    gate=torch.rand(10,128,dtype=torch.float64,generator=gen)
    gate[:,0]=1;gate[:,1:32]=0
    state=torch.zeros(10,dtype=x.dtype);gold=state.clone();err=0.;snapshot=None
    for i in range(128):
        raw=(1-gate[:,i])*state+gate[:,i]*x[:,i]
        # Only the physical quote crosses the port; receiver reconstructs prior to next step.
        state=relay(raw)
        gold=(1-gate[:,i])*gold+gate[:,i]*x[:,i]
        err=max(err,float((state-gold).abs().max().detach()))
        if i==31:snapshot=state
    grad=torch.autograd.grad(snapshot.sum(),x)[0]
    assert err<1e-12 and (grad[:,0]-1).abs().max()<1e-12 and grad[:,1:].abs().max()==0
    record=dict(seed=37991,calibrated_normalized_wall_at_zero=origin.item(),calibrated_normalized_slope=gain.item(),
        batches=10,ticks=128,full_recursion_linf_error=err,
        hold_for_31_ticks_last_value_error=float((snapshot.detach()-x.detach()[:,0]).abs().max()),
        derivative_error_first=float((grad[:,0]-1).abs().max()),
        derivative_all_later_linf=float(grad[:,1:].abs().max()),trainable_parameters=0)
    (HERE/"relay.json").write_text(json.dumps(record,indent=2)+"\n")


if __name__=="__main__":
    run()
