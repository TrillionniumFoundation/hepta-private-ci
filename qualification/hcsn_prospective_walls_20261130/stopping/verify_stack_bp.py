"""Verify that chunked full-batch differentiation yields the same gradient at every physical edge."""
import argparse
import json
from pathlib import Path

import numpy as np
import torch

from stack_backprop import SCALE, WallStack
from stack_label_write import load_prices
from transition_timing import Layer


def main(path,checkpoint):
    layer=Layer()
    price=load_prices(path)
    model=WallStack(layer,price,151)
    rng=torch.Generator().manual_seed(99041)
    x=torch.randn((27,562),dtype=torch.float64,generator=rng)
    y=torch.eye(6,dtype=torch.float64)[torch.randint(6,(27,),generator=rng)]
    full=(model(x)-y).square().mean()
    true=torch.autograd.grad(full,model.coords)
    kernels=model.kernels()
    leaves=[v.detach().requires_grad_(True) for v in kernels]
    total=0.
    for i in range(0,len(x),7):
        loss=(model(x[i:i+7],leaves)-y[i:i+7]).square().sum()/y.numel()
        loss.backward()
        total+=float(loss.detach())
    chunked=torch.autograd.grad(kernels,model.coords,grad_outputs=[v.grad for v in leaves])
    diffs=[float(abs(a-b).max()) for a,b in zip(true,chunked)]
    if max(diffs)>1e-10 or abs(total-float(full.detach()))>1e-10:
        raise ValueError("physical gradient mismatch")
    report=dict(examples=len(x),maximum_per_parameter_absolute_gradient_error=diffs,
                physical_coordinates=[a.numel() for a in true],
                maximum_absolute_reference_gradient=[float(a.abs().max()) for a in true],
                loss_error=abs(total-float(full.detach())))
    if checkpoint is not None:
        saved=torch.load(checkpoint,map_location="cpu",weights_only=False)
        if saved["identity"]!=(151,"lbfgs",1.,(64,),7352,2947):
            raise ValueError("wrong training checkpoint")
        init=[p.detach().clone() for p in model.coords]
        model.load_state_dict(saved["model"])
        report["seed151_full_lbfgs_physical_logit_change_l2"]=[float((a.detach()-b).norm()*SCALE)
                                                               for a,b in zip(model.coords,init)]
    return report


if __name__=="__main__":
    arg=argparse.ArgumentParser(description=__doc__)
    arg.add_argument("upstream_pricer",type=Path)
    arg.add_argument("--local-final-checkpoint",type=Path)
    opt=arg.parse_args()
    torch.set_num_threads(1)
    print(json.dumps(main(opt.upstream_pricer,opt.local_final_checkpoint),indent=2,allow_nan=False))
