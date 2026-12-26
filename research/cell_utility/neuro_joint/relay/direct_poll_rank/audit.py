"""Replay a mass-first trace. Reopen each query in isolation only."""
from collections import Counter
from datetime import timedelta
from fractions import Fraction as F
from prefix import root
from ..direct_repeated.study import IDS,check,bit
from ..direct_queue.replay import usec
from ..direct_poll_game.game import Game
from ..direct_tick_skip.code import encode,decode,POLL,REPORT,PLAIN
from ..direct_tick_fold.codec import pack,unpack
from .rank import Audit


def stress(inputs,gaps,ready,levels):
    recorded = Audit(inputs,gaps,ready)
    complete = Audit(inputs,gaps,[v[2:] for v in inputs])
    fixed,na = recorded.solve()
    full,nb = complete.solve()
    check(full[0]==complete.exact and full[0][1]<=complete.universal_cap,"formula")
    facts = recorded.observed(levels)
    check(all(x<=y for row,limit in zip(facts,fixed[1:],strict=True)
              for x,y in zip(row,limit,strict=True)),"real incident")
    return facts,fixed,full,na,nb,complete.universal_cap


def totals(rows):
    out = {}
    for mode,legs in (("observed",("mass","upper")),("recorded",("optimal","mass","upper")),
                      ("ready",("optimal","mass","upper"))):
        index = ("observed","recorded","ready").index(mode)
        cfg = out[mode] = {}
        for j,leg in enumerate(legs):
            fees = [r[index][j] for r in rows]
            cfg[leg] = dict(positive=sum(p>0 for p,b in fees),paying=sum(b>0 for p,b in fees),
                            peak_polls=max((p for p,b in fees),default=0),
                            peak_bytes=max((b for p,b in fees),default=0),
                            sum_polls=sum(p for p,b in fees),sum_bytes=sum(b for p,b in fees))
    out.update(active=len(rows),worlds=[sum(r[k] for r in rows) for k in (3,4)],
               unrestricted_byte_ceiling=sum(r[5] for r in rows),digest=root(rows))
    return out


def audit(tasks,dates,prior,anchor,keyed,lag,reference,summary):
    pending = [[],[],[]]
    previous = [-1]*3
    history,steps,arrivals,rows = [],[],[],[]
    known = {}
    left = 5
    calls,charge = 0,0
    counts = Counter()

    def due(i,j):
        if lag is None:
            return []
        return [(pos,bit(tasks[history[s][0]][i][history[s][1]]))
                for pos,s in enumerate(pending[i]) if j==len(dates)
                or dates[s][4][i]+timedelta(seconds=lag)<=dates[j][0]]

    def accept(i,j):
        frame = pack(len(pending[i]),due(i,j),True)
        for k,z in reversed(unpack(len(pending[i]),frame,True)):
            s = pending[i].pop(k)
            check(s not in known,"only once")
            known[s] = z
            arrivals.append((j,s,z))
        return len(frame)

    def send(i,j,kind):
        raw = encode(previous[i],j,kind)
        check(decode(previous[i],raw)==(j,kind),"dispatch")
        previous[i] = j
        return len(raw)

    for j,(now,key,trial,start,end) in enumerate(dates):
        def weight(s):
            return 1+int(keyed and history[s][0]==key)
        inputs = []
        for i in IDS:
            seen = [k for k in known if history[k][2]==i]
            p = prior[i]+sum(known[k]*weight(k) for k in seen)
            m = 1+sum(weight(k) for k in seen)
            d = sum(weight(k)==2 for k in pending[i])
            inputs.append((p,m,len(pending[i])-d,d))
        gaps = [j-prev for prev in previous]
        game = Game(inputs,previous,j,"mass",None if left else anchor)
        initial,quota = game.begin()
        chosen = initial
        alive,best = game.pending,game.initial
        # The following audit is outside the router. It never supplies a decision.
        frozen = None
        if initial[2] is not None:
            ready,levels = [],[]
            for i,(p,m,s,d) in enumerate(inputs):
                replies = [(weight(pending[i][pos]),z) for pos,z in due(i,j)]
                ready.append(tuple(sum(w==k for w,z in replies) for k in (1,2)))
                levels.append((F(p+sum(w*z for w,z in replies),m+sum(w for w,z in replies)),-i))
            if len(game.pending)>1:
                counts["multi_peer"] += 1
            frozen = stress(inputs,gaps,ready,levels)
            rows.append(frozen)
            probe = Audit(inputs,gaps,ready)
            witness = probe.ordered(levels,probe.mass)
        mask = fee = 0
        while chosen[2] is not None:
            i = chosen[2]
            mask |= 1<<i
            fee += send(i,j,POLL)+accept(i,j)
            seen = [k for k in known if history[k][2]==i]
            u = prior[i]+sum(known[k]*weight(k) for k in seen)
            v = 1+sum(weight(k) for k in seen)
            alive = tuple(k for k in alive if k!=i)
            best = max(best,(u/v,-i))
            quota -= 1
            chosen = game.solve(alive,best,quota)
            check(chosen is not None,"available query")
        i = chosen[3]
        left -= int(i!=anchor)
        check(left>=0,"cap")
        fee += send(i,j,REPORT if left else PLAIN)
        if left:
            pending[i].append(j)
        count = mask.bit_count()
        if frozen is not None:
            check(witness==(mask,(count,fee)) and i==-max(levels)[1],"audit replay")
        else:
            counts["inactive"] += 1
        history.append((key,trial,i,usec(start[i]-now),usec(end[i]-start[i])))
        steps.append((*initial[:2],fee,count))
        calls += count
        charge += fee
    tail = sum(1+accept(i,len(dates)) for i in IDS if pending[i])
    check(reference==dict(actions=root(history),delivery=root(arrivals),steps=root(steps)),"frozen trace")
    check((calls,charge+tail+33,tail)==tuple(summary[k] for k in ("polls","wire","drain")),"fees")
    return dict(totals(rows),inactive=counts["inactive"],multi_peer=counts["multi_peer"])
