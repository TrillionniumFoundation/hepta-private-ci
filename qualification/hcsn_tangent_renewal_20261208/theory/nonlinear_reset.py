"""State-dependent, generator-consistent delayed-reset free-boundary solver.

The actual drift is nonlinear; all value and event channels are solved under
that same generator. This finite-interval research oracle uses a reflecting
upper cap, which is part of its declared model, not a hidden truncation.
"""
from dataclasses import dataclass, asdict, replace
import json
from pathlib import Path
import argparse
import numpy as np
from scipy.integrate import solve_bvp
from scipy.optimize import brentq


@dataclass(frozen=True)
class Model:
    theta: float = .15
    leak: float = .35
    feedback: float = .4
    diffusion: float = .12
    discount: float = .3
    reward_slope: float = 1.
    reward_cost: float = .6
    reset_cost: float = .15
    delay: float = .2
    reset: float = .8
    cap: float = 2.5
    lower_search: float = -3.

    def drift(self,y): return self.theta-self.leak*y-self.feedback*np.tanh(y)
    def drift_prime(self,y): return -self.leak-self.feedback/np.cosh(y)**2
    def reward(self,y): return self.reward_slope*y-self.reward_cost


def validate_model(p):
    values=np.asarray(list(asdict(p).values()),dtype=float)
    if not np.all(np.isfinite(values)):
        raise ValueError('Every model parameter must be finite.')
    if not (p.diffusion>0 and p.discount>0 and p.reward_slope>0 and p.reset_cost>0 and p.delay>0):
        raise ValueError('Diffusion, discount, reward slope, reset cost and refractory delay must be positive.')
    if p.leak<0 or p.feedback<0:
        raise ValueError('This implementation admits only nonnegative leak and feedback, ensuring mu_prime-r<0 globally.')
    if not (p.lower_search<p.reset-1e-5 and p.reset<p.cap):
        raise ValueError('Require a representable root search interval below reset and reset below cap.')


def validate_bvp(b,p,tol):
    validate_model(p)
    if not np.isfinite(b) or not b<p.cap:
        raise ValueError('Finite boundary below the declared reflecting cap required.')
    if not np.isfinite(tol) or not 1e-12<=tol<=1e-3:
        raise ValueError('Numerical BVP tolerance must lie in [1e-12, 1e-3].')


def solve_value(b,p,tol=2e-9):
    validate_bvp(b,p,tol)
    nodes=np.linspace(b,p.cap,160)
    def ode(y,u):
        return np.vstack((u[1],(p.discount*u[0]-p.reward(y)-p.drift(y)*u[1])/p.diffusion))
    def bc(left,right): return np.array([left[1],right[1]])
    initial=np.vstack((p.reward(nodes)/p.discount,np.zeros_like(nodes)))
    sol=solve_bvp(ode,bc,nodes,initial,tol=tol,max_nodes=10000)
    if not sol.success or not np.all(np.isfinite(sol.y)): raise RuntimeError(sol.message)
    return sol


def solve_risk(b,p,tol=2e-9):
    validate_bvp(b,p,tol)
    nodes=np.linspace(b,p.cap,160)
    def ode(y,h):
        return np.vstack((h[1],(p.discount*h[0]-p.drift(y)*h[1])/p.diffusion))
    def bc(left,right): return np.array([left[0]-1.,right[1]])
    initial=np.vstack((np.exp(-(nodes-b)), -np.exp(-(nodes-b))))
    sol=solve_bvp(ode,bc,nodes,initial,tol=tol,max_nodes=10000)
    if not sol.success or not np.all(np.isfinite(sol.y)): raise RuntimeError(sol.message)
    return sol


def value_residual(b,p,sol=None):
    if sol is None: sol=solve_value(b,p)
    s=np.exp(-p.discount*p.delay)
    return sol.sol(b)[0]+p.reset_cost-s*sol.sol(p.reset)[0]


def solve(p):
    validate_model(p)
    lo=p.lower_search; hi=p.reset-1e-5
    endpoints=[value_residual(lo,p),value_residual(hi,p)]
    if endpoints[0]*endpoints[1]>=0: raise ValueError(f'No admitted bracket: {endpoints}')
    b=brentq(lambda b:value_residual(b,p),lo,hi,xtol=5e-12)
    u=solve_value(b,p); h=solve_risk(b,p)
    return b,u,h,endpoints


def theta_tangent_at_fixed_boundary(b,p,u):
    validate_bvp(b,p,2e-9)
    nodes=np.linspace(b,p.cap,160)
    def ode(y,w):
        # (L-r)w = -mu_theta U' = -U'
        return np.vstack((w[1],(p.discount*w[0]-p.drift(y)*w[1]-u.sol(y)[1])/p.diffusion))
    def bc(left,right):return np.array([left[1],right[1]])
    sol=solve_bvp(ode,bc,nodes,np.zeros((2,len(nodes))),tol=2e-9,max_nodes=10000)
    if not sol.success: raise RuntimeError(sol.message)
    return sol


