"""Actual PyTorch reverse-mode Jacobian for timed reset events."""
import json
import numpy as np
import torch
from forces import Flight,TRUTH,rate


def run():
    torch.set_num_threads(1)
    radii=np.array([.12,.28,.47,.72]); f=Flight(radii,1.25)
    base,j=f.values(TRUTH)
    w=torch.tensor(f.w,dtype=torch.float64);h=torch.tensor(f.basis,dtype=torch.float64)
    u=torch.tensor(f.u[:,None],dtype=torch.float64)
    pars=torch.tensor([*TRUTH,.12],dtype=torch.float64,requires_grad=True)
    def flow(p):
        t=(w/(u+h@p[:2])).sum(1)
        return torch.stack([t,t[1]+2*(p[2]+t),t[1]+7*(p[2]+t)])
    model=flow(pars)
    got=torch.autograd.functional.jacobian(flow,pars).detach().numpy()
    expected=np.stack([np.c_[j,np.zeros(4)],np.c_[j[1]+2*j,np.full(4,2)],
                       np.c_[j[1]+7*j,np.full(4,7)]])
    err=float(abs(got-expected).max())
    weights=torch.linspace(-.7,.9,12,dtype=torch.float64).reshape(3,4)
    (model*weights).sum().backward()
    vjp_err=float(abs(pars.grad.numpy()-np.einsum('ij,ijk->k',weights.numpy(),expected)).max())
    assert max(err,vjp_err)<2e-13
    return dict(version=torch.__version__,max_jacobian_abs=err,max_vjp_abs=vjp_err,
                gains_and_refractory_jacobian=got.tolist(),seed_times=model.detach().numpy().tolist())

if __name__=='__main__':print(json.dumps(run(),indent=2))
