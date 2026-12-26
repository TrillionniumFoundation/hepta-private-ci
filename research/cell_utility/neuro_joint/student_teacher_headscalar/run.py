"""All fixed scales. Arithmetic-only output for replay. No device or service state."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from . import core as v

z,c,r,m,check=v.z,v.c,v.r,v.m,v.check
HERE=Path(__file__).parent
FILES=("PLAN.md","__init__.py","core.py","run.py","test_scalar.py",
       "../student_teacher_headscale/results.json","../student_teacher_headscale/verified.json")


def files():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def generate(project,target,w,source,n):
    tick=c.tick()
    new=z.divide(w,n)
    p=z.divide(source,n)
    check(((0<=p)&(p<=v.C)).all())
    fits=(np.max(abs(new),axis=1)<=v.C)
    clock=[c.time_since(tick)]
    tick=c.tick()
    h=v.raw(project,new)
    clock.append(c.time_since(tick))
    tick=c.tick()
    bounds=v.allowed(h,target)
    clock.append(c.time_since(tick))
    tick=c.tick()
    data=v.install(bounds,p,fits).astype("<i8")
    clock.append(c.time_since(tick))
    tick=c.tick()
    v.certify(data,h,target,p,fits)
    clock.append(c.time_since(tick))
    tick=c.tick()
    report={k:v.stats(data[:,i],p,fits) for i,k in enumerate(v.REQUIRE)}
    clock.append(c.time_since(tick))
    return data,dict(fit=int(fits.sum()),intervals=report),clock


def run(repo,reference,archive,out):
    stamp=c.tick()
    cases,q,edits=v.old.gather(repo,reference,archive)
    prior=json.loads((v.old.HERE/"results.json").read_text())
    check(prior["files"]==v.old.files())
    init=c.time_since(stamp)
    reports={}
    costs={}
    with out.open("xb") as f:
        for mode,rows in zip(m.MODES,edits,strict=True):
            tick=c.tick()
            w=rows["effective"]
            p=rows["record"][:,-1]
            project=z.project(r.keys_for(cases,mode))
            target,conflict=v.conflict(project,q,w,p)
            prepare=c.time_since(tick)
            grid={}
            usage={}
            for n in z.DIVISORS:
                data,sample,clock=generate(project,target,w,p,n)
                counts=prior["results"][mode]["scales"][str(n)]["counts"]
                check(sample["fit"]==counts[4] and sample["intervals"]["strict"]["unchanged"]==counts[8])
                check(sample["intervals"]["winners"]["unchanged"]==counts[5])
                check(sample["intervals"]["winners"]["pure"]==counts[6])
                check(np.array_equal(data,data[::-1]))
                f.write(data.tobytes())
                grid[n]=sample
                usage[n]=clock
            reports[mode]=dict(conflict=conflict,grid=grid)
            costs[mode]=dict(prepare=prepare,grid=usage)
    tick=c.tick()
    a,b=[reports[k]["grid"] for k in m.MODES]
    common={n:{k:v.common(a[n]["intervals"][k],b[n]["intervals"][k]) for k in v.REQUIRE} for n in z.DIVISORS}
    join=c.time_since(tick)
    digest=sha256(out.read_bytes()).hexdigest()
    return dict(digest=digest,files=files(),conditions=v.REQUIRE,fields=v.FIELDS,
        reports=reports,common=common),dict(units=("cpu_ns","wall_ns"),phases=v.CLOCKS,
        setup=init,costs=costs,common=join,total=c.time_since(stamp))


if __name__=="__main__":
    check(len(sys.argv)==6)
    m.p.emit(*run(*map(Path,sys.argv[2:])),Path(sys.argv[1]))
