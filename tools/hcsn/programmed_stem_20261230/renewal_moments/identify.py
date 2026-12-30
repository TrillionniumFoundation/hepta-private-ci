"""Moment-only consistency sets. This file uses newly simulated paths only."""
import json,math,sys
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from paths import J,check,sample,timeline


def projected_band(W,D,err,limit):
    """Necessary and sufficient residual check for a FIXED exact W and additive ball."""
    norm = np.linalg.norm(W)
    check(norm>1.e-12 and err>=0 and limit>0,'unresolved')
    center = float(np.sum(D*W)/norm**2)
    perp = float(np.linalg.norm(D-center*W))
    scan = [k for k in range(1,limit+1) if np.linalg.norm(D-W/k)<=err]
    if perp>err:
        check(scan==[], 'perpendicular miss')
        return dict(k=scan,band=None)
    rad = math.sqrt(max(0.,err**2-perp**2))/norm
    band = [float(center-rad),float(center+rad)]
    check(scan==[k for k in range(1,limit+1) if band[0]<=1/k<=band[1]],'integer inverse')
    return dict(k=scan,band=band)


def radius(n,t,b,var):
    # A sufficient two-sided Bernstein radius with log factor t.
    return math.sqrt(2*var*t/n)+2*b*t/(3*n)


def invert(Y,a,alpha,limit=64):
    """Known path and all-ready initial law. Assumes independent physical units."""
    n = len(Y)
    t = math.log(2/alpha)
    b,p = max(a*a,(1-a)**2),a*(1-a)
    v = float(np.mean(Y))
    keep = []
    margin = []
    for k in range(1,limit+1):
        variance = 2*p*p/k**2+p*(1-6*p)/k**3
        rad = radius(n,t,b,variance)
        dist = abs(v-p/k)-rad
        margin.append(abs(dist))
        if dist<=0:
            keep.append(k)
    # For all larger integers bound mean and variance by decreasing envelopes.
    j = limit+1
    upper = p/j+radius(n,t,b,2*p*p/j**2+p*abs(1-6*p)/j**3)
    return dict(n=n,alpha=alpha,mean_a=a,empirical_second=v,retained=keep,
        min_abs_slack=min(margin),enumerated_to=limit,tail_upper=upper,
        larger_unresolved=bool(v<=upper))


def run(weights):
    i,x = timeline(weights)
    coeff = [J.rates(float(v)) for v in x]
    cases = [(k,np.full(8,2.)) for k in (1,4,16)]
    cases.append((4,np.array([0.,.02,.5,1.,2.,3.,.7,1.3])))
    studies = []
    for j,(K,dt) in enumerate(cases):
        rng = np.random.default_rng(240819+j)
        a = 1.
        for (_,h),s in zip(coeff,dt,strict=True):
            eq = .5/(.5+h)
            a = eq+(a-eq)*math.exp(-(.5+h)*s)
        sim,_,_ = sample(rng,coeff,dt,K,65536)
        result = invert((sim[:,-1,1]-a)**2,a,.05/len(cases))
        studies.append(dict(seed=240819+j,K=K,dt=dt.tolist(),**result))
    op = J.segment(.35,.25,2.)
    m = np.array([.375,1.,0.,0.])
    W = op[2]+op[3]
    C = J.step(op,m,np.zeros((4,4)),4)[1]
    shifted = C+.001*np.eye(4)
    errors = {str(e):projected_band(W,shifted,e,64) for e in (.001,.003,.03)}
    return dict(law='generated trajectories, all-ready iid units; no real observations',
        family_alpha=.05, fresh_trials=studies, residual_bands=errors,
        residual_example='K=4, additive 0.001*I, Frobenius error radii, 1<=K<=64')


if __name__ == '__main__':
    result = run(Path(sys.argv[1]))
    with Path(sys.argv[2]).open('x') as out:
        json.dump(result,out,sort_keys=True,indent=1)
        out.write('\n')
    print(json.dumps(result))
