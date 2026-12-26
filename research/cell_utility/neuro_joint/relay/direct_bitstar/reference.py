"""Independent Python bitstream, exact projected terms, objective audit and role sequence."""
from collections import Counter
from dataclasses import dataclass
from hashlib import sha256

import numpy as np

from ..direct_bids.replay import packet,prices
from ..direct_bitpack.codec import TYPE,reference
from ..direct_history.system import score,solution
from ..direct_history.wire import ACK,pack,stats,unpack
from ..direct_lexical.wire import encode as lexical,restore
from ..direct_line.dyadic import prepare
from ..direct_personal.edit import dual
from ..direct_process.protocol import BILL,NAMES
from ..direct_rotate.schedule import SWITCH
from ..direct_schur.exact import P,encode,projected
from ..direct_schur.project import DIRECTION,INSTALL,SCALAR,TERMS,audit,choose,install,replies
from ..direct_shards.wire import COUNT,frame
from ..direct_shrink.metric import IDX,estimate
from ..direct_shrink.schedule import roster
from ..direct_stream.protocol import WAVES,start
from ..model import check
from .protocol import STATE


@dataclass
class Candidate:
    shared: np.ndarray
    local: list
    take: bool
    links: list
    final: bytes
    models: list


@dataclass
class Wave:
    root: int
    answers: list
    models: list
    links: list
    declared: bytes
    take: bool
    bill: dict


def proposal(seq,root,rows,state,vectors,raw,sources,prior):
    order = roster(root)
    baseline = unpack(pack(solution(state,P),8),P,8)
    g = np.sum([vectors[i] for i in order],axis=0)
    lex,_ = estimate(rows[root][0][:,65:],int(state[0]),g,"diagonal")
    direction = lexical(lex,4)
    v = restore(direction,4)
    group = [sources[i] for i in order]
    exact = [projected(item,v) for item in group]
    center,radius,_,_ = replies(exact,seq)
    candidates,decision,bounds,_ = choose(state,baseline,v,center,radius)
    models = {k:install(b,v,a,seq)[0] for k,(b,a) in candidates.items()}
    event = audit(state,group,exact,models,v,decision,bounds)
    if prior is not None:
        check(event==prior[root]["events"][seq-1],"old guard and objective")
    w = models["guard"]
    local = [dual(a,b,w) for a,b in rows]
    outputs = [np.r_[w,q].astype("<f8").tobytes() for q in local]
    bh,alpha = candidates["guard"]
    final = pack(bh,8)+SCALAR.pack(alpha)
    links = []
    for slot,i in enumerate(order[1:],1):
        links.append([frame(TYPE,slot,len(rows[i][1]),raw[i],bits=4,seq=seq),
                      frame(DIRECTION,slot,1,direction,bits=4,seq=seq),
                      frame(TERMS,slot,1,encode(exact[slot]),bits=8,seq=seq)])
    return Candidate(w,local,event["take"],links,final,outputs)


class Board:
    def __init__(self,seq,blocks,history,prior,old):
        self.design = [np.c_[np.ones(len(y)),x] for x,y,_ in blocks]
        self.y,self.ids = (np.concatenate(q) for q in zip(*(b[1:] for b in blocks),strict=True))
        for i,(_,labels,_) in enumerate(blocks):
            history[i].append((self.design[i],labels.astype(float)))
        rows = [tuple(np.concatenate(v) for v in zip(*h,strict=True)) for h in history]
        credits = prices(blocks)[0]
        signals = [packet(a,b) for a,b in rows]
        vectors = [restore(v,4) for v in signals]
        sources = [prepare(a,b) for a,b in rows]
        moments = [stats(a[:,IDX],b) for a,b in rows]
        total = np.sum(moments,axis=0)
        raw = [COUNT.pack(credits[i])+reference(int(z[0]),state=z)[1]+signals[i]
               for i,z in enumerate(moments)]
        lengths = [len(x)+20 for x in raw]
        check(all(x<=c for x,c in zip(lengths,credits,strict=True)),"unsupported opening")
        self.credits,self.bills,self.candidates = [],[],[]
        for owner in range(8):
            peers = [i for i in range(8) if i!=owner]
            amount = sum(credits[i] for i in peers)
            cost = sum(lengths[i]+284 for i in peers)
            if old is not None:
                check([amount,cost,0]==old["waves"][seq-1]["bills"]["prefix"]["python"][owner],
                      "previous bit budget")
            self.credits.append(amount)
            self.bills.append(cost)
            self.candidates.append(proposal(seq,owner,rows,total,vectors,raw,sources,prior))
        self.margins = [x-y for x,y in zip(self.credits,self.bills,strict=True)]


