"""Exercise the actual early-closing class with deterministic rational draws."""
import deadline as d
from verify import D,R,F,json,outward,pair,verify
from itertools import product
import sys
if not __debug__:raise RuntimeError('enable assertions')

def implementation():
    source=d.randbelow
    total=0
    try:
        for l,u in [(F(1),F(1)),(F(1,2),F(1,2)),(F(1),F(1,2))]:
            for n in range(1,9):
                k,q=d.cutoff(n,l,u)
                for bits in product((0,1),repeat=n):
                    for hit in [0,1]:
                        def draw(den):
                            assert den==q.denominator
                            return 0 if hit else den-1
                        d.randbelow=draw
                        v=d.Trial(n,l,u)
                        for t,b in enumerate(bits,1):
                            r=v.add(u if b else -l)
                            if r is not None:break
                        assert r==int(sum(bits)>k or (sum(bits)==k and (hit or q==1)))
                        if t<n:
                            assert (r and (sum(bits[:t])>k or (sum(bits[:t])==k and q==1))) or (
                              not r and sum(bits[:t])+n-t<k)
                        try:v.add(0)
                        except ValueError:pass
                        else:raise AssertionError('extra draw')
                        total+=1
        v=d.Trial(10)
        for x in [True,1.0,F(-2),F(2)]:
            try:v.add(x)
            except ValueError:pass
            else:raise AssertionError('invalid score')
        assert v._t==0
        d.randbelow=lambda m:0
        assert any(v.add(F(1,3))==1 for i in range(10))
        v=d.Trial(10)
        d.randbelow=lambda m:m-1
        assert any(v.add(F(-1,3))==0 for i in range(10))
    finally:d.randbelow=source
    return total

def records():
    data=json.loads((D/'results.json').read_bytes())
    prior=json.loads((R/'power/results.json').read_bytes())
    stops=json.loads((D/'deadline.json').read_bytes())
    assert d.check()==stops['checks']
    for pair0,z in stops['positive_by'].items():
        l,u,g=pair0.split(':')
        if l==u=='1':a=prior['budgets']['4096']['alternatives'][str(F(int(g),1280))]
        else:a=data['additional'][('half' if l==u else 'margin')+':4096']['scenarios'][g]
        assert z[0][0]<=z[1][0]<=z[2][0] and z[2]==a['optimal']
    if '--replay' in sys.argv:
        assert json.loads(json.dumps(verify()))==data and d.run()==stops

if __name__=='__main__':
    records()
    print('Verified',implementation(),'endpoint and tie paths including early closure')
