"""Roster partitions and fixed methods. A separate observer marks novelty after each completed trace."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np

from . import core as c

s,check=c.s,c.check
FILES=("PLAN.md","__init__.py","axes.cc","core.py","test_core.py","run.py","test_run.py",
       "../student_teacher_onlinefit/stream.json","../student_teacher_onlinefit/kernel.cc",
       "../student_teacher_subspace/core.py","../student_teacher_subspace/grow.cc")
PHASES=("boot","new","old","forward","reverse","later","active","all")
FIELDS=("count","active","dimensions","present","after","tested","hits","rejected","retry","exact","invalid")


def files():
    return {k:sha256((c.HERE/k).read_bytes()).hexdigest() for k in FILES}


def observe(k,data,route):
    check(len(data)==len(route)==k+432*c.BLOCKS)
    current=np.zeros((k,s.w.SIZE),dtype=np.int64)
    seen=[set() for _ in range(k)]
    new=np.zeros(len(data),dtype=bool)
    for j,(who,delta) in enumerate(zip(route,data,strict=True)):
        current[who]+=delta
        check(0<=int(current[who].min()) and int(current[who].max())<=32767)
        key=current[who].astype("<i2").tobytes()
        new[j]=key not in seen[who]
        seen[who].add(key)
        if j>=k and (j-k+1)%216==0:
            check(np.array_equal(current,data[:k]))
    active=data.any(axis=1)
    index=np.arange(len(data))
    forward=(index>=k)&(index<k+216)
    reverse=(index>=k+216)&(index<k+432)
    check(not new[k+216:].any() and not (new&~active).any())
    return dict(boot=index<k,new=new&forward,old=active&forward&~new,forward=forward,reverse=reverse,
                later=index>=k+432,active=active&(index>=k),all=index>=0)


def dimensions(stats,usage,phases):
    changed=stats["changed"].astype(bool)
    result={}
    for tag,region in phases.items():
        a,x=stats[region],usage[region]
        result[tag]=list(map(int,(region.sum(),changed[region].sum(),(x["active"]>0).sum(),
                x["active"].sum(),x["reduced"].sum(),x["tested"].sum(),x["hit"].sum(),
                x["miss"].sum(),(a["fallback"]!=0).sum(),(a["fallback"]==3).sum(),x["failed"].sum())))
    return result


def summary(stats,usage,phases,route,k):
    costs=usage.view(np.uint8).reshape(len(usage),c.ITEM.itemsize)
    trace=sha256(costs[:,:-16].tobytes()).hexdigest()
    final=[usage[route==j][-1] for j in range(k)]
    return dict(trace=trace,records=c.old.fingerprint(stats,np.empty(0,dtype="<i4")),
                coverage=dimensions(stats,usage,phases),
                state=sum(int(v["allocated"]) for v in final),peak_upper=sum(int(v["peak"]) for v in final),
                entries=sum(int(v["stored"]+v["lines"]) for v in final))


def stats_in_order(measurements):
    values=np.asarray(measurements,dtype=np.int64)
    check(values.shape==(c.PASSES,len(PHASES)+1,2))
    return {"cpu":values[:,:,0].tolist(),"wall":values[:,:,1].tolist()}


def benchmark(lib,k,data,route,output):
    summaries={}
    times={key:[] for key in c.KINDS}
    components={key:[] for key in c.KINDS}
    masks=None
    for trial in range(c.PASSES):
        for name in c.KINDS[::(-1 if trial%2 else 1)]:
            stats,usage,clocks=c.play(lib,name,k,data,route)
            if not trial:
                output.write(c.old.reduce_output(stats))
            if masks is None:
                masks=observe(k,data,route)
            row=summary(stats,usage,masks,route,k)
            check(summaries.setdefault(name,row)==row)
            times[name].append([[int(usage[label][masks[tag]].sum()) for label in ("cpu","wall")]
                                for tag in PHASES]+[clocks])
            components[name].append(np.stack([stats["cpu"][masks[tag]].sum(axis=0)
                                              for tag in ("boot","new","all")]))
    timing={name:dict(**stats_in_order(times[name]),
                      component=np.median(np.asarray(components[name]),axis=0).tolist()) for name in c.KINDS}
    return summaries,timing


def run(repo,source,output):
    start=s.clock.now()
    prior=files()
    edits,_=s.load(source)
    _,workers,slots=s.t.dataset(repo)
    check(s.t.root(slots)==json.loads((s.HERE/"stream.json").read_bytes())["slots"])
    restore=s.clock.timing(start)
    report={}
    timings={}
    with TemporaryDirectory() as folder:
        tick=s.clock.now()
        lib,build=c.build(Path(folder))
        synthetic=c.collision(lib)
        setup=s.clock.timing(tick)
        tick=s.clock.now()
        with output.open("xb") as file:
            for k in c.SIZES:
                data,route=c.stream(k,workers,slots,edits)
                report[k],timings[k]=benchmark(lib,k,data,route,file)
        actual=s.clock.timing(tick)
    raw=output.read_bytes()
    expected=sum(k+432*c.BLOCKS for k in c.SIZES)*len(c.KINDS)
    check(len(raw)==expected*c.old.SUFFIX.itemsize and prior==files())
    return dict(files=prior,kernel=build,collision=synthetic,blocks=c.BLOCKS,loops=c.PASSES,fields=FIELDS,
                archive=sha256(raw).hexdigest(),heads=expected,cohorts=report),dict(
                restore=restore,bootstrap=setup,replay=actual,phases=(*PHASES,"life"),
                components=c.n.PARTS,parts=("boot","new","all"),cohorts=timings,total=s.clock.timing(start))


if __name__=="__main__":
    check(len(sys.argv)==5)
    result,cost=run(*map(Path,sys.argv[2:]))
    with Path(sys.argv[1]).open("x") as output:
        print(json.dumps(cost,sort_keys=True,separators=(",",":")),file=output)
    print(json.dumps(result,sort_keys=True,separators=(",",":")))
