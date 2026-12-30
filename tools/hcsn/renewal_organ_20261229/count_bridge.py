"""Two-date renewal law, direct HIA probability weights, forbidden second spike."""
from pathlib import Path
from hashlib import sha256
import argparse
import importlib.util
import json
from math import ceil,exp,pi,sqrt
import numpy as np
from scipy.integrate import quad
from scipy.special import ndtr
import hia_q38 as h

PIN='633ccfcf192d9cc92d83a92271759f45a9e52edc71b64b293ab8c1dc7928aa27'
Q,S=h.Q,h.S
SEED=298721
DRAWS=65536
TIMES=((1.125,1.25,1.375),(.5,1.125,2.25))
SHAPES=((.25,.375,.65,.5),(.5,.25,.9,.375))
DRIFTS=(-.75,0.,.375)


def check(condition,label):
    if not condition:
        raise ValueError(label)


def upstream(path):
    check(sha256(path.read_bytes()).hexdigest()==PIN,'upstream')
    spec=importlib.util.spec_from_file_location('fixed_renewal',path)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def cdf(x,u,mu,sig):
    if u<=0:
        return 0.
    v=sig*sqrt(u)
    return float(ndtr(-(x+mu*u)/v)+exp(-2*mu*x/sig**2)*ndtr(-(x-mu*u)/v))


def two(law,parameters,s,t):
    x,a,mu,sig,d=parameters
    check(0<s<t,'dates')
    na,nb=ceil(s/d),ceil(t/d)
    tail=np.zeros((na+2,nb+2))
    tail[0,0]=1
    for j in range(1,nb+1):
        tail[0,j]=cdf(x+(j-1)*a,t-(j-1)*d,mu,sig)
    err=0.
    for i in range(1,na+1):
        y=x+(i-1)*a
        cap=s-(i-1)*d
        tail[i,:i+1]=cdf(y,cap,mu,sig)
        for j in range(i+1,nb+1):
            remain=t-(j-1)*d
            def f(u):
                if u<=0:
                    return 0.
                density=y*exp(-(y+mu*u)**2/(2*sig**2*u))/(sig*sqrt(2*pi*u**3))
                return density*cdf((j-i)*a,remain-u,mu,sig)
            value,e=quad(f,0.,min(cap,remain),epsabs=2e-14,epsrel=2e-13,limit=250)
            tail[i,j]=value
            err=max(e,err)
    mass=np.diff(np.diff(tail,axis=0),axis=1)
    low=float(mass.min())
    check(low>=-2e-12 and abs(mass.sum()-1)<1e-12,'invalid joint')
    i,j=np.indices(mass.shape)
    forbidden=(j<i)|(j-i>ceil((t-s)/d))
    removed=float(np.abs(mass[forbidden]).sum())
    check(removed<1e-11,'impossible counts')
    mass[forbidden]=0.
    mass=np.maximum(mass,0)
    mass/=mass.sum()
    discrepancy=[]
    for date,p in [(s,mass.sum(1)),(t,mass.sum(0))]:
        ref=law.evaluate(*parameters,date,.0)['probabilities']
        discrepancy.append(float(abs(ref-np.pad(p,(0,len(ref)-len(p)))).sum()))
    check(max(discrepancy)<3e-12,'upstream marginal')
    active=mass.sum(1)
    check(active.min()>1e-11,'unstable conditional denominator')
    return mass,mass/active[:,None],dict(min_mass_before_clamp=low,
        quadrature_error_estimate=err,impossible_residue=removed,
        upstream_marginal_l1=max(discrepancy),min_conditioning_probability=float(active.min()))


