"""Independent quadrature/finite-difference qualification of interface gradients."""
import json
import math
from pathlib import Path

import numpy as np
from scipy.integrate import quad

from boundary_transport import BoundaryInterface, count_and_margin_derivatives


def exact_event_sampling(law, shift, horizon, size=200_000):
    """Independent inverse-Gaussian event simulation, with no time stepping."""
    if law.mu >= 0:
        raise ValueError('this validation sampler uses strictly negative drift')
    rng=np.random.default_rng(8120801)
    n_density,n_active_atom,n_age_density=size*6//10,size//10,size*2//10
    n_age_atom=size-n_density-n_active_atom-n_age_density
    margins=np.concatenate((rng.gamma(2,.5,n_density),np.full(n_active_atom,.16)))
    ages=np.concatenate((rng.uniform(0,law.delay,n_age_density),np.full(n_age_atom,.12)))
    gap=law.old_reset_margin-shift
    first_active=np.zeros(len(margins))
    survivor=margins>shift
    first_margin=margins[survivor]-shift
    first_active[survivor]=rng.wald(first_margin/(-law.mu),first_margin**2/law.sigma**2)
    first_refractory=law.delay-ages+rng.wald(gap/(-law.mu),gap**2/law.sigma**2,len(ages))
    event_times=np.concatenate((first_active,first_refractory))
    counts=np.zeros(size,dtype=np.int64)
    while True:
        hit=event_times<=horizon
        if not hit.any():
            break
        counts[hit]+=1
        event_times[hit]+=law.delay+rng.wald(gap/(-law.mu),gap**2/law.sigma**2,int(hit.sum()))
    # Fixed cohort proportions make this pooled standard error conservative.
    return dict(samples=size,mean=float(counts.mean()),standard_error=float(counts.std(ddof=1)/math.sqrt(size)),max_count=int(counts.max()))


