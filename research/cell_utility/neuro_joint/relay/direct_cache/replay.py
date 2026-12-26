"""Normalize the recovered packets to the original record before applying the old update."""
from collections import defaultdict
from hashlib import sha256

from ..direct_bitstar.protocol import STATE,SWITCH
from ..direct_bitstar.reference import Board,route
from ..direct_history.wire import ACK
from ..direct_moments.replay import delta,tick
from ..direct_process.protocol import BILL
from ..direct_schur.project import INSTALL
from ..direct_shards.wire import body,frame
from ..direct_shrink.schedule import roster
from ..direct_tree.replay import first_miss
from ..model import check
from .wire import DOWN,LOSSES,POLICIES,UP,Prior,Record,exchange,live,source


MODES = ("fixed","cycle","price")
FIELDS = ("initial","eligible","used_delta","misses","request","response","longest","peak_link","all_bytes")
STAGES = ("upload","direction")


def acknowledge(packet,slot,seq,successor):
    raw = body(packet,ACK,slot,1,seq=seq)
    check(raw==bytes([successor]),"missing role acknowledgment")


def audit(seq,installed,expected,recovered,third):
    successor,mask,b,v = STATE.unpack(expected.declared)
    check(0<=successor<8 and 0<=v<=b and mask>>expected.root&1,"state")
    nominal = installed+SWITCH.pack(successor,b,v)
    for i,(items,proof,reply) in enumerate(zip(recovered,expected.links,third,strict=True),1):
        put = frame(INSTALL,i,1,nominal,bits=8,seq=seq)
        check(body(put,INSTALL,i,1,bits=8,seq=seq)==nominal,"model")
        ack = frame(ACK,i,1,bytes([successor]),seq=seq)
        acknowledge(ack,i,seq,successor)
        normalized = [*items,reply,put,ack]
        check(BILL.pack(*map(len,normalized),sha256(b"".join(normalized)).digest())==proof,"oracle")
    return 7*(len(put)+len(ack))+sum(map(len,third))


def segment(direction,items,root,order,seq,prior,loss,policy,history):
    records = []
    recovered = []
    new = {}
    eligible = 0
    for slot,item in enumerate(items,1):
        sender,receiver = (order[slot],root) if direction==UP else (root,order[slot])
        earlier = prior.get((sender,receiver) if direction==UP else None)
        tx = earlier if policy not in ("absolute","raw") else None
        eligible += int(live(tx,seq))
        stale = loss=="loss" and seq in (2,4) and (direction==UP or slot<=2)
        rx = None if stale else tx
        record = history[(direction,sender,receiver)]
        normalized,values = exchange(item,policy,tx,rx,record)
        recovered.append(normalized)
        records.append(values)
        if policy not in ("absolute","raw"):
            new[(sender,receiver) if direction==UP else None] = Prior(seq,item.current)
    sizes,attempts,requests,answers = map(list,zip(*records,strict=True))
    total = sum(sizes)+sum(requests)+sum(answers)
    stats = [sum(sizes),eligible,sum(attempts),sum(x>0 for x in requests),sum(requests),
             sum(answers),max(sizes+requests+answers),max(a+c+d for a,b,c,d in records),total]
    return recovered,stats,new


def replay(material,ledger,loss,policy):
    cache = {}
    history = defaultdict(Record)
    fees,waves,clock = [],[],[]
    for seq,(route_info,expected) in enumerate(zip(material,ledger,strict=True),1):
        root = expected.root
        order = roster(root)
        instructions,reply,installed = route_info
        start = tick()
        up,a,new = segment(UP,instructions[0],root,order,seq,cache,loss,policy,history)
        uploaded = tick()
        down,b,next_common = segment(DOWN,instructions[1],root,order,seq,cache,loss,policy,history)
        done = tick()
        fixed = audit(seq,installed,expected,zip(up,down,strict=True),reply)
        charge = a[-1]+b[-1]+fixed
        check(fixed==7*120 and all(x==y.original() for x,y in zip(up+down,instructions[0]+instructions[1],strict=True)),
              "unchanged packets")
        if policy=="raw":
            check(charge==sum(expected.bill.values()),"old bill")
        if loss=="normal":
            check(not a[3] and not b[3] and charge<=sum(expected.bill.values()),"healthy")
        cache = {**new,**next_common}
        fees.append(charge)
        waves.append([a,b])
        clock.append([delta(start,uploaded),delta(uploaded,done),delta(done,tick())])
    return waves,fees,clock


def panel(waves,prior=None,bit=None,old=None):
    history = [[] for _ in range(8)]
    start = tick()
    boards = [Board(t,w,history,prior,bit) for t,w in enumerate(waves,1)]
    prepared = tick()
    cases,clocks = [],[]
    for first in range(8):
        result,times = {},{}
        for mode in MODES:
            expected,record = route(boards,first,mode,prior)
            if old is not None:
                original = old[first][mode]
                check(all(original[k]==v for k,v in record.items()),"bitstar reference")
            material = []
            for seq,(board,entry) in enumerate(zip(boards,expected,strict=True),1):
                proposal = board.candidates[entry.root]
                instructions = [[source(link[d],d,i,seq) for i,link in enumerate(proposal.links,1)]
                                for d in (UP,DOWN)]
                material.append((instructions,[link[2] for link in proposal.links],proposal.final))
            credits = [row[2] for row in record["ledger"]]
            paths,durations = {},{}
            for loss in LOSSES:
                paths[loss],durations[loss] = {},{}
                for policy in POLICIES:
                    data,fees,elapsed = replay(material,expected,loss,policy)
                    paths[loss][policy] = dict(waves=data,fees=fees,stop=first_miss(credits,fees))
                    durations[loss][policy] = elapsed
            result[mode] = dict(paths=paths,digest=record["digest"])
            times[mode] = durations
        cases.append(result)
        clocks.append(times)
    return cases,dict(preparation=delta(start,prepared),roots=clocks)
