"""Remove cost-dominated rivals before exact row generation, preserving silence and ties."""
from pathlib import Path
from fractions import Fraction as F
from collections import Counter
import json
import sys
import numpy as np
from .replay import HERE,LEGACY,MODES,PARTS,RANK,INTENTS,clock,charges,require,hash_file
from .score import MINOR,GROUP,NAMES,rebuild
from ..student_teacher_crossprice.certify import solve
from ..student_teacher_crossshare.price import integer_evaluate


class Scene:
    def __init__(self,ledger):
        self.candidate=ledger[GROUP,1:]
        self.harmed=ledger[GROUP,0]>0
        all_rivals=ledger[MINOR,1:]
        # Silence covers nonpositive alternatives at nonnegative prices.
        selected=np.zeros((len(MINOR)+1,5),dtype=np.int64)
        ids=[-1]
        ranked=np.lexsort((MINOR,all_rivals[:,4],all_rivals[:,3],
                           all_rivals[:,2],all_rivals[:,1],-all_rivals[:,0]))
        for n in ranked:
            v=all_rivals[n]
            if v[0]<=0:
                break
            if np.any(np.all(selected[1:len(ids),1:]<=v[1:],axis=1)):
                continue
            selected[len(ids)]=v
            ids.append(int(MINOR[n]))
        self.rows=selected[:len(ids)].copy()
        self.ids=np.asarray(ids)
        self.zero=self.candidate[:,0]-int(self.rows[:,0].max())
        self.limit=self.dominance()

    def dominance(self):
        ceiling=self.candidate[:,0].copy()
        pending=np.arange(len(GROUP))
        for row in self.rows[1:]:
            cheaper=np.all(row[1:]<=self.candidate[pending,1:],axis=1)
            ceiling[pending[cheaper]]-=row[0]
            pending=pending[~cheaper]
            if not len(pending):
                break
        return ceiling


def assemble(mode,part,actions,ledger):
    result={}
    for order in RANK:
        frames=[]
        for d in INTENTS:
            base=mode+"/"+order+"/"
            gross,loss=rebuild(ledger[base+part+"/"+d])
            fees=charges(actions[base+d],part)
            frame=np.column_stack((loss,gross,fees[:,:4]))
            result[order,d]=Scene(frame)
            frames.append(frame)
        result[order,"all"]=Scene(sum(frames))
    return result


def cut(views,ix):
    sections=[scene.candidate[ix]-scene.rows for scene in views]
    matrix=np.concatenate(sections)
    names=[f"{s}/{q}" for s,scene in enumerate(views) for q in scene.ids]
    restrict=set()
    start=0
    for section in sections:
        restrict.update([start,start+int(np.argmin(section[:,0]))])
        start+=len(section)
    for _ in range(len(names)+1):
        sample={names[t]:tuple(map(int,matrix[t])) for t in sorted(restrict)}
        evidence=solve(sample)
        values,upper=integer_evaluate(matrix,evidence)
        i=int(np.argmin(values))
        if int(values[i])==upper:
            return evidence
        require(int(values[i])<upper and i not in restrict)
        restrict.add(i)
    raise ValueError("price generation failed")


def choose(views):
    low=np.minimum.reduce([view.zero for view in views])
    cap=np.minimum.reduce([view.limit for view in views])
    harmed=np.logical_or.reduce([view.harmed for view in views])
    require(np.all(low<=cap))
    certificates={}
    result={}
    for tag,mask in (("any",np.ones(len(GROUP),dtype=bool)),("strict",~harmed)):
        opts=np.flatnonzero(mask)
        if not len(opts):
            result[tag]=None
            continue
        best=opts[np.argmax(low[opts])]
        value=F(int(low[best]))
        fee=["0"]*4
        for i in opts[np.argsort(-cap[opts],kind="stable")]:
            if int(cap[i])<=value:
                break
            code=str(int(GROUP[i]))
            if code not in certificates:
                certificates[code]=cut(views,i)
            answer=certificates[code]
            z=F(answer["margin"])
            require(int(low[i])<=z<=int(cap[i]))
            if z>value:
                best=i
                value=z
                fee=answer["price"]
        candidate=int(GROUP[best])
        result[tag]=dict(index=candidate,model=NAMES[candidate],margin=str(value),price=fee,
                         zero=int(low[opts].max()),direct=int(cap[opts].max()),allowed=len(opts))
    result["cuts"]=certificates
    return result


def boards():
    actions=json.loads((LEGACY/"actions.json").read_bytes())["entries"]
    ledger=json.loads((HERE/"ledger.json").read_bytes())["groups"]
    for mode in MODES:
        for part in PARTS:
            games=assemble(mode,part,actions,ledger)
            for intent in (*INTENTS,"all","each"):
                for order in (*RANK,"both"):
                    if intent=="each" and order!="both":
                        continue
                    key="/".join((mode,part,order,intent))
                    views=[games[o,d] for d in (INTENTS if intent=="each" else [intent])
                           for o in (RANK if order=="both" else [order])]
                    yield key,views


def run():
    groups={}
    for ident,views in boards():
        result=choose(views)
        result["kept"]=[len(g.ids) for g in views]
        groups[ident]=result
    return dict(groups=groups,coefficients=["labels","payload","index","scan"],
                files={k:hash_file(HERE/k) for k in ("prices.py","test_prices.py","ledger.json","score.py",
                                                        "replay.py","actions.json")})


if __name__=="__main__":
    require(len(sys.argv)==2)
    t0=clock()
    response=run()
    with Path(sys.argv[1]).open("x") as stream:
        print(json.dumps(dict(ns=[q-w for q,w in zip(clock(),t0)])),file=stream)
    print(json.dumps(response,sort_keys=True,separators=(",",":")))
