"""Choose only from acknowledged history. The old root knows the current complete bids."""
from dataclasses import dataclass
from struct import Struct

import numpy as np

from ..direct_bids.bids import FIXED,RESPONSE
from ..direct_history.wire import ACK
from ..direct_hybrid.protocol import LOW,SURCHARGE
from ..direct_schur.project import INSTALL,SCALAR,model
from ..direct_history.wire import unpack
from ..direct_schur.exact import P
from ..direct_shards.wire import body,frame
from ..model import check
from ..transport.frames import HEADER


SWITCH = Struct("<BII")
EXTRA = 7*SWITCH.size
RANDOM = tuple("shuffle"+str(i) for i in range(4))
RULES = ("fixed","cycle","price","costly","near","far",*RANDOM)
REGIMES = ("natural","common")
PRIMARY = "price"


@dataclass
class Profile:
    credit: int
    full: int
    denied: int
    short: int

    @property
    def headroom(self):
        return self.credit-self.full


def profile(bids):
    check(len(bids)==7,"peers")
    c = sum(b.credit for b in bids)
    n = sum(b.later for b in bids)
    early = sum(b.opening for b in bids)
    fee = sum(b.requested for b in bids)+n*SURCHARGE+sum(FIXED.values())
    check(early+7*RESPONSE<=c+7*LOW,"prepaid")
    return Profile(c,fee+EXTRA,early+7*RESPONSE,n)


def decision(before,virtual,root,profiles,regime,notice):
    check(0<=virtual<=before and regime in REGIMES and len(profiles)==8,"balances")
    p = profiles[root]
    overhead = 0 if notice else EXTRA
    full = p.full-overhead
    if regime=="common":
        credit = min(v.credit for v in profiles)
        ceiling = max(v.full for v in profiles)-overhead
        denial = max(v.denied for v in profiles)
    else:
        check(before==virtual,"natural")
        credit,ceiling,denial = p.credit,full,p.denied
    take = virtual+credit>=ceiling
    fee,charge = (full,ceiling) if take else (p.denied,denial)
    actual = before+p.credit-fee
    shadow = virtual+credit-charge
    draw,deficit = max(0,-actual),max(0,-shadow)
    check(actual>=shadow and draw<=7*LOW and (not take or shadow>=0),"admission")
    return dict(credit=p.credit,common=credit,need=full,ceiling=ceiling,paid=fee,charge=charge,take=take,
                balance=max(0,actual),virtual=max(0,shadow),draw=draw,deficit=deficit)


def distances(signals,sizes):
    g = np.asarray(signals)
    n = np.asarray(sizes,dtype=float)
    check(g.shape==(8,256) and n.shape==(8,) and min(n)>0,"signals")
    center = g.sum(axis=0)/n.sum()
    return np.sum((g/n[:,None]-center)**2,axis=1).tolist()


def shuffle(start,rule):
    if rule not in RANDOM:
        return ()
    ids = [i for i in range(8) if i!=start]
    return tuple(np.random.default_rng([712371,start,RANDOM.index(rule)]).permutation(ids).tolist())


def next_root(rule,current,visited,prices,geometry,permutation):
    if rule in ("fixed","plain","incremental"):
        return current
    candidates = [(current+i)%8 for i in range(1,8) if not visited>>((current+i)%8)&1]
    check(visited>>current&1 and candidates,"remaining owner")
    if rule=="cycle":
        return candidates[0]
    if rule in RANDOM:
        return next(i for i in permutation if i in candidates)
    check(rule in ("price","costly","near","far"),"policy")
    objective = prices if rule in ("price","costly") else geometry
    select = max if rule in ("price","far") else min
    return select(candidates,key=objective.__getitem__)


def install(seq,raw,vector,expected,successor,record,notice):
    check(record["take"] and 0<=successor<8,"status")
    metadata = (successor,record["balance"],record["virtual"])
    payload = raw+(SWITCH.pack(*metadata) if notice else b"")
    paid,receipts = 0,0
    for i in range(1,8):
        msg = frame(INSTALL,i,1,payload,bits=8,seq=seq)
        recovered = body(msg,INSTALL,i,1,bits=8,seq=seq)
        if notice:
            check(SWITCH.unpack(recovered[-SWITCH.size:])==metadata,"successor state")
            recovered = recovered[:-SWITCH.size]
        beta = unpack(recovered[:-SCALAR.size],P,8)
        scalar, = SCALAR.unpack(recovered[-SCALAR.size:])
        check(model(beta,vector,scalar).tobytes()==expected.tobytes(),"installed")
        value = bytes([successor]) if notice else b"\x01"
        ack = frame(ACK,i,1,value,seq=seq)
        check(body(ack,ACK,i,1,seq=seq)==value,"receipt")
        paid += len(msg)
        receipts += len(ack)
    check(paid==FIXED["final"]+int(notice)*EXTRA and receipts==7*(HEADER.size+1),"transfer")
    return paid+receipts
