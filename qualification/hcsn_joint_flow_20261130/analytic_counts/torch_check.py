"""Check the analytic count channel alone and after the native two-layer HCSN."""
import json
from pathlib import Path
import numpy as np
import torch
from scipy.stats import invgauss
from hepta_continuous_spiking import HeptaContinuousSpikingNetwork
from torch_counts import _hit, window_count_tails

torch.set_num_threads(1)
torch.manual_seed(12731)


def fixture(dtype):
    net = HeptaContinuousSpikingNetwork(2, 2, 2, layers=2, atoms=7, dt=.05, dtype=dtype)
    frames = torch.randn(5, 3, 2, dtype=dtype, requires_grad=True)
    def predict(frames):
        _, states=net(frames)
        state=states[-1]
        cell=net.cells[-1]
        gaps=(cell.reset_margin+torch.sigmoid(state.log_boundary)[...,None]*torch.linspace(
            .015,.12,6,dtype=dtype))
        return window_count_tails(state.active,state.refractory,cell.grid,gaps,.48,.31,.34,.05,.05)
    out=predict(frames)
    assert (out[...,1:]<=out[...,:-1]+1e-6).all() and (out>=0).all() and (out<=1.000001).all()
    weights = torch.linspace(.5,1.,6,dtype=dtype)
    loss=(out*weights).sum()
    grad=torch.autograd.grad(loss,(frames,net.cells[0].input_projection.weight,net.cells[-1].force_logits))
    direction=torch.randn_like(frames)
    direction/=torch.linalg.vector_norm(direction)
    step=1e-5 if dtype==torch.float64 else 3e-3
    with torch.no_grad():
        fd=((predict(frames+step*direction)-predict(frames-step*direction))*weights).sum()/(2*step)
    actual=(grad[0]*direction).sum()
    assert (fd-actual).abs() < (1e-7 if dtype==torch.float64 else 1e-3)
    return dict(output_shape=list(out.shape),min_prob=float(out.detach().min()),max_prob=float(out.detach().max()),
                input_gradient_norm=grad[0].norm().item(),first_projection_gradient_norm=grad[1].norm().item(),
                top_force_gradient_norm=grad[2].norm().item(),directional_bp=actual.item(),directional_fd=fd.item())


def local():
    dt=torch.float64
    active=torch.tensor([.3,.2],dtype=dt);refr=torch.tensor(.5,dtype=dt)
    grid=torch.tensor([.07,.35],dtype=dt)
    raw=[torch.tensor(x,dtype=dt,requires_grad=True) for x in ([.2,.25,.3],.40,.4,.28,.03,.02)]
    def f(*args):
        return window_count_tails(active,refr,grid,*args)
    assert torch.autograd.gradcheck(f,tuple(raw))
    tail=f(*raw).detach().numpy()
    base,given,v,sd,dead,left=[x.detach().numpy() for x in raw]
    def independent(d,t):
        mean=d/v
        shape=d*d/sd**2
        return invgauss.cdf(t,mean/shape,scale=shape) if t>0 else np.zeros_like(d)
    match=[]
    for i in range(len(base)):
        t=given-i*dead
        match.append(active.numpy()@independent(grid.numpy()+sum(base[:i]),t)
                     +refr.item()*independent(sum(base[:i+1]),t-left))
    assert np.max(abs(tail-match))<1e-12
    # The left-reflection branch is necessary for outward drift and long windows.
    x,t,mu,s=[torch.tensor(y,dtype=dt,requires_grad=True) for y in (.12,5.,-.9,.35)]
    assert torch.autograd.gradcheck(_hit,(x,t,mu,s))
    expected=(np.exp(2*mu.item()*x.item()/s.item()**2))
    floor=_hit(x,torch.tensor(1e4,dtype=dt),mu,s).item()
    assert abs(floor-expected)<1e-12
    exact_dead=window_count_tails(torch.tensor([0.],dtype=dt),torch.tensor(1.,dtype=dt),
        torch.tensor([.2],dtype=dt),torch.tensor([.2,.2],dtype=dt),.1,.2,.35,.05,.1)
    assert torch.equal(exact_dead,torch.zeros_like(exact_dead))
    return {"cdf_reference_max_error":float(np.max(abs(tail-match))),"interior_gradcheck":True,"outward_gradcheck":True,
            "outward_eventual_hit":floor,"no_time_after_refractory":exact_dead.tolist()}


if __name__=="__main__":
    result={"torch":torch.__version__,"seed":12731,"unit":local(),"native_float64":fixture(torch.float64),"native_float32":fixture(torch.float32)}
    (Path(__file__).parent/"torch_checks.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result,indent=2))
