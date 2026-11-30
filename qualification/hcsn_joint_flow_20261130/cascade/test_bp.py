"""Verify first-order gradients to both drive and coupling and recover them from output supervision."""
import json
from pathlib import Path
import torch
from torch_layer import firing_fraction
torch.set_num_threads(1)
torch.manual_seed(9103)
W=torch.tensor([[.13,.07,.03],[.02,.09,.06],[.04,.04,.14]],dtype=torch.float64)
x=(torch.rand(7,3,dtype=W.dtype)*.4+.3).requires_grad_()
check=torch.autograd.gradcheck(firing_fraction,(x,W.clone().requires_grad_()),eps=1e-6,atol=1e-7,rtol=1e-5)
u=torch.rand(256,3,dtype=W.dtype)*.5+.27
v=torch.rand(512,3,dtype=W.dtype)*.55+.3
truth=firing_fraction(u,W)
a=torch.zeros_like(W,requires_grad=True)
opt=torch.optim.LBFGS([a],max_iter=200,tolerance_grad=1e-12,tolerance_change=1e-15,line_search_fn='strong_wolfe')
def gains():return .2*torch.sigmoid(a)
def closure():
    opt.zero_grad()
    loss=(firing_fraction(u,gains())-truth).square().mean()
    loss.backward()
    return loss
def held():return float((firing_fraction(v,gains())-firing_fraction(v,W)).square().mean().sqrt().detach())
before=held()
opt.step(closure)
after=held()
assert after<1e-6 and check
rejected=False
try: firing_fraction(u,torch.eye(3,dtype=W.dtype))
except ValueError:rejected=True
assert rejected
Path(__file__).with_name('bp_results.json').write_text(json.dumps(dict(gradcheck=check,
    unsupported_strong_gain_rejected=rejected,held_rmse_before=before,held_rmse_after=after,
    max_weight_error=float(abs(gains().detach()-W).max())),indent=2)+'\n')
