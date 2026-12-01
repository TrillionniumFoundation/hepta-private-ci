"""Independent adaptive integration with events, crossing-search and whole-path numerical gradients."""
import argparse
import json
from pathlib import Path
import numpy as np
from scipy.integrate import solve_ivp
import torch
import filtered_cell as cell


def reference(targets):
    d,v,w=1.,0.,0.
    out=[];times=[]
    for it,g in enumerate(targets):
        deriv=lambda s,z: ((g-z[0])/.1,z[0]-z[1],2*z[0]-z[2])
        def hit(s,z):return z[1]-.5
        hit.terminal=True;hit.direction=1
        sol=solve_ivp(deriv,[0,.2],[d,v,w],events=hit,rtol=2e-12,atol=2e-14,max_step=.012)
        d,v,w=sol.y[:,-1]
        if len(sol.t_events[0]):
            ht=sol.t_events[0][0];times.append((it,ht))
            if ht<.2:
                sol=solve_ivp(deriv,[ht,.2],[d,0.,w],rtol=2e-12,atol=2e-14,max_step=.012)
                d,v,w=sol.y[:,-1]
            else:v=0.
        s=2*v;q=s*(1-s)
        out.append(w+(.2*np.exp(4-1/q) if q>0 else 0.))
    return np.array(out),times


def verify(lib):
    cell.load(lib);torch.set_num_threads(1)
    rng=np.random.default_rng(88261)
    profiles=[rng.uniform(.16,1.84,24) for _ in range(4)]
    profiles.append(np.tile([1.79,1.65,.18,.22,.79],5))
    interior=np.array([.3462017525772825,.8406853105674564,1.8142757777310716,.2190080176333168])
    profiles.append(interior)
    rows=[]
    for prof in profiles:
        x=torch.tensor(prof.reshape(1,-1,1),dtype=torch.float64,requires_grad=True)
        cot=rng.normal(size=len(prof))
        y=cell.Cell.apply(x);g,=torch.autograd.grad((y.flatten()*torch.tensor(cot)).sum(),x)
        compare,events=reference(prof)
        err=float(np.max(np.abs(y.flatten().detach().numpy()-compare)))
        direction=rng.normal(size=len(prof));direction/=np.linalg.norm(direction);eps=2e-6
        hi,te_hi=reference(prof+eps*direction);lo,te_lo=reference(prof-eps*direction)
        assert [a for a,_ in events]==[a for a,_ in te_hi]==[a for a,_ in te_lo]
        numeric=(hi-lo)@cot/(2*eps)
        analytic=g.flatten().numpy()@direction
        graderr=abs(analytic-numeric)
        assert err<2e-10 and graderr<3e-7
        rows.append(dict(steps=len(prof),events=len(events),max_observation_error=err,
                         finite_directional_gradient_error=graderr))
    # This profile crosses inside the last token and its unrestricted endpoint is below .5.
    d,v=1.,0.
    for g in interior:
        sol=solve_ivp(lambda t,z: ((g-z[0])/.1,z[0]-z[1]),[0,.2],[d,v],rtol=2e-12,atol=2e-14,
                      max_step=.005,dense_output=True)
        d,v=sol.y[:,-1]
    peak=float(sol.sol(np.linspace(0,.2,2001))[1].max())
    assert v<.5<peak and rows[-1]['events']==1
    return dict(checked=rows,total_resets=sum(r['events'] for r in rows),
                interior_hit_control=dict(unrestricted_endpoint=float(v),sampled_unrestricted_peak=peak),
                largest_observation_error=max(r['max_observation_error'] for r in rows),
                largest_adjoint_error=max(r['finite_directional_gradient_error'] for r in rows),
                minimum_cross_velocity=cell.MIN_RATE)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('lib',type=Path);args=p.parse_args()
    print(json.dumps(verify(args.lib),indent=2))
