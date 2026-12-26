"""One complete comparison of the 48 historical readers and unmodified continuation."""
from bisect import bisect_left
from collections import Counter
from hashlib import sha256
from itertools import combinations_with_replacement
from statistics import median
from pathlib import Path
import json
import sys
from . import device as d
from ..student_teacher_streaming import replay as live
from ..student_teacher_survey import replay as legacy
from ..student_teacher_round import replay as blocks

np,t,g,check,HERE=d.np,d.t,d.g,d.check,d.HERE
q=d.p.Q
FILES=("PLAN.md","price.json","design.json","audit.json","receiver.cc","device.py","test_device.py",
       "replay.py","test_replay.py","../student_teacher_rollin/receiver.cc","../student_teacher_rollin/replay.py",
       "../student_teacher_rollin/results.json","../student_teacher_rollin/device.py",
       "../student_teacher_streaming/replay.py","../student_teacher_streaming/results.json",
       "../student_teacher_streaming/bridge.py","../student_teacher_streaming/stream.cc",
       "../student_teacher_survey/replay.py","../student_teacher_survey/device.py",
       "../student_teacher_ratio/receiver.cc","../student_teacher_round/receiver.cc",
       "../student_teacher_likelihood/device.cc","../student_teacher_slope/device.cc")


def identity():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def lookup(x,y,model):
    i,j=bisect_left(model.axes[0],x-1070),bisect_left(model.axes[1],y-1070)
    return model.score[8*i+j]


def pair_test(model,keys):
    grid=model.tables["166"]
    key=(4096,4096,0)
    cfg=grid[key]
    cuts=g.HEADER.unpack(cfg[:24])[-2:]
    words=sorted(keys)
    labels=np.asarray([keys[k] for k in words],np.uint16)
    left,right=[np.searchsorted(axis,np.array(words)-1070) for axis in model.axes]
    scores=np.asarray(model.score,np.int32).reshape(9,8)
    digest=sha256()
    count=0
    for x,y,valid in blocks.batches(len(words),4096):
        pairs=labels[np.column_stack((x,y)).reshape(-1)]
        row=d.old.prior.observation(pairs[:,0],pairs[:,1])
        native=np.empty(4096,np.int32)
        check(model.dll.all_terms(model.packet,len(model.packet),cfg,len(cfg),4096,row[2],row[3],native)==1)
        check(np.array_equal(native,scores[left[x],right[y]]))
        total=int(native.sum(dtype=np.int64))
        check(d.old.prior.recommend(model.dll,model.packet,grid,key,cfg,row,0,True)==(legacy.lookup(total,cuts),total))
        digest.update(native[:valid].astype("<i4").tobytes())
        count+=valid
    check(count==2059**2)
    return dict(checked=count,padding=(-count)%4096,digest=digest.hexdigest())


