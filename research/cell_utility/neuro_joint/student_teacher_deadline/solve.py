"""Compute the earliest legal trigger over the whole calibrated family and a specific deployed policy."""
from functools import lru_cache
from fractions import Fraction as Q
from pathlib import Path
import json
import sys

from ..student_teacher_alphabet import witness as w

a,b,x,np,g,m,check=w.a,w.b,w.x,w.np,w.g,w.m,w.check
v,p,c=a.v,b.p,b.c
HERE=Path(__file__).parent
N=132
SHORT=m.N-m.B-1
INF=1<<27
FILES=("__init__.py","PLAN.md","solve.py","test_solve.py",
       "../student_teacher_alphabet/witness.py","../student_teacher_exchange/projection.json",
       "../student_teacher_table/packed.json","../student_teacher_stopping/selection.json",
       "../student_teacher_stopping/calibrate.py","../student_teacher_stopping/law.py",
       "../student_teacher_tilt/constants.json")


def identity():
    return {name:x.digest((HERE/name).read_bytes()) for name in FILES}


def max_prefix(allowed,steps):
    n=len(allowed)
    ratios=[x.multiplier(244,i) for i in x.ALPHABET]
    state=[(Q(1),i,()) for i in range(n)]
    for j in range(steps):
        target=[None]*n
        for teacher,record in enumerate(state):
            if record is None:
                continue
            value,start,path=record
            for i,t in enumerate(x.ALPHABET):
                if not allowed[teacher,i]:
                    continue
                after=(teacher+1+t)%n
                next_value=value*ratios[i]
                if target[after] is None or target[after][0]<next_value:
                    target[after]=(next_value,start,path+(i,))
        state=target
    return state


def indexes(allowed):
    n=len(allowed)
    mask=(1<<n)-1
    possible=[sum(1<<teacher for teacher in range(n) if allowed[teacher,j]) for j in range(5)]
    shift=[(1+i)%n for i in x.ALPHABET]

    @lru_cache(None)
    def reachable(counts):
        if not sum(counts):
            return mask
        result=0
        for j,weight in enumerate(counts):
            if weight:
                before=counts[:j]+(weight-1,)+counts[j+1:]
                previous=reachable(before)&possible[j]
                result|=((previous<<shift[j])&mask)|(previous>>(n-shift[j]))
        return result

    def recover(counts,end):
        path=[]
        while sum(counts):
            for j,weight in enumerate(counts):
                if weight:
                    start=(end-shift[j])%n
                    before=counts[:j]+(weight-1,)+counts[j+1:]
                    if allowed[start,j] and (reachable(before)>>start)&1:
                        path.append(j)
                        counts=before
                        end=start
                        break
            else:
                raise ArithmeticError("invalid teacher and histogram")
        return end,tuple(reversed(path))

    return reachable,recover


def suffix(allowed,weights,steps):
    arms=len(weights)
    teachers=len(allowed)
    moves=(np.arange(teachers)[:,None]+1+np.asarray(x.ALPHABET))%teachers
    best=np.zeros((steps+1,arms,teachers),dtype=np.int64)
    choices=np.zeros_like(best,dtype=np.uint8)
    for t in range(1,steps+1):
        scores=best[t-1][:,moves]+weights[:,None,:]
        feasible=np.where(allowed[None,:,:],scores,-INF)
        best[t]=feasible.max(axis=2)
        choices[t]=feasible.argmax(axis=2)
    check(best.min()==0)
    return best,choices


def follow(choices,actor,arm,t):
    n=choices.shape[-1]
    codes=[]
    for left in range(t,0,-1):
        i=int(choices[left,arm,actor])
        codes.append(i)
        actor=(actor+1+x.ALPHABET[i])%n
    return tuple(codes)


def family(allowed,dynamic,previous):
    paths=max_prefix(allowed,m.B)
    check(all(item is not None for item in paths))
    prices=np.empty((m.K,N),dtype=np.int64)
    with c.library() as (dll,cc):
        check(cc==previous["compiler"])
        for arm,row in enumerate(dynamic):
            tail,_=c.intervals(dll,row["rate"],np.asarray(row["cutoff"],dtype=np.int32))
            check(p.summarize(tail)==row["short_array"])
            for j,(A,start,path) in enumerate(paths):
                hist=tuple(map(int,np.bincount(path,minlength=5)))
                check(c.bound(hist)==A*c.BUDGET and w.end(start,path)==j)
                prices[arm,j]=c.choose(tail,A*c.BUDGET).price
    def retrieve(arm,actor):
        _,start,path=paths[actor]
        return start,path,None
    return prices,retrieve


