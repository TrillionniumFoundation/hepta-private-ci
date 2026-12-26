"""Integer-coded Python oracle. Compare full application frames against prior ledgers."""
from collections import Counter
from dataclasses import replace
from hashlib import sha256

from ..direct_bitstar.protocol import STATE
from ..direct_bitstar.reference import Board,route
from ..direct_cache.codec import SIZE,pack
from ..direct_cache.wire import ABS,DELTA,DOWN,UP
from ..direct_history.wire import ACK
from ..direct_pin.wire import HELD
from ..direct_process.protocol import BILL,NAMES
from ..direct_rotate.schedule import SWITCH
from ..direct_schur.project import INSTALL
from ..direct_shards.wire import frame
from ..direct_shrink.schedule import roster
from ..model import check
from ..transport.frames import HEADER
from .protocol import ARMS


def expected_wave(seq,proposal,original,mode,prior):
    nxt,_,b,v = STATE.unpack(original.declared)
    notice = proposal.final+SWITCH.pack(nxt,b,v)
    links,cost = [],Counter()
    common = proposal.links[0][1][-SIZE:]
    down = pack(common)
    diff = bytes([seq-1])+pack(common,prior) if prior is not None else None
    declared,applied = 0,0
    for i,(upload,direction,reply) in enumerate(proposal.links,1):
        check(direction[-SIZE:]==common,"common")
        if mode!="raw":
            offer = seq>1 and mode in ("held","drop") and not (mode=="drop" and seq in (2,4) and i<=2)
            count = HEADER.unpack_from(upload)[5]
            prefix,vector = upload[HEADER.size:-SIZE],upload[-SIZE:]
            data = bytes([len(prefix)-4])+prefix+pack(vector)
            upload = frame(HELD if offer else ABS[UP],i,count,data,bits=4,seq=seq)
            use = offer and diff is not None and len(diff)<len(down)
            direction = frame(DELTA[DOWN] if use else ABS[DOWN],i,1,diff if use else down,bits=4,seq=seq)
            declared += int(offer)
            applied += int(use)
        messages = [upload,direction,reply,frame(INSTALL,i,1,notice,bits=8,seq=seq),
                    frame(ACK,i,1,bytes([nxt]),seq=seq)]
        lengths = list(map(len,messages))
        links.append(BILL.pack(*lengths,sha256(b"".join(messages)).digest()))
        cost.update(dict(zip(NAMES,lengths,strict=True)))
        if mode=="raw":
            check(links[-1]==original.links[i-1],"raw proof")
    return replace(original,links=links,bill=dict(cost)),declared,applied,common


def compressed(boards,path,original,mode,old=None):
    previous = None
    route_plan,ledger = [],[]
    bill,endpoints = Counter(),Counter()
    balance = 0
    trace = sha256()
    for seq,(expected,entry,board) in enumerate(zip(path,original["ledger"],boards,strict=True),1):
        result,declared,used,previous = expected_wave(seq,board.candidates[expected.root],expected,mode,previous)
        charge = sum(result.bill.values())
        balance += entry[2]-charge
        check(balance>=entry[4]>=0,"budget")
        if mode=="raw":
            check(result.bill==expected.bill and balance==entry[4],"original ledger")
        elif old:
            policy = "absolute" if mode=="absolute" else "held"
            scenario = "before" if mode=="drop" else "normal"
            baseline = old["paths"][scenario][policy]["waves"][seq-1]
            check([result.bill["upload"],declared,used,result.bill["direction"],charge]==
                  [baseline[k] for k in (0,1,4,9,11)],"declaration ledger")
        endpoints[expected.root] += charge
        for owner,packet in zip(roster(expected.root)[1:],result.links,strict=True):
            endpoints[owner] += sum(BILL.unpack(packet)[:5])
        bill.update(result.bill)
        trace.update(b"".join(result.answers+result.models+result.links)+result.declared+bytes([result.take]))
        ledger.append([expected.root,entry[2],entry[3],entry[4],charge,balance,declared,used])
        route_plan.append(result)
    check(sum(endpoints.values())==2*sum(bill.values()),"port costs")
    if mode=="raw":
        check(original["digest"]==trace.hexdigest(),"raw digest")
    record = dict(bill=dict(bill),ledger=ledger,peak=max(endpoints.values()),digest=trace.hexdigest(),
                  original=original["digest"])
    return route_plan,record


def reference_paths(waves,prior=None,bit=None,old=None):
    history = [[] for _ in range(8)]
    boards = [Board(t,v,history,prior,bit) for t,v in enumerate(waves,1)]
    paths = []
    for start in range(8):
        path,record = route(boards,start,"cycle",prior)
        earlier = old[start]["cycle"] if old else None
        if earlier:
            check(earlier["digest"]==record["digest"],"prior base")
        paths.append({m:compressed(boards,path,record,m,earlier) for m,_ in ARMS})
    return paths
