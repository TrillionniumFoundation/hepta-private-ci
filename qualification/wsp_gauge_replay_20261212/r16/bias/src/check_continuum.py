"""Independent audit of the asymmetric prior reduction and integer bounds."""
from itertools import product
from continuum import (np,F,q,GA,load,Options,Study,ROOT,UNIT,COEFF,GRID,
                       exp_bounds,envelope,corners,verify_dual,OUT,json,MULT,OSC_SCALE,ceil)
import sys


def verify_parameterization(p):
    rng=np.random.default_rng(90012)
    count=0
    axis=(-4,-4,-2,0,2,4,4)
    for i in rng.choice(len(p.ix),size=36,replace=False):
        # Work at both ends of rational exponential enclosures.
        z=[q(t) for t in p.z[i]]
        vec=[exp_bounds(t-max(z)) for t in z]
        eta=[int(k) for k in rng.integers(1,1000,7)]
        c=min(F(2),q(p.cost[i])+F(1,10))
        t=int(p.ix[i])%4
        for s,r,e,orient in product((1,-1),(1,2),(1,-1),(1,-1)):
            v=q(p.V[t,r])*GA
            charge=c-q(p.V[t,r-1])*GA
            price=[min(4,max(-4,s*q(m)-charge))-v for m in p.M]
            out=envelope(p,i,s,r,orient,e)
            # beta/alpha ranges from a strongly directional prior to a
            # symmetric prior. Force exact rational distances to the faces.
            for eps in [F(1,32),F(1),F(4)]:
                b=[F(0)]*7
                b[0 if e==1 else 6]=(4-eps)/4
                b[3]=eps/5
                b[0]+=F(1,8)
                b[-1]+=F(1,8)
                S=4+e*sum(u*a for u,a in zip(b,axis))
                B=(1+sum(b))/S
                L=sum(b[2:5])/S
                assert 0<S<=4 and 0<=B<=60000 and 0<=L<=6
                params=[F(1),B,L,S,B*S,L*S]
                extra=sum(u*h for u,h in zip(b,price))
                # Check each column separately, independent of any cancellation.
                for j in range(7):
                    for x in vec[j]:
                        denominator=S if axis[j]*e==4 else 1
                        exact=eta[j]*x*orient*(price[j]+extra)/denominator
                        upper=eta[j]*sum(int(u)*a for u,a in zip(out[:,j],params))/COEFF
                        assert 0<=upper-exact<F(1,10000)
                        count+=1
    return count


def reject(fn):
    try:
        fn()
    except AssertionError:
        return
    raise RuntimeError('accepted a corrupted certificate')


def test(features,path,ticks=0):
    assert __debug__
    p,ref,_=load('F',features,path)
    cases=verify_parameterization(p)
    stem='continuum' if not ticks else f'continuum_{ticks}'
    proof=json.loads((OUT/(stem+'_proof.json')).read_text())
    assert proof['binding']['ticks']==ticks
    for e,node in zip((1,-1),proof['tree'],strict=True):
        study=Study(Options(p,ref),e,ticks)
        g,a=study.arrays(ROOT)
        for mat,coeffs in ((g,study.wait),(a,study.action)):
            vs=corners(ROOT)
            na=np.array(coeffs,dtype=object)
            gap=GRID*GRID*(COEFF//UNIT)
            for ix in range(0,len(coeffs),13):
                refmax=[]
                for v in vs:
                    linear=np.array(na[ix],dtype=object).reshape(-1,6,7)
                    exact=np.vstack([v.astype(object)@c for c in linear]).max(0)
                    for term in exact:
                        value=ceil(F(int(term),gap))
                        estimate=max(value,ceil(F(value*study.factor,MULT)))
                        assert F(estimate)>=F(int(term),gap)
                        assert F(estimate)>=F(int(term),gap)/exp_bounds(-F(ticks,OSC_SCALE))[0]
                        refmax.append(estimate)
                assert np.array_equal(mat[ix],np.asarray(refmax,dtype=np.int64))
        term=node['remove'][0]
        verify_dual(g,a,term)
        reject(lambda:verify_dual(g,a,[term[0],-1]))
        reject(lambda:verify_dual(g,a,[term[0],10**19]))
        reject(lambda:verify_dual(g,a,[len(a),1]))
    print('rational comparisons',cases,'integer arrays and mutations passed',flush=True)


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('features')
    parser.add_argument('path')
    parser.add_argument('--ticks',type=int,default=0)
    test(**vars(parser.parse_args()))
