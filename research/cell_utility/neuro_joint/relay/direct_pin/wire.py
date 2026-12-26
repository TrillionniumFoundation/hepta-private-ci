"""A current receiver can reserve one already delivered base before the root chooses."""
from dataclasses import dataclass,field

from ..direct_cache.codec import pack
from ..direct_cache.wire import (ABS,DELTA,DOWN,RAW,UP,live,receive,repair,request,respond)
from ..direct_shards.wire import body,frame
from ..model import check
from ..transport.frames import HEADER


HELD,VERSION = 119,120
POLICIES = ("absolute","optimistic","wide","held","version")
LOSSES = ("normal","before","root","after")


def opening(item,policy,local):
    check(item.direction==UP and policy in POLICIES,"upload choice")
    hold = live(local,item.seq)
    op = HELD if hold and policy=="held" else ABS[UP]
    raw = bytes([len(item.prefix)-4])+item.prefix+pack(item.current)
    if policy=="version":
        op = VERSION
        raw = bytes([item.seq-1 if hold else 0])+raw
    return item.wrap(op,raw)


def accept(blob,slot,seq,policy):
    check(policy in POLICIES and len(blob)>HEADER.size,"opening")
    _,_,_,op,_,n,_ = HEADER.unpack_from(blob)
    data = body(blob,op,slot,n,bits=4,seq=seq)
    if policy=="version":
        check(op==VERSION and len(data)>1 and data[0] in (0,seq-1),"version")
        held,data = data[0]>0,data[1:]
    else:
        held = op==HELD
        check(op==ABS[UP] or (policy=="held" and held and seq>1),"presence opcode")
    check(len(data)>0,"summary")
    canonical = frame(ABS[UP],slot,n,data,bits=4,seq=seq)
    n,prefix,lex = receive(canonical,UP,slot,seq,None)
    return frame(RAW[UP],slot,n,prefix+lex,bits=4,seq=seq),held


def directions(items,policy,local,declarations):
    # No access to recipients' copies or injected events.
    check(policy in POLICIES and len(items)==len(declarations)==7,"broadcast")
    current,seq = items[0].current,items[0].seq
    check(all(i.current==current and i.seq==seq and i.direction==DOWN for i in items),"shared")
    absolute = pack(current)
    usable = declarations if policy in ("version","held") else [policy!="absolute"]*7
    diff = None
    if any(usable) and live(local,seq):
        diff = bytes([seq-1])+pack(current,local.raw)
    threshold = 24 if policy=="wide" else 1
    shorter = diff is not None and len(absolute)-len(diff)>=threshold
    outgoing = []
    for item,possible in zip(items,usable,strict=True):
        use = possible and shorter
        op,data = (DELTA[DOWN],diff) if use else (ABS[DOWN],absolute)
        outgoing.append(item.compressed(op,data))
    return outgoing,absolute,diff is not None


@dataclass
class Meter:
    primary: list = field(default_factory=list)
    attempted: int = 0
    request: list = field(default_factory=list)
    response: list = field(default_factory=list)

    def total(self):
        return sum(self.primary)+sum(self.request)+sum(self.response)


def deliver(items,outgoing,absolute,local,meter,*,reply=respond):
    check(len(items)==len(outgoing)==len(local)==7,"targets")
    meter.primary = list(map(len,outgoing))
    meter.attempted = sum(HEADER.unpack_from(x)[3]==DELTA[DOWN] for x in outgoing)
    restored = []
    for item,blob,base in zip(items,outgoing,local,strict=True):
        i,t = item.slot,item.seq
        _,_,raw = receive(blob,DOWN,i,t,base)
        if raw is None:
            q = request(i,t)
            meter.request.append(len(q))
            answer = reply(item,absolute,q)
            meter.response.append(len(answer))
            raw = repair(i,t,answer)
        restored.append(frame(RAW[DOWN],i,1,raw,bits=4,seq=t))
    return restored
