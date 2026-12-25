"""Synthetic exact invariance of a centered affine simplex calibrator.

No actual calibration profile, checkpoint, or market row is loaded. The source
contract is normalize(a + lambda*normalize(raw)), with nonnegative fixed a.
Exact invariance is separate from the floating-point counterexample and from
any independently collected native finite-row diagnostics.
"""
from fractions import Fraction as F
from hashlib import sha256
import json
import math
from pathlib import Path
import random


MARKERS=tuple(map(F,(-13,-6,-2,0,2,6,13)))


def normalize(values):
    total=sum(values,F(0))
    assert total>0 and all(x>=0 for x in values)
    return tuple(x/total for x in values)


def median(values):
    s=sorted(values);n=len(s)
    return s[n//2] if n%2 else (s[n//2-1]+s[n//2])/2


def dot(x,y):
    return sum((a*b for a,b in zip(x,y,strict=True)),F(0))


def calibrate(raw,a,weight):
    p=normalize(raw)
    assert weight>=0 and all(x>=0 for x in a)
    return normalize(tuple(x+weight*v for x,v in zip(a,p,strict=True)))


def cells(direction,spread,train_n):
    threshold=median(direction[:train_n]);spread_threshold=median(spread[:train_n])
    return tuple(2*int(d>threshold)+int(s>spread_threshold)
                 for d,s in zip(direction,spread,strict=True))


def kl(p,q):
    return sum(float(x)*math.log(float(x/y)) for x,y in zip(p,q,strict=True) if x)


def encode(value):
    if isinstance(value,F):return str(value)
    if isinstance(value,dict):return {str(k):encode(v) for k,v in value.items()}
    if isinstance(value,(tuple,list)):return [encode(v) for v in value]
    return value


def main():
    rng=random.Random(20261214127)
    count=dict(profiles=0,rows=0,partition_equalities=0,KL_contractions=0,
               certified_perturbed_rows=0,normalization_constants_not_one=0)
    largest_kl_ratio=0.
    digest=sha256()
    for case in range(64):
        # Lift F64 storage constants exactly; their real sums need not be one.
        prior=tuple(F(float(x)) for x in normalize(tuple(F(rng.randrange(1,20)) for _ in range(7))))
        mean=tuple(F(float(x)) for x in normalize(tuple(F(rng.randrange(1,20)) for _ in range(7))))
        upper=min((F(1),)+tuple(p/m for p,m in zip(prior,mean,strict=True) if m>0))
        weight=upper/2
        a=tuple(p-weight*m for p,m in zip(prior,mean,strict=True))
        total=sum(a)+weight
        assert total>0 and weight>0
        rho=weight/total;c=dot(a,MARKERS)/total
        train_n=7+case%2
        raw=[]
        for _ in range(24):
            p=normalize(tuple(F(rng.randrange(1,50)) for _ in range(7)))
            # A small common scale models a raw softmax sum close to one.
            scale=1+F(rng.randrange(-4,5),10**7)
            raw.append(tuple(v*scale for v in p))
        raw[1]=raw[0]  # Preserve exact ties, not merely generic strict order.
        p=[normalize(v) for v in raw]
        q=[calibrate(v,a,weight) for v in raw]
        direction=[dot(v,MARKERS) for v in p]
        transformed=[dot(v,MARKERS) for v in q]
        ideal=[c+rho*d for d in direction]
        assert transformed==ideal
        assert median(transformed[:train_n])==c+rho*median(direction[:train_n])
        spread=[F(rng.randrange(1,5)) for _ in raw]
        before,after=cells(direction,spread,train_n),cells(transformed,spread,train_n)
        assert before==after
        # Every collision remains a collision; the fixed positive map is invertible.
        assert q[0]==q[1]
        for before_p,after_q in zip(p,q,strict=True):
            reconstructed=tuple((v-a[j]/total)/rho for j,v in enumerate(after_q))
            assert reconstructed==before_p
        # A rowwise perturbation certificate includes B-median movement.
        eps=F(1,10**5)
        errors=[F(rng.randrange(-10,11),10**6) for _ in raw]
        observed=[v+e for v,e in zip(ideal,errors,strict=True)]
        eps_b=max(abs(e) for e in errors[:train_n])
        observed_median=median(observed[:train_n])
        assert abs(observed_median-median(ideal[:train_n]))<=eps_b<=eps
        tau=median(direction[:train_n])
        for d,dh,e in zip(direction,observed,errors,strict=True):
            if rho*abs(d-tau)>abs(e)+eps_b:
                assert (dh>observed_median)==(d>tau)
                count['certified_perturbed_rows']+=1
        for j in range(0,24,2):
            source_kl=kl(p[j],p[j+1]);target_kl=kl(q[j],q[j+1])
            assert target_kl<=float(rho)*source_kl+2e-14
            if source_kl>1e-15:
                largest_kl_ratio=max(largest_kl_ratio,target_kl/(float(rho)*source_kl))
            count['KL_contractions']+=1
        count['profiles']+=1;count['rows']+=len(raw);count['partition_equalities']+=len(raw)
        count['normalization_constants_not_one']+=total!=1
        digest.update(json.dumps(encode(dict(case=case,c=c,rho=rho,cells=before)),sort_keys=True).encode())
    # Seven-class argmax can change even though every linear-score median cell
    # with its correspondingly refitted threshold is invariant.
    prior=(F(1,2),)+(F(1,12),)*6
    mean=(F(1,7),)*7;weight=F(1,10)
    a=tuple(p-weight*m for p,m in zip(prior,mean,strict=True))
    raw=(F(1,10),F(1,2))+(F(2,25),)*5
    out=calibrate(raw,a,weight)
    raw_argmax=max(range(7),key=lambda j:raw[j]);cal_argmax=max(range(7),key=lambda j:out[j])
    assert raw_argmax==1 and cal_argmax==0
    # A zero weight is the separate constant-map branch.
    inputs=[raw,tuple(reversed(raw)),mean]
    directions=[dot(calibrate(p,prior,F(0)),MARKERS) for p in inputs]
    assert len(set(directions))==1
    assert all(not d>median(directions) for d in directions)
    # A merely monotone non-affine transform need not commute with the average
    # of two middle observations. Native median uses this averaging convention.
    training=[F(0),F(2)];probe=F(6,5)
    assert probe>median(training) and probe**2<median([v**2 for v in training])
    # Positive weight alone is not enough for floating-point implementations.
    tiny=2.**-60
    f_inputs=[[.75,.25],[.25,.75]]
    def float_apply(p):
        p=[v/sum(p) for v in p]
        values=[.5+tiny*v for v in p]
        return [v/sum(values) for v in values]
    raw_d=[p[1]-p[0] for p in f_inputs]
    float_d=[q[1]-q[0] for q in map(float_apply,f_inputs)]
    assert raw_d==[-.5,.5] and float_d==[0.,0.]
    assert [d>0 for d in raw_d]!=[d>0 for d in float_d]
    report=dict(schema='hepta.wsp.calibrator-median-invariance-synthetic.v1',
                source_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
                scope='Synthetic profiles and exact rational invariance; no actual profile values or market rows loaded.',
                source_contract_sha256='623e2e871644d6f68efaba91e331150da0a453b557155aec4665b21b28dd0a96',
                native_partition_source_sha256='d929393adde4f10089be92ba64e5e1352065c2135aa4e14c4e05033763430d7f',
                counts=count,canonical_check_sha256=digest.hexdigest(),
                largest_float_KL_to_rho_bound_ratio=largest_kl_ratio,
                argmax_counterexample=dict(raw=raw,calibrated=out,raw_argmax=raw_argmax,calibrated_argmax=cal_argmax),
                nonlinear_even_median_counterexample=dict(training=training,probe=probe,
                    raw_threshold=median(training),transformed_threshold=median([v**2 for v in training])),
                positive_weight_float_collapse=dict(weight='1/1152921504606846976',
                    raw_direction=raw_d,computed_direction=float_d,
                    scope='Specified F64 toy arithmetic, not observed Hepta failure.'),
                limits=['Actual Torch F32 softmax, native F64 softmax and accumulation order must be compared separately.',
                        'The raw baseline in the exact theorem is the same normalized probability vector fed to the calibrator.',
                        'Positive affine invariance is for linear marker plus corresponding B median; not argmax, entropy, arbitrary nonlinear beliefs or an old unfitted threshold.',
                        'If lambda is zero, the direction becomes constant and the partition can change.',
                        'No classification or trading benefit follows from a preserved partition.'])
    path=Path(__file__).with_suffix('.json')
    path.write_text(json.dumps(encode(report),indent=2,allow_nan=False)+'\n')
    print(json.dumps(dict(output=str(path),**count,largest_KL_ratio=largest_kl_ratio),allow_nan=False))


if __name__=='__main__':
    main()
