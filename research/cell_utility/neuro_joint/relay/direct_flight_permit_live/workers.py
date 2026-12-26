"""One parent endpoint plus seven children. Measurement channels are separate."""
import json
from multiprocessing import get_context
from resource import getrusage, RUSAGE_CHILDREN
import socket

from ..direct_flight.run import tick, elapsed
from ..direct_flight.simulator import check, encode, digest
from .peer import node
from .stream import MissingStatus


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
    tag = bytes.fromhex(digest(["permit-live-1",profile,"144","twelve-date"]))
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
        try:
            reports = [node(0,work[0],streams,tag,profile)]
        except MissingStatus:
            check(profile in ("abort","interrupt") and collectors[0].poll(60),"test-only interruption")
            reject = json.loads(collectors[0].recv_bytes())
            reason = "missing scheduler confirmation" if profile=="abort" else "missing retry order"
            check(reject=={"incomplete":reason},"peer detected loss")
            return reject,dict(until_rejected=elapsed(start))
        check(profile not in ("abort","interrupt"),"absent interruption")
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
                  root=reports[0]["times"],desk=reports[1]["times"],nodes_cpu={k:sum(x["times"][k][1] for x in reports)
                                                    for k in reports[0]["times"]})
    return reports,timing
