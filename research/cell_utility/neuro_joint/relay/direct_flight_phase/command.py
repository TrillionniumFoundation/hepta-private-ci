"""Packed control stream, one ordered socket per nonroot endpoint."""
from dataclasses import dataclass,field
from functools import lru_cache
from struct import Struct
from ..direct_flight.simulator import check
from ..direct_flight_witness.price import SLOTS,INF
from ..direct_flight_evidence.evidence import WORD,BIT
from ..direct_flight_meter.codec import exact
from ..direct_flight_mux.code import END

DATA = Struct("!BI")
EVENTS = 4608
DECISION = 4*EVENTS
LAST = DECISION+576*29
check(END==b"\xff\xff" and LAST<65280,"terminal")


@lru_cache(None)
def masks(i):
    check(i in range(1,8),"recipient")
    return tuple(m for m in range(256) if m.bit_count()<=2 and not m>>i&1)


def head(code):
    check(0<=code<LAST,"reserved")
    return b"\xff"+WORD.pack(code)


def issue(i,t,kind,e,*payload):
    check(i in range(1,8) and t in range(1,145) and e//32==t-1,"window")
    check((kind in ("request","decision"))==(e%8==i),"link")
    if kind in ("request","invite"):
        k,v = payload
        check(0<=k<SLOTS and 0<=v<INF,"terms")
        return head(e+EVENTS*(k>>8))+DATA.pack(k&255,v)
    value, = payload
    if kind=="result":
        check(value in (0,1),"outcome")
        return head(2*EVENTS+2*e+value)
    check(kind=="decision" and value in masks(i),"permitted mask")
    return head(DECISION+29*(e//8)+masks(i).index(value))


def read_command(i,t,up,read,terminal=False):
    # The FF marker has already been read.
    second = exact(read,1)
    if second==b"\xff":
        check(terminal and up and t==144,"unexpected terminal")
        return ("end",)
    check(not terminal,"missing terminal")
    code = WORD.unpack(second+exact(read,1))[0]
    if code<2*EVENTS:
        high,e = divmod(code,EVENTS)
        rest = exact(read,DATA.size)
        k,v = DATA.unpack(rest)
        command = ("request" if up else "invite",e,256*high+k,v)
    else:
        check(not up and code<LAST,"direction")
        rest = b""
        if code<DECISION:
            e,value = divmod(code-2*EVENTS,2)
            command = ("result",e,value)
        else:
            j,rank = divmod(code-DECISION,29)
            command = ("decision",8*j+i,masks(i)[rank])
    check(issue(i,t,*command)==head(code)+rest,"command")
    return command


def receipt(e,raw):
    check(0<=e<EVENTS and raw==WORD.pack(e),"receipt")


def response(e,raw):
    check(0<=e<EVENTS and len(raw)==3,"response")
    event,flag = BIT.unpack(raw)
    check(event==e and flag in (0,1),"answer")
    return flag


@dataclass
class Pending:
    peer:int
    t:int
    buyer:int|None = None
    sellers:dict = field(default_factory=dict)
    replying:int|None = None
    closed:bool = False

    def take(self,command):
        check(not self.closed and self.replying is None,"pending response")
        kind,e,*items = command
        check(kind in ("decision","invite","result"),"downlink command")
        issue(self.peer,self.t,kind,e,*items)
        if kind=="invite":
            check(e not in self.sellers,"duplicate")
            self.sellers[e] = "invited"
            self.replying = e
        elif kind=="result":
            check(self.sellers.get(e)=="accepted","no accepted offer")
            self.sellers[e] = "notified"
            self.replying = e
        else:
            check(e==self.buyer,"unexpected decision")
            self.buyer = None
            self.replying = e
            self.sellers[e] = "buyer" if items[0] else "refused"

    def finish_reply(self,e,flag=None):
        check(self.replying==e,"wrong phase")
        status = self.sellers[e]
        if status in ("invited","buyer"):
            check(flag in (0,1),"answer needed")
            self.sellers[e] = ("accepted" if flag else "refused") if status=="invited" else "done"
        else:
            check(flag is None,"receipt only")
            self.sellers[e] = "done"
        self.replying = None

    def complete(self):
        check(not self.closed and self.buyer is None and self.replying is None and
              all(s in ("refused","done") for s in self.sellers.values()),"unacknowledged")
        self.closed = True
