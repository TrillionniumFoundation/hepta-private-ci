"""One parent endpoint plus seven children. Measurement channels are separate."""
import json
from multiprocessing import get_context
from resource import getrusage, RUSAGE_CHILDREN
import socket

from ..direct_flight.run import tick, elapsed
from ..direct_flight.simulator import check, encode, digest
from ..direct_flight_delta.codec import combine
from ..direct_flight_meter.codec import narrow,SUPPORT
from ..direct_flight_witness.price import INF
from ..direct_flight_evidence.evidence import WORD,BIT
from ..direct_flight_ipc.channel import Lane
from ..direct_flight_ipc.workers import initialize
from ..direct_flight_hintcode.codec import frame
from ..direct_flight_phase.command import issue,receipt,response,Pending
from ..direct_flight_phase.stream import item
from .model import Agent,Root


class Line(Lane):
    def __init__(self,stream,i,k,edges):
        super().__init__(stream,i,k)
        self.i,self.edges = i or k,edges
        self.partial = self.whole = self.pieces = self.answers = 0

    def data(self,t,bids,mask):
        halves,answers,full = bids
        raw,h = (frame(t,self.edges,True,bool(self.local),halves,answers,full,mask)
                 if t%12 else (SUPPORT.encode(t,mask),0))
        check(t%12 or not any(bids),"support only")
        whole = len(narrow(full))
        check(len(raw)==len(SUPPORT.encode(t,mask))+h+whole,"payload")
        self.ledger.propose(t)
        self.write("support",raw)
        self.price += h+whole
        self.partial += h
        self.whole += whole
        self.pieces += len(halves)
        self.answers += len(answers)

    def get(self,t):
        msg = item(self.i,t,not self.local,"partial",self.edges,self.read)
        if msg[0]=="data":
            self.ledger.accept(t)
        return msg

    def close(self,context):
        record = super().close(context)
        record["prices"] = [self.partial,self.whole,self.pieces,self.answers]
        return record


def commands(local,lane,t,ask,bids,value):
    state = Pending(local.i,t,ask[0] if ask else None)
    while True:
        command = lane.get(t)
        if command[0]=="data":
            state.complete()
            _,forward,aid,lower,delta = command
            check(not aid,"no down answers")
            local.install(t,bids,forward,lower)
            return value ^ delta
        state.take(command)
        kind,e,*payload = command
        if kind=="invite":
            local.accept(*payload)
            lane.write("seller",BIT.pack(e,1))
            receipt(e,lane.read(2))
            state.finish_reply(e,1)
        elif kind=="result":
            check(payload==[1],"paid")
            lane.write("seller_result",WORD.pack(e))
            state.finish_reply(e)
            local.sold.append(e)
        else:
            check(kind=="decision" and ask and ask[0]==e and payload[0],"recorded purchase")
            lane.write("buyer",WORD.pack(e))
            local.result(ask,payload[0])
            lane.write("buyer_result",BIT.pack(e,1))
            receipt(e,lane.read(2))
            state.finish_reply(e,1)


def settle(root,lanes,t,ask):
    e,k,v = ask
    buyer = e%8
    mask = root.award(ask)
    providers = [i for i in lanes if mask>>i&1]
    for i in providers:
        line = lanes[i]
        line.write("seller",issue(i,t,"invite",e,k,root.local.public[k]))
        check(response(e,line.read(3))==1,"seller assent")
        line.write("seller",WORD.pack(e))
    if buyer:
        line = lanes[buyer]
        line.write("buyer",issue(buyer,t,"decision",e,mask))
        receipt(e,line.read(2))
        check(response(e,line.read(3))==1,"buyer positive")
        line.write("buyer_result",WORD.pack(e))
    else:
        root.local.result(ask,mask)
    for i in providers:
        line = lanes[i]
        line.write("seller_result",issue(i,t,"result",e,1))
        receipt(e,line.read(2))
    if mask&1:
        root.local.sold.append(e)
    root.sales.append([e,mask])


def barrier(root,lanes,t,base,value,ask,bids):
    root.open(t)
    agenda = [ask] if ask else []
    proposals = [bids]+[None]*7
    changes = [base ^ value]+[None]*7
    for i,line in lanes.items():
        msg = line.get(t)
        if msg[0]=="request":
            agenda.append(msg[1:])
            msg = line.get(t)
        check(msg[0]=="data","upload")
        proposals[i],changes[i] = msg[1:4],msg[4]
    for request in sorted(agenda):
        settle(root,lanes,t,request)
    shared,_,*masks = combine(base,changes)
    public,forward = root.merge(t,proposals)
    for i in (*lanes,0):
        _,aid,full = proposals[i]
        known = root.local.public | full | aid
        lower = {k:v for k,v in public.items() if v<known.get(k,INF)}
        check(public==known|lower,"corrected")
        if i:
            lanes[i].data(t,(forward[i],{},lower),masks[i])
        else:
            root.local.install(t,bids,forward[i],lower)
            check(root.local.public==public and shared==value ^ masks[0],"root")
    return shared


