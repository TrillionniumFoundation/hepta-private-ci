"""Independent exact acceptance tests, arithmetic edges and dependence examples."""
from fractions import Fraction as F
from itertools import product
from pathlib import Path
import json
import sys

import uniform

if not __debug__:
    raise RuntimeError('enable assertions')


def coverage_walk():
    # Non-stationary: the next law depends on the previous sign.
    def visit(i,prev,levels,payout,probability):
        if i==13:
            return F(0)
        q=F(2,5) if prev<1 else F(3,5)
        level=levels+2*q
        result=0
        for y,p in ((0,1-q),(2,q)):
            capital=payout*y
            if not capital:
                continue
            if capital > uniform.VECTOR*(level/(i+1))**(i+1):
                result+=probability*p
            else:
                result+=visit(i+1,y,level,capital,probability*p)
        return result
    risk=visit(0,0,0,1,F(1))
    assert 0<risk<F(1,uniform.VECTOR)
    return risk


def endpoint_counterexample():
    # With a fair sign, a product factor is 0 or 2. Nine heads give 512.
    hits=any_endpoint=0
    for seq in product((0,1),repeat=18):
        a,b=all(seq[:9]),all(seq[9:])
        any_endpoint+=int(a or b)
        hits+=int(b)
    assert 2**8<uniform.SUFFIX<=2**9
    assert F(hits,2**18)<=F(1,uniform.SUFFIX)<F(any_endpoint,2**18)
    return hits,any_endpoint


def exact_prefixes(rows):
    facts=uniform.vector(rows)
    shifted=[F(1)]*4
    total=0
    for t,r in enumerate(rows,1):
        for j,(a,offset,unit) in enumerate(zip(r,[1,F(1,4),1,F(1,4)],[1,16384,1,16384])):
            shifted[j]*=offset+F(a,unit)
            root=F(facts[t-1][j],10**6)+offset
            assert root**t<=shifted[j]/960<(root+F(1,10**6))**t
        for shift in (F(1,8),F(5,4)):
            pos=uniform.positive_suffix(rows[:t],shift)
            def check(w):
                wealth=F(1)
                for ds,cs,dl,cl in rows[:t]:
                    asset=(1-w)*(ds+F(cs,16384))+w*(dl+F(cl,16384))
                    wealth*=1+asset/shift
                return wealth>=480
            if pos is None:
                assert not check(F(1))
            else:
                assert check(F(pos,10**6)) and check(F(1))
                assert not pos or not check(F(pos-1,10**6))
                total+=1
    # Zero product, a falling slope, and an empty accepted interval.
    assert uniform.vector([(-1,-4096,-1,-4096)])[0]==(-1000000,-250000,-1000000,-250000)
    assert uniform.positive_suffix([(1,0,-1,0)]*32,F(5,4)) is None
    return total


if __name__=='__main__':
    rows=uniform.read(Path(sys.argv[1]) if len(sys.argv)>1 else uniform.PANEL)
    assert json.dumps(uniform.summarize(rows),indent=2,sort_keys=True)+'\n'==(uniform.HERE/'results.json').read_text()
    print('Exact coordinate bounds at all 128 prefixes. Nonempty suffix certificates:',exact_prefixes(rows))
    print('Conditional mean example, probability of ever missing coverage:',coverage_walk())
    print('Endpoint and any-endpoint false positives among 262144 fair paths:',endpoint_counterexample())
