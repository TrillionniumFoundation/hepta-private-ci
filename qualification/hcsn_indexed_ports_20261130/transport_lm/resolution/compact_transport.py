"""Compare compact fixed tables and a positive two-moment closure on held-out controls."""
import argparse
import json
from pathlib import Path
import time

import numpy as np
from scipy.integrate import quad
from scipy.special import ndtr

from resolution_physics import BASE, C, DRIFT, H, IDIO, RESET, VAR, nodes, replicate, run_grid

EDGES=np.r_[0.,(BASE[1:]+BASE[:-1])/2,np.inf]
RESET_BIN=int(np.searchsorted(EDGES[1:],RESET))
SD=IDIO*np.sqrt(H)


def truncated_normal(mean):
    """Unnormalized zeroth, first and second raw moments in each bin."""
    lo=(EDGES[:-1]-mean)/SD
    hi=(EDGES[1:]-mean)/SD
    mass=np.where(lo>=0,ndtr(-lo)-ndtr(-hi),ndtr(hi)-ndtr(lo))
    pdf_lo=np.exp(-.5*lo**2)/np.sqrt(2*np.pi)
    pdf_hi=np.exp(-.5*hi**2)/np.sqrt(2*np.pi)
    dp=pdf_lo-pdf_hi
    zphi_lo=lo*pdf_lo
    zphi_hi=np.where(np.isfinite(hi),hi,0.)*pdf_hi
    first=mean*mass+SD*dp
    second=(mean**2+SD**2)*mass+2*mean*SD*dp+SD**2*(zphi_lo-zphi_hi)
    return np.stack([mass,first,second],axis=1)


def transported_atoms(x,z):
    m=x[:,None]+DRIFT*H+C*np.sqrt(H)*z
    k=2*x[:,None]/(VAR*H)
    image=np.exp(-k*m+.5*(k*SD)**2)
    alive=truncated_normal(m)-image[:,None,:]*truncated_normal(m-k*SD**2)
    hit=ndtr(-m/SD)+image*ndtr((m-k*SD**2)/SD)
    assert alive[:,0,:].min()>=-1e-12
    assert abs(alive[:,0,:].sum(1)+hit[:,0]-1.).max()<2e-12
    return alive,hit[:,0]


def atoms(state):
    result=[]
    for i,(p,first,second) in enumerate(state.T):
        if p<=1e-15:
            continue
        low,high=EDGES[i:i+2]
        mean=np.clip(first/p,low,high)
        var=max(0.,second/p-mean*mean)
        if var<=1e-14 or mean<=low or mean>=high:
            result.append((p,mean))
            continue
        gap=mean-low
        min_gap=0. if not np.isfinite(high) else var/(high-mean)
        if min_gap>gap+1e-7:
            raise ValueError('conditional variance outside support')
        a=min(gap,max(np.sqrt(var),min_gap))
        b=var/a
        result.extend([(p*b/(a+b),mean-a),(p*a/(a+b),mean+b)])
    return np.asarray(result).T


def run_moments(zs):
    state=np.zeros((3,len(BASE)))
    reset_mom=np.array([1.,RESET,RESET**2])
    state[:,RESET_BIN]=reset_mom
    held=0.
    flux=[]
    for z in zs:
        weights,x=atoms(state)
        alive,cross=transported_atoms(x,z)
        next_state=np.einsum('i,irj->rj',weights,alive)
        next_state[:,RESET_BIN]+=held*reset_mom
        held=float(weights@cross)
        state=next_state
        assert abs(state[0].sum()+held-1.)<2e-11
        flux.append(held)
    return flux


def numeric_checks():
    largest=0.
    for x in [.015,.25,.75,2.7]:
        for z in [-2.,0.,1.87]:
            vals,_=transported_atoms(np.array([x]),z)
            m=x+DRIFT*H+C*np.sqrt(H)*z
            k=2*x/(VAR*H)
            for i,(lo,hi) in enumerate(zip(EDGES,EDGES[1:])):
                for r in range(3):
                    def density(y):
                        return y**r*np.exp(-.5*((y-m)/SD)**2)*(-np.expm1(-k*y))/(np.sqrt(2*np.pi)*SD)
                    got=quad(density,lo,hi,epsabs=3e-13)[0]
                    largest=max(largest,abs(got-vals[0,r,i]))
    assert largest<5e-11
    return largest


