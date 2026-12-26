"""One parent endpoint plus seven children. Measurement channels are separate."""
import json
from multiprocessing import get_context
import socket

from ..direct_flight.run import tick, elapsed
from ..direct_flight.simulator import check, encode, digest
from ..direct_flight_delta.codec import combine
from ..direct_flight_ipc.workers import initialize,child_cpu
from ..direct_flight_mesh.model import Root,INF
from ..direct_flight_mesh.workers import Line,settle
from .stream import Buyer,peer_round,get_data


def barrier(root,lanes,t,base):
    root.open(t)
    engine = root.local.advance(t,base)
    local = next(engine)
    early = root.local.early
    agenda = []
    if len(local)==3:
        agenda.append(local)
        local = None if early else next(engine)
    proposals = [None]*8
    changes = [None]*8
    for i,line in lanes.items():
        msg = line.get(t)
        if msg[0]=="request":
            agenda.append(msg[1:])
            if early:
                continue
            msg = get_data(line,t)
        check(msg[0]=="data","upload")
        proposals[i],changes[i] = msg[1:4],msg[4]
    for request in sorted(agenda):
        settle(root,lanes,t,request)
        if early:
            buyer = request[0]%8
            if buyer:
                msg = get_data(lanes[buyer],t)
                proposals[buyer],changes[buyer] = msg[1:4],msg[4]
            else:
                local = next(engine)
    value,bids = local
    proposals[0],changes[0] = bids,value ^ base
    check(all(row is not None for row in proposals),"all uplinks")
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
    key,early = profile
    local = Buyer(i,work,key,early)
    root = None if i else Root(local,key)
    base = initialize(lanes,i,tag,work.seed)
    times = dict(setup=elapsed(start))
    since = tick()
    states,tables,owners = [base],[],[]
    for t in range(1,145):
        if i:
            base = peer_round(local,lanes[0],t,base)
        else:
            base = barrier(root,lanes,t,base)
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
                  sold=local.sold,bought=local.bought,times=times,waits=local.waits)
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


def launch(work, profile, reverse):
    start, before = tick(), child_cpu()
    ctx = get_context("fork")
    tag = bytes.fromhex(digest(["early",profile,"144","twelve-date"]))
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
