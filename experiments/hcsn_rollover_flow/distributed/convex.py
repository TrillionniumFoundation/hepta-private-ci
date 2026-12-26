"""Strong convexity of the fixed distributed model and absolute precision tests."""
from fractions import Fraction as Q
from pathlib import Path
import argparse
import csv
import json

from distributed import tight as D
from graded import bound as B
from graded.refine import decimal,weight_bounds
from graded.rails import refine


ROOT=Path(__file__).resolve().parent
R,LAM,ALPHA=D.R,D.LAMBDA,D.ALPHA
N=D.N
COUNTS=(511,512)
TAU=Q('.000259432')
WIDE=Q('31.623')
ETA=Q('1e-13')
TOL=Q('.001')


def circuit(i):
    """Bound the full receiver's first and second derivatives, not just f''/d."""
    c,b=B.CENTER[i],B.CENTER[1-i]
    v,g=abs(B.SLOPE[i]),abs(B.SLOPE[1-i])
    dist=abs(B.ANCHOR[i]-B.ANCHOR[1-i])
    x,r,p,t,a,j=refine(c,B.R)
    _,_,p0,t0=B.propagate(c,Q(0),120)
    h=abs(x-B.ANCHOR[i])+r+B.EPS
    assert 0<h<dist/2 and B.EPS>=ETA
    span=dist-h
    ratio=h/span
    u=dist/span**2
    v2=2*dist/span**3
    w1=4*ratio**3*u
    w2=(12*ratio**2+32*ratio**6)*u*u+4*ratio**3*v2
    spread=abs(c-b)+h/v+(dist+h)/g
    _,l1=weight_bounds(i,h)
    l2=2*w1*(1/v+1/g)+w2*spread
    first=(abs(p0-B.SLOPE[i])+t0)/v+l1*(abs(p)+t)
    second=(1/v+l1)*(abs(a)+j)+l2*(abs(p)+t)**2
    assert first<D.FLOOR and second<D.C[i]
    assert (abs(p)+t)/v<Q('1.0001') and 1+v*l1<Q('1.000001')
    if i==1:
        assert Q('.04')<x-r and x+r<Q('.043')
        assert B.SLOPE[i]>0 and 1/v-l1>500 and 1/v+l1<508
    return dict(log_interval_radius=decimal(h),receiver_slope_error=decimal(l1,places=26),
                receiver_abs_second=decimal(l2),composite_center_slope_error=decimal(first),
                composite_abs_second=decimal(second))


def arithmetic():
    assert N==1024 and B.R==10*R and R==Q('4e-8')
    assert LAM==Q('.001') and ALPHA==Q('2.4e-10')
    assert B.CENTER==(0,Q('-.5')) and B.SLOPE[0]<0
    table=B.t.certificate()['sha256']
    B.t.smooth()
    sectors=[circuit(i) for i in range(2)]
    assert sum(COUNTS)==N-1
    ds=[D.FLOOR+c*R for c in D.C]
    product=lambda sign:(1+sign*ds[0])**COUNTS[0]*(1+sign*ds[1])**COUNTS[1]
    assert product(1)<1+TAU and product(-1)>1-TAU
    assert WIDE**2*LAM>1 and ALPHA*(1+TAU)*5*WIDE<R
    curvature=5*ALPHA*(1+TAU)**3*sum(n*c for n,c in zip(COUNTS,D.C))
    residual=1+(1+TAU)*WIDE
    floor=LAM-curvature*residual
    ceiling=LAM+(1+TAU)**2+curvature*residual
    assert curvature<Q('7.8e-6') and residual<Q('32.64')
    assert floor>Q('.000745') and ceiling<Q('1.003')
    assert ceiling/floor<1346
    return dict(table=table,sectors=sectors,
                output_second=decimal(curvature),residual_bound=decimal(residual),
                strong_convexity=decimal(2*floor,True),gradient_lipschitz=decimal(2*ceiling),
                condition_upper=decimal(ceiling/floor))


