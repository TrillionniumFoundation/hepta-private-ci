"""Small exact adversarial tests with no model or archive requirement."""
from cross import *
from radius import widest


def test_words():
    for d in (0.,-0.,1.e-15,.5,-.5,2.,-2.):
        assert number(bitkey(d))==d
        assert at(ceil_word(F(d)))==at(floor_word(F(d)))==F(d)
        for q in (0.,.5,math.nextafter(.5,1.),.125,1.,2.):
            for a in (0,2,5):
                assert analytic(d,q,a)==change_point(d,q,a)
    assert ceil_word(F(0))==bitkey(-0.) and floor_word(F(0))==bitkey(0.)
    assert number(ceil_word(F(0),True))>0 and number(floor_word(F(0),True))<0


def test_erosion():
    rng=np.random.default_rng(19271834)
    checked=0
    for middle in (bitkey(1.),bitkey(0.),bitkey(-1.)):
        a=middle-10;b=middle+10
        W=list(range(a,b+1))
        D=(at(a),at(b))
        step=min(abs(at(q)-at(q-1))for q in W if at(q)!=at(q-1))
        for sample in range(8):
            scores=rng.integers(-4,8,len(W)).tolist()
            ok=rng.integers(0,2,len(W)).astype(bool).tolist()
            if not sample:ok=[True]*len(W)
            if middle==bitkey(0.):
                # Both signed zeroes represent the same physical point.
                ok[9]=ok[10];scores[9]=scores[10]
            items=[Segment(q,q,Value(z,0,0,0,F()),0,0,0,F(),{})for q,z in zip(W,scores)]
            for threshold in (-4,0,6):
                result=widest(items,ok,threshold,D)
                support=[q for i,q in enumerate(W)if ok[i]and scores[i]>=threshold]
                allowed=set(support)
                safe=[]
                for w in support:
                    limit=min(at(w)-D[0],D[1]-at(w))
                    forbidden=min((abs(at(w)-at(q))for q in W if q not in allowed),default=limit+1)
                    safe.append((min(limit,forbidden),limit<forbidden))
                assert (None if not result else (F(result['exact']),result['included']))==max(safe,default=None)
            for k in (0,1,2,3,4,8,15,25):
                r=k*step/2
                got=solve(items,ok,D,r)
                brute=[]
                for v in W:
                    if at(v)-r<D[0]or at(v)+r>D[1]:continue
                    ids=[i for i,q in enumerate(W)if abs(at(q)-at(v))<=r]
                    if all(ok[i]for i in ids):brute.append(min(scores[i]for i in ids))
                assert (None if not got else got['worst'])==max(brute,default=None)
                checked+=1
    return checked


if __name__=='__main__':
    test_words()
    print('oracle and exhaustive box tests ok',test_erosion())