def route(boards,first,mode,prior):
    root,seen = first,set()
    expression = start().astype(float)
    personal = [expression]*8
    expected,observations,margins,ledger = [],[],[],[]
    spent,edges,peak,officer = Counter(),set(),Counter(),Counter()
    balance = virtual = 0
    alternative = None
    signature = sha256()
    for seq,board in enumerate(boards,1):
        if alternative is not None:
            other,prev = alternative
            margins.append([prev,board.margins[root]-board.margins[other]])
        p = [np.clip(x@expression,0.,1.) for x in board.design]
        q = [np.clip(x@w,0.,1.) for x,w in zip(board.design,personal,strict=True)]
        answers = [np.r_[u,v].astype("<f8").tobytes() for u,v in zip(p,q,strict=True)]
        observations.append((board.ids,board.y,np.concatenate(p),np.concatenate(q)))
        seen.add(root)
        choice = root
        if mode!="fixed" and seq<WAVES:
            cyclic = [(root+j)%8 for j in range(1,8) if (root+j)%8 not in seen]
            choice = cyclic[0]
            if mode=="price":
                best = max(board.margins[i] for i in cyclic)
                choice = next(i for i in cyclic if board.margins[i]==best)
                alternative = (cyclic[0],best-board.margins[cyclic[0]])
        model = board.candidates[root]
        balance += board.margins[root]
        conservative = min(board.credits)-max(board.bills)
        virtual += conservative
        check(balance>=virtual>=0,"budget path")
        ledger.append([root,choice,board.credits[root],board.bills[root],balance,virtual,conservative])
        mask = sum(1<<i for i in seen)
        declared = STATE.pack(choice,mask,balance,virtual)
        final = model.final+SWITCH.pack(choice,balance,virtual)
        bill,links = Counter(),[]
        for slot,partial in enumerate(model.links,1):
            frames = partial+[frame(INSTALL,slot,1,final,bits=8,seq=seq),
                              frame(ACK,slot,1,bytes([choice]),seq=seq)]
            lengths = list(map(len,frames))
            links.append(BILL.pack(*lengths,sha256(b"".join(frames)).digest()))
            bill.update(dict(zip(NAMES,lengths,strict=True)))
            peer = roster(root)[slot]
            edges.add(tuple(sorted((root,peer))))
            peak[peer] += sum(lengths)
        check(sum(bill.values())==board.bills[root],"reference charge")
        officer[root] += board.bills[root]
        peak[root] += board.bills[root]
        spent.update(bill)
        signature.update(b"".join(answers+model.models+links)+declared+bytes([model.take]))
        expected.append(Wave(root,answers,model.models,links,declared,model.take,dict(bill)))
        expression,personal = model.shared,model.local
        root = choice
    metrics = dict(all=score(observations),later=score(observations[1:]))
    if prior is not None and mode=="fixed":
        check(metrics==prior[first]["methods"]["guard"],"fixed-root scores")
    check(2*sum(spent.values())==sum(peak.values()),"both endpoints")
    record = dict(metrics,ledger=ledger,margins=margins,pairs=len(edges),incident=max(peak.values()),
                  officer=max(officer.values()),bill=dict(spent),digest=signature.hexdigest())
    return expected,record


def reference_paths(waves,prior=None,old=None):
    history = [[] for _ in range(8)]
    boards = [Board(seq,blocks,history,prior,old) for seq,blocks in enumerate(waves,1)]
    return [{m:route(boards,first,m,prior) for m in ("fixed","cycle","price")} for first in range(8)]
