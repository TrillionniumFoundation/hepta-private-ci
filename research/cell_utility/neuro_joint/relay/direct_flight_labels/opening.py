"""Synthetic spending levels over the original public session opening."""
from socket import socketpair
from time import perf_counter_ns,thread_time_ns
from types import SimpleNamespace
from ..direct_flight.simulator import check,digest
from ..direct_flight_socket.protocol import encode,HEADER
from ..direct_flight_permit_live.stream import Wire
from ..direct_flight_duplex.stream import Wire as Appendix
from ..direct_flight_half.test_half import EDGES

MODES = ("plain","append","name")
VERSION = "synthetic service 1"
CLOCK = ("setup_wall","open_wall","root_cpu","peer_cpu","root_name","peer_names","identify")


def context(session,version,index):
    return bytes.fromhex(digest([version,session,index]))


class Tap:
    """Buffer the opening header exactly once before ordinary consumption."""
    def __init__(self,s):
        self.s = s
        self.settimeout = s.settimeout
        self.close = s.close
        self.count = 0
        self.consumed = 0
        self.buffer = b""

    def sendall(self,body):
        self.s.sendall(body)

    def recv(self,n):
        if self.buffer:
            chunk,self.buffer = self.buffer[:n],self.buffer[n:]
            return chunk
        data = self.s.recv(n)
        self.count += 1
        self.consumed += len(data)
        return data

    def inspect(self):
        raw = b""
        while len(raw)<HEADER.size:
            part = self.recv(HEADER.size-len(raw))
            if not part:
                raise EOFError("opening incomplete")
            raw += part
        self.buffer = raw
        return raw


def consumer(peer,session,mode,issue):
    begin = thread_time_ns()
    labels = mode=="name"
    version = "previous edition" if issue=="different" else VERSION
    identify = 0
    if labels:
        choices = {}
        for flag in (0,1):
            name = context(session,version,flag)
            choices[encode(5,0,1,name,0,None)] = (name,flag)
        check(len(choices)==2,"two names")
    else:
        name = context(session,version,"ordinary")
    prepare = thread_time_ns()-begin
    if labels:
        packet = peer.stream.inspect()
        start = thread_time_ns()
        selection = choices.get(packet)
        identify = thread_time_ns()-start
        if selection is None:
            peer.stream.close()
            return "different",thread_time_ns()-begin,prepare,identify
        name,flag = selection
    peer.consume(5,name,fault="missing" if issue=="missing" else None)
    if labels and issue is None:
        peer.authorized = bool(flag)
    return issue,thread_time_ns()-begin,prepare,identify


def service(root,peer,balance,drop,mode):
    active = {0:0,1:0}
    funded = mode!="plain" and balance>=11
    check(peer.credit is None and peer.authorized==root.authorized==funded,"spending level")
    for t in (1,2):
        peer.data(t,((),{},{}),0)
        check(root.get(t)[0]=="data","upload")
        root.data(t,((),{},active if t==1 else {}),0)
        check(peer.get(t)[0]=="data","download")
        if t==1 and mode!="plain":
            peer.send_map(1,((),{},{}),active)
            dest = root.resolve(1,active)
            check(dest==({0:1,1:2} if funded and not drop else {}),"destinations")
            root.publish_credit(1,24 if dest else 0)
    peer.status.end()
    check(peer.authorized==root.authorized and root.acks==funded==peer.status.delivered,"settled")
    if mode!="plain":
        check(root.credit==balance-11*funded+24*(funded and not drop),"one settlement")
    return [root.requests,root.refusals,root.dropped,root.savings,root.credit,peer.authorized]


def trial(executor,session,mode,balance,drop,issue=None):
    check(mode in MODES and (issue is None or mode=="name" and issue in ("different","missing")),"scenario")
    before = perf_counter_ns()
    a,b = socketpair()
    with a,b:
        profile = "full" if mode=="plain" else "drop" if drop else "permit"
        impl = Wire
        if mode=="append":
            profile = "lost" if drop else "single"
            impl = Appendix
        tape = dict(edges=EDGES,next={1:set(range(32)),2:set(range(32))})
        root = impl(Tap(a),0,1,SimpleNamespace(credit=balance,**tape),profile)
        peer = impl(Tap(b),1,0,SimpleNamespace(tables=[{0:1,1:2}],**tape),profile)
        start = perf_counter_ns()
        result = executor.submit(consumer,peer,session,mode,issue)
        cpu = thread_time_ns()
        if mode=="name":
            root.credit = root.minimum = balance
            root.authorized = balance>=11
            name = context(session,VERSION,int(root.authorized))
        else:
            name = context(session,VERSION,"ordinary")
        root_name = thread_time_ns()-cpu
        try:
            root.publish(5,name)
        except EOFError:
            check(issue is not None,"unexpected termination")
        else:
            check(issue is None,"unacknowledged opening")
        root_cpu = thread_time_ns()-cpu
        outcome,peer_cpu,prep,lookup = result.result(15)
        finish = perf_counter_ns()
        check(outcome==issue,"failure condition")
        wire = [*root.count["open"],*peer.count["open"]]
        reads = [root.stream.count,peer.stream.count]
        check(wire[0]==peer.stream.consumed and wire[2]==root.stream.consumed,"actual consumption")
        check(root.stats["confirmed"]==int(issue is None),"receipt")
        clocks = [start-before,finish-start,root_cpu,peer_cpu,root_name,prep,lookup]
        state = service(root,peer,balance,drop,mode) if not issue else None
        return dict(wire=wire,state=state,issue=issue),clocks,reads
