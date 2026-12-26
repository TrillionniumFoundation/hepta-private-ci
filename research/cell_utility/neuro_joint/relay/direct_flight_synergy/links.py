"""The supplier uses only the requested route, threshold and its earlier legs."""
from dataclasses import dataclass
from struct import Struct
from ..direct_flight.simulator import check,PROFILES
from ..direct_flight_visibility.view import minimum,INF
from ..direct_flight_evidence.evidence import ITEM,WORD,BIT

HEAD = Struct("!HH")
PIECE = Struct("!BBII")


@dataclass(frozen=True)
class Request:
    event:int
    slot:int
    start:int
    end:int
    price:int

    @property
    def buyer(self):
        return self.event%8


@dataclass(frozen=True)
class Reply:
    sent:tuple
    raw:int
    unique:int
    wire:int


def relevant(q,legs):
    cabin,n = PROFILES[q.slot%3]
    for a,b,start,end,mask,low,high in legs:
        if not (mask >> (q.slot%3) & 1):
            continue
        value = n*(low if cabin == "economy" else high)
        if value >= q.price:
            continue
        if a == q.start and b != q.end:
            yield (0,b,end,value)
        if b == q.end and a != q.start:
            yield (1,a,start,value)


def front(records):
    chosen = []
    lowest = {}
    for side,airport,time,price in sorted(records,key=lambda r:(r[0],r[1],-r[2] if r[0] else r[2],r[3])):
        key = side,airport
        if price < lowest.get(key,INF):
            chosen.append((side,airport,time,price))
            lowest[key] = price
    return tuple(sorted(chosen))


def cheapest(rows,limit):
    left = [(u,t,p) for side,u,t,p in rows if not side]
    right = [(v,t,p) for side,v,t,p in rows if side]
    return min((a+b for u,t,a in left for v,s,b in right
                if u == v and s >= t+2700 and a+b < limit),default=INF)


def send(q,legs):
    request = ITEM.pack(q.event,q.slot,q.price)
    check(ITEM.unpack(request) == (q.event,q.slot,q.price), "request")
    eligible = list(relevant(q,legs))
    unique = set(eligible)
    rows = front(unique)
    packet = HEAD.pack(q.event,len(rows))+b"".join(PIECE.pack(*r) for r in rows)
    received = receive(q,packet)
    receipt = WORD.pack(q.event)
    check(WORD.unpack(receipt)[0]==q.event and received == rows,"receipt")
    return Reply(received,len(eligible),len(unique),len(request)+len(packet)+len(receipt))


def receive(q,packet):
    check(len(packet)>=HEAD.size,"header")
    event,count = HEAD.unpack_from(packet)
    check(event == q.event and len(packet) == HEAD.size+PIECE.size*count,"length")
    entries = tuple(PIECE.iter_unpack(packet[HEAD.size:]))
    check(all(a < 2 and b < 20 and b not in (q.start,q.end) and t < 86400 and p < q.price
              for a,b,t,p in entries),"conditions")
    check(entries == front(entries),"dominance")
    return entries


def original(q,legs):
    value = minimum(legs,q.start,q.end,q.slot%3)
    return value if value < q.price else INF


def grant(q,sender):
    check(sender != q.buyer,"self award")
    question = ITEM.pack(q.event,q.slot,q.price)
    reply = BIT.pack(q.event,1)
    answer = BIT.pack(q.event,1)
    echo = WORD.pack(q.event)
    check(ITEM.unpack(question)==(q.event,q.slot,q.price) and BIT.unpack(reply)==(q.event,1)
          and WORD.unpack(echo)[0] == q.event and answer == reply,"acknowledged")
    return len(question)+len(reply)+len(answer)+2*len(echo)
