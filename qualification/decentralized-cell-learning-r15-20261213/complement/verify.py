"""Small, independent checks for the four-repeat audit. Run without -O."""
from collections import Counter
from itertools import product, combinations
from fractions import Fraction as F
from math import prod
import json

import complement as c

if not __debug__:
    raise RuntimeError('enable assertions')


def ambiguous():
    # The other two teachers always return zero. The second is one minus the first.
    laws=[[(F(0),F(7,9)),(F(3,4),F(2,9))],
          [(F(1,4),F(14,15)),(F(1),F(1,15))]]
    tables=[]
    gains=[]
    for law in laws:
        distribution=Counter()
        gains.append(sum(r*w/2 for r,w in law))
        for magnitude,mass in law:
            for sign in (-1,1):
                p=(1+sign*magnitude)/2
                for word in product((0,1),repeat=4):
                    distribution[word]+=mass*prod(p if bit else 1-p for bit in word)/2
        assert sum(distribution.values())==1
        tables.append(distribution)
        assert sum(w*m**2 for m,w in law)==F(1,8)
        assert sum(w*m**4 for m,w in law)==F(9,128)
    assert tables[0]==tables[1] and gains==[F(1,12),F(3,20)]
    # A fair coin locked for all repeats. Switching between coins per task creates
    # an apparent gain of 1/2 from the holdout even with identical task means.
    cases=[]
    for bit in (0,1):
        fixed=(bit,1-bit,0,0)
        cases.append(c.analyze({'results':{a:[(x,0)]*4 for a,x in zip(c.ARMS,fixed)}}))
    assert c.avg(x['pilot']-x['c'] for x in cases)==F(1,2)
    assert c.avg(x['cf_u2'] for x in cases)==1
    print('Indistinguishable laws, identical probabilities for all 16 words. Gains 1/12 and 3/20.')
    print('One shared coin across repeats gives apparent gain 1/2 when true gain is zero.')


def polynomials():
    for numerator in range(-1000,1001):
        d=F(numerator,1000)
        r=abs(d)
        small,unit,large=c.poly(r**2,r**4)
        for t,lower in [(F(3,4),small),(F(1),unit)]:
            assert r-lower==r*(r-t)**2*(r+2*t)/(2*t**3)>=0
        u=F(1,4)
        assert large-r==(r-u)**2*(1-r)*(r+1+2*u)/(2*u*(1+u)**2)>=0
        assert max(0,d)>=(d+d*d)/2
    print('Exact quartic remainder checks at 2001 grid points.')


def replicated():
    # Dependence among four teachers at the same index, independent indices.
    patterns=[(1,0,0,1),(0,1,1,0),(0,0,0,0),(1,1,1,1)]
    probs=[F(x,10) for x in (1,4,2,3)]
    delta=F(-3,10)
    summary=Counter()
    for indices in product(range(4),repeat=4):
        p=prod(probs[i] for i in indices)
        episodes={a:[(patterns[i][j],0) for i in indices] for j,a in enumerate(c.ARMS)}
        obs=c.analyze({'results':episodes})
        for k in ['cf_u2','cf_u4','pilot','emp_max','c','f']:
            summary[k]+=p*obs[k]
    assert summary['c']-summary['f']==delta
    assert summary['cf_u2']==delta**2 and summary['cf_u4']==delta**4
    assert summary['pilot']<=summary['f']<=summary['emp_max']
    print('256 shared-trial words reproduce second and fourth moments and both selector inequalities.')


def independent_readback():
    raw=json.loads(c.PANEL.read_bytes())
    by_task=[]
    for obj in raw['tasks'].values():
        rows=list(zip(*[[item[0] for item in obj['results'][a]] for a in c.ARMS]))
        expected=F(0)
        for n,held in enumerate(rows):
            sums=list(map(sum,zip(*(rows[:n]+rows[n+1:]))))
            chosen=[held[i] for i,s in enumerate(sums) if s==max(sums)]
            expected+=F(sum(chosen),4*len(chosen))
        out=c.analyze(obj)
        assert expected==out['pilot']
        for i,j in combinations(range(4),2):
            differences=[row[i]-row[j] for row in rows]
            second=F(sum(differences)**2-sum(v*v for v in differences),12)
            assert out[c.ARMS[i]+c.ARMS[j]+'_u2']==second
        by_task.append([obj['domain'],out])
    # For two profile classes compare the factored product test to full enumeration.
    for by_domain in (True,False):
        names=sorted(set(d for d,o in by_task)) if by_domain else ['fixed']
        groups={(d,n):o for n,(d,o) in enumerate(by_task)}
        res=c.contrast(groups,by_domain)
        small=[]
        big=[]
        for config in product(c.ARMS,repeat=len(names)):
            winners=dict(zip(names,config))
            samples=[(o,o[winners[d if by_domain else 'fixed']]) for d,o in by_task]
            small.append(prod(1+o['pilot']-v for o,v in samples))
            big.append(prod(1-(o['emp_max']-v)/2 for o,v in samples))
        assert res['product_at_zero']==min(small)
        for k,b in [('nominal',F(1,40)),('across_nine',F(1,360))]:
            left,right=res[k]
            if left:
                assert (1+left)**278<=min(small)*b
            assert min(small)*b<(1+left+F(1,10**6))**278
            target=b*sum(big)/len(big)
            assert (1-right/2)**278<=target<(1-(right-F(1,10**6))/2)**278
    print('278 held-out scores and 1668 pairs match. 68 explicit teacher profiles reproduce products.')


if __name__=='__main__':
    ambiguous()
    polynomials()
    replicated()
    independent_readback()
    assert c.format_result()==(c.HERE/'results.json').read_text()
    print('Archived inputs and saved results match.')