def run(output_path=None):
    p=Model(); b,u,h,bracket=solve(p)
    s=np.exp(-p.discount*p.delay); M=float(u.sol(b)[0]); ha=float(h.sol(p.reset)[0])
    upp=(p.discount*M-p.reward(b))/p.diffusion
    shape_amplitude=-upp/h.sol(b)[1]
    Rb=float(shape_amplitude*(1-s*ha))
    w=theta_tangent_at_fixed_boundary(b,p,u)
    Rtheta=float(w.sol(b)[0]-s*w.sol(p.reset)[0])
    btheta=-Rtheta/Rb
    bcost=-1/Rb
    eps=2e-5
    theta_fd=(solve(replace(p,theta=p.theta+eps))[0]-solve(replace(p,theta=p.theta-eps))[0])/(2*eps)
    cost_fd=(solve(replace(p,reset_cost=p.reset_cost+eps))[0]-solve(replace(p,reset_cost=p.reset_cost-eps))[0])/(2*eps)
    grid=np.linspace(b,p.cap,1801)
    uv=u.sol(grid); hv=h.sol(grid)
    # Independent derivative check differentiates the interpolation, not the ODE rhs.
    u_second=u.sol(grid,1)[1]
    h_second=h.sol(grid,1)[1]
    residual=p.diffusion*u_second+p.drift(grid)*uv[1]-p.discount*uv[0]+p.reward(grid)
    risk_res=p.diffusion*h_second+p.drift(grid)*hv[1]-p.discount*hv[0]
    stop_grid=np.linspace(p.lower_search,b,401)
    stop_res=p.reward(stop_grid)-p.discount*M
    # VJP/JVP at one state includes the moving-domain shape derivative.
    y=.35
    uy_theta=float(w.sol(y)[0]+shape_amplitude*h.sol(y)[0]*btheta)
    pu=solve(replace(p,theta=p.theta+eps)); mu=solve(replace(p,theta=p.theta-eps))
    uy_theta_fd=float((pu[1].sol(y)[0]-mu[1].sol(y)[0])/(2*eps))
    # Boundary matching of discounted event count, with deterministic refractory delay.
    n0=1/(1-s*ha); na=ha/(1-s*ha)
    target_boundary=.45
    target_field=solve_value(target_boundary,p)
    programmed_cost=float(s*target_field.sol(p.reset)[0]-target_field.sol(target_boundary)[0])
    edited=replace(p,reset_cost=programmed_cost)
    edited_solution=solve(edited)
    report={
      'parameters':asdict(p),'model_scope':'Nonlinear state feedback on a finite interval with a declared reflecting cap; constant external parameters; fixed absolute reset and deterministic refractory delay.',
      'boundary':b,'value_at_boundary':M,'value_at_reset':float(u.sol(p.reset)[0]),'root_bracket_residuals':bracket,
      'value_matching_residual':float(value_residual(b,p,u)),
      'smooth_fit_residual':float(u.sol(b)[1]),'cap_reflection_residual':float(u.sol(p.cap)[1]),
      'maximum_continuation_pde_residual':float(np.max(np.abs(residual))),
      'maximum_risk_pde_residual':float(np.max(np.abs(risk_res))),
      'minimum_active_intervention_gap':float(np.min(uv[0]-M)),
      'maximum_stopping_continuation_residual':float(np.max(stop_res)),
      'minimum_value_derivative':float(np.min(uv[1])),
      'maximum_mu_prime_minus_discount':float(np.max(p.drift_prime(grid)-p.discount)),
      'risk_range':[float(hv[0].min()),float(hv[0].max())],
      'maximum_risk_derivative':float(hv[1].max()),
      'renewal_denominator':float(1-s*ha),
      'count_boundary_residual':float(n0-1-s*na),
      'boundary_residual_derivative_Rb':Rb,
      'theta_boundary_gradient':btheta,'theta_boundary_gradient_fd':theta_fd,'theta_boundary_gradient_abs_error':abs(btheta-theta_fd),
      'reset_cost_boundary_gradient':bcost,'reset_cost_boundary_gradient_fd':cost_fd,'reset_cost_boundary_gradient_abs_error':abs(bcost-cost_fd),
      'theta_value_gradient':uy_theta,'theta_value_gradient_fd':uy_theta_fd,'theta_value_gradient_abs_error':abs(uy_theta-uy_theta_fd),
      'direct_reset_cost_edit':{'target_boundary':target_boundary,'original_cost':p.reset_cost,'programmed_cost':programmed_cost,'verified_boundary':edited_solution[0],'boundary_error':abs(edited_solution[0]-target_boundary),'method':'One Neumann BVP at the specified target boundary followed by K=exp(-r*d)U(a)-U(b). Independent bracketing free-boundary solve verifies the edit.','target_source':'Synthetic declared boundary target, not a learned task target.'},
      'claims_excluded':['No global uniqueness claimed for arbitrary recurrent or time-dependent feedback.','No end-to-end training benchmark is performed.','Financial HX values are not asserted to solve this new generator.']
    }
    # Invalid assumptions are rejected before launching a BVP or root solve.
    rejected=[]
    for name,change in [('nan_theta',{'theta':float('nan')}),('infinite_cap',{'cap':float('inf')}),('negative_leak',{'leak':-.1}),('negative_feedback',{'feedback':-.1}),('zero_diffusion',{'diffusion':0.}),('zero_discount',{'discount':0.}),('negative_delay',{'delay':-.1}),('reset_above_cap',{'reset':3.})]:
        try:solve(replace(p,**change))
        except ValueError:rejected.append(name)
        else:raise AssertionError('Invalid case was accepted: '+name)
    report['admissibility_rejections']=rejected
    output=Path(output_path) if output_path is not None else Path(__file__).with_name('nonlinear_reset_validation.json')
    output.write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,help='Separate verification output path; avoids replacing the original record.')
    run(parser.parse_args().output)
