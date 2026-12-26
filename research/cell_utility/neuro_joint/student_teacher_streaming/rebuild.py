"""Rebuild committed simulation inputs on another compiler and require byte equality."""
from hashlib import sha256
from pathlib import Path
import json
import sys

from ..student_teacher_alphabet import transport as a
from ..student_teacher_invariance import tables as t
from . import replay as old

np,l,fit,b,k,check=t.np,t.l,t.fit,t.b,t.k,t.check


def ranks():
    cuts,_,reference,_,seed=a.sources()
    projection,*_=a.f.r.sources()
    law=a.g.tables(projection)
    with a.g.library() as (draw,cc):
        counts=a.observations(draw,law,seed,reference)
    frozen=json.loads((a.HERE/"transport.json").read_bytes())
    check(frozen["files"]==a.identity() and cc["source"]==projection["compiler"]["source"])
    all_tags=[]
    for n,levels in enumerate(cuts,2):
        tags=fit.letters(counts,levels)
        check(sha256(tags.tobytes()).hexdigest()==frozen["measured"][str(n)]["tags"])
        order=l.indices(tags,n).astype("<u2")
        check(sha256(order.tobytes()).hexdigest()==frozen["measured"][str(n)]["codes"])
        all_tags.append(order)
    raw=np.stack(all_tags,axis=-1).tobytes()
    check(sha256(raw).hexdigest()==old.prev.old.ARCHIVE==frozen["ranks"])
    return raw,dict(compiler=cc,digest=frozen["ranks"],size=len(raw))


def curves():
    _,reference,(earlier,_,_)=fit.r.sources()
    with fit.g.a.library() as (fn,cc),b.c.library() as (dll,prior):
        check(cc["source"]==reference["compiler"]["source"])
        result,summary,_=b.prepare(dll,fn,earlier)
        check(summary==reference["profiles"])
    return result,dict(response=cc,calibration=prior)


def table():
    record=json.loads((t.HERE/"tables.json").read_bytes())
    check(record["files"]==t.identity())
    proof=json.loads((l.HERE/"fit.json").read_bytes())
    check(proof["files"]==fit.identity() and proof["chosen"][-1]==[1,2,6])
    check(np.finfo(l.F).nmant==63 and b.k.SCALE==1<<36)
    table,meta=curves()
    with l.compiled() as (solver,compiler):
        peers,status,_=l.compute(solver,l.source(),(1,2,6))
        expected,=[v["model"] for v in proof["stages"][-1]["candidates"].values() if v["model"]["cuts"]==[1,2,6]]
        check(status==expected and sha256(t.freeze([peers])).hexdigest()==record["peer"])
    states=k.states(32)
    weights=np.asarray(l.BASE,dtype=l.F)/l.D
    local=np.empty((len(states),96),dtype=l.F)
    arms=np.empty(len(states),dtype=np.int8)
    for j in range(0,len(states),48):
        at=min(j,len(states)-48)
        block=slice(at,at+48)
        local[block]=np.stack([fit.u.relative(h) for h in states[block]])*weights
        fit.u.relative.cache_clear()
        values=np.stack([s[v[block]] for s,v in zip(table.answers,table.words,strict=True)],axis=1).astype(np.int64)
        values*=np.asarray(b.a.MARGINS,dtype=np.int64)
        arms[block]=fit.select((local[block],values))
    check(sha256(arms.tobytes()).hexdigest()==record["arm_digest"])
    raw=t.encode(local,peers,table,arms)
    check(len(raw)==record["bytes"] and sha256(raw).hexdigest()==record["sha256"])
    meta.update(peer=compiler,digest=record["sha256"],size=len(raw))
    return raw,meta


if __name__=="__main__":
    rebuild={"ranks":ranks,"table":table}[sys.argv[1]]
    payload,report=rebuild()
    with Path(sys.argv[2]).open("xb") as dest:
        dest.write(payload)
    print(json.dumps(report,indent=2,sort_keys=True))
