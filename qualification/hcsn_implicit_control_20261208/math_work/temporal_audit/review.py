"""Independent NumPy mathematics oracle for the proposed Torch temporal model.

This does not execute Torch or validate its autograd. It checks the source
equations, physical-coordinate convention and finite-volume invariants.
"""
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import sys

import numpy as np


HERE=Path(__file__).resolve().parent
ROOT=HERE.parent


def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path);module=importlib.util.module_from_spec(spec)
    sys.modules[name]=module;spec.loader.exec_module(module);return module


QVI=load('_temporal_review_qvi',ROOT/'new_free_boundary/model.py')
RISK=load('_temporal_review_risk',ROOT/'coupled_boundary/upstream/risk.py')
MU,SIGMA,R,Q,A,TAU,LENGTH=-.5,.25,.5,1.,.2,.1,2.
BLO,BHI,RELAXATION=-.45,-.05,1.5
K=2*R/(math.hypot(MU,math.sqrt(2*R)*SIGMA)-MU)
DELTA,MISSING=math.exp(-R*TAU),-math.expm1(-R*TAU)
OFFSET=SIGMA**2*K/(2*R)
CALL_SCALE=Q/(R*K)*(K*LENGTH+math.expm1(-K*LENGTH))


def cost(boundary):
    g=A-boundary
    return Q/R*(MISSING*g+DELTA/K*(K*g+np.expm1(-K*g))-MISSING*(A+OFFSET))


def fields(boundary,h,dt):
    centers=(np.arange(round(LENGTH/h))+.5)*h
    remaining=(np.arange(round(TAU/dt))+.5)*dt
    H=np.exp(-K*(A-boundary));psi_a=H*(2-H)
    den=MISSING+DELTA*(1-H)**2
    amplitude=MISSING/den
    intervention=Q/R*(boundary+OFFSET)
    c_reset=Q/(R*K)*(K*(A-boundary)+np.expm1(-K*(A-boundary)))
    Ua=intervention+c_reset
    call=Q/(R*K)*(K*centers+np.expm1(-K*centers))/CALL_SCALE
    psi=2*np.exp(-K*centers)-np.exp(-2*K*centers)
    wait=np.exp(-R*remaining)
    ca=(wait*Ua-intervention)/CALL_SCALE
    ra=wait*amplitude*psi_a
    values=np.r_[call,amplitude*psi,ca,ra]
    psia_b=2*K*H*(1-H)
    amplitude_b=MISSING*DELTA*psia_b/den**2
    derivative=np.r_[np.zeros(len(centers)),amplitude_b*psi,
                      Q/R*(wait*H-1)/CALL_SCALE,wait*(amplitude_b*psi_a+amplitude*psia_b)]
    return centers,remaining,values,derivative


def deposition(boundary,h):
    centers=(np.arange(round(LENGTH/h))+.5)*h
    d=abs((A-boundary-centers)/h)
    weights=np.where(d<1,2/3-d*d+.5*d**3,np.where(d<2,(2-d)**3/6,0.))
    return weights/weights.sum(),centers


def step(active,age,escape,b,bdot,h,dt,end_wall=True):
    D=.5*SIGMA**2;relative=MU-bdot
    up,down=D/h**2+relative/(2*h),D/h**2-relative/(2*h)
    flux=up*active[:-1]-down*active[1:]
    derivative=np.r_[-flux[0],flux[:-1]-flux[1:],flux[-1]]
    hit=2*D/h**2*active[0];far=2*D/h**2*active[-1]
    derivative[0]-=hit;derivative[-1]-=far
    injection,_=deposition(b+dt*bdot if end_wall else b,h)
    return active+dt*derivative+age[0]*injection,np.r_[age[1:],dt*hit],escape+dt*far


