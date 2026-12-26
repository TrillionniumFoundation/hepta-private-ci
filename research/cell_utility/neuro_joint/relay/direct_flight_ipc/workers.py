"""One parent endpoint plus seven children. Measurement channels are separate."""
import json
from multiprocessing import get_context
from resource import getrusage, RUSAGE_CHILDREN
import socket

from ..direct_flight.run import tick, elapsed
from ..direct_flight.simulator import check, encode, digest
from ..direct_flight_credit.replay import update
from ..direct_flight_delta.codec import combine
from ..direct_flight_short.codec import Directory
from ..direct_flight_witness.price import INF
from .channel import Lane, next_item, PAIR
from .market import Local, Root, PROFILES


def initialize(lanes, i, context, seed):
    if i:
        lane = lanes[0]
        lane.consume(5,context)
        lane.publish(1,context,seed.to_bytes(48,"little"))
        return int.from_bytes(lane.consume(2,context),"little")
    for lane in lanes.values():
        lane.publish(5,context)
    for lane in lanes.values():
        seed |= int.from_bytes(lane.consume(1,context),"little")
    for lane in lanes.values():
        lane.publish(2,context,seed.to_bytes(48,"little"))
    return seed


def exchange(root, seq, base, value, request, bids):
    local, lanes = root.local,root.lanes
    agenda = [request] if request is not None else []
    changes = [value ^ base]+[None]*7
    proposals = [bids]+[None]*7
    for i,lane in lanes.items():
        head,e = next_item(lane.read,seq)
        if e is not None:
            check(e % 8 == i, "wrong buyer")
            agenda.append((e,*PAIR.unpack(lane.read(PAIR.size))))
            head,e = next_item(lane.read,seq)
            check(e is None, "repeated buyer")
        changes[i],proposals[i] = lane.install(seq,head)
    root.serve(agenda)
    root.store(seq,proposals)
    shared,_,*masks = combine(base,changes)
    lower = {}
    for row in proposals:
        for k,x in row.items():
            lower[k] = min(x,lower.get(k,INF))
    for i,lane in lanes.items():
        reply = {k:v for k,v in lower.items() if v < proposals[i].get(k,INF)}
        lane.announce(seq,masks[i],reply)
    local.install(seq,bids,lower)
    return shared


def audit(root, local, lanes, mode):
    directory = Directory(local.history)
    if local.i:
        lanes[0].disclose(mode,directory,local.notices,local.hidden)
        return None
    registered = root.archive
    buyer = [local.notices]+[None]*7
    for i,lane in lanes.items():
        buyer[i],hidden = lane.disclose(mode,directory,None,None)
        for t,k,v in hidden:
            check(k not in registered[t][i] and local.history[t].get(k,INF) <= v, "hidden")
            registered[t][i][k] = v
    # Verify that all service requests match the final registered scope.
    events = sorted(8*j+i for i,rows in enumerate(buyer) for j,k,p in rows if not k & 32768)
    check(events == [r[0] for r in root.receipts], "requests vs audit")
    return digest([registered,buyer])


def node(i, work, streams, tag, profile):
    start = tick()
    lanes = {k:Lane(s,i,k) for k,s in streams.items()}
    arm,mode,opening = PROFILES[profile]
    local = Local(i,work,arm)
    root = Root(local,lanes,arm,opening) if not i else None
    base = initialize(lanes,i,tag,work.seed)
    times = dict(setup=elapsed(start))
    since = tick()
    states, tables = [base],[]
    for seq, group in enumerate(work.facts,1):
        request,bids = local.prepare(seq)
        value = base
        for facts in group:
            value = update(value,facts)
        if i:
            lane = lanes[0]
            if request is not None:
                lane.request(*request)
            lane.announce(seq,value ^ base,bids)
            delta,reply = local.commands(lane,seq,request)
            base = value ^ delta
            local.install(seq,bids,reply)
        else:
            base = exchange(root,seq,base,value,request,bids)
        states.append(base)
        tables.append(local.public.copy())
    for lane in lanes.values():
        lane.finish(work.interrupt)
    times["exchange"] = elapsed(since)
    since = tick()
    recovered = audit(root,local,lanes,mode) if arm != "none" else None
    times["disclosure"] = elapsed(since)
    since = tick()
    connections = {str(k):ch.close(tag) for k,ch in lanes.items()}
    times["close"] = elapsed(since)
    times["service"] = elapsed(start)
    return dict(links=connections,states=digest(states),prices=digest(tables),audit=recovered,
                receipts=local.receipts if i else root.receipts,times=times,
                free=None if i else root.cash)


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
    tag = bytes.fromhex(digest(["ipc",profile,"144","twelve-date"]))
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
    timing = dict(socketpairs=created,forked=forked,closed=closed,complete=complete,child_cpu=kids,
                  total_cpu=complete[1]+kids,reports=sizes,
                  root=reports[0]["times"],nodes_cpu={k:sum(x["times"][k][1] for x in reports)
                                                    for k in reports[0]["times"]})
    return reports,timing
