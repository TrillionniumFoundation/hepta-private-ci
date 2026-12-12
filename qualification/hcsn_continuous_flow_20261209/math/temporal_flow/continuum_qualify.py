"""Compare an ALE discretization and its tangent with a continuum integral."""
import json,sys,traceback,time
from pathlib import Path
import numpy as np
from . import flow as F,discrete as D,continuum as Q
from .qualify import error,hashfile
here=Path(__file__).resolve().parent


def volume(p,n):
    dt=.4/n
    g=F.Mesh(n=n,m=3+int(np.ceil(p[5]/dt)),dt=dt)
    para=F.DEFAULT.copy()
    para[:6]=p[:6]
    f=np.arange(2*n+1)/(2*n)
    shape=np.sin(2*np.pi*f)+.45*np.cos(4*np.pi*f)
    q=p[6]+p[7]*shape
    b,bq=g.wall(q[0])
    Z=para[3]-b
    xa=(para[4]-b)/Z
    rho,prime=F.spline(n*(g.centers-xa))
    s=np.r_[rho,np.zeros(g.m),q[0],0.]
    run=D.rollout(g,para,s,q[1:],prescribed=True)
    def collect(history,observed):
        return np.r_[history[-1,-1],history[-1,n:-2].sum(),history[1:,-1].sum()*dt,
                     observed[-1,[2,3,5]]]
    out=collect(run.states,run.values)
    tangent=[]
    for seed in np.eye(len(p)):
        dp=np.r_[seed[:6],np.zeros(6)]
        dq=seed[6]+seed[7]*shape
        db=bq*dq[0]
        dxa=(seed[4]-db-xa*(seed[3]-db))/Z
        ds=np.r_[-n*dxa*prime,np.zeros(g.m),dq[0],0.]
        st,ob=run.jvp(ds,dp,dq[1:])
        tangent.append(collect(st,ob))
    return out,np.stack(tangent,axis=1),float(abs(run.states[:,:-2].sum(1)-1.).max())


def row(k,x,y,m):
    return dict(level=k,terminal=x.tolist(),jacobian=y.tolist(),mass_error=m)


def compare(r,a,b):
    x,y=np.array(r['terminal']),np.array(r['jacobian'])
    r.update(scaled_values=error(x,a),scaled_derivatives=error(y,b),
             value_gaps=(x-a).tolist(),gradient_gaps=(y-b).tolist())


def run():
    pin=here/'CONTINUUM_MANIFEST.json'
    for f,h in json.loads(pin.read_text())['sources'].items():
        if hashfile(here.parent/f)!=h:raise ValueError(f)
    p=Q.DEFAULT.copy()
    control=p.copy()
    control[7]=0.
    val=Q.spectral(control,.13)
    ref=[]
    for k in (384,768,1536):
        x,m,minimum=Q.terminal(p,k)
        y=Q.derivative(p,k)
        r=row(k,x,y,m)
        J=Q.emission(control,k,.13)[1][-1]
        r.update(min_emission=minimum,spectral_error=abs(J-val),spectral_prediction=J)
        ref.append(r)
    for r in ref[:-1]:compare(r,x,y)
    half=error(Q.derivative(p,k,1e-5),y)
    check=bool(half<1.e-5 and ref[-1]['spectral_error']<2.e-4 and abs(m)<2.e-5
               and max(ref[-2]['scaled_values'],ref[-2]['scaled_derivatives'])<2.e-4)
    levels=[]
    for k in (12,24,48,96,192):
        r=row(k,*volume(p,k))
        compare(r,x,y)
        levels.append(r)
    ratios={key:levels[-1][key]/levels[0][key] for key in ['scaled_values','scaled_derivatives']}
    gate=bool(max(ratios.values())<.25 and max(levels[-1][key] for key in ratios)<.05
              and max(r['mass_error'] for r in levels)<2.e-10)
    return dict(manifest=hashfile(pin),names=Q.NAMES,outputs=Q.OUTPUTS,parameters=p.tolist(),
                constant_wall_spectral=val,reference=ref,half_difference_error=half,
                ale=levels,ratios=ratios,reference_ok=check,comparison_ok=gate,passed=gate and check)


if __name__=='__main__':
    start=time.perf_counter()
    dst=here/(sys.argv[1] if len(sys.argv)>1 else 'CONTINUUM_RESULT.json')
    if dst.parent!=here:raise ValueError('local output only')
    with dst.open('x') as stream:
        try:r=run()
        except Exception:r=dict(passed=False,error=traceback.format_exc())
        r['seconds']=time.perf_counter()-start
        json.dump(r,stream,indent=2,allow_nan=False)
    print(r['passed'],r.get('error'),r['seconds'])
    if not r['passed']:raise SystemExit(1)

