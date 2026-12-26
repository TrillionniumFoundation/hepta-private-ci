"""Build the old arbitrary-precision proposal and canonical frames without live peer code."""
from collections import Counter
from dataclasses import dataclass
from hashlib import sha256

import numpy as np

from ..direct_history.system import score
from ..direct_history.wire import ACK,pack,unpack
from ..direct_lexical.diagnostic import signal
from ..direct_lexical.wire import attach,encode as lexical,restore
from ..direct_line.dyadic import prepare
from ..direct_personal.edit import dual
from ..direct_schur.exact import P,encode,projected
from ..direct_schur.exchange import allocate,incoming
from ..direct_schur.project import DIRECTION,INSTALL,SCALAR,TERMS,audit,choose,install,replies
from ..direct_shards.wire import frame
from ..direct_shrink.metric import IDX
from ..direct_shrink.schedule import credits,roster
from ..direct_stream.protocol import SCHEDULE,WAVES,start
from ..model import check
from .protocol import BILL,NAMES


@dataclass
class Expected:
    answers: list
    links: list
    models: list
    ledger: list
    charged: dict
    take: bool

    def digest(self):
        return sha256(b"".join(self.answers+self.links+self.models)+bytes([self.take])).digest()


def proof(rows,sources,root,order,state,seq):
    assignment = roster(root)
    h,lex,up,_ = incoming(rows,order,seq,root,state,"diagonal")
    base = unpack(pack(h,8),P,8)
    vector = lexical(lex,4)
    v = restore(vector,4)
    group = [sources[i] for i in assignment]
    exact = [projected(item,v) for item in group]
    center,radius,_,_ = replies(exact,seq)
    candidates,decision,bounds,_ = choose(state,base,v,center,radius)
    models = {k:install(b,v,a,seq)[0] for k,(b,a) in candidates.items()}
    event = audit(state,group,exact,models,v,decision,bounds)
    beta,a = candidates["guard"]
    final = pack(beta,8)+SCALAR.pack(a)
    charged,links = Counter(schedule=SCHEDULE),[]
    for node,i in enumerate(assignment[1:],1):
        gradient = lexical(signal(*rows[i],IDX)[0],4)
        peer = [attach(order.frames[node-1],gradient,node,seq,4),
                frame(DIRECTION,node,1,vector,bits=4,seq=seq),
                frame(TERMS,node,1,encode(exact[node]),bits=8,seq=seq),
                frame(INSTALL,node,1,final,bits=8,seq=seq),
                frame(ACK,node,1,b"\x01",seq=seq)]
        lengths = list(map(len,peer))
        links.append(BILL.pack(*lengths,sha256(b"".join(peer)).digest()))
        charged.update(dict(zip(NAMES,lengths,strict=True)))
    check(charged["upload"]==up and sum(charged.values())==order.ledger[2],"charge")
    return models["guard"],event,links,dict(charged)


def replay(waves,prior=None):
    check(len(waves)==WAVES,"waves")
    inputs = [[] for _ in range(8)]
    states = [np.zeros(P*(P+3)//2,"<i8") for _ in range(8)]
    shared = [start().astype(float) for _ in range(8)]
    local = [[w]*8 for w in shared]
    recorded = [[] for _ in range(8)]
    actual,virtual = [0]*8,[0]*8
    seen = [[0]*8 for _ in range(8)]
    expected = [[] for _ in range(8)]
    for seq,blocks in enumerate(waves,1):
        design = [np.c_[np.ones(len(y)),x] for x,y,_ in blocks]
        y,ids = (np.concatenate(q) for q in zip(*(b[1:] for b in blocks),strict=True))
        for i,(_,labels,_) in enumerate(blocks):
            inputs[i].append((design[i],labels.astype(float)))
        rows = [tuple(np.concatenate(v) for v in zip(*items,strict=True)) for items in inputs]
        orders = allocate([(a,b,None) for a,b in rows],credits(blocks),seq,seen,actual,virtual,"natural")
        sources = [prepare(a,b) for a,b in rows]
        for root,order in enumerate(orders):
            check(order.ledger[5],"all waves must be payable")
            assignment = roster(root)
            p = [np.clip(a@shared[root],0.,1.) for a in design]
            q = [np.clip(a@w,0.,1.) for a,w in zip(design,local[root],strict=True)]
            recorded[root].append((ids,y,np.concatenate(p),np.concatenate(q)))
            answers = [np.r_[p[i],q[i]].astype("<f8").tobytes() for i in assignment]
            w,event,links,bill = proof(rows,sources,root,order,states[root],seq)
            if prior is not None:
                check(order.ledger==prior[root]["ledger"][seq-1],"old ledger")
                check(event==prior[root]["events"][seq-1],"old objective and guard")
            actual[root],virtual[root] = order.ledger[3:5]
            seen[root] = [len(b) for a,b in rows]
            shared[root] = w
            local[root] = [dual(a,b,w) for a,b in rows]
            models = [np.r_[w,local[root][i]].astype("<f8").tobytes() for i in assignment]
            expected[root].append(Expected(answers,links,models,order.ledger,bill,event["take"]))
    if prior is not None:
        for root,outputs in enumerate(recorded):
            metrics = dict(all=score(outputs),later=score(outputs[1:]))
            check(metrics==prior[root]["methods"]["guard"],"old predictions")
            check(sum((Counter(r.charged) for r in expected[root]),Counter())==prior[root]["cost"],"sum")
    return expected
