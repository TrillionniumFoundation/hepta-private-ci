"""Load the frozen selection, reconstruct its exact rows, and check one threshold per world."""
from fractions import Fraction as F
from hashlib import sha256
from ...coalition.family import Family,route
from ...dominance.replay import models
from ...reproduce import read,require
from ...shared.train import parse,save
from ..train import HERE,build,source
from ..select import send
from .cover import certificate,fit


def data(a,assets):
    lock = read(HERE,"train.json")
    require(source()==lock["source"],"program")
    ctx,_,own,_,model,_,_,impl,worlds = assets
    actors,ids = build(a,assets,{})
    require(ids==lock["models"],"models")
    engine = Family(ctx,actors)
    digest = sha256()
    rows = []
    for p in worlds:
        final,pmf = route(ctx,own,model,p,engine.trees(p))
        J = {x:impl.w.summary.metrics(v["payoff"],v["calls"],F(1))["J"] for x,v in pmf.items()}
        row = [F(J[x]-J[final[0]]) for x in final[1:]]
        for x in row:
            digest.update(send(x))
        rows.append(row)
    require(digest.hexdigest()==lock["gains"],"binding")
    return lock,rows


def build_proof(lock,rows):
    out = []
    for k in range(1,9):
        ids = lock["groups"]["marginal"][:k]
        thresholds = fit(rows,ids)
        # Store only a column number or a dyadic constant if it is not an existing score.
        record = {}
        for i,(r,t) in enumerate(zip(rows,thresholds,strict=True)):
            if t:
                record[str(i)] = r.index(t) if t in r else str(t)
        gap = certificate(rows,ids,thresholds)
        out.append(dict(ids=ids,slack=float(gap),exact=gap==0,thresholds=record))
    return dict(gains=lock["gains"],witnesses=out)


def verify(lock,rows,proof):
    require(lock["gains"]==proof["gains"] and len(proof["witnesses"])==8,"summary")
    for k,v in enumerate(proof["witnesses"],1):
        ids = lock["groups"]["marginal"][:k]
        require(v["ids"]==ids,"fixed prefix")
        t = [F()]*len(rows)
        for j,code in v["thresholds"].items():
            i = int(j)
            require(0<=i<len(rows) and str(i)==j,"index")
            if type(code) is int:
                require(0<=code<len(rows[i]),"proposal")
                t[i] = rows[i][code]
            else:
                t[i] = F(code)
        gap = certificate(rows,ids,t)
        require(v["exact"]==(gap==0) and v["slack"]==float(gap),"rational comparison")
        print("k",k,"exact",gap==0,"slack",float(gap),flush=True)


if __name__=="__main__":
    a = parse()
    with models(a) as (assets,_):
        lock,rows = data(a,assets)
        file = HERE/"optimum"/"witness.json"
        if file.exists():
            proof = read(file.parent,file.name)
        else:
            proof = build_proof(lock,rows)
        verify(lock,rows,proof)
        save(a.out,"witness.json",proof)