def precision():
    # All results concern state increments, not perturbations of the weight tensor.
    q=1-TAU
    u=1+TAU
    denom=q*N
    assert denom*Q('4e-11')>R
    necessary=ALPHA*TOL/denom
    sufficient=ALPHA*TOL/(u*N)
    assert u*(5*WIDE*ALPHA+N*sufficient)<R
    # One repeated raw normalized-quote offset for one class at high stations.
    # log(1+eta*exp(-s)) >= eta / (exp(s)+eta), for eta >= 0.
    high=COUNTS[1]
    assert Q(1)/(1/(1-Q('.043'))+ETA)>Q('.95')
    raw_gain=Q('.95')*500
    quote_tol=ALPHA*TOL/(q*high*raw_gain)
    signal_bound=u*5*7
    max_radius=u*(ALPHA*5*7+high*508*ETA)
    increase=q*high*raw_gain*ETA/ALPHA
    assert max_radius<Q('3.45e-8')<R and increase>101>2*signal_bound
    # Even ideal computation followed by a binary32 store at p=-.5 can lose a row.
    # A partial sum within a pair after a rounded odd station obeys the same bound.
    assert signal_bound*ALPHA<Q(1,2**26)
    # Normalized log residual: exact coding/decoding plus signed fixed-point channel.
    half_step=Q(1,2**20)
    relative=Q('1.000001')
    assert ALPHA*max(map(abs,B.SLOPE))*half_step<B.EPS
    score_error=u*N*relative*half_step
    signal=u*(5*WIDE+N*relative*half_step)
    assert score_error<TOL and signal*ALPHA<R
    assert signal*Q('1.0001')<159<256-2*half_step
    return dict(score_tolerance=str(TOL),necessary_pulse=decimal(necessary,places=28),
                sufficient_pulse=decimal(sufficient,True,28),
                necessary_high_raw_quote=decimal(quote_tol,places=28),
                raw_offset=str(ETA),one_class_min_rise=decimal(increase,True),
                perturbed_max_radius=decimal(max_radius),clean_abs_score=decimal(signal_bound),
                high_storage_half_ulp=str(Q(1,2**26)),normalized_half_step=str(half_step),
                normalized_max_score_error=decimal(score_error))


def data_trial(data,task,ref):
    import numpy as np
    x,y,_,n,k=D.load(data,task,13)
    features=D.features(x,n,task)
    h=D.hadamard(N,dtype=float)[:features.shape[1]]/32
    f=features[:n]
    coeff=np.linalg.solve(f.T@f/n+float(LAM)*np.eye(len(h)),f.T@y[:n]/n)
    w=h.T@coeff
    test=features[k:]@h
    labels=y[k:].argmax(axis=1)
    assert np.linalg.norm(w)<7 and np.max(np.linalg.norm(test,axis=1))<5
    assert np.sum(f*f)/n<=1
    full=test@w
    clean=(full.argmax(axis=1)==labels).sum()
    assert len(labels)==int(ref['test']) and clean==int(ref['linear_correct'])
    # Every high write becomes its exact center. Last low output has only the last row.
    limit=float(ALPHA)*(1+float(TAU))*5*7
    endpoints=np.array([-.5-limit,-.5+limit]).astype(np.float32)
    assert np.all(endpoints==-.5)
    last_row=test[:,-1,None]*w[-1]
    guessed=last_row.argmax(axis=1)
    assert len(np.unique(guessed))<=2
    return dict(task=task,train=n,test=len(labels),weight_norm=float(np.linalg.norm(w)),
                baseline_correct=int(clean),binary32_high_correct=int((guessed==labels).sum()),
                predicted_classes=np.unique(guessed).tolist(),
                positive_offset_class0_correct=int((labels==0).sum()))


def trials(data):
    with (ROOT/'stable.csv').open() as f:
        refs={r['task']:r for r in csv.DictReader(f)}
    return [data_trial(data,key,refs[key]) for key in ('av','har','digits')]


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions are part of the verification')
    p=argparse.ArgumentParser()
    p.add_argument('data',nargs='?')
    p.add_argument('--write',action='store_true')
    args=p.parse_args()
    result=dict(exact=arithmetic(),precision=precision())
    if args.data:
        result['tasks']=trials(args.data)
    name=ROOT/'convex.json'
    if args.write:
        if not args.data:
            p.error('Please supply the HCSN10 data root with --write')
        name.write_text(json.dumps(result,indent=2)+'\n')
    old=json.loads(name.read_text())
    assert old['exact']==result['exact'] and old['precision']==result['precision']
    if args.data:
        for a,b in zip(result['tasks'],old['tasks'],strict=True):
            assert abs(a['weight_norm']-b['weight_norm'])<1.e-10
            b['weight_norm']=a['weight_norm']
            assert a==b
    print(json.dumps(result,indent=2))
