"""A four-point Call/Risk counterexample with complete renewal output."""
import hashlib
import json
from pathlib import Path

import numpy as np

from stationary import Contract


def main():
    c=Contract();b=-.25;gap=c.reset-b
    y=np.array([.05,.2,.6,1.2])
    k=c.kappa;r=c.discount;q=c.reward
    H=np.exp(-k*y);Hg=np.exp(-k*gap)
    delta=np.exp(-r*c.delay)
    A=(1-delta)/(1-delta*(2*Hg-Hg*Hg))
    call=q/(r*k*c.call_scale)*(k*y+np.expm1(-k*y))
    risk=A*(2*H-H*H)
    observation=np.stack([np.ones_like(y),call,risk])
    u,s,vh=np.linalg.svd(observation,full_matrices=True)
    assert s[-1]>1e-5
    nu=vh[-1]
    positive=np.maximum(nu,0);negative=np.maximum(-nu,0)
    positive/=positive.sum();negative/=negative.sum()
    discount=1.3
    D=.5*c.sigma**2;v=-c.drift
    ks=2*discount/(np.sqrt(v*v+4*D*discount)+v)
    hit=np.exp(-ks*y)
    first=[float(p@hit) for p in [positive,negative]]
    renewal=1-np.exp(-discount*c.delay-ks*gap)
    error=float(np.max(abs(observation@(positive-negative))))
    assert error<1e-13 and abs(first[0]-first[1])>1e-4
    result=dict(boundary=b,gap_support=y.tolist(),probability_positive=positive.tolist(),
                probability_negative=negative.tolist(),observation_names=['mass','normalized_call','normalized_risk'],
                equal_observations=[(observation@p).tolist() for p in [positive,negative]],
                maximum_observation_difference=error,observation_singular_values=s.tolist(),
                observation_discount=discount,first_hit_laplace=first,
                complete_renewal_discounted_counts=[x/renewal for x in first],
                scope='Continuous half-line diffusion; identical initial Call/Risk moments but distinct future whole-renewal event counts. Does not claim all approximate reductions fail.',
                source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    (Path(__file__).parent/'NONCLOSURE_RESULTS.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    main()