def positions(model):
    terms=np.frombuffer(model.packet,dtype="<i2",count=20825)
    groups=[{},{}]
    rank=live.prev.rank
    for a,b,c in combinations_with_replacement(range(49),3):
        idx=rank(a,b,c)
        for cuts,cells in zip(model.axes,groups,strict=True):
            i=bisect_left(cuts,int(terms[idx]))
            if i not in cells:
                tags=[0]*a+[1]*(b-a)+[2]*(c-b)+[3]*(48-c)
                ranks=[rank(a-int(u==0),b-int(u<2),c-int(u<3)) for u in tags]
                check(all(model.dll.key_for(r,t)==idx for r,t in zip(ranks,tags,strict=True)))
                cells[i]=(ranks,tags)
    check(list(map(len,groups))==[9,8])
    return [(groups[0][k//8],groups[1][k%8]) for k in range(72)]


def fields(points,sequence):
    rows=[cell for j in sequence for cell in points[j]]
    ranks,tags=zip(*rows,strict=True)
    return [d.old.prior.observation(u,v) for u,v in zip(np.array(ranks).T,np.array(tags).T,strict=True)]


def tests(model,points):
    enabled=d.old.Grant(True,True,True,True,0)
    wire=model.tables["166"][d.SPEC]
    cuts=g.HEADER.unpack(wire[:24])[-2:]
    check(cuts==(2146,16196))
    rows=[]
    for target in (cuts[0]-1,cuts[0],cuts[1]-1,cuts[1]):
        indices=live.prev.construct(model.score,d.SPEC[0],target)
        obs=fields(points,indices)
        outcome=d.recommend(model,d.SPEC,wire,obs,enabled)
        check(outcome==(legacy.lookup(target,cuts),target))
        rows.append([target,d.old.route(outcome[0],enabled,d.SPEC[1])])
    for grant in (d.old.Grant(False,True,True,True,0),d.old.Grant(True,True,True,False,0),
                  d.old.Grant(True,True,True,True,1)):
        check(d.recommend(model,d.SPEC,wire,obs,grant)==(0,0))
    check(d.recommend(model,d.SPEC,wire[:-1],obs,enabled)==(0,0))
    for j,bad in enumerate([1,33,19600,4,0,0]):
        holder=obs[-1][j]
        actual=holder[0]
        holder[0]=bad
        check(d.recommend(model,d.SPEC,wire,obs,enabled)==(0,0))
        holder[0]=actual
    repeats=[]
    for _ in range(9):
        start=t.start()
        check(d.recommend(model,d.SPEC,wire,obs,enabled)==(90,cuts[1]))
        repeats.append(t.elapsed(start))
    return rows,dict(samples=repeats,median_cpu_ns_per_device_period=median(
        [v["cpu"] for v in repeats])/(48*d.SPEC[0]))


def copied(model,points,mass):
    wire=model.tables["166"][d.SPEC]
    n=d.SPEC[0]
    cuts=g.HEADER.unpack(wire[:24])[-2:]
    table=d.p.c.observations(mass,model.packet)["integer"]
    law=d.p.a.path_laws(table,model.axes)
    outcomes=[]
    for j,value in enumerate(model.score):
        pair=points[j]
        obs=d.old.prior.observation([r[0] for r,tags in pair]*n,[tags[0] for r,tags in pair]*n)
        result=d.old.prior.apply(model.dll,model.packet,wire,obs,d.SPEC[1],0)
        check(result==(legacy.lookup(n*value,cuts),n*value))
        outcomes.append(result[0])
    def probability(row,admit):
        p=q(sum(x for x,z in zip(row,outcomes,strict=True) if bool(z)==admit),d.p.c.T**2)
        return max(0,(p-2*d.p.c.E)*d.p.a.R//1)
    # Match path_laws ordering, preserving the repeated history as a single trial.
    data={}
    it=iter(law)
    for i,a in enumerate(d.p.c.SOURCES):
        for j,b in enumerate(d.p.c.SOURCES):
            if (i<2)==(j<2) and i!=j:
                continue
            good,row=next(it)
            check(good==(i>=2>j))
            data[a+"_"+b]=probability(row,not good)
    check(data["hidden_hidden"]*1024>d.p.a.R and data["independent_hidden"]*20>d.p.a.R)
    return dict(terms=dict(Counter(outcomes)),unit=d.p.a.R,error_floor=data)


def envelopes(model,points):
    stats=Counter()
    grid=model.tables["166"]
    a=model.score.index(min(model.score))
    b=model.score.index(max(model.score))
    for key,wire in grid.items():
        n,k,drop=key
        cuts=g.HEADER.unpack(wire[:24])[-2:]
        for m in legacy.possible(n,model.score[a],model.score[b],cuts):
            pts=[points[a]]*(n-m)+[points[b]]*m
            tags=[t[0] for pair in pts for r,t in pair]
            ranks=[r[0] for pair in pts for r,t in pair]
            raw=d.old.prior.observation(ranks,tags)
            expected=(n-m)*model.score[a]+m*model.score[b]
            observed=d.old.prior.recommend(model.dll,model.packet,grid,key,wire,raw,drop,True)
            check(observed==(legacy.lookup(expected,cuts),expected))
            stats[observed[0]]+=1
    return dict(stats)


def exposed(model,seen,ranks,own):
    # Old windows are highly overlapping. Only 16/64 fit. No extrapolation to 1,290.
    out={}
    grant=d.old.Grant(True,True,True,True,0)
    for n in (16,64):
        key=(n,4096,0)
        wire=model.tables["166"][key]
        cuts=g.HEADER.unpack(wire[:24])[-2:]
        totals=[]
        modes=Counter()
        for j in range(105-n):
            rows=((np.arange(j,j+n)*64)[:,None]+[31,32]).reshape(-1)
            first=[seen[int(u),int(v)] for u,v in zip(ranks[rows,0],own[rows,0],strict=True)]
            tally=sum(lookup(x,y,model) for x,y in zip(first[::2],first[1::2],strict=True))
            obs=[d.old.prior.observation(ranks[rows,i],own[rows,i]) for i in range(48)]
            tag=legacy.lookup(tally,cuts)
            check(d.recommend(model,key,wire,obs,grant)==(tag,tally))
            totals.append(tally)
            modes[tag]+=1
        out[n]=dict(low=min(totals),high=max(totals),trials=len(totals),outcomes=dict(modes))
    return out


def run(packet,mass,archive):
    now=t.start()
    files=identity()
    previous=d.p.read("../student_teacher_streaming/results")
    check(sha256(archive).hexdigest()==previous["archive"]==blocks.ARCHIVE)
    ranks,own,generator=live.visible(archive)
    skip=live.prev.reference.r.prior.archive.t.a.TRAIN
    ranks,own=ranks[skip:].astype(np.uint16),own[skip:].astype(np.uint8)
    check(ranks.shape==own.shape==(6656,48))
    with d.compiled() as (dll,meta):
        model=d.install(dll,packet)
        seen,keys=legacy.reverse(dll,packet)
        terms=pair_test(model,keys)
        points=positions(model)
        repetition=copied(model,points,mass)
        corners=envelopes(model,points)
        boundaries,elapsed=tests(model,points)
        prior=exposed(model,seen,ranks,own)
    # Under the constructed history decisions execute only the previous host's actual slot requests.
    with live.live.compiled() as (dll,_):
        student=d.old.install(dll,packet)
        plans=live.prev.project(student,own)
        comparison={}
        for tag in sorted({z for target,z in boundaries}):
            calls,summary=live.checked(student,tag,ranks,own,plans[tag])
            check(summary==previous["policies"][str(tag)])
            comparison[tag]=summary
        check(set(comparison)=={0,75,90})
        disabled=d.old.route(90,d.old.Grant(True,True,False,True,0),4096)
        check(disabled==0)
        none=d.old.route(90,d.old.Grant(True,False,True,True,0),4096)
        check(none is None)
    check(files==identity())
    return dict(files=files,compiler=meta,archive=blocks.ARCHIVE,generator=generator,exposed=prior,
                terms=terms,boundaries=boundaries,copied=repetition,corners=corners,future=comparison),dict(
                    history=elapsed,total=t.elapsed(now))


if __name__=="__main__":
    report,times=run(*(Path(v).read_bytes() for v in sys.argv[2:5]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(times,indent=2,sort_keys=True),file=out)
    print(json.dumps(report,indent=2,sort_keys=True))
