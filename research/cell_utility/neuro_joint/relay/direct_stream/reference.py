"""A separate integer replay, including exact pre-update inner products."""
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np

from prefix import DOMAINS
from ..direct_line.dyadic import U,prepare
from ..direct_line.solver import accumulate,decide,quadratic
from ..direct_line.wire import vector
from ..direct_pcg.certificate import M
from ..direct_shards.fit import solve_model,stats
from ..direct_shards.scoring import metrics
from ..direct_socket.oracle import Expected,Witness
from ..direct_socket.wire import ACK,ORDER
from ..model import check
from ..teacher_stack.select import task_ids
from ..teacher_transfer.streams import TEACHERS,donors,inventory,matched
from .lock import HERE,bind
from .protocol import ROUND,SCHEDULE,WAVES,schedule,start


@dataclass
class Wave:
    prediction: list
    training: Expected
    bill: dict


def panels(archive,prior):
    for domain in DOMAINS:
        rows,roster,audit = inventory(archive,domain,True)
        check(dict(roster=roster,audit=audit)==prior["inventory"][domain],"roster")
        for target in TEACHERS:
            key = domain+"_"+target
            a,b = donors(target)
            train,meta = matched(rows[a],rows[b])
            check(meta==prior["panels"][key]["training"],"training corpus")
            waves = split(*train["pair"],task_ids(rows[a],rows[b],meta))
            yield key+"_forward",waves
            yield key+"_reverse",waves[::-1]


def split(x,y,ids):
    check(len(x)==len(y)==len(ids) and min(ids)>=0,"inputs")
    waves = []
    for j in range(WAVES):
        blocks = []
        for node in range(8):
            take = (ids%8==node)&((ids//8)%WAVES==j)
            check(0<take.sum()<=512,"owner wave")
            blocks.append((x[take],y[take],ids[take]))
        waves.append(blocks)
    check(sum(len(b) for w in waves for _,b,_ in w)==len(ids),"all rows")
    return waves


def predict(x,beta):
    rows = prepare(np.c_[np.ones(len(x)),x],np.zeros(len(x)))
    values,e = rows.residual(beta,False)
    return np.asarray([min(max(v,0),1<<e)/(1<<e) for v in values],"<f8")


def solve(rows,current,bill):
    count = bill["count"]
    link = Witness(bill["spent"])
    link.plan = dict(setup=0,step=ROUND,rounds=count,cap=count*ROUND)
    local = [current.copy() for _ in rows]
    installed,decisions,losses = [current],bytearray(),[]
    if count:
        encoded = [prepare(a,y) for a,y in rows]
        d = 4.+8.*(rows[0][0]**2).sum(axis=0)
    remaining = None
    for seq in range(1,count+1):
        center,_,_,residuals = accumulate(encoded,local,link,8,seq)
        raw = vector(-np.asarray([x/M for x in center])/d,8)
        directions,previous,_,exact,alpha = quadratic(encoded,local,link,residuals,raw,8,seq)
        take,actual,upper = decide(encoded,local,link,directions,previous,alpha,seq)
        check(remaining in (None,exact) and actual<=upper and (not take or actual<0),"descent")
        remaining = exact+(actual if take else 0)
        installed.append(local[0])
        decisions.append(take)
        losses.append([exact/U,actual/U,remaining/U])
    link.receipt(count)
    state = bytes(decisions)+np.stack(installed).astype("<f4").tobytes()
    if count:
        for peer in link.links:
            peer.mark(ACK,count,bytes([decisions[-1]]))
    paid = {str(k):sum(t.cost[k] for t in link.links) for k in ORDER}
    check(sum(paid.values())+SCHEDULE==bill["spent"],"receipt")
    return local[0],Expected(state,[peer.export() for peer in link.links],paid,count),losses


def score(selected):
    ids,y,*values = (np.concatenate(parts) for parts in zip(*selected,strict=True))
    names = ("distributed","flat","rate","central")
    return dict(tasks=len(np.unique(ids)),rows=len(ids),
                scores={k:metrics(p,y,ids) for k,p in zip(names,values,strict=True)})


def replay(waves):
    check(len(waves)==WAVES,"four waves")
    beta,central,rate,balance = start(),start(),.5,0
    outputs,records,expected = [],[],[]
    prefix = [[] for _ in range(8)]
    seen = set()
    for blocks in waves:
        # Each reference prediction uses coefficients fixed before the new labels.
        predictions = [predict(x,beta) for x,_,_ in blocks]
        xx = np.concatenate([x for x,_,_ in blocks])
        fused = np.clip(xx.astype(float)@central[1:]+central[0],0.,1.)
        bill = schedule(balance,blocks)
        balance = bill["balance"]
        yy,ids = (np.concatenate(v) for v in zip(*(b[1:] for b in blocks),strict=True))
        check(seen.isdisjoint(ids.tolist()),"task leakage")
        seen.update(ids.tolist())
        outputs.append((ids,yy,np.concatenate(predictions),np.full(len(ids),.5),
                        np.full(len(ids),rate),fused))
        rows = []
        for owner,(x,y,_) in enumerate(blocks):
            prefix[owner].append((x,y))
            xa,ya = (np.concatenate(q) for q in zip(*prefix[owner],strict=True))
            check(0<len(ya)<=512,"cumulative rows")
            rows.append((np.c_[np.ones(len(ya)),xa],ya.astype(float)))
        full,labels = (np.concatenate(v) for v in zip(*rows,strict=True))
        rate = float(labels.mean())
        central,_ = solve_model(stats(full[:,1:],labels))
        beta,proof,losses = solve(rows,beta,bill)
        responses = [v.tobytes() for v in predictions]
        expected.append(Wave(responses,proof,bill))
        records.append(dict(bill=bill,losses=losses,accepted=sum(proof.state[:proof.count]),
                            prefix=len(labels),states=sha256(proof.state).hexdigest(),
                            links=sha256(b"".join(proof.links)).hexdigest(),
                            predictions=sha256(b"".join(responses)).hexdigest(),
                            **score(outputs[-1:])))
    check(len(seen)==score(outputs)["tasks"],"task count")
    return dict(waves=records,all=score(outputs),later=score(outputs[1:])),expected


def freeze(archive,*args):
    with TemporaryDirectory() as tmp:
        source,prior,_,_ = bind(*args,Path(tmp))
        check(source==json.loads((HERE/"source.json").read_text()),"binding")
        return dict(source=source,panels={k:replay(w)[0] for k,w in panels(archive,prior)})


if __name__=="__main__":
    print(json.dumps(freeze(*sys.argv[1:]),sort_keys=True,indent=1,allow_nan=False))
