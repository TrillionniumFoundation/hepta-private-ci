"""The live-sized 20-byte header carries the requested summary length on compact bids."""
from dataclasses import dataclass

from ..direct_bids.bids import (BASE,DECISION,FIXED,MAXIMUM,PRIMARY as FULL,RESERVE,RESPONSE,
                                open_bid,read)
from ..direct_lexical.wire import width
from ..direct_shards.wire import COUNT,body,frame
from ..model import check
from ..transport.frames import HEADER


MINI,GRANT = 100,101
LOW,HIGH = RESPONSE,RESERVE[FULL]
SURCHARGE = BASE+RESPONSE
METHODS = dict(mixed=(LOW,False),mixed23=(23,False),complete=(HIGH,False),compact=(LOW,True))
HORIZONS = (4,16,64,256)


@dataclass
class Bid:
    credit: int
    requested: int
    opening: int
    later: bool
    summary: bytes


def offer(node,seq,credit,length,reserve,force,original):
    check(1<=node<=7 and LOW<=reserve<=HIGH and BASE<=credit<1<<32
          and BASE+width(4)<length<=MAXIMUM,"limits")
    if force or length+RESPONSE>credit+reserve:
        return frame(MINI,node,length,COUNT.pack(credit),seq=seq)
    return open_bid(FULL,node,seq,credit,length,original)


def inspect(node,seq,raw,reserve):
    check(LOW<=reserve<=HIGH and 1<=node<=7 and len(raw)>=BASE,"bid bounds")
    *_,kind,_,length,_ = HEADER.unpack_from(raw)
    if kind!=MINI:
        result = read(FULL,node,seq,raw)
        check(not result.denied and result.opening+RESPONSE<=result.credit+reserve,"full quote")
        return Bid(result.credit,len(result.summary),len(raw),False,result.summary)
    check(BASE+width(4)<length<=MAXIMUM and len(raw)==BASE,"compact quote")
    c, = COUNT.unpack(body(raw,MINI,node,length,seq=seq))
    check(c>=BASE and len(raw)+RESPONSE<=c+reserve,"compact prepaid")
    return Bid(c,length,len(raw),True,b"")


def authorize(before,reserve,bids):
    check(before>=0 and LOW<=reserve<=HIGH and len(bids)==7,"ledger")
    total = sum(v.credit for v in bids)
    available = before+total
    cover = [max(0,x.opening+RESPONSE-x.credit) for x in bids]
    check(max(cover)<=reserve,"individual funding")
    opening = sum(v.opening for v in bids)
    short = sum(v.later for v in bids)
    later = sum(v.requested for v in bids if v.later)
    required = opening+short*RESPONSE+later+sum(FIXED.values())
    check(required==sum(v.requested for v in bids)+SURCHARGE*short+sum(FIXED.values()),"fees")
    take = available>=required
    fees = dict(opening=opening,grant=short*RESPONSE*int(take),denial=7*RESPONSE*int(not take),
                missing=later*int(take),**{k:v*int(take) for k,v in FIXED.items()})
    left = available+7*reserve
    for k,v in fees.items():
        left -= v
        check(left>=0 and (k!="opening" or left>=7*RESPONSE) and (not take or left>=7*reserve),
              "stage solvency")
    paid = sum(fees.values())
    draw = max(0,paid-available)
    check(not draw or not take,"reserve draw on success")
    check(draw<=sum(cover) and left==7*reserve-draw+max(0,available-paid),"conservation")
    return dict(before=before,credit=total,charged=paid,balance=max(0,available-paid),draw=draw,
                take=take,short=short,forced=sum(x.requested+RESPONSE>x.credit+reserve for x in bids),
                exposure=sum(cover),peak=max(cover),fees=fees)


def transfer(seq,record,bids,originals):
    check(len(bids)==len(originals)==7,"peers")
    grant = denial = missing = 0
    summaries = []
    for i,(bid,original) in enumerate(zip(bids,originals,strict=True),1):
        if not record["take"]:
            msg = frame(DECISION,i,1,b"\x00",seq=seq)
            check(body(msg,DECISION,i,1,seq=seq)==b"\x00","refusal")
            denial += len(msg)
        elif bid.later:
            msg = frame(GRANT,i,1,b"\x01",seq=seq)
            check(body(msg,GRANT,i,1,seq=seq)==b"\x01","permission")
            grant += len(msg)
            check(len(original)==bid.requested,"wrong grant size")
            missing += len(original)
            summaries.append(original)
        else:
            summaries.append(bid.summary)
    check((grant,denial,missing)==tuple(record["fees"][k] for k in ("grant","denial","missing")),
          "grant charge")
    if record["take"]:
        check(summaries==originals,"unchanged complete summaries")
    else:
        check(not summaries,"no partial commit")
    return summaries


def frontier(records):
    # All offers on the hypothetical fully completed path have no pending rows.
    check(len(records)==4,"four waves")
    high = [max(LOW,max(row[1][j] for row in records)) for j in range(7)]
    check(max(high)<=HIGH,"zero-short bound")
    floors = []
    for r in range(LOW,HIGH+1):
        count = 0
        margins = []
        for balance,levels in records:
            count += sum(v>r for v in levels)
            margins.append(balance-count*SURCHARGE)
        floors.append(min(margins))
    check(all(a<=b for a,b in zip(floors,floors[1:])),"monotonicity")
    return dict(feasible=next((r for r,m in enumerate(floors,LOW) if m>=0),None),
                low_margin=floors[0],high_margin=floors[-1],uniform=max(high),personal=sum(high),
                changes=[[r,v] for r,v in enumerate(floors,LOW) if r==LOW or v!=floors[r-LOW-1]])
