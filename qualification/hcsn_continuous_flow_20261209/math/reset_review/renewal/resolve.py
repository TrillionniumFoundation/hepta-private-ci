"""Deterministic quadrature of both exit samplers followed by one fixed Philox cohort."""
from .run import *
from .symmetry import conditional,table

def from_transforms(first,repeat):
    a,b=first
    h,g=repeat
    denom=1-eta*h
    m=b/denom + a*eta*(g+WAIT*h)/denom**2
    return float(m)

def midpoint(f):
    t=(np.arange(len(f)-1)+.5)*STEP
    m=np.diff(f)*np.exp(-t)
    return float(m.sum()),float(m@t)

def symmetric(x):
    t,f=table()
    k=np.flatnonzero(np.diff(f)>0.)
    dt=t[k+1]-t[k]
    mass=f[k+1]-f[k]
    # Conditional on the CDF bin the interpolated exit duration is uniform.
    nodes,weights=np.polynomial.legendre.leggauss(3)
    pts=(t[k,None]+dt[:,None]*(.5+.5*nodes[None,:])).ravel()
    p=(mass[:,None]*(weights[None,:]*.5)).ravel()
    v=1-wall(.5)
    z,m,prob,mean,weighted=1.,0.,1.,0.,0.
    for _ in range(56):
        duration=(v-x)**2*pts
        vals=p*np.exp(-duration)
        a,b=vals.sum(),vals@duration
        prob*=.5
        z,m=z*a,m*a+z*b
        mean+=prob*z
        weighted+=prob*m
        x=abs(2*x-v)
    return float(mean),float(weighted)

def cohort(rng,f0,f):
    # Accumulate durations in each path in integer time units plus deterministic waits.
    # Reimplemented independently of the three simultaneous interval trajectories.
    live=np.arange(N)
    steps=np.zeros(N,dtype=np.int64)
    M=np.zeros(N)
    hits=0
    for k in range(1,257):
        if not len(live):break
        q=rng.uniform(size=len(live))
        index=np.searchsorted(f0 if k==1 else f,q,side='right')
        hits+=len(live)
        steps[live]+=index
        tmin=(steps[live]-k)*STEP+(k-1)*WAIT
        keep=tmin<END
        live=live[keep]
        t=tmin[keep]+k*.5*STEP
        M[live]+=t*np.exp(-t)
    assert not len(live)
    return M,hits

def inspect():
    validate()
    true,var=conditional()
    first,_=law(.5,.1)
    repeat,_=law(.5,.5)
    ref=json.loads((here/'SYMMETRY.json').read_bytes())
    a0,a1=midpoint(first),midpoint(repeat)
    b0,b1=symmetric(.9),symmetric(.5)
    grid=from_transforms(a0,a1)
    walk=from_transforms(b0,b1)
    out=dict(script=sha(Path(__file__)),source=sha(here/'SYMMETRY.json'),protocol=sha(here/'RESOLVE.md'),
        exact=true,variance=var,grid_hits=[a0,a1],walk_hits=[b0,b1],
        grid_expected=grid,walk_expected=walk,grid_shift=grid-true,walk_shift=walk-true)
    print('analytic shifts',grid-true,walk-true,flush=True)
    original=json.loads((here/'RESULT.json').read_bytes())['cases']['0.5_1']
    trace,hits=cohort(np.random.Generator(np.random.PCG64(original['seed'])),first,repeat)
    out['replay']=dict(hits=hits,mean=float(trace.mean()),mean_difference=float(trace.mean()-ref['original']['mean']))
    assert abs(out['replay']['mean_difference'])<1.e-12 and hits==original['sample']['draws']
    out['seed']=991204
    out['prior_five']=ref['including_original']
    rng=np.random.Generator(np.random.Philox(out['seed']))
    total=0.;squares=0.;n=0;draws=0
    out['blocks']=[]
    for block in range(64):
        sample,h=cohort(rng,first,repeat)
        total+=float(sample.sum())
        squares+=float(sample@sample)
        n+=len(sample)
        draws+=h
        out['blocks'].append(dict(mean=float(sample.mean()),variance=float(sample.var(ddof=1)),draws=h))
        if block%16==15:print(block+1,n,draws,flush=True)
    out['new']=dict(count=n,draws=draws,mean=total/n,variance=(squares-total*total/n)/(n-1),
        standard_error=float(np.sqrt(var/n)),mean_z=float((total/n-true)/np.sqrt(var/n)))
    total+=out['prior_five']['count']*out['prior_five']['mean']
    n+=out['prior_five']['count']
    out['all']=dict(count=n,mean=total/n,mean_z=float((total/n-true)/np.sqrt(var/n)))
    return out

if __name__=='__main__':
    r=inspect()
    with Path(sys.argv[1]).open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
