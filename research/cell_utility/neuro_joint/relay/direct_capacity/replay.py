"""Observation construction is outside, and richer than, the isolated causal policy."""
from collections import Counter
from dataclasses import dataclass
from itertools import product

from ..direct_moments.replay import delta,tick
from ..direct_schur.project import INSTALL
from ..direct_history.wire import ACK
from ..direct_shards.wire import body,frame
from ..direct_tree import codec
from ..direct_tree.network import NOTICE
from ..direct_tree.replay import Board,Prefix,first_miss
from ..model import check
from .policy import (CAPACITIES,CLOCKED,DELAYS,GROUPS,REPEATS,STAR,STAR_TOKEN,TREE,TREE_TOKEN,
                     Star,Tree,choose,recompress,star_cost,tree_cost)


LAYOUTS = ("star","sorted_both","plain","sorted_plain")
SCENARIOS = tuple(product(CAPACITIES,DELAYS))


@dataclass
class Event:
    views: tuple
    bills: list
    edges: list
    base: dict
    model: bytes


def tree_view(star):
    """Use only the three grouped arrivals to form the next policy input."""
    lengths = [None]*7
    requests,replies = [],[]
    for group in GROUPS:
        n = len(group)
        owners = [star.local[i] for i in group]
        members = codec.pool([codec.read_owner(*x) for x in owners])
        merged,bundle = codec.combine(members),codec.bundle(owners)
        kind,item = ((codec.SUM,merged) if len(merged)<len(bundle) else (codec.BUNDLE,bundle))
        arrivals = codec.receive_group(kind,item,n)
        for i,(_,u) in zip(group,arrivals.prices,strict=True):
            lengths[i] = u
        requests.append(20+len(item))
        codes = [star.replies[i] for i in group]
        merged,bundle = codec.reply(codes),b"".join(codes)
        kind,item = ((codec.MERGED,merged) if len(merged)<len(bundle) else (codec.TERMS,bundle))
        codec.receive_reply(kind,item,n)
        replies.append(20+len(item))
    return Tree(tuple(lengths),tuple(requests),tuple(replies))


def level_cost(k,edges):
    total = 0
    for level in edges:
        for stage in range(5):
            rates = Counter()
            largest = 0
            for a,b,*values in level:
                v = values[stage]
                rates[a] += v
                rates[b] += v
                largest = max(largest,v)
            total += max(k*largest,max(rates.values()))
    return total


def event(board,old):
    star = Star(tuple(board.owners[i] for i in board.peers),tuple(board.replies[i] for i in board.peers))
    tree = tree_view(star)
    check(tree.leaves==star.lengths() and (tree.upload,tree.projection)==recompress(star),"root observations")
    edges,bills = [],[]
    for key in LAYOUTS:
        prices = old["routes"][key]["waves"][board.seq-1]["edges"]
        top = [edge for edge in prices if edge[0]==board.root]
        leaf = [edge for edge in prices if edge[0]!=board.root]
        edges.append([top,leaf] if leaf else [top])
        bills.append(sum(sum(e[2:]) for e in prices))
    base = {k:[level_cost(k,layers) for layers in edges] for k in CAPACITIES}
    for k,(s,t,a,b) in base.items():
        check(star_cost(tree.leaves,k,0)==s and tree_cost(tree.leaves,(tree.upload,tree.projection),k,0)==t,
              "level costs")
        check(s-a==3*max(k,7) and t-b==3*(max(k,2)+max(k,3)),"notice load")
    check(bills[0]-bills[2]==bills[1]-bills[3]==21,"receipt switch cost")
    return Event((star,tree),bills,edges,base,board.final)


