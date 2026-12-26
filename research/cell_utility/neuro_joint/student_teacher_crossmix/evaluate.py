"""Integrate the four service laws, check six controls, and bound all mixtures of frozen placements."""
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from . import robust as g,train as t
from ..student_teacher_crosslaw import law

u,check=t.u,t.check
HERE=t.HERE
FILES=("robust.py","test_game.py","evaluate.py","models.json","verified.json",
       "../student_teacher_crosslaw/law.json")
IDX=tuple((serv,wording) for serv in ("equipment","library") for wording in (0,1))


def score(table,records,expected):
    x=[]
    y=[]
    digest=sha256()
    for k,(mass,rule) in sorted(table.items()):
        digest.update(k)
        digest.update(np.array([*mass,rule],dtype="<i8").tobytes())
        x.append(np.frombuffer(k,dtype="u1").reshape(7,85))
        y.append(mass)
    check(digest.hexdigest()==expected["digest"])
    x=np.array(x,np.int64)
    y=np.array(y,np.int64)
    check(y.sum()==expected["mass"])
    sig=(x[:,0,16]>0).astype(np.int64)+2*(x[:,0,3]>0).astype(np.int64)
    keys=np.arange(len(x))
    outputs={}
    for tag in t.TAGS:
        record=records["models"][tag]
        weights=u.heads(np.array(record["full"],np.int64))
        gate,blind=u.route(np.array(record["heldout"],np.int64))
        check(gate==record["route"] and blind==record["flat"])
        scores=(x@weights.T).argmax(axis=1)
        hits=y[keys[:,None],scores]
        panel=np.array([hits[sig==j].sum(axis=0) for j in range(4)])
        picked=np.array([[k,0,7,blind,u.rotate(k),1,2,4] for k in gate])
        success=panel[np.arange(4)[:,None],picked].sum(axis=0)
        # Materialize the compiled transport payload, reload it and compare each winner.
        raw=bytes(gate)+t.cell.pack32(weights[sorted(set(gate))])
        check(sha256(raw).hexdigest()==records["fees"][tag]["compiled_sha256"])
        ids=list(raw[:4])
        index=sorted(set(ids))
        w=np.frombuffer(raw[4:],dtype="<i4").reshape(-1,85).astype(np.int64)
        loaded=w[[index.index(k) for k in ids]]
        direct=(x@loaded.T).argmax(axis=1)[keys,sig]
        check(np.array_equal(direct,scores[keys,np.array(gate)[sig]]))
        check(y[keys,direct].sum()==success[0])
        check(success.max()<=panel.max(axis=1).sum()<=hits.max(axis=1).sum()<=expected["free_choice"])
        outputs[tag]=dict(scores=success.tolist(),by_class=panel.tolist(),
                          arbitrary_path=int(hits.max(axis=1).sum()))
    for key,tag in t.ANCHORS.items():
        row=outputs[tag]
        i=u.CONFIG.index(key)
        check(row["scores"]==expected["scores"][i*8:i*8+8])
        check(row["by_class"]==expected["profiles"][i])
        check(row["arbitrary_path"]==expected["free_route"][i])
    return outputs


def grouped(items,mass):
    board={}
    for size in range(1,4):
        names=[tag for tag in t.TAGS if len(set(tag))==size]
        data=np.array([items[tag]["scores"] for tag in names],np.int64)
        board[str(size)]=dict(n=len(names),sum=data.sum(axis=0).tolist(),
                              denominator=len(names)*mass,min=data.min(axis=0).tolist(),
                              max=data.max(axis=0).tolist(),leaders=[
                                  [key for key,s in zip(names,col,strict=True) if s==max(col)]
                                  for col in data.T])
    return board


def run():
    tick=u.now()
    files={k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}
    inspected=json.loads((HERE/"verified.json").read_bytes())
    check(inspected["models"]==files["models.json"])
    cube=json.loads((HERE/"models.json").read_bytes())
    check(cube["files"]==t.files() and sorted(inspected["verified"])==list(t.TAGS))
    old=json.loads((law.HERE/"law.json").read_bytes())
    check(old["files"]==law.files() and old["teacher"]==law.act.files())
    data=[]
    times={"setup":u.elapsed(tick)}
    payoff={key:[] for key in t.TAGS}
    for name,generator in zip(law.e.src.SERVICES,(law.e.appointments,law.e.library),strict=True):
        ts=u.now()
        tables,meta=law.e.integrate(generator)
        check(meta==old["results"][name]["meta"])
        times[name+"_integrate"]=u.elapsed(ts)
        for j,table in enumerate(tables):
            check(IDX[len(data)]==(name,j))
            ts=u.now()
            expected=old["results"][name]["variants"][j]
            rows=score(table,cube,expected)
            groups=grouped(rows,meta["weight"])
            target=groups["1"]["max"][0]
            for key in t.TAGS:
                payoff[key].append(F(rows[key]["scores"][0]-target,meta["weight"]))
            data.append(dict(service=name,variant=j,mass=meta["weight"],baseline=target,
                             records=rows,groups=groups))
            times[name+str(j)]=u.elapsed(ts)
    ts=u.now()
    solutions={mode:g.solve(payoff,mode) for mode in ("single","three","balanced","all")}
    fixed={key:str(min(values)) for key,values in payoff.items()}
    winners=[key for key,values in payoff.items() if min(values)>0]
    times["bound"]=u.elapsed(ts)
    times["total"]=u.elapsed(tick)
    return dict(files=files,endpoints=data,methods=u.RANKINGS,solutions=solutions,
                worst=fixed,strictly_better=winners),times


if __name__=="__main__":
    check(len(sys.argv)==2)
    u.m.p.emit(*run(),Path(sys.argv[1]))
