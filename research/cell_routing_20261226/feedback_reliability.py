"""Independent request replay and reliability calculation under a conditional error law."""
from collections import Counter
from fractions import Fraction as F
from functools import lru_cache
from hashlib import sha256
from itertools import product
import json
from math import comb,prod
from pathlib import Path
import sys

from dispatch_risk import INPUT
from massive_panel import body,digest,require
from risk_input import ORDER,REJECT,inputs,sequence

BITS='9a2f616fb8c3185441eacb30772213a288b313b26af25dd4a14eac219ae80503'
ERRORS=(0,1,5,10,20,50)
REPEATS=(1,3,5,7,9)


def outcome(x,y):
    if x==REJECT:
        return -1
    if x==y:
        return 0
    return {-2:2,-1:3}.get(y,1)


def ok(t,b):
    return t[0]>b[0] and t[1]<=b[1] and t[2]<=b[2] and t[3]<=b[3]


def replay(rows,truth,order,gate,mode,errors=()):
    current=[0]*9
    record=bytearray()
    asked=[]
    taken=False
    for j in order:
        r,y=rows[j],truth[j]
        ans=r.a if r.old else REJECT
        bit=2
        disagree=r.a!=r.b
        request=disagree if r.old else not taken and (0,r.common,r.separate,1)[gate]
        if request:
            offered=r.a if r.old else r.merged
            real=(offered==y)
            bit=int([real,r.vote==offered,True,False][mode]) ^ int(j in errors)
            if r.old:
                ans=[r.b,r.a][bit]
            elif bit:
                ans=offered
                taken=True
            asked.append((j,r.old))
            current[4 if r.old else 5]+=1
            current[6 if r.old else 7]+=int(real!=bit)
        record.extend((ans+3,bit))
        k=outcome(ans,y)
        if k>=0:
            current[k]+=1
        base=[outcome(x,y) for x in (r.a,r.b)] if r.old else [-1,-1]
        if any((z==0 and k!=0) or (k>=1 and z!=k) for z in base):
            current[8]+=1
    return current,asked,sha256(record).digest()


def test_group(rows,truth,order,g,ref):
    stats=[]
    logs=[]
    for mode in range(4):
        t,asked,h=replay(rows,truth,order,g,mode)
        stats.append(t)
        logs.append(h)
        if mode==0:
            clean=asked
    impact=[0]*9
    for j,old in clean:
        changed,_,_=replay(rows,truth,order,g,0,(j,))
        impact[0]+=1
        impact[1 if old else 2]+=1
        impact[3 if old else 4]+=int(changed[:4]!=stats[0][:4])
        impact[5]+=int(ok(stats[0],ref) and not ok(changed,ref))
        for k in (1,2,3):
            impact[5+k]+=int(changed[k]>ref[k])
    return dict(stats=stats,flips=impact),b''.join(logs)