def main():
    law=BoundaryInterface(mu=-.4,sigma=.5,old_reset_margin=.8,delay=.3)
    density=lambda x:.6*4*x*math.exp(-2*x) if x>=0 else 0.0
    refractory=lambda age:.2/law.delay
    active_atoms=((.16,.1),)
    refractory_atoms=((.12,.1),)
    rows=[]
    for shift in (-.2,0.,.1,.25,.6):
        horizon=1.2
        out=law.expected_count(density,refractory,shift,horizon,active_atoms,refractory_atoms)
        eps=1e-5
        fplus=law.expected_count(density,refractory,shift+eps,horizon,active_atoms,refractory_atoms)['count']
        fminus=law.expected_count(density,refractory,shift-eps,horizon,active_atoms,refractory_atoms)['count']
        finite_difference=(fplus-fminus)/(2*eps)
        state=out['state']
        total=quad(state['density'],max(0.,-shift),math.inf,epsabs=1e-12,epsrel=1e-12)[0]+sum(w for _,w in state['active_atoms'])+state['absorbed_mass']+.3
        expected_hit=.6*(-math.expm1(-2*max(shift,0))-2*max(shift,0)*math.exp(-2*max(shift,0)))+sum(w for x,w in active_atoms if x<=shift)
        rows.append(dict(shift=shift,reset_margin=state['new_reset_margin'],count=out['count'],dshift=out['dshift'],finite_difference=finite_difference,
                         derivative_error=abs(finite_difference-out['dshift']),mass_error=abs(total-1),absorbed_mass=state['absorbed_mass'],
                         analytic_absorbed_mass_error=abs(expected_hit-state['absorbed_mass']),boundary_term=out['boundary_term']))
    # For an arbitrary observable the Leibniz boundary term does NOT cancel.
    # Active mass has phi=1 and the new refractory cohort has psi=0.
    shift=.25
    active_derivative=-density(shift)
    h=1e-6
    mass=lambda delta:quad(density,max(delta,0),math.inf,epsabs=1e-12)[0]+sum(w for x,w in active_atoms if x>delta)
    mass_fd=(mass(shift+h)-mass(shift-h))/(2*h)
    # The atomic interface is non-smooth, even though a positive-horizon count
    # is continuous by compatibility of the hit and reset kernels.
    xatom=.16
    at=law.expected_count(density,refractory,xatom,1.2,active_atoms,refractory_atoms)
    left=law.expected_count(density,refractory,xatom-h,1.2,active_atoms,refractory_atoms)
    right=law.expected_count(density,refractory,xatom+h,1.2,active_atoms,refractory_atoms)
    edge_density=lambda x:.7*math.exp(-x) if x>=0 else 0.0
    edge_refractory=lambda age:.3/law.delay
    edge_now=law.expected_count(edge_density,edge_refractory,0.,0.)
    edge_later=law.expected_count(edge_density,edge_refractory,0.,1.2)
    edge_step=1e-7
    edge_fd=(law.expected_count(edge_density,edge_refractory,edge_step,1.2)['count']-law.expected_count(edge_density,edge_refractory,-edge_step,1.2)['count'])/(2*edge_step)
    extreme_refusals=[]
    cases=(('nan_drift',(1.,1.,float('nan'),.5,.8,.3)),
           ('infinite_diffusion',(1.,1.,-.4,float('inf'),.8,.3)),
           ('underflowed_variance',(1.,1.,-.4,1e-200,.8,.3)),
           ('overflowed_variance',(1.,1.,-.4,1e200,.8,.3)),
           ('infinite_reset_gap',(1.,1.,-.4,.5,float('inf'),.3)),
           ('infinite_delay',(1.,1.,-.4,.5,.8,float('inf'))),
           ('overflowed_drift_scaling',(1.,1.,1e308,.5,.8,.3)),
           ('unresolved_series_budget',(1.,1.,-.4,.5,.8,1e-308)))
    for name,arguments in cases:
        try:
            count_and_margin_derivatives(*arguments)
        except (ValueError,ArithmeticError) as error:
            extreme_refusals.append(dict(case=name,exception=type(error).__name__,message=str(error)))
    sampling=[]
    for shift in (-.2,.1,.25,.6):
        observed=exact_event_sampling(law,shift,1.2)
        expected=law.expected_count(density,refractory,shift,1.2,active_atoms,refractory_atoms)['count']
        observed.update(shift=shift,exact_integrated_count=expected,standardized_error=abs(observed['mean']-expected)/observed['standard_error'])
        sampling.append(observed)
    result=dict(model=dict(mu=law.mu,sigma=law.sigma,old_reset_margin=law.old_reset_margin,delay=law.delay),
                comparisons=rows,active_mass_boundary_term=dict(exact=active_derivative,finite_difference=mass_fd,error=abs(mass_fd-active_derivative)),
                independent_exact_event_sampling=sampling,
                extreme_parameter_refusals=extreme_refusals,
                density_boundary_corner=dict(instantaneous_derivative_refused=edge_now['dshift'] is None,
                                             positive_horizon_derivative=edge_later['dshift'],finite_difference=edge_fd),
                atom_crossing=dict(shift=xatom,derivative_refused=at['dshift'] is None,immediate_mass_jump=right['state']['absorbed_mass']-left['state']['absorbed_mass'],
                                   left_count_derivative=left['dshift'],right_count_derivative=right['dshift'],count_difference=right['count']-left['count']))
    assert max(row['mass_error'] for row in rows)<2e-12
    assert max(row['analytic_absorbed_mass_error'] for row in rows)<2e-13
    assert max(row['derivative_error'] for row in rows)<1e-7
    assert abs(mass_fd-active_derivative)<1e-8
    assert result['atom_crossing']['derivative_refused']
    assert abs(result['atom_crossing']['left_count_derivative']-result['atom_crossing']['right_count_derivative'])>1e-3
    assert max(row['standardized_error'] for row in sampling)<5
    assert result['density_boundary_corner']['instantaneous_derivative_refused']
    assert abs(edge_later['dshift']-edge_fd)<1e-7
    assert len(extreme_refusals)==len(cases)
    Path(__file__).with_name('boundary_transport_results.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    main()
