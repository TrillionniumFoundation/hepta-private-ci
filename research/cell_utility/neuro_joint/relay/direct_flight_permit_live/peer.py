"""One-period read before publication, including the original private offer policy."""
from ..direct_flight.simulator import check,digest
from ..direct_flight.run import tick,elapsed
from ..direct_flight_delta.codec import combine
from ..direct_flight_witness.price import INF
from ..direct_flight_ipc.workers import initialize
from ..direct_flight_mesh.workers import settle,commands
from ..direct_flight_deadline.retire import Broker
from ..direct_flight_phase.command import issue
from .stream import Wire


from ..direct_flight_desk_live.peer import Local
from ..direct_flight_windowcode.codec import pack


def barrier(root,lanes,t,base,value,ask,bids,mode):
    root.open(t)
    root.retired = root.local.tape.retired[t]
    root.next_window = root.local.tape.next[t]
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
    before = root.owners.copy()
    proposed,forward = root.merge(t,proposals)
    final = {k:v for k,v in proposed.items() if k in root.next_window}
    root.owners = before|{k:root.owners[k] for k in final}
    check(not final.keys()&root.local.public.keys(),"one final price")
    destinations = {}
    gross = 0
    for i in (1,*(k for k in lanes if k!=1),0):
        _,aid,full = proposals[i]
        known = full|aid
        lower = {k:v for k,v in final.items() if v<known.get(k,INF)
                 and (not i or not destinations or i==destinations[k] or root.owners[k]>>i&1)}
        if not i or not destinations:
            check(final==known|lower,"full recipient")
        if i:
            if i!=1 and destinations:
                ordinary = {k:v for k,v in final.items() if v<known.get(k,INF)}
                gross += len(pack(ordinary,root.next_window))-len(pack(lower,root.next_window))
            lanes[i].data(t,(forward[i],{},lower),masks[i])
            if i==1 and mode!="full" and final:
                destinations = lanes[1].resolve(t,final)
        else:
            root.local.install(t,bids,forward[i],lower)
            check(shared==value^masks[0],"root support")
    lanes[1].publish_credit(t,gross)
    return shared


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
