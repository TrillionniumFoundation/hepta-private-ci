"""Truthful local declarations, working reserves and all-or-nothing projection admission."""
from dataclasses import dataclass
from struct import Struct

from ..direct_history.wire import RAW,ZIPPED,size
from ..direct_lexical.wire import width
from ..direct_schur.exact import P,REPLY
from ..direct_schur.project import SCALAR
from ..direct_shards.wire import COUNT,body,frame
from ..model import check
from ..transport.frames import HEADER


BID,SHORT,DECISION = range(97,100)
QUOTE = Struct("<IH")
BASE = HEADER.size+COUNT.size
RESPONSE = HEADER.size+1
MAXIMUM = BASE+P*(P+3)+width(4)
FIXED = dict(direction=7*(HEADER.size+width(4)),reply=7*(HEADER.size+REPLY.size),
             final=7*(HEADER.size+size(P,8)+SCALAR.size),ack=7*RESPONSE)
LOW = HEADER.size+QUOTE.size+RESPONSE-BASE
RESERVE = dict(separate=LOW,attached=MAXIMUM+COUNT.size+RESPONSE-BASE,
               replaced=MAXIMUM+RESPONSE-BASE,attached_low=LOW,replaced_low=LOW)
MODES = tuple(RESERVE)
PRIMARY = "replaced"


@dataclass
class Offer:
    credit: int
    opening: int
    later: int
    denied: bool
    summary: bytes


def eligible(mode,credit,summary):
    check(mode in MODES and BASE<=credit<1<<32 and BASE+width(4)<summary<=MAXIMUM,"offer")
    return mode=="separate" or summary+COUNT.size*mode.startswith("attached")+RESPONSE<=credit+RESERVE[mode]


def open_bid(mode,node,seq,credit,summary,packet):
    # No lexical work or bytes are needed for a stand-alone price or forced deferral.
    allowed = eligible(mode,credit,summary)
    if mode=="separate":
        return frame(BID,node,1,QUOTE.pack(credit,summary),seq=seq)
    if not allowed:
        return frame(SHORT,node,1,COUNT.pack(credit),seq=seq)
    check(len(packet)==summary,"full opening")
    *_,kind,_,n,_ = HEADER.unpack_from(packet)
    raw = body(packet,kind,node,n,bits=4,seq=seq)
    check(kind in (RAW,ZIPPED) and COUNT.unpack_from(raw)==(n,),"history identity")
    payload = COUNT.pack(credit)+(raw if mode.startswith("attached") else raw[COUNT.size:])
    return frame(kind,node,n,payload,bits=4,seq=seq)


def read(mode,node,seq,packet):
    check(mode in MODES and len(packet)>=BASE,"opening")
    *_,kind,_,n,_ = HEADER.unpack_from(packet)
    if mode=="separate":
        raw = body(packet,BID,node,1,seq=seq)
        check(len(raw)==QUOTE.size,"quote")
        c,u = QUOTE.unpack(raw)
        eligible(mode,c,u)
        return Offer(c,len(packet),u,False,b"")
    if kind==SHORT:
        raw = body(packet,SHORT,node,1,seq=seq)
        check(len(raw)==COUNT.size,"short credit")
        c, = COUNT.unpack(raw)
        check(c>=BASE,"credit")
        return Offer(c,len(packet),0,True,b"")
    check(kind in (RAW,ZIPPED) and 1<=n<=512,"bid kind")
    raw = body(packet,kind,node,n,bits=4,seq=seq)
    c, = COUNT.unpack_from(raw)
    restored = raw[COUNT.size:] if mode.startswith("attached") else COUNT.pack(n)+raw[COUNT.size:]
    check(len(restored)>COUNT.size and COUNT.unpack_from(restored)==(n,),"history count")
    original = frame(kind,node,n,restored,bits=4,seq=seq)
    check(eligible(mode,c,len(original)),"underfunded offer")
    return Offer(c,len(packet),0,False,original)


def account(mode,before,offers):
    check(mode in MODES and before>=0 and len(offers)==7,"ledger")
    c = sum(x.credit for x in offers)
    opened = sum(x.opening for x in offers)
    forced = sum(x.denied for x in offers)
    exposure = [max(0,x.opening+RESPONSE-x.credit) for x in offers]
    check(max(exposure)<=RESERVE[mode],"prepaid opening and denial")
    available = before+c
    split = mode=="separate"
    extra = sum(x.later for x in offers)
    need = opened+7*RESPONSE*split+extra+sum(FIXED.values()) if not forced else None
    take = bool(not forced and available>=need)
    fees = dict(opening=opened,decision=7*RESPONSE*int(split or not take),
                summary=extra if take else 0,**{k:v if take else 0 for k,v in FIXED.items()})
    running = available+7*RESERVE[mode]
    for k,v in fees.items():
        running -= v
        check(running>=0 and (k!="opening" or running>=7*RESPONSE),"stage insolvency")
    paid = sum(fees.values())
    draw = max(0,paid-available)
    balance = max(0,available-paid)
    check(draw<=sum(exposure) and (not take or (paid==need and draw==0)),"reserve")
    check(running==balance+7*RESERVE[mode]-draw,"balance")
    return dict(before=before,credit=c,charged=paid,balance=balance,take=take,draw=draw,
                partial=forced,exposure=sum(exposure),peak=max(exposure),fees=fees)


def confirm(record,seq):
    if not record["fees"]["decision"]:
        check(record["take"],"implicit direction")
        return
    total = 0
    for node in range(1,8):
        blob = frame(DECISION,node,1,bytes([record["take"]]),seq=seq)
        raw = body(blob,DECISION,node,1,seq=seq)
        check(raw==bytes([int(record["take"])]),"admission")
        total += len(blob)
    check(total==record["fees"]["decision"],"decision fees")
