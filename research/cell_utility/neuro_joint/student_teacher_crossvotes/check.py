"""Verify every two-sided vote certificate from raw role streams with no LP call."""
from collections import Counter
from base64 import b64decode
from fractions import Fraction as F
from hashlib import sha256
from math import lcm
from pathlib import Path
from time import process_time_ns, perf_counter_ns
import resource
import sys
import json
import zlib

from ..student_teacher_crossstream.replay import TEACHERS, archive, families, live

ROOT=Path(__file__).resolve().parent


def valid(test):
    if not test:
        raise ArithmeticError("receipt rejected")


def requests(repo):
    inventory,registry=archive(repo)
    ordered=families(inventory)["service_issue"]
    index=sorted(uid for _,ids in ordered for uid in ids)
    valid(len(index)==len(set(index))==29 and len(ordered)==21)
    stats={}
    for order,blocks in (("forward",ordered),("reverse",ordered[::-1])):
        previous=[[] for _ in range(3)]
        active=total=reported=0
        for _,ids in blocks:
            current=[]
            for uid in ids:
                for t,teacher in enumerate(TEACHERS):
                    for _,messages in sorted(registry[teacher][uid].items()):
                        h=None
                        for kind,payload in live(messages,"service_lookup"):
                            if kind=="query":
                                valid(h is None)
                                h=payload[0]
                            else:
                                valid(kind=="outcome" and h is not None)
                                current.append((index.index(uid)*3+t,h,payload in (2,3)))
                                h=None
                        valid(h is None)
            total+=len(current)
            if all(len(lane)>=24 for lane in previous):
                active+=1
                reported+=len(current)
                tables=[]
                for lane in previous:
                    lookup=[Counter()]
                    for k in range(1,13):
                        picked=[lane[int((j+F(1,2))*len(lane)/k)] for j in range(k)]
                        lookup.append(Counter(picked))
                    tables.append(lookup)
                yield order,current,tables
            for who,h,y in current:
                previous[who%3].append((h,y))
        stats[order]=[len(blocks),active,total,reported]
    yield stats


def partitions(catalog,quota):
    split,pooled=Counter(),Counter()
    controls={"pure":[Counter(),Counter()],"price":[Counter(),Counter()]}
    for order,rows,tables in catalog:
        d=int(order=="reverse")
        v=[tab[k] for tab,k in zip(tables,quota,strict=True)]
        tags={}
        for who,h,positive in rows:
            gain=5*positive-1
            if h not in tags:
                local=tuple(lane[h,y] for lane in v for y in (True,False))
                up=sum(local[::2])
                down=sum(local[1::2])
                tags[h]=((h,)+local,(h,up,down),up>0 and down==0,4*up>down)
            detail,group,pure,price=tags[h]
            split[87*d+who,detail]+=gain
            pooled[87*d+who,group]+=gain
            if pure:
                controls["pure"][d][who]+=gain
            if price:
                controls["price"][d][who]+=gain
    stat={key:[[sum(r.values()),sum(i<0 for i in r.values())] for r in rows]
          for key,rows in controls.items()}
    return pooled,split,stat


def frac(s):
    x=F(s)
    valid(str(x)==s)
    return x


def unpack(n,extras,vector=None):
    if vector is None:
        vector=[F(0)]*n
    indices=[]
    for i,s in extras:
        x=frac(s)
        valid(type(i) is int and 0<=i<n and x>0 and not vector[i])
        indices.append(i)
        vector[i]=x
    valid(indices==sorted(set(indices)))
    return vector


def scale(v):
    denominator=lcm(*(x.denominator for x in v))
    return [int(x*denominator) for x in v],denominator


def verify(proof,dim,edges,directions,safe):
    lo,hi,ones,rest,lambdas,prices=proof
    n=len(directions)
    bits=b64decode(ones,validate=True)
    valid(len(bits)==(dim+7)//8 and int.from_bytes(bits,"little")>>dim==0)
    p=unpack(dim,rest,[F(bits[i//8]>>(i%8)&1) for i in range(dim)])
    valid(all(v<=1 for v in p) and all(p[i]<1 for i,_ in rest))
    mix=list(map(frac,lambdas))
    valid(len(mix)==n and min(mix)>=0 and sum(mix)==1)
    if not safe:
        valid(not prices)
    mu=unpack(n*87,prices)
    levels,den=scale(p)
    rates,size=scale([mix[j//87]+mu[j] for j in range(n*87)])
    scores=[0]*(n*87)
    slopes=[0]*dim
    for local,d in enumerate(directions):
        for user,c,v in edges[d]:
            j=87*local+user
            scores[j]+=v*levels[c]
            slopes[c]+=v*rates[j]
    valid(not safe or min(scores)>=0)
    achieved=min(sum(scores[j*87:j*87+87]) for j in range(n))
    bound=sum(max(x,0) for x in slopes)
    valid(0<=F(achieved,den)==frac(lo)<=frac(hi)==F(bound,size))
    return (lo==hi,len(rest)>0)


def check_tier(counter,tier,tally):
    dim,proofs=tier
    cols={key:i for i,key in enumerate(sorted(set(key for _,key in counter)))}
    valid(dim==len(cols) and len(proofs)==6)
    edges=[[],[]]
    for (who,key),v in counter.items():
        if v:
            edges[who//87].append((who%87,cols[key],v))
    for j,proof in enumerate(proofs):
        directions=((0,),(1,),(0,1))[j//2]
        exact,randomized=verify(proof,dim,edges,directions,j%2==1)
        tally["objectives"]+=1
        tally["exact"]+=int(exact)
        tally["fractional_witnesses"]+=int(randomized)


def check(repo):
    start,cpu=perf_counter_ns(),process_time_ns()
    catalog=list(requests(repo))
    payload=(ROOT/"certificate.json").read_bytes()
    container=json.loads(payload)
    valid(container["events"]==catalog.pop() and container["solver"]=="vote-v1")
    raw=zlib.decompress(b64decode(container["proofs"],validate=True))
    valid(sha256(raw).hexdigest()==container["sha256"])
    rows=json.loads(raw)
    expect=set((i,j,k) for i in range(13) for j in range(13-i) for k in range(13-i-j))
    tally=Counter()
    for quota,prior,combined,lanes in rows:
        expect.remove(tuple(quota))
        a,b,old=partitions(catalog,quota)
        check_tier(a,combined,tally)
        if sum(quota):
            valid(old==prior)
            tally["rule_order_pairs"]+=4
            check_tier(b,lanes,tally)
        else:
            valid(prior is None and lanes is None)
    valid(not expect and tally["objectives"]==5454)
    return dict(certificate=sha256(payload).hexdigest(),counts=dict(tally),
                wall_ns=perf_counter_ns()-start,cpu_ns=process_time_ns()-cpu,
                peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


if __name__=="__main__":
    print(json.dumps(check(Path(sys.argv[1])),sort_keys=True))
