"""Conditional finite-sample assignment probabilities. No resampling."""
from fractions import Fraction as F
from pathlib import Path
import sys
from collections import Counter
import math,json,zlib,base64
def check(c,label):
    if not c:raise ValueError(label)
def load(path):
    return json.loads(path.read_bytes())
def groups(root):
    old=json.loads(zlib.decompress(base64.b64decode((root/'repeat.b64').read_bytes(),validate=True)))
    held=load(root/'cross.json')
    for task,total in [('sports',9120),('motion',2681),('harth',11523)]:
        base=task=='harth'
        source=held['folds'] if base else old[task]['results']
        keys='SLNKVW' if base else 'SLNVW'
        groups={'person':{},'class':{}}
        for fold in source:
            for person,cls,*bins in fold['bins']:
                for mask,count in bins:
                    hits=tuple((mask>>keys.index(arm))&1 for arm in 'SVW')
                    for k,i in [('person',person),('class',cls)]:
                        groups[k].setdefault(i,Counter())[hits]+=count
        for k,rows in groups.items():
            check(sum(sum(row.values())for row in rows.values())==total,'count')
            den={i:sum(row.values())for i,row in rows.items()}
            hits={i:tuple(sum(mask[j]*n for mask,n in row.items())for j in range(3))for i,row in rows.items()}
            floor=min(F(hits[i][0],den[i])for i in rows)
            for i,row in sorted(rows.items()):
                cutoff=max(floor,F(hits[i][0],den[i])-F(1,20))
                yield task,k,i,den[i],hits[i],cutoff,tuple(sorted(row.items()))

def dot(w,h):return sum(v*c for v,c in zip(w,h,strict=True))
def below(w,row,need):
    # P(X<need). All coefficients are integers in a common denominator.
    bins=Counter()
    for mask,n in row:bins[dot(w,mask)]+=n
    need-=bins.pop(100,0)
    bins.pop(0,0)
    n=sum(bins.values())
    if need<=0:return F(0)
    if n<need:return F(1)
    # Complement for high thresholds.
    flip=need>n+1-need
    if flip:
        bins={100-p:c for p,c in bins.items()}
        need=n+1-need
    a=[1]
    for p,c in bins.items():
        for _ in range(c):
            a=[(100-p)*a[0]]+[(100-p)*x+p*y for x,y in zip(a[1:need],a)]+([p*a[-1]]if len(a)<need else [])
    q=F(sum(a),100**n)
    return 1-q if flip else q
def certificate(rows,w):
    check(sum(w)==100 and min(w)>=0,'shares')
    chance={}
    losses=[]
    gains={}
    for task,k,i,n,hits,cutoff,row in rows:
        val=F(dot(w,hits),100*n)
        check(val>=cutoff,'mean threshold')
        if k=='person':gains.setdefault(task,[]).append(val-F(hits[0],n))
        need=math.ceil(n*cutoff)
        f=below(w,row,need)
        key=task+'_'+k
        chance[key]=chance.get(key,F(1))*(1-f)
        losses.append((f,key,i,need,n))
    lo=hi=F(1)
    for task in gains:
        p,c=[chance[task+'_'+k]for k in ['person','class']]
        # Independent draws per window => increasing events in independent correctness bits.
        # Positive association gives a lower bound even when rows cross.
        lo*=p*c
        hi*=min(p,c)
    avg={k:sum(v)/len(v)for k,v in gains.items()}
    check(min(avg.values())>0,'mean gain')
    def bounds(v):return [math.floor(v*10**9),math.ceil(v*10**9)]
    return dict(SVW=w,mean_gain_pp={k:float(v*100)for k,v in avg.items()},mean_min_pp=float(100*min(avg.values())),
        group_count=len(losses),joint_pass_per_billion=[bounds(lo)[0],bounds(hi)[1]],
        partition_pass_per_billion={k:bounds(v)for k,v in chance.items()},
        largest_failures=[[k,i,d,n,bounds(f)] for f,k,i,d,n in sorted(losses,reverse=True)[:5]])
def frontier(rows):
    tasks=sorted(set(r[0]for r in rows))
    gains=[]
    for task in tasks:
        cases=[(n,h)for t,k,i,n,h,*_ in rows if t==task and k=='person']
        gains.append(tuple(sum(F(h[z]-h[0],n)for n,h in cases)/len(cases)for z in range(3)))
    candidates=[]
    for w in range(101):
        for v in range(101-w):
            mix=(100-w-v,v,w)
            g=min(dot(mix,h)for h in gains)
            if g>0 and all(dot(mix,h)>=c for _,_,_,n,h,cut,_ in rows for c in [math.ceil(100*n*cut)]):
                candidates.append((g,mix))
    ordering=[('sports','class',11),('motion','class',1),('motion','person',6),('sports','class',2),('sports','person',3)]
    ordered=sorted(rows,key=lambda x:ordering.index(x[:3])if x[:3]in ordering else len(ordering))
    first=None
    tested=0
    for g,mix in sorted(candidates,reverse=True):
        tested+=1
        product=F(1)
        for task,k,i,n,h,cutoff,row in ordered:
            product*=1-below(mix,row,math.ceil(n*cutoff))
            if product<F(19,20):break
        else:
            first=certificate(rows,mix)
            break
    return dict(shares=5151,positive_feasible=len(candidates),tested=tested,winner=first)

def test_distribution():
    from itertools import product
    w=(55,29,16)
    rows=[(1,1,1),(0,0,0),(1,0,1),(1,0,1),(0,1,1),(1,0,0),(0,1,0)]
    hist=Counter()
    for choices in product(range(3),repeat=len(rows)):
        hits=sum(row[arm]for row,arm in zip(rows,choices,strict=True))
        hist[hits]+=math.prod(w[i]for i in choices)
    check(sum(hist.values())==100**len(rows),'enumeration')
    for need in range(9):
        ref=F(sum(count for i,count in hist.items()if i<need),100**len(rows))
        check(below(w,tuple(Counter(rows).items()),need)==ref,'probability')
def main(root):
    test_distribution()
    rows=list(groups(root))
    check(len(rows)==83,'group count')
    panel=[certificate(rows,w)for w in [(55,29,16),(68,21,11),(80,13,7),(90,7,3)]]
    return dict(control=panel,grid=frontier(rows))
if __name__=='__main__':
    print(json.dumps(main(Path(sys.argv[1])),sort_keys=True,indent=1))
