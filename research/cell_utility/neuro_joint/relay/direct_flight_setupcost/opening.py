"""Synthetic public product catalogue for the simulated opening only."""
from socket import socketpair
from types import SimpleNamespace
from time import perf_counter_ns,thread_time_ns
from ..direct_flight.simulator import check
from ..direct_flight_socket.protocol import encode
from ..direct_flight_labels.opening import Tap,context,VERSION,CLOCK
from ..direct_flight_permit_live.stream import Wire
from ..direct_flight_half.test_half import EDGES

MODES = ("public","two_plus","amount","field")
BASE = ("plain","two")


class Opening(Wire):
    def send(self,body):
        if self.extra:
            if self.local:
                self.extra = self.read(len(self.extra))
            body += self.extra
        super().send(body)


def label(session,version,mode,d,index,flag):
    if mode in ("two","two_plus"):
        key = flag
    elif mode=="public":
        key = ("choice",d,index,flag)
    else:
        key = "ordinary"
    return context(session,version,key)


def fields(mode,d):
    if mode=="amount":
        return 2+int(d>1)
    return int(mode=="field" or mode=="two_plus" and d>1)


def consumer(peer,session,mode,d,issue):
    begin = thread_time_ns()
    version = "wrong catalogue" if issue=="different" else VERSION
    named = mode in ("two","public","two_plus")
    if named:
        menu = {}
        for index in range(d if mode=="public" else 1):
            for b in (0,1):
                name = label(session,version,mode,d,index,b)
                menu[encode(5,0,1,name,0,None)] = name,index,b
        check(len(menu)==(2*d if mode=="public" else 2),"distinct public choices")
    else:
        name = label(session,version,mode,d,0,0)
    peer.extra = bytes(fields(mode,d))
    prep = thread_time_ns()-begin
    identify = 0
    if named:
        raw = peer.stream.inspect()
        mark = thread_time_ns()
        choice = menu.get(raw)
        identify = thread_time_ns()-mark
        if choice is None:
            peer.stream.close()
            return None,"different",thread_time_ns()-begin,prep,identify
        name,index,b = choice
    peer.consume(5,name,fault="missing" if issue=="missing" else None)
    known = None
    if issue is None:
        if mode=="amount":
            b = int(int.from_bytes(peer.extra[:2],"big")>=11)
            index = int.from_bytes(peer.extra[2:],"big")
        elif mode=="field":
            index,b = divmod(peer.extra[0],2)
        elif mode=="two_plus":
            index = int.from_bytes(peer.extra,"big")
        elif mode=="plain":
            index,b = 0,0
        check(0<=index<d and b in (0,1),"decoded menu entry")
        known = index,b
    return known,issue,thread_time_ns()-begin,prep,identify


def trial(pool,session,mode,d,index,balance,issue=None):
    check(mode in MODES+BASE and 1<=d<=128 and 0<=index<d and
          (mode in MODES or d==1) and 0<=balance<=65535,"synthetic product")
    check(issue is None or mode=="public" and issue in ("different","missing"),"issue")
    before = perf_counter_ns()
    a,b = socketpair()
    with a,b:
        tape = dict(edges=EDGES,next={1:set(range(32)),2:set(range(32))})
        root = Opening(Tap(a),0,1,SimpleNamespace(credit=balance,**tape),"full")
        peer = Opening(Tap(b),1,0,SimpleNamespace(tables=[{0:1,1:2}],**tape),"full")
        start = perf_counter_ns()
        result = pool.submit(consumer,peer,session,mode,d,issue)
        cpu = thread_time_ns()
        flag = int(balance>=11 and mode!="plain")
        name = label(session,VERSION,mode,d,index,flag)
        extra = bytes([index]) if d>1 else b""
        if mode=="field":
            root.extra = bytes([2*index+flag])
        elif mode=="amount":
            root.extra = balance.to_bytes(2,"big")+extra
        else:
            root.extra = extra if mode=="two_plus" else b""
        root_name = thread_time_ns()-cpu
        try:
            root.publish(5,name)
        except EOFError:
            check(issue is not None,"unexpected missing echo")
        else:
            check(issue is None,"receipt absent")
            if root.extra:
                check(root.read(len(root.extra))==root.extra,"fields echoed")
        root_cpu = thread_time_ns()-cpu
        choice,outcome,peer_cpu,prep,lookup = result.result(15)
        finish = perf_counter_ns()
        wire = [*root.count["open"],*peer.count["open"]]
        check(wire[0]==peer.stream.consumed and wire[2]==root.stream.consumed,"physical bytes")
        check(outcome==issue and root.stats["confirmed"]==int(issue is None),"confirm")
        check(choice==((index,flag) if issue is None else None),"decoded choice")
        return (wire,choice,[start-before,finish-start,root_cpu,peer_cpu,root_name,prep,lookup],
                [root.stream.count,peer.stream.count])
