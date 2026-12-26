"""One parent endpoint plus seven children. Measurement channels are separate."""
import json
from multiprocessing import get_context
from resource import getrusage, RUSAGE_CHILDREN
import socket

from ..direct_flight.run import tick, elapsed
from ..direct_flight.simulator import check, encode, digest
from ..direct_flight_credit.replay import update
from ..direct_flight_ipc.market import PROFILES
from ..direct_flight_ipc.workers import exchange, audit, initialize, child_cpu
from .service import Scheduled, MeterRoot, MeterLane


def node(i, work, streams, tag, profile, merged, width, phase):
    start = tick()
    lanes = {k:MeterLane(s,i,k,merged,width) for k,s in streams.items()}
    arm,mode,opening = PROFILES[profile]
    local = Scheduled(i,work,arm,width,phase)
    root = MeterRoot(local,lanes,arm,opening) if not i else None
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
    return dict(record=digest(local.journal),journal=None if i else local.journal,links=connections,markers={str(k):lane.markers for k,lane in lanes.items()},states=digest(states),prices=digest(tables),audit=recovered,
                receipts=local.receipts if i else root.receipts,times=times,
                free=None if i else root.cash)


def peer(i, work, links, output, tag, profile, merged, width, phase):
    try:
        for j,(a,b) in enumerate(links,1):
            a.close()
            if i != j:
                b.close()
        record = node(i,work,{0:links[i-1][1]},tag,profile,merged,width,phase)
        output.send_bytes(encode(record))
    except (OSError,ValueError,EOFError) as exc:
        try:
            output.send_bytes(encode({"incomplete":str(exc)}))
        except OSError:
            pass
    finally:
        output.close()


def launch(work, profile, reverse, merged, width, phase):
    start, before = tick(), child_cpu()
    ctx = get_context("fork")
    tag = bytes.fromhex(digest(["meter",width,phase,merged,profile,"144","twelve-date"]))
    pairs = [socket.socketpair(socket.AF_UNIX,socket.SOCK_STREAM) for _ in range(7)]
    created = elapsed(start)
    processes, collectors = [],[]
    try:
        order = range(7,0,-1) if reverse else range(1,8)
        for i in range(1,8):
            rx,tx = ctx.Pipe(duplex=False)
            process = ctx.Process(target=peer, args=(i,work[i],pairs,tx,tag,profile,merged,width,phase))
            process.start()
            tx.close()
            processes.append(process)
            collectors.append(rx)
        for _,b in pairs:
            b.close()
        forked = elapsed(start)
        streams = {i:pairs[i-1][0] for i in order}
        reports = [node(0,work[0],streams,tag,profile,merged,width,phase)]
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