def deployed(allowed,matrix):
    possible,recover=indexes(allowed)
    histories=[b.q.c.unpack(h.to_bytes(2,"little")) for h in range(v.N)]
    raw=b"".join(possible(hist).to_bytes((N+7)//8,"little") for hist in histories)
    available=np.unpackbits(np.frombuffer(raw,dtype=np.uint8).reshape(v.N,-1),bitorder="little",axis=1,count=N)
    cheapest=np.empty((v.N,m.K),dtype=np.int64)
    indices=np.empty_like(cheapest)
    for arm in range(m.K):
        prices=np.where((matrix&7)==arm+1,matrix>>3,INF)
        cheapest[:,arm]=prices.min(axis=1)
        indices[:,arm]=prices.argmin(axis=1)
    winners=np.stack([np.where(available[:,j,None],cheapest,INF).argmin(axis=0) for j in range(N)]).T
    costs=cheapest[winners,np.arange(m.K)[:,None]]
    check((costs<INF).all())
    def retrieve(arm,actor):
        key=int(winners[arm,actor])
        j=int(indices[key,arm])
        check(matrix[key,j]==int(costs[arm,actor])*8+arm+1)
        start,head=recover(histories[key],actor)
        return start,head,j
    counts=dict(prefixes=len(histories),any=int(available.any(axis=1).sum()),
                pairs=int(available.sum()),table_keys=int(matrix.size),
                counts_visited=possible.cache_info().currsize,sets=x.digest(raw))
    return costs,retrieve,counts


def witnesses(draw,law,allowed,dynamic,prices,retrieve,score,paths):
    low=w.greedy(0,m.B,allowed)
    high=(4,)*m.B
    report=[]
    for arm,row in enumerate(dynamic):
        threshold=np.asarray(row["cutoff"][SHORT:0:-1],dtype=np.int64)
        crossed=score[1:,arm]+threshold[:,None]>=prices[arm,None,:]
        hits=np.argwhere(crossed)
        if not len(hits):
            report.append(dict(rate=row["rate"],time=None))
            continue
        t,actor=map(int,hits[0])
        t+=1
        first,head,j=retrieve(arm,actor)
        tail=follow(paths,actor,arm,t)
        price=int(prices[arm,actor])
        check(w.end(first,head)==actor and w.first(dynamic,price*8+arm+1,tail)==m.B+t)
        check(sum(row["steps"][i] for i in tail)==score[t,arm,actor])
        word=int.from_bytes(b.q.c.pack(tuple(map(int,np.bincount(head,minlength=5)))),"little")
        mass={}
        for z in w.Z:
            size=w.log_mass(draw,law,z,first,head+tail)
            if j is not None:
                size+=j*w.log_mass(draw,law,z,0,high)+(47-j)*w.log_mass(draw,law,z,0,low)
            mass[z]=size
        report.append(dict(rate=row["rate"],time=t,at=m.B+t,price=price,actor=first,after=actor,
                           h=word,j=j,prefix=[x.ALPHABET[i] for i in head],
                           suffix=[x.ALPHABET[i] for i in tail],log10_given_z=mass))
    minimum=min(row["time"] for row in report if row["time"] is not None)
    return dict(arms=report,earliest=minimum,latest_batch=minimum+1,
                slack_at_16=minimum-15,boundary_loss=1)


def run(body):
    files=identity()
    start=x.source.timestamp()
    packed=json.loads((v.HERE/"packed.json").read_bytes())
    check(v.identity()==packed["files"] and packed["summary"]["direct"]==x.digest(body))
    matrix=np.frombuffer(body,dtype="<u4").reshape(v.N,m.P)
    projection,_,(previous,_,_)=a.bit.r.sources()
    dynamic=previous["methods"]["dynamic"]
    law=g.tables(projection)
    den,cdf=law
    edges=np.zeros((96,N,6),dtype=np.int64)
    edges[:,:,1:5]=cdf[:96]
    edges[:,:,5]=den
    valid=np.diff(edges,axis=2)>0
    allowed=valid[1]
    check((valid[1:]==allowed).all() and (valid[0]<=allowed).all())
    weights=np.asarray([row["steps"] for row in dynamic],dtype=np.int64)
    score,paths=suffix(allowed,weights,SHORT)
    times=dict(continuations=p.interval(start))
    with g.library() as (draw,cc):
        check(cc==projection["compiler"])
        noted=x.source.timestamp()
        prices,extract=family(allowed,dynamic,previous)
        domain=witnesses(draw,law,allowed,dynamic,prices,extract,score,paths)
        times["family"]=p.interval(noted)
        noted=x.source.timestamp()
        specific,retrieve,coverage=deployed(allowed,matrix)
        check((specific>=prices).all())
        policy=witnesses(draw,law,allowed,dynamic,specific,retrieve,score,paths)
        times["deployed"]=p.interval(noted)
    prior=json.loads((HERE/"../student_teacher_tilt/constants.json").read_bytes())
    bound=m.N-m.B-prior["rest"]
    check(bound<=domain["earliest"]<=policy["earliest"] and files==identity())
    times["all"]=p.interval(start)
    return dict(files=files,unrestricted=bound,family=domain,binary=policy,coverage=coverage),times


if __name__=="__main__":
    result,times=run(Path(sys.argv[2]).read_bytes())
    with Path(sys.argv[1]).open("x") as clock:
        print(json.dumps(times,sort_keys=True,indent=2),file=clock)
    print(json.dumps(result,sort_keys=True,indent=2))
