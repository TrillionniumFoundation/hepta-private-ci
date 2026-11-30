"""Check constant/switching, censoring, atomic event masses and parameter gradients."""
from dataclasses import replace
import json
from math import exp, log, pi, sqrt
from pathlib import Path

import numpy as np
from scipy.integrate import quad
from scipy.special import ndtr

from event_likelihood import Drive, gap, spatial_rule, train_loglik


def inverse_gaussian_hit(y, t, m, s):
    return y / (s * sqrt(2*pi*t**3)) * exp(-(y+m*t)**2/(2*s*s*t))


def killed(y, z, t, m, s):
    normal = lambda x: exp(-x*x/(2*s*s*t)) / (s*sqrt(2*pi*t))
    return normal(z-y-m*t) - exp(-2*m*y/s**2)*normal(z+y-m*t)


def check():
    initial, reset, refractory = .42, .29, .12
    rule = spatial_rule(7., 24)
    drive = Drive((.4, .9, 1.5, 2.4), (-.33,.41,-.83,.29), (.56,.62,.49,.54),
                  (.16,-.13,.08,0.))
    events = [.4,1.81,2.08]
    score = lambda d, r=rule: train_loglik(d, events, 2.4, initial, reset, refractory, r)
    value, derivative, factors = score(drive)
    step = 2e-5
    fd = []
    for i in range(len(drive.ends)):
        shift = np.eye(len(drive.ends))[i]*step
        upper = score(replace(drive, drift=tuple(np.array(drive.drift)+shift)))[0]
        lower = score(replace(drive, drift=tuple(np.array(drive.drift)-shift)))[0]
        fd.append((upper-lower)/(2*step))

    # One constant-coefficient interval and no spatial quadrature at all.
    mu, sig = -.42, .55
    single = Drive((2.4,), (mu,), (sig,))
    subdivided = Drive(drive.ends, (mu,)*4, (sig,)*4)
    constant_log = 0.
    last, x = 0., initial
    for t in events:
        constant_log += log(inverse_gaussian_hit(x,t-last,mu,sig))
        x, last = reset,t+refractory
    if last < 2.4:
        dt=2.4-last
        constant_log += log(ndtr((x+mu*dt)/(sig*sqrt(dt)))
                            - exp(-2*mu*x/sig**2)*ndtr((-x+mu*dt)/(sig*sqrt(dt))))
    const_error = abs(score(single)[0]-constant_log)
    semigroup_error = abs(score(subdivided)[0]-constant_log)
    # Independent scalar adaptive integration and image-method kernel at first switch.
    t1, m1, s1 = drive.ends[0],drive.drift[0],drive.sigma[0]
    jump = drive.wall_jumps[0]
    atom = exp(gap(drive,0.,t1,initial,True,rule)[0])
    survive = exp(gap(drive,0.,t1,initial,False,rule)[0])
    cont_reference = quad(lambda t: inverse_gaussian_hit(initial,t,m1,s1),0.,t1)[0]
    atom_reference = quad(lambda z:killed(initial,z,t1,m1,s1),0.,jump)[0]
    dt,m2,s2 = .276,drive.drift[1],drive.sigma[1]
    switched_ref = quad(lambda z:killed(initial,z+jump,t1,m1,s1)*inverse_gaussian_hit(z,dt,m2,s2),0.,8.)[0]
    switched = exp(gap(drive,0.,t1+dt,initial,True,rule)[0])
    tiny = 1e-7
    tiny_drive=replace(drive,wall_jumps=(tiny,0.,0.,0.))
    tiny_mass=exp(gap(tiny_drive,0.,t1,initial,True,rule)[0])
    tiny_ref=quad(lambda z:killed(initial,z,t1,m1,s1),0.,tiny)[0]
    # A spike after the jump is continuous, so interval probability / width converges to density.
    time=t1+dt
    bin_errors={}
    for width in (.08,.04,.02,.01,.005):
        left=gap(drive,0.,time-width/2,initial,False,rule)[0]
        right=gap(drive,0.,time+width/2,initial,False,rule)[0]
        bin_errors[str(width)]=abs((exp(left)-exp(right))/width-switched)
    # Seconds to milliseconds only changes the two absolutely continuous factors.
    scale=1000.
    scaled=Drive(tuple(scale*np.array(drive.ends)),tuple(np.array(drive.drift)/scale),
                 tuple(np.array(drive.sigma)/sqrt(scale)),drive.wall_jumps)
    scaled_log=train_loglik(scaled,scale*np.array(events),2400.,initial,reset,scale*refractory,rule)[0]
    scale_error=abs((value-scaled_log)-2*log(scale))
    past = gap(drive,0.,.75,initial,True,rule)[0]
    future = replace(drive,drift=(drive.drift[0],drive.drift[1],25.,-30.))
    causal_error=abs(past-gap(future,0.,.75,initial,True,rule)[0])
    impossible=train_loglik(drive,[.4,.45],2.4,initial,reset,refractory,rule)[0]==-np.inf
    competing=replace(drive,wall_jumps=(),common_atoms=(.4,))
    assert train_loglik(competing,[.4],.75,initial,reset,refractory,rule)[0]==-np.inf
    assert train_loglik(drive,[],0.,initial,reset,refractory,rule)[0]==0.
    assert train_loglik(drive,[.4],.45,initial,reset,refractory,rule)[2][-1]==0.
    # Fixed cutoff refinement and widened cutoff separate truncation from discretization.
    meshes={str(panels):score(drive,spatial_rule(7.,panels))[0] for panels in (2,4,8,16,24,32)}
    truncation=abs(score(drive,spatial_rule(9.,32))[0]-meshes['32'])

    # Independent Brownian-bridge crossing simulation for a switched first event.
    # Sample noisy endpoints exactly, then sample whether absorption occurred
    # within each segment. This gives exact category samples, with no time bins.
    random=np.random.default_rng(803971)
    trials=250_000
    def segment(y,dt,mu,sigma):
        endpoint=y+mu*dt+sigma*sqrt(dt)*random.standard_normal(len(y))
        crossed=endpoint<=0
        ii=~crossed
        crossed[ii]=random.random(ii.sum()) < np.exp(-2*y[ii]*endpoint[ii]/(sigma*sigma*dt))
        return endpoint[~crossed], crossed.sum()
    alive,n1=segment(np.full(trials,initial),t1,m1,s1)
    na=(alive<=jump).sum()
    alive,n2=segment(alive[alive>jump]-jump,dt,m2,s2)
    sim=np.array([n1,na,n2,len(alive)])/trials
    end_survival=exp(gap(drive,0.,t1+dt,initial,False,rule)[0])
    model=np.array([cont_reference,atom,survive-end_survival,end_survival])
    standard_errors=np.sqrt(model*(1-model)/trials)
    z=(sim-model)/standard_errors
    fd_error=float(np.max(np.abs(derivative-fd)))
    assert const_error<1e-11 and semigroup_error<1e-10
    assert abs(cont_reference+atom+survive-1.)<1e-11
    assert abs(atom-atom_reference)<1e-12 and abs(switched-switched_ref)<1e-11
    assert abs(tiny_mass/tiny_ref-1)<1e-7
    assert fd_error<1e-7 and causal_error==0 and impossible and scale_error<1e-10
    assert abs(meshes['24']-meshes['32'])<1e-10 and truncation<1e-10
    assert max(abs(z))<5
    return dict(synthetic=True,unit="seconds, distances in log-wall units",
                drive=drive.__dict__,times=events,initial=initial,reset=reset,refractory=refractory,
                joint_loglik=value,log_factors=factors,drift_score=derivative.tolist(),
                finite_difference_drift_score=fd,max_drift_error=fd_error,
                independent_constant_error=const_error,semigroup_log_error=semigroup_error,
                at_first_jump=dict(continuous_before=cont_reference,instantaneous_at_jump=atom,
                survive_through=survive,independent_atom_error=abs(atom-atom_reference),
                mass_balance_error=abs(cont_reference+atom+survive-1.)),
                two_stage_density=switched,independent_density_error=abs(switched-switched_ref),
                tiny_jump_mass=tiny_mass,tiny_jump_relative_error=abs(tiny_mass/tiny_ref-1),
                bin_density_absolute_errors=bin_errors,seconds_to_milliseconds_error=scale_error,
                causal_prefix_error=causal_error,impossible_refractory_rejected=bool(impossible),
                spatial_panel_loglik=meshes,cutoff_7_to_9_error=truncation,
                bridge_check=dict(seed=803971,trials=trials,
                categories=["first_interval_hit","jump_hit","second_interval_hit","survive"],
                predicted=model.tolist(),simulated=sim.tolist(),z_scores=z.tolist()))


if __name__ == "__main__":
    result=check()
    output=json.dumps(result,indent=2,allow_nan=False)
    print(output)
    Path(__file__).with_name("results.json").write_text(output+"\n")