def node(i,work,streams,tag,profile):
    start = tick()
    lanes = {k:Line(s,i,k,work.edges) for k,s in streams.items()}
    local = Agent(i,work,profile)
    root = None if i else Root(local,profile)
    base = initialize(lanes,i,tag,work.seed)
    times = dict(setup=elapsed(start))
    since = tick()
    states,tables,owners = [base],[],[]
    for t in range(1,145):
        value,ask,bids = local.prepare(t,base)
        if i:
            line = lanes[0]
            if ask:
                line.write("buyer",issue(i,t,"request",*ask))
            line.data(t,bids,value ^ base)
            base = commands(local,line,t,ask,bids,value)
        else:
            base = barrier(root,lanes,t,base,value,ask,bids)
            owners.append(root.owners.copy())
        states.append(base)
        tables.append(local.public.copy())
    times["exchange"] = elapsed(since)
    since = tick()
    for ch in lanes.values():
        ch.finish(work.interrupt)
    times["finish"] = elapsed(since)
    since = tick()
    connections = {str(k):ch.close(tag) for k,ch in lanes.items()}
    times["close"] = elapsed(since)
    report = dict(links=connections,states=digest(states),prices=digest(tables),
                  sold=local.sold,bought=local.bought,times=times)
    if root:
        report.update(graph=root.history.summary(),owners=digest(owners),sales=root.sales,
                      terminal=root.terminal,updates=root.updates)
    times["service"] = elapsed(start)
    return report


def peer(i, work, links, output, tag, profile):
    try:
        for j,(a,b) in enumerate(links,1):
            a.close()
            if i != j:
                b.close()
        record = node(i,work,{0:links[i-1][1]},tag,profile)
        output.send_bytes(encode(record))
    except (OSError,ValueError,EOFError) as exc:
        try:
            output.send_bytes(encode({"incomplete":str(exc)}))
        except OSError:
            pass
    finally:
        output.close()


def child_cpu():
    usage = getrusage(RUSAGE_CHILDREN)
    return round(1e9*(usage.ru_utime+usage.ru_stime))


def launch(work, profile, reverse):
    start, before = tick(), child_cpu()
    ctx = get_context("fork")
    tag = bytes.fromhex(digest(["mesh",profile,"144","twelve-date"]))
    pairs = [socket.socketpair(socket.AF_UNIX,socket.SOCK_STREAM) for _ in range(7)]
    created = elapsed(start)
    processes, collectors = [],[]
    try:
        order = range(7,0,-1) if reverse else range(1,8)
        for i in range(1,8):
            rx,tx = ctx.Pipe(duplex=False)
            process = ctx.Process(target=peer, args=(i,work[i],pairs,tx,tag,profile))
            process.start()
            tx.close()
            processes.append(process)
            collectors.append(rx)
        for _,b in pairs:
            b.close()
        forked = elapsed(start)
        streams = {i:pairs[i-1][0] for i in order}
        reports = [node(0,work[0],streams,tag,profile)]
        closed = elapsed(start)
        sizes = []
        for rx in collectors:
            check(rx.poll(60), "timeout reporting")
            payload = rx.recv_bytes()
            sizes.append(len(payload))
            report = json.loads(payload)
            check("incomplete" not in report,"peer failed")
            reports.append(report)
        reported = elapsed(start)
        for process in processes:
            process.join(60)
            check(process.exitcode == 0,"peer exit")
    finally:
        for a,b in pairs:
            a.close()
            b.close()
        for rx in collectors:
            rx.close()
        for proc in processes:
            if proc.is_alive():
                proc.terminate()
                proc.join()
    complete = elapsed(start)
    kids = child_cpu()-before
    timing = dict(socketpairs=created,forked=forked,closed=closed,reported=reported,complete=complete,child_cpu=kids,
                  total_cpu=complete[1]+kids,reports=sizes,
                  root=reports[0]["times"],nodes_cpu={k:sum(x["times"][k][1] for x in reports)
                                                    for k in reports[0]["times"]})
    return reports,timing
