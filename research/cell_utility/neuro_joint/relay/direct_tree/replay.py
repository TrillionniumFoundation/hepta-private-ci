"""Fixed-root whole-prefix reconstruction and independent first-miss accounting."""
from time import perf_counter_ns

import numpy as np

from ..direct_bids.replay import packet,prices
from ..direct_history.system import solution
from ..direct_history.wire import pack,stats,unpack
from ..direct_lexical.wire import encode as lexical,restore
from ..direct_line.dyadic import prepare
from ..direct_schur.exact import P,aggregate,encode,projected
from ..direct_schur.project import SCALAR,audit,choose,install,replies
from ..direct_shrink.metric import IDX,estimate
from ..direct_shrink.schedule import roster
from ..model import check
from .codec import owner,read_owner
from .network import MODES,RANDOM,RULES,STAGES,amounts,initial,transmit


ARMS = {"star":("star","bundle",True),"plain":("star","bundle",False)}
ARMS.update({m+"_"+s:(m,s,True) for m in MODES for s in RULES})
ARMS.update({m+"_plain":(m,"both",False) for m in ("sorted",*RANDOM)})


class Prefix:
    def __init__(self,seq,blocks,history):
        self.seq = seq
        for i,(x,y,_) in enumerate(blocks):
            history[i].append((np.c_[np.ones(len(y)),x],y.astype(float)))
        self.rows = [tuple(np.concatenate(v) for v in zip(*h,strict=True)) for h in history]
        credits,_ = prices(blocks)
        signals = [packet(a,b) for a,b in self.rows]
        self.vectors = [restore(g,4) for g in signals]
        self.sources = [prepare(a,b) for a,b in self.rows]
        history = [stats(a[:,IDX],b) for a,b in self.rows]
        self.state = np.sum(history,axis=0)
        self.owners = [owner(z,c,g) for z,c,g in zip(history,credits,signals,strict=True)]
        self.inputs = [read_owner(*item) for item in self.owners]
        self.units = aggregate([x.lexical for x in self.inputs])
        check(all(np.array_equal(v.state,x) for v,x in zip(self.inputs,history,strict=True)),"history")


class Board:
    def __init__(self,prefix,root,prior,old):
        self.seq,self.root = prefix.seq,root
        self.owners,self.state,self.units = prefix.owners,prefix.state,prefix.units
        self.local = prefix.inputs[root]
        order = roster(root)
        self.peers = order[1:]
        self.terms = [prefix.inputs[i].prices[0] for i in self.peers]
        self.credit = sum(c for c,_ in self.terms)
        self.upload = sum(u for _,u in self.terms)
        check(all(c>=u for c,u in self.terms),"old full upload eligibility")
        if old is not None:
            baseline = old["waves"][self.seq-1]
            check(baseline["bills"]["prefix"]["python"][root]==[self.credit,self.upload+7*284,0]
                  and [pair[1] for pair in self.terms]==
                      [baseline["frames"]["prefix"][i][2][0] for i in self.peers],"old bill")
        self.vector_sum = np.sum([prefix.vectors[i] for i in order],axis=0)
        base = unpack(pack(solution(self.state,P),8),P,8)
        lex,_ = estimate(prefix.rows[root][0][:,65:],int(self.state[0]),self.vector_sum,"diagonal")
        self.direction = lexical(lex,4)
        v = restore(self.direction,4)
        group = [prefix.sources[i] for i in order]
        exact = [projected(item,v) for item in group]
        self.exact = exact[0]
        self.replies = {i:encode(x) for i,x in zip(self.peers,exact[1:],strict=True)}
        c,r,_,_ = replies(exact,self.seq)
        self.target = (c,r)
        models,decision,bounds,_ = choose(self.state,base,v,c,r)
        params = {k:install(b,v,a,self.seq)[0] for k,(b,a) in models.items()}
        event = audit(self.state,group,exact,params,v,decision,bounds)
        if prior is not None:
            check(event==prior[root]["events"][self.seq-1],"same guard and objective")
        beta,alpha = models["guard"]
        self.final = pack(beta,8)+SCALAR.pack(alpha)


def first_miss(credit,amounts):
    current,low = 0,None
    for seq,(c,fee) in enumerate(zip(credit,amounts,strict=True),1):
        current += c-fee
        low = current if low is None else min(low,current)
        if current<0:
            return [seq,current]
    return [0,low]


def replay(boards):
    root = boards[0].root
    credits = [b.credit for b in boards]
    output,clocks = {},{}
    for arm,(mode,scheme,notify) in ARMS.items():
        start = perf_counter_ns()
        order = initial(root,mode)
        waves,fees = [],[]
        for board in boards:
            record,order = transmit(board,mode,scheme,order,notify)
            totals = amounts(record["edges"],root)
            if mode=="star":
                check(totals["bill"]==board.upload+7*(275+3*notify),"star price")
            waves.append(record)
            fees.append(totals["bill"])
        output[arm] = dict(waves=waves,stop=first_miss(credits,fees))
        clocks[arm] = perf_counter_ns()-start
    return dict(credits=credits,routes=output),clocks


def panel(waves,prior=None,old=None):
    history = [[] for _ in range(8)]
    start = perf_counter_ns()
    prefixes = [Prefix(j,blocks,history) for j,blocks in enumerate(waves,1)]
    prepared = perf_counter_ns()
    logs,times = [],[]
    audited = 0
    for root in range(8):
        begin = perf_counter_ns()
        boards = [Board(p,root,prior,old) for p in prefixes]
        audited += perf_counter_ns()-begin
        record,elapsed = replay(boards)
        logs.append(record)
        times.append(elapsed)
    return logs,dict(preparation=prepared-start,audit=audited,roots=times)
