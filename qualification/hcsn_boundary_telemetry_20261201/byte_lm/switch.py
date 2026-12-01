"""A reachable future discontinuity despite a smooth instantaneous reset observable; continuous-drive repair."""
import json
from math import exp,expm1,log
from pathlib import Path
import sys
import numpy as np
from scipy.optimize import brentq
from scipy.special import expit,logit
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from finite_link import price,RANGE

H=.5;DT=.2;A=exp(-DT);U=1-A;TAU=.1
LOW=.25/(1-A**4)
FIRST=1.5


def bump(v):
    s=2*v
    return .2*exp(4-1/(s*(1-s))) if 0<s<1 else 0.


def zoh(ds):
    v=0.;w=0.;out=[]
    for d in ds:
        f=A*v+U*d; hit=f>=H
        v=d*(f-H)/(d-H) if hit else f
        w=A*w+2*U*d
        out.append((v,w,w+bump(v),int(hit)))
    return np.array(out)


def flow(v,d,g,t):
    # d'(s)=(g-d(s))/tau and v'(s)=d(s)-v(s)
    return v*exp(-t)+g*(-expm1(-t))+(d-g)*(exp(-t/TAU)-exp(-t))/(1-1/TAU)


def drive(d,g,t):return g+(d-g)*exp(-t/TAU)


def filtered(ds):
    d=FIRST;v=0.;w2=0.;out=[]
    for g in ds:
        def voltage(s):return flow(v,d,g,s)
        def rate(s):return drive(d,g,s)-voltage(s)
        peak=DT
        if rate(0)>0 and rate(DT)<0:
            peak=brentq(rate,0,DT,xtol=5e-15)
        hit=max(v,voltage(peak))>=H
        w2=flow(w2,d,g,DT)
        if hit:
            time=brentq(lambda s: voltage(s)-H,0,peak,xtol=5e-15)
            v=flow(0,drive(d,g,time),g,DT-time)
        else:v=voltage(DT)
        d=drive(d,g,DT);w=2*w2
        out.append((v,w,w+bump(v),int(hit)))
    return np.array(out)


def run():
    prev=U*FIRST
    crit=(H-A*prev)/U
    crit_filter=brentq(lambda g:flow(prev,FIRST,g,DT)-H,.15,1.849,xtol=5e-15)
    v_unreset=.25+H*A**4
    predicted=.2-bump(v_unreset)
    e0=price('equity',0.);e1=price('equity',RANGE)
    l0=price('credit',0.);l1=price('credit',RANGE)
    def native_drive(x):
        eq=(price('equity',x)-e0)/(e1-e0)
        loss=(price('credit',x)-l1)/(l0-l1)
        return .15+1.7*expit(3*(loss-eq))
    lifts={}
    for label,value in [('first',FIRST),('critical',crit),('filtered_critical',crit_filter),('low',LOW)]:
        x=brentq(lambda z:native_drive(z)-value,0.,RANGE,xtol=1e-14)
        lifts[label]=dict(drive=value,margin=x,valid_projection_logit=float(logit(x/RANGE)),error=abs(native_drive(x)-value))
    records=[]
    for eps in (1e-3,1e-4,1e-5,1e-6,1e-7,1e-8,1e-9):
        row={'epsilon':eps}
        for name,meth,center in [('step_drive',zoh,crit),('continuous_drive',filtered,crit_filter)]:
            left=meth([FIRST,center-eps]+[LOW]*4);right=meth([FIRST,center+eps]+[LOW]*4)
            assert left[1,3]==0 and right[1,3]==1
            row[name]=dict(token2_observation_gap=float(right[1,2]-left[1,2]),
                           token6_observation_gap=float(right[-1,2]-left[-1,2]),
                           centered_token6_slope=float((right[-1,2]-left[-1,2])/(2*eps)),
                           left_hits=left[:,3].astype(int).tolist(),right_hits=right[:,3].astype(int).tolist())
        records.append(row)
    assert abs(records[-1]['step_drive']['token6_observation_gap']-predicted)<1.e-8
    assert abs(records[-1]['continuous_drive']['token6_observation_gap'])<1.e-7
    assert abs(records[-1]['continuous_drive']['centered_token6_slope']-records[-3]['continuous_drive']['centered_token6_slope'])<2e-6
    return dict(native_parameters=dict(restoring_and_recruitment_softplus=3,bias=0),native_lifts=lifts,
                zoh_token6_discontinuity_limit=predicted,zoh_one_sided_final_membranes=[v_unreset,.25],
                filtered_switch_drive_at_critical=drive(FIRST,crit_filter,DT),
                filtered_transverse_speed_at_switch=drive(FIRST,crit_filter,DT)-H,
                epsilon_runs=records)


if __name__=='__main__': print(json.dumps(run(),indent=2))
