"""Independent first-hit, delayed-reset, mass, and autograd checks of torch_wall."""
import json
import math
import numpy as np
import torch
from scipy.stats import norm,qmc
from indexed_replay import Dynamics
from torch_wall import filter_wall


def simulated(seed, increments, h, x, r, d):
    """Conditional Brownian endpoints and exact bridge-hit draws, with frame-clock resets."""
    n=len(increments)
    samples=qmc.Sobol(2*n,scramble=True,seed=seed).random_base2(14)
    normals=norm.ppf(samples[:,:n])
    xnow=np.full(len(samples),x)
    held=np.zeros(len(samples),dtype=bool)
    rates=[]
    for j,z in enumerate(increments):
        y=d.endpoint(xnow,h,z)+d.idio*math.sqrt(h)*normals[:,j]
        prob=np.exp(-2*xnow*np.maximum(y,0.)/(d.vol**2*h))
        new=(~held)&(samples[:,n+j]<prob)
        rates.append(new.mean())
        # A neuron held throughout this slot is ready to fire in the next slot.
        # It has fixed *relative* margin at that next slot's observed boundary.
        xnow=np.where(held|new,r,y)
        held=new
    return rates


def main():
    torch.set_num_threads(1)
    dt=.5
    d=Dynamics(.25)
    z=np.array([1.5,-1.5,.4,1.1,-1.2,.2,.8,-.9])
    reset=.28
    logs=np.r_[0.,np.cumsum((d.g-d.nu**2/2)*dt+d.nu*math.sqrt(dt)*z)]
    kwargs=dict(dt=dt,sigma=d.sigma,index_vol=d.nu,corr=d.correlation,rate=d.r,payout=d.delta,growth=d.g)
    def run(values, reset=reset, nodes=96, upper=4.5, extra=None):
        params=dict(kwargs)
        if extra:
            params.update(extra)
        return filter_wall(values.reshape(1,-1),.25,reset_margin=reset,nodes=nodes,upper=upper,**params)
    inputs=torch.tensor(logs,dtype=torch.float64,requires_grad=True)
    corr=torch.tensor(d.correlation,dtype=torch.float64,requires_grad=True)
    result=run(inputs,extra={'corr':corr})
    weights=torch.arange(1,len(z)+1,dtype=torch.float64)/len(z)
    def score(result):
        return (result.firing*weights).sum()
    wall_grad,corr_grad=torch.autograd.grad(score(result),(inputs,corr))
    def f(values,extra=None):
        return score(run(torch.tensor(values,dtype=torch.float64),extra=extra)).item()
    step=1e-5
    fd=[]
    for direction in np.eye(len(logs)):
        fd.append((f(logs+step*direction)-f(logs-step*direction))/(2*step))
    corr_fd=(f(logs,{'corr':d.correlation+step})-f(logs,{'corr':d.correlation-step}))/(2*step)
    single=run(inputs,reset=None)
    expected_two=d.two(.25,dt,z[0],z[1])
    first_two,delta=single.firing[0,:2].sum(), []
    obs_grad=torch.autograd.grad(first_two,inputs)[0][:3].numpy()
    def reference(logs3):
        z3=(np.diff(logs3)-(d.g-d.nu**2/2)*dt)/(d.nu*math.sqrt(dt))
        return d.two(.25,dt,*z3)
    for direction in np.eye(3):
        delta.append((reference(logs[:3]+direction*step)-reference(logs[:3]-direction*step))/(2*step))
    measured=result.firing.detach().numpy()[0]
    groups=np.array([simulated(91200+i,z,dt,.25,reset,d) for i in range(24)])
    coarse=run(inputs,nodes=48)
    fine=run(inputs,nodes=160)
    narrow=run(inputs,upper=.65)
    wide=run(inputs,upper=6.,nodes=160)
    # On slot three the extra flux over permanent absorption comes solely from hits in slot one.
    third_difference=(result.firing[0,2]-single.firing[0,2]).item()
    reset_law=single.firing[0,0].item()*d.conditional(reset,dt,z[2])[0]
    def balance(run):
        return (run.alive_after+run.refractory_after+run.escaped.cumsum(1)
                +run.quadrature_residual.cumsum(1)-1).abs().max().item()
    pair=filter_wall(inputs[:3].expand(2,-1),.25,**kwargs,nodes=96,upper=4.5)
    assert (pair.firing[0]-pair.firing[1]).abs().max().item()==0
    output=dict(torch_version=torch.__version__,device=str(inputs.device),precision=str(inputs.dtype),
                standardized_wall_increments=z.tolist(),filter_firing=measured.tolist(),
                sobol_conditional_firing=groups.mean(0).tolist(),scramble_standard_error=(groups.std(0,ddof=1)/math.sqrt(len(groups))).tolist(),
                sobol_scrambles=len(groups),samples_per_scramble=2**14,
                max_simulation_abs_diff=float(np.max(np.abs(measured-groups.mean(0)))),
                two_frame_independent=expected_two,two_frame_torch=first_two.item(),
                two_frame_independent_gradient_error=float(max(abs(obs_grad-np.array(delta)))),
                total_gradient_log_wall=wall_grad.tolist(),wall_gradient_fd_error=float(max(abs(wall_grad.numpy()-fd))),
                correlation_gradient=corr_grad.item(),correlation_gradient_fd_error=abs(corr_grad.item()-corr_fd),
                reset_slot_three_extra=third_difference,analytic_slot_three_extra=reset_law,
                analytic_slot_three_error=abs(third_difference-reset_law),
                framewise_mass_balance_error=balance(result),maximum_quadrature_residual=result.quadrature_residual.abs().max().item(),
                total_right_tail=result.escaped.sum().item(),narrow_upper_total_right_tail=narrow.escaped.sum().item(),
                narrow_upper_balance_error=balance(narrow),
                fine_refinement_max_flux_error=(result.firing-fine.firing).abs().max().item(),
                coarse_refinement_max_flux_error=(coarse.firing-fine.firing).abs().max().item(),
                wider_upper_max_flux_difference=(wide.firing-fine.firing).abs().max().item())
    assert abs(first_two.item()-expected_two)<1e-9 and output['two_frame_independent_gradient_error']<1e-7
    assert output['max_simulation_abs_diff']<.004 and output['analytic_slot_three_error']<1e-9
    assert max(output['wall_gradient_fd_error'],output['correlation_gradient_fd_error'])<1e-6
    assert output['maximum_quadrature_residual']<1e-10 and output['framewise_mass_balance_error']<1e-10
    assert output['narrow_upper_total_right_tail']>.01 and output['narrow_upper_balance_error']<1e-10
    print(json.dumps(output,indent=2,allow_nan=False))


if __name__=="__main__":
    main()
