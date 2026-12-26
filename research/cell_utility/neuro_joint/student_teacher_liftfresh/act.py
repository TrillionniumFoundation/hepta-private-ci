"""Run each frozen method through separate read-only sessions, before decoding target bits."""
from collections import Counter
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import sys

from . import public as p
from prefix import encoded

a,y,HERE,g,l,check=p.a,p.y,p.HERE,p.g,p.l,p.check
FILES=("PLAN.md","__init__.py","law.py","generator.py","public.py","test_law.py","act.py",
       "score.py","test_score.py","integral.json","../student_teacher_lift/actions.json",
       "../student_teacher_fresh/sources.json","../../recheck/exposure.json",
       *("../"+v+"/seed.txt" for v in y.PRIOR))


def identity():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def request(query,arm,heads,tables,n):
    """Methods receive the roster markers and each newly observed row, never a role or template."""
    if arm=="skip":
        return a.Outcome((),(),0,0)
    session=g.Session(*query.env,query.owner,query.text)
    verb=g.tags(query.text)
    if arm in l.MODES:
        scope=y.extra(query.text,session.handles) if arm=="scope" else -1
        selected=l.play(arm,tables[arm,n],verb,session.mentions,scope,session.take)
    else:
        selected=a.predict(arm,heads,verb,session.mentions,n,session.take)
    chosen,seen=session.finish(selected)
    return a.Outcome(chosen,seen,1,n)


@dataclass(frozen=True)
class Record:
    kind:str
    order:str
    by_slot:str
    direction:int
    decisions:bytes


def record(query,meta,codes):
    # Audit-only mapping from opaque slots back to roles. No target set is supplied.
    ids=sorted(meta.ids,key=lambda z:(not g.host.mentioned(query.text,meta.ids[z]),
                                       g.root([g.SALT,meta.ids[z]])))
    return Record(meta.kind,meta.order,"".join(ids),meta.direction,codes)


def run(repo,dry=False):
    start=a.tick()
    files=identity()
    if dry:
        seed,size=y.DRY,16
        bundle=None
    else:
        sealed=(HERE/"dry.json").read_bytes()
        check(json.loads(sealed)["files"]==files)
        bundle=sha256(sealed).hexdigest()
        seed,size=y.parse((HERE/"seed.txt").read_bytes()),y.N
    sources=y.exclude(repo,seed)
    timing=dict(exclude=a.elapsed(start))
    stamp=a.tick()
    heads,env,methods,tables,law=p.build(repo)
    routes=y.schedule(env)
    timing["restore"]=a.elapsed(stamp)
    stamp=a.tick()
    cache,integrated=p.integral(methods,heads,tables,law)
    check(json.loads(encoded(integrated))==json.loads((HERE/"integral.json").read_bytes()))
    timing["integrate"]=a.elapsed(stamp)
    records=[]
    trace=sha256()
    tally=Counter()
    hashes={n:{method:sha256() for method in methods} for n in a.BUDGET}
    create=[0,0]
    decide=[0,0]
    audit=[0,0]
    for index in range(size):
        stamp=a.tick()
        q,meta=y.generate(seed,index,env,routes)
        before=y.trace(q)
        trace.update(bytes.fromhex(before))
        for j,val in enumerate(a.tick()):
            create[j]+=val-stamp[j]
        stamp=a.tick()
        codes=bytearray()
        for n in a.BUDGET:
            for method in methods:
                out=request(q,method,heads,tables,n)
                packed=p.pack(out,n)
                hashes[n][method].update(bytes((packed,)))
                codes.append(packed)
                tally["profiles"]+=out.profile
                tally["details"]+=len(out.used)
        for j,val in enumerate(a.tick()):
            decide[j]+=val-stamp[j]
        stamp=a.tick()
        projection=y.verify_projection(q,meta)
        check(bytes(codes)==b"".join(cache[n,projection] for n in a.BUDGET))
        check(y.trace(q)==before)
        records.append(record(q,meta,bytes(codes)))
        for j,val in enumerate(a.tick()):
            audit[j]+=val-stamp[j]
    check(files==identity())
    for k,pair in (("generate",create),("decide",decide),("audit",audit)):
        timing[k]=dict(cpu=pair[0],wall=pair[1])
    timing["total"]=a.elapsed(start)
    digests={n:{k:v.hexdigest() for k,v in values.items()} for n,values in hashes.items()}
    row=dict(files=files,inputs=sources,rehearsal=bundle,accounts=size,methods=methods,dry=dry,
             profiles=tally["profiles"],details=tally["details"],audit_profiles=size,audit_details=4*size,
             actions=len(a.BUDGET)*len(methods)*size,trace=trace.hexdigest(),choices=digests,
             seed=sha256((seed+"\n").encode()).hexdigest())
    return row,records,timing


if __name__=="__main__":
    check(len(sys.argv)==3 or len(sys.argv)==4 and sys.argv[3]=="--dry")
    row,_,timing=run(Path(sys.argv[2]),len(sys.argv)==4)
    p.emit(row,timing,Path(sys.argv[1]))