def run():
    contracts=[];maximum=0.;grad_max=0.
    for h,dt in ((.05,.0125),(.025,.003125)):
        for b in np.linspace(BLO,BHI,17):
            c=float(cost(b))
            qvi=QVI.Solution(QVI.Contract(drift=MU,volatility=SIGMA,discount=R,reward_slope=Q,
                                         reset_cost=c,reset_level=A,delay=TAU))
            risk=RISK.SmoothRisk(RISK.Contract(drift=MU,volatility=SIGMA,discount=R,
                                              boundary=b,reset_level=A,delay=TAU))
            centers,remaining,computed,derivative=fields(b,h,dt)
            reference=np.r_[qvi.evaluate(b+centers)['continuation_advantage']/CALL_SCALE,
                             MISSING*risk.evaluate(b+centers)['risk_plus_events'],
                             (qvi.refractory_value(remaining)-qvi.intervention_value)/CALL_SCALE,
                             MISSING*risk.refractory_value(remaining)]
            error=float(np.max(abs(computed-reference)))
            gradient=(fields(b+1e-6,h,dt)[2]-fields(b-1e-6,h,dt)[2])/(2e-6)
            gerror=float(np.max(abs(gradient-derivative)))
            assert c>0 and error<2e-12 and gerror<2e-8
            assert abs(qvi.boundary-b)<2e-13
            maximum=max(maximum,error);grad_max=max(grad_max,gerror)
            weights,y=deposition(b,h)
            mean=float(weights@(b+y));variance=float(weights@((b+y-A)**2))
            assert abs(mean-A)<1e-14 and abs(variance-h*h/3)<1e-14
            contracts.append({'h':h,'dt':dt,'boundary':b,'positive_reset_cost':c,
                              'independent_price_error':error,'field_b_derivative_error':gerror,
                              'reset_mean':mean,'reset_variance':variance})
    rng=np.random.default_rng(8122026)
    conservation=[];max_mass=0.;min_mass=1.
    for h,dt in ((.05,.0125),(.025,.003125)):
        for bdot in (-.6,-.2,0.,.2,.6):
            size=round(LENGTH/h);ages=round(TAU/dt)
            law=rng.dirichlet(np.ones(size+ages+1))
            active,age,escape=step(law[:size],law[size:-1],law[-1],-.25,bdot,h,dt)
            mass_error=float(abs(active.sum()+age.sum()+escape-1))
            minimum=float(min(active.min(),age.min(),escape))
            assert mass_error<2e-14 and minimum>=0
            max_mass=max(max_mass,mass_error);min_mass=min(min_mass,minimum)
            conservation.append({'h':h,'dt':dt,'bdot':bdot,'mass_error':mass_error,'minimum_mass':minimum})
    release=[]
    for bdot in (-.6,.6):
        h,dt=.05,.0125;b=-.25;size=round(LENGTH/h);ages=round(TAU/dt)
        p=np.zeros(size);age=np.zeros(ages);age[0]=1.
        new,_,_=step(p,age,0.,b,bdot,h,dt,True)
        old,_,_=step(p,age,0.,b,bdot,h,dt,False)
        y=(np.arange(size)+.5)*h
        newmean=float(new@(b+dt*bdot+y));oldmean=float(old@(b+dt*bdot+y))
        assert abs(newmean-A)<1e-14 and abs(oldmean-A-dt*bdot)<1e-14
        release.append({'bdot':bdot,'correct_end_wall_mean':newmean,
                        'old_wall_injection_mean':oldmean,'old_coordinate_error':oldmean-A})
    return {'status':'PASS','scope':'Independent NumPy mathematics; Torch/autograd not executed here',
            'summary':{'price_contracts':len(contracts),'max_price_error':maximum,
                       'max_field_boundary_derivative_error':grad_max,
                       'conservation_cases':len(conservation),'max_mass_error':max_mass,'minimum_mass':min_mass,
                       'coarse_min_interior_rate':.5*SIGMA**2/.05**2-1.1/(2*.05),
                       'coarse_worst_outflow_cfl':.0125*(3*.5*SIGMA**2/.05**2+1.1/(2*.05)),
                       'minimum_cost_over_wall_interval':float(cost(BHI)),
                       'maximum_cost_over_wall_interval':float(cost(BLO))},
            'price_and_deposition_cases':contracts,'conservation_cases':conservation,
            'physical_release_coordinate_regression':release}


if __name__=='__main__':
    path=HERE/'RESULTS.json'
    if path.exists():raise SystemExit('Refusing to overwrite RESULTS.json')
    result=run();result['review_source_sha256']=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    path.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result['summary'],indent=2))
