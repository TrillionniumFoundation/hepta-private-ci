"""Price all fixed divisors without selecting versions or tasks. Candidate guidance stays public."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from . import rounding as z

g=z.g
c,b,r,m,check=g.c,g.b,g.r,g.m,g.check
HERE=Path(__file__).parent
FILES=("PLAN.md","__init__.py","graph.py","rounding.py","run.py","test_scale.py",
       "../student_teacher_headstep/results.json","../student_teacher_headminimum/branch.json")
COUNTS=("pre_q24","pre_pure","pre_top","pre_pure_top","post_q24","post_top","post_pure_top",
        "pre_and_all_original_strict","post_and_all_adapter_strict")


def files():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def gather(repo,reference,archive):
    info=json.loads((r.HERE/"results.json").read_bytes())
    check(info["files"]==r.files())
    raw=archive.read_bytes()
    check(sha256(raw).hexdigest()==info["digest"])
    edits=np.frombuffer(raw,dtype=r.ARCHIVE).reshape(2,5,r.LENGTH)[:,4]
    return b.groups(repo),r.inputs(reference),edits


def drive(q,keys,adapter,d):
    start=c.tick()
    design=g.systems(keys,d)
    project=z.project(keys)
    source=z.predict(project,q)
    direct=z.predict(project,d[None,:])[1]
    existing=adapter["effective"]
    penalty=adapter["record"][:,-1]
    baseline=z.predict(project,existing,penalty)
    check((baseline[1]==direct).all() and (penalty>0).all())
    setup=c.time_since(start)
    tick=c.tick()
    arcs=g.reduce_arcs(design,q)
    compile_cost=c.time_since(tick)
    tick=c.tick()
    step,offset=g.solve(arcs,c.bound(q,d))
    graph_cost=c.time_since(tick)
    tick=c.tick()
    accepted=step>=0
    w=q+np.maximum(0,step)[:,None]*d
    moved=np.sum(q!=w,axis=1)
    check((z.predict(project,w,potential=offset)[1][accepted]==direct).all())
    check(abs(w).max()<=c.CAP)
    same=g.pure(q,d,design)
    data=np.c_[step,offset,same].astype("<i8")
    report=dict(graph_ok=int(accepted.sum()),pure_ok=int((same>=0).sum()),
                different=int(moved[accepted].sum()),arcs=len(arcs[0]),classes=len(arcs[2]),
                steps=[int(step[accepted].min()),int(step[accepted].max())] if accepted.any() else [],
                largest_bias=int(-offset.min()),scales={})
    verified=c.time_since(tick)
    timing={}
    for divisor in z.DIVISORS:
        tick=c.tick()
        left=z.divide(q,divisor)
        right=z.divide(existing,divisor)
        p=z.divide(penalty,divisor)
        rounding=c.time_since(tick)
        tick=c.tick()
        level,pre=z.scaled(left,d,design)
        if divisor==1:
            check(np.array_equal(level,penalty))
        strict=c.time_since(tick)
        tick=c.tick()
        pure=g.pure(left,d,design)
        no_bias=c.time_since(tick)
        tick=c.tick()
        after=np.max(abs(right),axis=1)<=c.CAP
        check((p<=c.CAP).all())
        first=z.predict(project,left)
        second=z.predict(project,right,p)
        vanished=z.predict(project,right)[1]
        fixed=z.predict(project,left+7*level[:,None]*d,level)[1]
        prior=z.predict(project,left+np.maximum(0,pure)[:,None]*d)[1]
        def same_order(x,y):
            return ~((x[0]!=0)&(x[0]!=y[0])).any(axis=1)
        def matches(votes):
            return (votes==direct).all(axis=1)
        status=[pre,pure>=0,pre&matches(fixed),(pure>=0)&matches(prior),after,
                after&matches(second[1]),after&matches(vanished),pre&same_order(source,first),
                after&same_order(baseline,second)]
        check(np.array_equal(status[0],status[2]) and np.array_equal(status[1],status[3]))
        report["scales"][divisor]=dict(counts=[int(v.sum()) for v in status],original=z.compare(source,first),
                    adapter=z.compare(baseline,second),max_weight=int(abs(right).max()),
                    threshold=[int(level.min()),int(level.max())])
        timing[divisor]=dict(rounding=rounding,scaled=strict,pure=no_bias,verify=c.time_since(tick))
    return data,report,dict(prepare=setup,arcs=compile_cost,graph=graph_cost,
                            graph_verification_and_pure=verified,divisors=timing)


def run(repo,reference,archive,out):
    stamp=c.tick()
    cases,q,edits=gather(repo,reference,archive)
    init=c.time_since(stamp)
    summaries={}
    costs={}
    with out.open("xb") as sink:
        for mode,source in zip(m.MODES,edits,strict=True):
            keys=r.keys_for(cases,mode)
            data,summaries[mode],costs[mode]=drive(q,keys,source,r.direction(mode))
            sink.write(data.tobytes())
    return dict(files=files(),counts=COUNTS,comparisons=z.COMPARE,results=summaries,
                digest=sha256(out.read_bytes()).hexdigest()),dict(units=("cpu_ns","wall_ns"),setup=init,
                profiles=costs,total=c.time_since(stamp))


if __name__=="__main__":
    check(len(sys.argv)==6)
    m.p.emit(*run(*map(Path,sys.argv[2:])),Path(sys.argv[1]))
