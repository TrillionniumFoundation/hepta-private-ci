"""Per-method synthetic TelecomTools sessions. No access to the unobserved target bit."""
from collections import Counter
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import sys

from . import gateway as u
from prefix import encoded

t,g,a,check,HERE=u.t,u.g,u.a,u.check,u.HERE
p=t.public
FILES=("PLAN.md","lock.json","gateway.py","act.py","score.py","test_live.py",
       "../student_teacher_liftfresh/public.py","../student_teacher_liftfresh/generator.py",
       "../student_teacher_lift/score.py","../student_teacher_fresh/sources.json",
       "../../recheck/exposure.json",*("../"+k+"/seed.txt" for k in u.PRIOR))


def identity():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def template(session,text,n):
    """Extra knowledge: canonical synonyms, grammar, group sizes and correction polarity."""
    proper=u.restore(text)
    positive=u.correction(proper,session.handles)
    if positive is not None:
        if positive>=n:
            return ()
        for j in range(positive+1):
            session.take(j)
        return (positive,)
    marks=tuple(j for j,v in enumerate(session.mentions) if v)
    if marks:
        if max(marks)>=n:
            return ()
        for j in marks:
            session.take(j)
        return marks
    words=g.host.words(proper)
    plan=any(k<=words for k in session.catalog.values())
    active="active" in words
    paused="suspended" in words
    alias="known" in words
    need=2 if "all" in words else 1
    chosen=[]
    for j in range(n):
        if need-len(chosen)>n-j:
            break
        row=session.take(j)
        if ((not active or row.pending) and (not paused or row.delivered)
                and (not plan or row.full) and (not alias or row.options)):
            chosen.append(j)
            if len(chosen)==need:
                return tuple(chosen)
    return ()


def call(query,text,tag,n,heads):
    if tag=="skip":
        return a.Outcome((),(),0,0)
    session=u.Session(query,text)
    if tag=="template":
        selected=template(session,text,n)
    else:
        selected=a.predict(tag,heads,u.tags(text),session.mentions,n,session.take)
    return session.finish(selected,n)


def projected(query,text):
    active=u.Session(query,text)
    rows=tuple(active.take(j) for j in range(4))
    active.finish((),4)
    return active.handles,active.mentions,rows,u.tags(text)


def audit(query,meta):
    canonical=projected(query,query.canonical)
    alternate=projected(query,query.literal)
    repaired=projected(query,u.restore(query.literal))
    check(canonical==repaired and canonical[:3]==alternate[:3])
    handles,marks,_,_=canonical
    check(set(handles)==set(meta.identifiers.values()))
    names={k:z for z,k in meta.identifiers.items()}
    return "".join(names[k] for k in handles),any(marks),canonical!=alternate


@dataclass(frozen=True)
class Record:
    kind:str
    order:str
    requested:str
    excluded:str
    marked:bool
    packed:bytes


def act(query,meta,methods,heads):
    before=u.digest(query)
    codes=bytearray()
    detail=profiles=0
    for mode in u.MODES:
        text=getattr(query,mode)
        for n in a.BUDGET:
            for tag in methods:
                out=call(query,text,tag,n,heads)
                codes.append(p.pack(out,n))
                profiles+=out.profile
                detail+=len(out.used)
    order,marked,changed=audit(query,meta)
    check(before==u.digest(query))
    return Record(meta.kind,order,meta.requested,meta.excluded,marked,bytes(codes)),before,(
        profiles,detail,int(changed))


def run(repo,dry=False):
    start=a.tick()
    files=identity()
    if dry:
        seed,size,receipt=u.DRY,16,None
    else:
        raw=(HERE/"dry.json").read_bytes()
        check(json.loads(raw)["files"]==files)
        seed,size=u.parse((HERE/"seed.txt").read_bytes()),u.N
        receipt=sha256(raw).hexdigest()
    exclusion=u.exclude(repo,seed)
    env=u.environment(repo)
    timing=dict(environment=a.elapsed(start))
    models,trained,times=t.run(repo)
    check(json.loads(encoded(trained))==json.loads((HERE/"lock.json").read_bytes()))
    timing["training"]=times
    methods=(*sorted(models),*a.RULES,"template")
    check(len(set(methods))==len(methods)==37)
    counts=Counter()
    decisions=[]
    prefix=sha256()
    labels=[f"{mode}/{n}/{k}" for mode in u.MODES for n in a.BUDGET for k in methods]
    hashes={tag:sha256() for tag in labels}
    stamp=a.tick()
    for index in range(size):
        query,meta=u.generate(seed,index,env)
        result,view,(profiles,details,changed)=act(query,meta,methods,models)
        counts.update(profiles=profiles,details=details,changed_projection=changed)
        prefix.update(bytes.fromhex(view))
        for tag,code in zip(labels,result.packed,strict=True):
            hashes[tag].update(bytes((code,)))
        decisions.append(result)
    timing["generate_predict_check"]=a.elapsed(stamp)
    check(files==identity() and len(decisions)==size)
    row=dict(files=files,seed=sha256((seed+"\n").encode()).hexdigest(),training=trained["files"],
             sources=u.SOURCES,dry=dry,samples=size,methods=methods,exclusion=exclusion,
             usage=counts,audit_profiles=3*size,audit_details=12*size,repaired_projection=size,
             predictions=len(labels)*size,rehearsal=receipt,prefix=prefix.hexdigest(),
             actions={k:v.hexdigest() for k,v in hashes.items()})
    timing["total"]=a.elapsed(start)
    return row,decisions,timing


if __name__=="__main__":
    check(len(sys.argv)==3 or len(sys.argv)==4 and sys.argv[3]=="--dry")
    row,_,timing=run(Path(sys.argv[2]),len(sys.argv)==4)
    p.emit(row,timing,Path(sys.argv[1]))