def check_transition(ev,selected,next_mode,seq):
    token = NOTICE.pack((STAR_TOKEN,TREE_TOKEN)[next_mode])
    model = ev.model+token
    sent = echoed = 0
    active = ev.edges[selected]
    for stage,op,bits,raw in ((3,INSTALL,8,model),(4,ACK,0,token)):
        for level in (active if stage==3 else reversed(active)):
            for a,b,*sizes in level:
                msg = frame(op,b+1,1,raw,bits=bits,seq=seq)
                arrived = body(msg,op,b+1,1,bits=bits,seq=seq)
                check(arrived==raw and len(msg)==sizes[stage],"transition charge")
                check(NOTICE.unpack(arrived[-2:])==((STAR_TOKEN,TREE_TOKEN)[next_mode],),"role word")
                sent += len(msg) if stage==3 else 0
                echoed += len(msg) if stage==4 else 0
    check((sent,echoed)==(315,154),"all receipts")


def timed(view,k,b,seq,root):
    timings = {"eager":[],"lazy":[]}
    selected = {}
    for t in range(REPEATS+1):
        methods = ("eager","lazy")
        for mode in methods if (seq+root+t)%2 else methods[::-1]:
            start = tick()
            result = choose(view,k,b,mode=="lazy")
            cost = delta(start,tick())
            check(selected.setdefault(mode,result)==result,"repeat decision")
            if t:
                timings[mode].append(cost)
    check(selected["eager"][0]==selected["lazy"][0],"shortcut")
    return selected["lazy"],timings


def schedule(events,credits,k,b,root):
    active = STAR
    timing,actions,branches,fees = [],[],[],[]
    differences,costs = [],[]
    for t,ev in enumerate(events,1):
        actions.append(active)
        successor = active
        if t<4:
            view = ev.views[active]
            if (k,b) in CLOCKED:
                (successor,branch),sample = timed(view,k,b,t,root)
                timing.append(sample)
            else:
                successor,branch = choose(view,k,b,True)
                check(successor==choose(view,k,b,False)[0],"choice")
            branches.append(branch)
        # Pricing and oracle calculations start only after the observation-based decision.
        check_transition(ev,active,successor,t)
        row = [a+k*b*d for a,d in zip(ev.base[k],(5,10,5,10),strict=True)]
        check(t==4 or successor==int(row[TREE]<row[STAR]),"active-only oracle check")
        costs.append(row)
        fees.append(ev.bills[active])
        differences.append(row[TREE]-row[STAR])
        active = successor
    loss = [row[a] for row,a in zip(costs,actions,strict=True)]
    oracle = [min(row[:2]) for row in costs]
    bound = loss[0]-oracle[0]+sum(abs(r-l) for l,r in zip(differences[:-1],differences[1:],strict=True))
    check(0<=sum(loss)-sum(oracle)<=bound,"variation bound")
    mask = sum(v<<i for i,v in enumerate(actions))
    return dict(mask=mask,branches=branches,cost=sum(loss),oracle=sum(oracle),bound=bound,
                fixed=list(map(sum,zip(*costs,strict=True))),fees=sum(fees),stop=first_miss(credits,fees)),timing


def panel(waves,prior,reference,baseline):
    history = [[] for _ in range(8)]
    start = tick()
    prefixes = [Prefix(t,blocks,history) for t,blocks in enumerate(waves,1)]
    prep = tick()
    cases,times,views,boards = [],[],[],[]
    for root in range(8):
        begin = tick()
        public = [Board(p,root,reference,baseline) for p in prefixes]
        ready = tick()
        events = [event(v,prior[root]) for v in public]
        now = tick()
        boards.append(delta(begin,ready))
        views.append(delta(ready,now))
        cells,clock = [],{}
        credits = [v.credit for v in public]
        check(credits==prior[root]["credits"],"prior credit")
        for k,b in SCENARIOS:
            cell,elapsed = schedule(events,credits,k,b,root)
            cells.append(cell)
            if elapsed:
                clock[f"{k}_{b}"] = elapsed
        cases.append(dict(cells=cells,thresholds=[[e.base[k][0]-e.base[k][1] for e in events]
                                                 for k in CAPACITIES]))
        times.append(clock)
    return cases,dict(prep=delta(start,prep),boards=boards,views=views,roots=times)
