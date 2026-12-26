"""One-period read before publication, including the original private offer policy."""
from ..direct_flight.simulator import check,digest
from ..direct_flight.run import tick,elapsed
from ..direct_flight_permit_live.peer import barrier
from ..direct_flight_ipc.workers import initialize
from ..direct_flight_mesh.workers import commands
from ..direct_flight_deadline.retire import Broker
from ..direct_flight_phase.command import issue
from .stream import Wire
from ..direct_flight_desk_live.peer import Local


def node(i,work,streams,tag,mode):
    start = tick()
    lanes = {k:Wire(s,i,k,work,mode) for k,s in streams.items()}
    local = Local(i,work,"rolling2")
    root = None if i else Broker(local,"matched")
    base = initialize(lanes,i,tag,work.seed)
    for line in lanes.values():
        line.start()
    times = dict(setup=elapsed(start))
    since = tick()
    states = [base]
    for t in range(1,145):
        value,ask,bids = local.prepare(t,base)
        if i:
            line = lanes[0]
            if ask:
                line.write("buyer",issue(i,t,"request",*ask))
            line.data(t,bids,value ^ base)
            base = commands(local,line,t,ask,bids,value)
            line.send_map(t,bids,local.public)
        else:
            base = barrier(root,lanes,t,base,value,ask,bids,mode)
        states.append(base)
    times["exchange"] = elapsed(since)
    since = tick()
    for ch in lanes.values():
        ch.finish()
    times["finish"] = elapsed(since)
    since = tick()
    connections = {str(k):ch.close(tag) for k,ch in lanes.items()}
    times["close"] = elapsed(since)
    times["mapping"] = [sum(ch.address_ns[j] for ch in lanes.values()) for j in (0,1)]
    report = dict(links=connections,states=digest(states),sold=local.sold,bought=local.bought,times=times)
    if root:
        report.update(sales=root.sales)
    times["service"] = elapsed(start)
    return report