def held_out():
    rng=np.random.default_rng(931107)
    seq={}
    for i in range(16):
        seq[f'iid_{i:02d}']=rng.uniform(-2,2,16)
    for i in range(16):
        noise=rng.uniform(-2,2,16)
        for t in range(1,16):
            noise[t]=.8*noise[t-1]+.2*noise[t]
        seq[f'smooth_{i:02d}']=noise
    for i in range(16):
        sign=rng.choice([-1,1])
        amp=rng.uniform(0,2,2)
        cut=rng.integers(4,13)
        seq[f'switch_{i:02d}']=sign*np.r_[np.full(cut,-amp[0]),np.full(16-cut,amp[1])]
    for i in range(16):
        sign=rng.choice([-1,1])
        amp=rng.uniform(.5,1.7)
        seq[f'noisy_{i:02d}']=np.clip(sign*np.repeat([-amp,amp],8)+rng.uniform(-.6,.6,16),-2,2)
    return seq


def fixed(n,L,p):
    out=.04+(L-.04)*np.linspace(0,1,n)**p
    i=np.argmin(abs(out[1:-1]-RESET))+1
    out[i]=RESET
    return np.sort(out)


def grid_flux(x,z):
    return run_grid(x,z)['by_frame']


def error(pred,ref):
    residual=np.asarray(pred)-np.asarray(ref)
    return dict(cumulative=float(residual.sum()),resets=float(residual[:-1].sum()),
                max_frame=float(np.abs(residual).max()))


def aggregate(rows):
    c=np.abs([v['cumulative'] for v in rows])
    return dict(mean=float(np.mean(c)),median=float(np.median(c)),max=float(c.max()),
                max_frame=float(max(v['max_frame'] for v in rows)))


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--physics',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    selfcheck=numeric_checks()
    physics=json.loads(args.physics.read_text())
    train={k:np.asarray(v['z']) for k,v in physics['cases'].items()}
    targets={k:v['grid']['dx025']['by_frame'] for k,v in physics['cases'].items()}
    development={}
    choices={}
    for size in (9,17):
        specs=[]
        for L in (1.6,2.4,3.2,4.5):
            for p in (1.3,1.75,2.3):
                x=fixed(size,L,p)
                summary=aggregate([error(grid_flux(x,z),targets[n]) for n,z in train.items()])
                specs.append((summary['max'],summary['mean'],L,p,summary))
        best=min(specs,key=lambda v:v[:4])
        choices['fixed'+str(size)]=fixed(size,best[2],best[3])
        development[str(size)]=[dict(L=a[2],p=a[3],metric=a[4]) for a in specs]
    holdouts=held_out()
    sets={'calibration':train,'heldout':holdouts}
    candidates={'original':BASE,**choices,'moments':None}
    records={}
    timing={k:0. for k in candidates}
    for split,controls in sets.items():
        store={}
        for i,(name,z) in enumerate(controls.items()):
            ref=targets[name] if split=='calibration' else grid_flux(nodes(.025),z)
            row={'z':z.tolist(),'fine_reference':ref,'method':{}}
            for k,x in candidates.items():
                start=time.perf_counter()
                flux=run_moments(z) if x is None else grid_flux(x,z)
                timing[k]+=time.perf_counter()-start
                row['method'][k]=dict(events=flux,**error(flux,ref))
            if split=='heldout' and i%16 in (0,15):
                m=replicate(z,'full',946000+i)
                row['mc']={k:m[k] for k in ['cumulative','cumulative_se','resets','resets_se','by_frame']}
            store[name]=row
        records[split]=store
    summary={}
    for split,rows in records.items():
        groups=['all'] if split=='calibration' else ['all','iid','smooth','switch','noisy']
        summary[split]={g:{k:aggregate([rec['method'][k] for n,rec in rows.items()
                                       if g=='all' or n.startswith(g+'_')])
                           for k in candidates} for g in groups}
    passed={}
    for k in candidates:
        two=[summary[s]['all'][k] for s in records]
        passed[k]=(all(v['median']<.02 and v['max']<.10 for v in two) and
                   two[1]['max']<.5*summary['heldout']['all']['original']['max'])
    out=dict(scalar_state_count=dict(original=6,fixed9=10,fixed17=18,moments=16),
             chosen={k:v.tolist() for k,v in choices.items()},
             calibration_candidates=development,analytic_moment_quad_max_error=selfcheck,
             forward_uncached_total_seconds=timing,summary=summary,passed=passed,trajectories=records)
    args.output.write_text(json.dumps(out,allow_nan=False,separators=(',',':'))+'\n')
    print('calibration',summary['calibration']['all'])
    print('heldout',summary['heldout']['all'])
    print('pass',passed,'cumulative uncompiled seconds',timing)


if __name__=='__main__':
    main()