@lru_cache(None)
def majority(p,n):
    return sum(comb(n,i)*p**i*(1-p)**(n-i) for i in range(n//2+1,n+1))


@lru_cache(None)
def binomial_cdf(n,m,e):
    return sum((comb(n,k)*e**k*(1-e)**(n-k) for k in range(m+1)),F(0))


def statistics(rows,truth,order):
    cross=[0,0]
    categories=[]
    disputes=0
    for j in order:
        r,y=rows[j],truth[j]
        if r.old and r.a!=r.b:
            disputes+=1
            cross[0]+=int(y==r.a)
            cross[1]+=int(y==r.b)
        if not r.old:
            categories.append(outcome(r.merged,y))
    return sum(cross),min(cross),categories,disputes


def probability(k,m,new,disputes,e):
    # A wrong bit on a disagreement costs a hit precisely on one-winner rows.
    reach=F(1)
    calls=F(disputes)
    mass=[F(0)]*4
    for z in new:
        calls+=reach
        halt=e if z else 1-e
        mass[z]+=halt*reach
        reach*=1-halt
    require(sum(mass)+reach==1,'bit stopping distribution')
    pass_p=(reach+mass[1])*binomial_cdf(k,m-1,e)+mass[0]*binomial_cdf(k,m,e)
    return pass_p,calls


def check_small():
    from risk_input import Offer
    checked=patterns=0
    old=Offer(0,True,0,1,0,0,(0,1),True,True)
    new=old._replace(old=False)
    rows=[old,old,new,new,new]
    order=list(range(len(rows)))
    e=F(1,5)
    for truth in product((0,1,-2,-1),repeat=5):
        counts=[Counter(outcome(x,y) for y in truth[:2]) for x in (0,1)]
        ref=[(max if k==0 else min)(a[k],b[k]) for k in range(4) for a,b in [counts]]
        predicted=probability(*statistics(rows,truth,order),e)
        # Potential bits are independent even for suffixes not reached.
        correct=F(0)
        cost=F(0)
        for mask in range(32):
            errors={j for j in order if mask>>j&1}
            t,asked,_=replay(rows,truth,order,3,0,errors)
            p=e**len(errors)*(1-e)**(5-len(errors))
            correct+=p*int(ok(t,ref))
            cost+=p*len(asked)
            patterns+=1
        require((correct,cost)==predicted,'finite probability')
        checked+=1
    return dict(streams=checked,masks=patterns)


def report(p,groups,truths,h,record):
    reference=[r['reference'] for r in h['services']]
    checks=[sha256() for _ in range(40)]
    paired=[[] for _ in checks]
    cases=0
    systems=[]
    for seed in ORDER:
        stats=[]
        for i,(rows,truth,ref) in enumerate(zip(groups,truths,reference,strict=True)):
            order=sequence(p,rows,seed)
            stats.append(statistics(rows,truth,order))
            for g in range(4):
                vals,raw=test_group(rows,truth,order,g,ref)
                cases+=vals['flips'][0]
                checks[i*4+g].update(raw)
                paired[i*4+g].append(vals)
        systems.append(stats)
    for j,(check,values) in enumerate(zip(checks,paired,strict=True)):
        evidence=record['services'][j//4]['gates'][j%4]
        require(check.hexdigest()==evidence['logs'] and digest(values)==evidence['metrics'],
                'independent decision and single-bit replay')
    # Exact rational arithmetic, storing conservative floors in parts per million.
    table={}
    for pct in ERRORS:
        rows=[]
        for n in REPEATS:
            e=majority(F(pct,100),n)
            joint=[]
            calls=[]
            for system in systems:
                q,c=zip(*(probability(*z,e) for z in system))
                joint.append(prod(q))
                calls.append(n*sum(c))
            rows.append([n,int(min(joint)*10**6),int(joint[0]*10**6),int(max(joint)*10**6),
                         int(calls[0]*1000),int(max(calls)*1000)])
        table[str(pct)]=rows
    # Aggregate check for the publication's natural-order metrics.
    for g,gate in enumerate(record['summary'][k] for k in ('off','common','separate','open')):
        for i,key in enumerate(('perfect','agreement','positive','negative')):
            scores=[x[0]['stats'][i] for x in paired[g::4]]
            total=list(map(sum,zip(*scores)))+[sum(ok(t,r) for t,r in zip(scores,reference,strict=True))]
            require(total==gate['signals'][key]['first'],'natural order')
        require(list(map(sum,zip(*(z['flips'] for h in paired[g::4] for z in h))))==gate['flips'],
                'all-order errors')
    return dict(single_bit_replays=cases,open=table)


def run(file,*args):
    raw=Path(file).read_bytes()
    require(sha256(raw).hexdigest()==BITS,'bit table')
    data=json.loads(raw)
    result={}
    for p,gs,ys,h in inputs(*args):
        require(digest(gs)==INPUT[p],'inputs')
        result[p]=report(p,gs,ys,h,data['panels'][p])
    return dict(table_sha256=BITS,small=check_small(),panels=result,
                columns=['votes','min_ppm','first_ppm','max_ppm','first_millicalls','max_millicalls'])


if __name__=='__main__':
    sys.stdout.buffer.write(body(run(*sys.argv[1:]))+b'\n')