def emit(engine,reference,kernel):
    # Cumulative rounding guarantees unit total and structural zeros.
    weights=np.diff(np.rint(np.column_stack((np.zeros(len(kernel)),
                      np.cumsum(kernel,axis=1)))*Q).astype('i8'),axis=1)
    check(weights.min()>=0 and (weights.sum(1)==Q).all(),'probability simplex')
    check(not (weights[kernel==0]).any(),'support')
    encoded=[]
    for i,row in enumerate(weights.tolist()):
        params=tuple((i,i,w*(S//Q),0,0) for w in row)+((0,)*5,)*(20-len(row))
        x=tuple(Q*int(j==i) for j in range(32))
        got=engine.step(x,params,(0,)*20)
        check(got==reference.step(x,params,(0,)*20) and not any(got[1])
              and got[0]==tuple(row)+(0,)*(20-len(row)),'HIA row')
        encoded.append([w*(S//Q) for w in row])
    check(np.abs(weights/Q-kernel).max()<=1/Q+1e-14,'rounding')
    return weights/Q,encoded


def sample(parameters,s,t,rng,shape):
    x,a,mu,sig,d=parameters
    when=np.zeros(DRAWS)
    left=np.zeros(DRAWS,dtype=int)
    right=left.copy()
    for k in range(ceil(t/d)):
        dist=x if k==0 else a
        if mu:
            dt=rng.wald(dist/abs(mu),(dist/sig)**2,size=DRAWS)
            if mu>0:
                dt[rng.random(DRAWS)>exp(-2*mu*dist/sig**2)]=np.inf
        else:
            dt=(dist/(sig*rng.standard_normal(DRAWS)))**2
        when+=dt+(d if k else 0)
        left+=when<=s
        right+=when<=t
    return np.bincount(left*shape[1]+right,minlength=int(np.prod(shape))).reshape(shape)/DRAWS


def risk(mass,predictions):
    return float(1-2*(mass*predictions).sum()+(mass.sum(1)*np.square(predictions).sum(1)).sum())


def main(source):
    law=upstream(source)
    engine=h.CarryNative()
    reference=h.CarryAssembly()
    rng=np.random.default_rng(SEED)
    rows=[]
    for x,a,sig,d in SHAPES:
        for mu in DRIFTS:
            for s,middle,t in TIMES:
                p=(x,a,mu,sig,d)
                joint,direct,r1=two(law,p,s,t)
                _,k12,r2=two(law,p,s,middle)
                _,k23,r3=two(law,p,middle,t)
                # Compile all three kernels before drawing any synthetic trajectories.
                active,w13=emit(engine,reference,direct)
                u,w12=emit(engine,reference,k12)
                v,w23=emit(engine,reference,k23)
                composed=k12@k23
                product=u@v
                base=np.tile(joint.sum(0),(len(joint),1))
                start=joint.sum(1)
                i,j=np.indices(joint.shape)
                impossible=(j-i>ceil((t-s)/d))
                analytic_leak=float((start[:,None]*composed)[impossible].sum())
                q_leak=float((start[:,None]*product)[impossible].sum())
                if t-s<d:
                    check(analytic_leak>0 and q_leak>0 and not joint[impossible].any(),
                          'expected a refractory violation')
                observed=sample(p,s,t,rng,joint.shape)
                risks={tag:risk(joint,vv) for tag,vv in {
                    'marginal':base,'direct':direct,'two_bridges':composed,'direct_hia':active,
                    'composed_hia_tables':product}.items()}
                check(risks['direct_hia']<=risks['direct']+joint.shape[1]/Q**2+3e-15,
                      'excess Brier')
                rows.append(dict(parameters=p,dates=[s,middle,t],diagnostics=[r1,r2,r3],
                    weights_q38=dict(first_to_last=w13,first_to_middle=w12,middle_to_last=w23),
                    joint=joint.tolist(),max_cell_gap_mc=float(np.max(abs(observed-joint))),
                    mc_total_variation=float(abs(observed-joint).sum()/2),
                    forbidden_mass_composed=analytic_leak,forbidden_mass_composed_q24=q_leak,
                    conditional_tv_average=float(abs(joint-start[:,None]*composed).sum()/2),
                    expected_brier=risks,empirical_brier={k:risk(observed,vv)
                    for k,vv in [('marginal',base),('direct_hia',active),('composed',product)]}))
    return dict(source=PIN,script=sha256(Path(__file__).read_bytes()).hexdigest(),
        synthetic=True,seed=SEED,draws_each=DRAWS,raw_native_calls=engine.calls,
        interpreter_calls=reference.calls,rows=rows)


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('upstream',type=Path)
    ap.add_argument('result',type=Path)
    a=ap.parse_args()
    check(not a.result.exists(),'output exists')
    data=main(a.upstream)
    with a.result.open('x') as f:
        json.dump(data,f,indent=2,allow_nan=False)
        f.write('\n')
