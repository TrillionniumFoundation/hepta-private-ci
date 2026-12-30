"""Paired sign-flip checks. Use one sign per contiguous 16-question block,
not per row. Aggregate output only, no independent-speaker assumption.
"""
from itertools import product
from fractions import Fraction
from collections import Counter
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
import math,json
KEYS=('topic','route','joint','triple','exact','f1')
def need(ok):
    if not ok:raise ValueError('invalid block test')
@lru_cache(maxsize=1)
def masks():
    return tuple(int.from_bytes(sha256(b'MetaQA-panel4-sign-check-v1\0'+j.to_bytes(4,'big')).digest()[:6],'little')
                 for j in range(32767))
def exact_tail(values):
    totals=Counter({0:1})
    for a in values:
        nexts=Counter()
        for x,n in totals.items():
            nexts[x+a]+=n
            nexts[x-a]+=n
        totals=nexts
    observed=sum(values)
    return (sum(n for x,n in totals.items()if x>=observed),
            sum(n for x,n in totals.items()if abs(x)>=abs(observed)),2**len(values))
def simulated_tail(raw):
    need(len(raw)==48)
    partial=[]
    for off in range(0,48,8):
        lookup=[0]
        for x in raw[off:off+8]:
            lookup=[v+x for v in lookup]+[v-x for v in lookup]
        partial.append(lookup)
    a,b,c,d,e,f=partial
    l=sum(raw);abs_l=abs(l);one=two=1
    for k in masks():
        t=a[k&255]+b[(k>>8)&255]+c[(k>>16)&255]+d[(k>>24)&255]+e[(k>>32)&255]+f[k>>40]
        one+=t>=l;two+=abs(t)>=abs_l
    return one,two,32768
def tail(values,rows,probabilistic=False):
    need(len(values)==48 and rows>0)
    need(all(type(x)in(int,Fraction)for x in values))
    den=math.lcm(*(x.denominator for x in values))
    full=[x.numerator*(den//x.denominator)for x in values]
    active=[x for x in full if x]
    simulation=probabilistic and len(active)>16
    one,two,n=simulated_tail(full) if simulation else exact_tail(active)
    return dict(n=rows,active=len(active),better=sum(x>0 for x in full),worse=sum(x<0 for x in full),
                delta=float(Fraction(sum(full),den*rows)),method='mc_add1'if simulation else 'exact',
                positive_p=one/n,two_sided_p=two/n,counts=[one,two,n])
def paired(candidate,baseline,blocks,index=None):
    need(len(candidate)==len(baseline)==len(blocks)==768)
    need(Counter(blocks)==Counter({i:16 for i in range(48)}))
    chosen=list(range(len(blocks)))if index is None else list(index)
    need(len(chosen)==len(set(chosen))and all(0<=i<768 for i in chosen))
    if not chosen:return None
    out={}
    for k in KEYS:
        sums=[0]*48
        for i in chosen:
            a,b=candidate[i][k],baseline[i][k]
            if k!='f1':need(a in(0,1)and b in(0,1))
            else:need(type(a)in(int,Fraction)and type(b)in(int,Fraction)and 0<=a<=1 and 0<=b<=1)
            sums[blocks[i]]+=a-b
        out[k]=tail(sums,len(chosen),k=='f1')
    return out
def self_test():
    n=0
    for row in ([1,-2,1],[4,-1,2,-1,1],[1]*7,[],[-1,-1],[16,-16,-6]):
        threshold=sum(row)
        vals=[sum(x*s for x,s in zip(row,b))for b in product((-1,1),repeat=len(row))]
        expect=(sum(z>=threshold for z in vals),sum(abs(z)>=abs(threshold)for z in vals),len(vals))
        need(exact_tail(row)==expect);n+=1
    q=[(i-7)*(-1)**(i//5)for i in range(48)]
    t=sum(q)
    explicit=[sum(-z if (m>>i)&1 else z for i,z in enumerate(q))for m in masks()]
    need(simulated_tail(q)==(1+sum(z>=t for z in explicit),1+sum(abs(z)>=abs(t)for z in explicit),32768))
    a=[dict.fromkeys(KEYS,int(i<16))for i in range(768)]
    b=[dict.fromkeys(KEYS,0)for i in range(768)]
    g=paired(a,b,[i//16 for i in range(768)])
    need(g['joint']['counts']==[1,2,2])
    p=tail([Fraction(1,i+2)for i in range(48)],768,True)
    need(p['method']=='mc_add1'and p['two_sided_p']>0)
    return dict(program=sha256(Path(__file__).read_bytes()).hexdigest(),exhaustive_matches=n,
                one_block_sixteen_net_gains=g['joint'],mc_verified_by_bitwise_loop=len(explicit))
if __name__=='__main__':print(json.dumps(self_test(),sort_keys=True,indent=2))
