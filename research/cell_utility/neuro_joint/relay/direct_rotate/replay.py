"""Causal role rotation. Predicted arrays and profiles stay in memory only."""
from collections import Counter
from time import perf_counter_ns

import numpy as np

from ..direct_bids.bids import FIXED,RESPONSE
from ..direct_history.system import score
from ..direct_hybrid.protocol import SURCHARGE
from ..direct_personal.edit import dual
from ..direct_shrink.schedule import roster
from ..direct_stream.protocol import WAVES,start
from ..model import check
from .prefix import Prefix
from .schedule import REGIMES,RULES,SWITCH,decision,install,next_root,shuffle


FIELDS = ("root","next","credit","common","need","ceiling","paid","charge","balance","virtual","draw",
          "deficit","take","short","pending","suffix")


def predict(design,own,model):
    edited = perf_counter_ns()
    p = np.concatenate([np.clip(a@model,0.,1.) for a in design])
    q = np.concatenate([np.clip(a@w,0.,1.) for a,w in zip(design,own,strict=True)])
    return p,q,dict(predict=perf_counter_ns()-edited)


class Path:
    def __init__(self,root,mode,regime):
        self.root,self.mode,self.regime = root,mode,regime
        self.permutation = shuffle(root,mode)
        self.notice = mode in RULES
        self.model,self.key = start().astype(float),None
        self.balance,self.virtual = 0,0
        self.local = [self.model]*8
        self.visited,self.closed = 0,False
        self.history,self.ledger = [],[]
        self.edges,self.active = set(),set()
        self.officer,self.incident = [0]*8,[0]*8
        self.next_check = None
        self.margins = []
        self.rows = 0
        self.clock = Counter()

    def predict(self,design,cache):
        if self.key not in cache:
            cache[self.key] = predict(design,self.local,self.model)
        p,q,cost = cache[self.key]
        self.clock.update(cost)
        self.history.append((p,q))

    def edit(self,board,key,model):
        if key not in board.edits:
            start_edit = perf_counter_ns()
            own = [dual(a,b,model) for a,b in board.rows]
            check(all(np.isfinite(v).all() for v in own),"local edits")
            board.edits[key] = own,perf_counter_ns()-start_edit
        self.local,duration = board.edits[key]
        self.clock.update(edit=duration)

    def use(self,board):
        root,seq = self.root,board.seq
        req = board.requests[root]
        if self.next_check is not None:
            a,b,prior = self.next_check
            check(a==root,"committed role")
            self.margins.append([prior,board.prices[a]-board.prices[b]])
            self.next_check = None
        if self.closed:
            self.edit(board,self.key,self.model)
            return dict.fromkeys(FIELDS,0)|dict(balance=self.balance,virtual=self.virtual,next=root)
        self.clock.update(credit=board.clock["credit"],own_credit=board.owner_credit[root],
                          lexical=board.clock["lexical"],history_opening=req.duration,
                          own_summary=board.own_time[root])
        t = perf_counter_ns()
        record = decision(self.balance,self.virtual,root,board.profiles,self.regime,self.notice)
        decided = perf_counter_ns()
        initial = board.exchange(root,record)
        granted = perf_counter_ns()
        self.clock.update(admit=decided-t,grant_verify=granted-decided)
        target = root
        if record["take"]:
            result = board.results[root]
            self.clock.update(result.timing)
            before = perf_counter_ns()
            mask = self.visited|1<<root
            if seq<WAVES:
                target = next_root(self.mode,root,mask,board.prices,board.geometry,self.permutation)
                if self.mode in ("price","costly"):
                    alt = next_root("cycle",root,mask,board.prices,board.geometry,())
                    self.next_check = (target,alt,board.prices[target]-board.prices[alt])
            elapsed = perf_counter_ns()
            if self.mode in ("near","far") and seq<WAVES:
                self.clock.update(geometry=board.clock["geometry"])
            self.edit(board,(seq,root),result.model)
            install_time = perf_counter_ns()
            end = install(seq,result.final,result.vector,result.model,target,record,self.notice)
            self.clock.update(policy=elapsed-before,installation=perf_counter_ns()-install_time)
            check(record["paid"]==initial+FIXED["direction"]+FIXED["reply"]+end,"active bill")
            self.visited,self.root = mask,target
            self.model,self.key = result.model,(seq,root)
            self.rows = 0
        else:
            self.edit(board,self.key,self.model)
            check(initial==record["paid"],"refusal")
        self.officer[root] += record["paid"]
        self.incident[root] += record["paid"]
        for i,bid in zip(roster(root)[1:],req.bids,strict=True):
            edge = tuple(sorted((i,root)))
            self.edges.add(edge)
            if record["take"]:
                self.active.add(edge)
                amount = (bid.requested+SURCHARGE*int(bid.later)+sum(FIXED.values())//7+
                          SWITCH.size*int(self.notice))
            else:
                amount = bid.opening+RESPONSE
            self.incident[i] += amount
        check(sum(self.incident)==2*sum(self.officer),"two endpoints")
        return dict(record,next=target,short=req.profile.short)

    def update(self,ids,y,board,baseline):
        answer = self.history[-1]
        self.history[-1] = (ids,y,*answer)
        self.rows += len(y)
        root = self.root
        if self.mode=="incremental":
            record = baseline["ledger"][board.seq-1]
            check(record["take"],"active old path")
            self.key = board.seq,root
            self.model = board.results[root].model
            self.edit(board,self.key,self.model)
            return
        r = self.use(board)
        r.update(root=root,pending=self.rows,suffix=self.closed)
        self.ledger.append([int(r[k]) for k in FIELDS])
        self.balance,self.virtual = r["balance"],r["virtual"]
        self.closed |= r["deficit"]>0

    def finish(self):
        data = dict(all=score(self.history),later=score(self.history[1:]))
        if self.mode!="incremental":
            data.update(ledger=self.ledger,roots=self.visited.bit_count(),edges=len(self.edges),
                        active=len(self.active),peak=max(self.officer),endpoint=max(self.incident))
            if self.margins:
                data.update(margins=self.margins)
        return data


def panel(waves,old,baseline):
    groups = {reg:{k:[Path(i,k,reg) for i in range(8)] for k in
                   (("incremental","plain",*RULES) if reg=="natural" else RULES)} for reg in REGIMES}
    paths = [case for g in groups.values() for cases in g.values() for case in cases]
    prefix = [[] for _ in range(8)]
    rows,clocks = [],[]
    for seq,blocks in enumerate(waves,1):
        design = [np.c_[np.ones(len(x)),x] for x,_,_ in blocks]
        cached = {}
        for case in paths:
            case.predict(design,cached)
        y,ids = (np.concatenate(q) for q in zip(*(item[1:] for item in blocks),strict=True))
        for i,(_,labels,_) in enumerate(blocks):
            prefix[i].append((design[i],labels.astype(float)))
        rows = [tuple(np.concatenate(v) for v in zip(*h,strict=True)) for h in prefix]
        board = Prefix(seq,blocks,rows,old)
        clocks.append(dict(board.clock,distinct_predictions=len(cached)))
        for case in paths:
            case.update(ids,y,board,baseline[case.root])
    output,clktime = {},{}
    for reg,g in groups.items():
        output[reg] = {k:[a.finish() for a in group] for k,group in g.items()}
        clktime[reg] = {k:[dict(a.clock) for a in group] for k,group in g.items() if k!="incremental"}
    for i,case in enumerate(output["natural"]["incremental"]):
        if old is not None:
            check(case==old[i]["methods"]["guard"],"old trajectory")
    return output,dict(paths=clktime,shared=clocks)
