"""Local service: deliver reached observations, never transport a peer's graph."""
from contextlib import ExitStack
from hashlib import sha256
import json
from pathlib import Path
import socket
import subprocess as sp
import sys
import time
from .desk_discover import build,reorder,NETWORKS
from .desk_link import frame,STEP,TABLE,REPORT,deliver,get,graph_id,adjacency,N
from .desk_pipe import stop
from .desk_online import ORDERS
from .wide_peer import need
from .wide_archive import digest

HERE = Path(__file__).resolve().parent
ZERO = (0,0,0)


def launch(stack,mode):
    def pair():
        a,b = socket.socketpair(socket.AF_UNIX,socket.SOCK_SEQPACKET)
        for s in (a,b):
            s.settimeout(20)
            stack.enter_context(s)
        return a,b
    peers = [{} for _ in range(N)]
    for i in range(N):
        for j in adjacency(i,mode):
            if j not in peers[i]:
                peers[i][j],peers[j][i] = pair()
    sockets,workers = [],[]
    for i,others in enumerate(peers):
        left,right = pair()
        sockets.append(left)
        fds = [right.fileno()]+[s.fileno() for s in others.values()]
        args = [sys.executable,"-IB",str(HERE/"desk_link.py"),str(right.fileno())]
        args += [f"{j}={s.fileno()}" for j,s in others.items()]
        proc = sp.Popen(args,pass_fds=tuple(fds),stdin=sp.DEVNULL,stdout=sp.DEVNULL)
        stack.callback(stop,proc)
        workers.append(proc)
        right.close()
        for s in others.values():
            s.close()
    return sockets,workers


def session(service,mode,scores,items):
    control = [0,0]
    def down(i,b):
        deliver(service[i],b)
        control[0] += len(b)
    def up(i):
        b = get(service[i])
        control[1] += len(b)
        return b
    for i in range(N):
        down(i,TABLE.pack(i,mode,1,*sum(scores,[])))
    for i in range(N):
        need(up(i)==b"OK","ready")
    notify = [0]*N
    log = []
    observations = []
    calls = wins = steps = announced = 0
    start = time.perf_counter_ns()
    for t in range(576):
        batch = items[t*N:(t+1)*N]
        active = list(range(N))
        played = [[] for _ in range(N)]
        out = [0]*N
        observed = [set() for _ in range(N)]
        for i,(_,_,row) in enumerate(batch):
            down(i,frame(b"S",t,row[0][0],notify[i]))
        while active:
            follow = []
            for i in active:
                op,seq,z = STEP.unpack(up(i))
                a = z&127
                need(op==b"A" and seq==t and a<5,"action")
                row = batch[i][2]
                ix = len(played[i])
                (_,l,r),goal = row[ix]
                observed[i].add(tuple(sorted((l,r))))
                steps += 1
                calls += a!=4
                played[i].append(a)
                if a==goal and a!=4:
                    down(i,frame(b"R",t,row[ix+1][0]))
                    follow.append(i)
                else:
                    wins += a==goal
                    down(i,frame(b"E",t,ZERO))
                    out[i] = z>>7
            active = follow
        observations.append(observed)
        notify = [0]*N
        for i,flag in enumerate(out):
            log.append([batch[i][0],played[i]])
            if flag:
                for j in adjacency(i,mode):
                    notify[j] |= 1<<i
                    announced += 1
    active_ns = time.perf_counter_ns()-start
    for i in range(N):
        down(i,frame(b"Z",576,ZERO,notify[i]))
    reports = [up(i) for i in range(N)]
    return dict(wins=wins,calls=calls,control=control,steps=steps,announced=announced,
                active_ns=active_ns),log,observations,reports


def check(result,log,observations,reports,mode,ref):
    data,tx,rx = [],[],[]
    for b in reports:
        need(len(b)==REPORT.size+64*N,"report")
        data.append(REPORT.unpack(b[:REPORT.size]))
        hashes = [b[j:j+32] for j in range(REPORT.size,len(b),32)]
        tx.append(hashes[:N])
        rx.append(hashes[N:])
    for i in range(N):
        for j in range(N):
            need(tx[i][j]==rx[j][i],"direct link")
    sent,received,p,q,useful = [sum(row[k] for row in data) for k in range(5)]
    need(sent==received==ref["bytes"] and p==q==ref["packets"]==result["announced"],"traffic")
    need(useful==ref["useful"] and (sent-16*p)==2*ref["received"],"peer learns")
    need(digest(log)==ref["trace"] and all(result[k]==ref[k] for k in ("calls","wins")),"replay")
    # Independent set recursion. Each predecessor can move a newly seen edge
    # at most one hop this round. For direct delivery the union goes to all.
    state = [set() for _ in range(N)]
    for row in observations:
        after = [a|b for a,b in zip(state,row)]
        if mode==1:
            state = [after[i]|after[i-1] for i in range(N)]
        elif mode==2:
            state = [set().union(*after)]*N
        else:
            state = after
    for i,edges in enumerate(state):
        need(len(edges)==data[i][5]==ref["pairs"][i] and graph_id(edges)==data[i][7],"terminal graph")
    control = [N*TABLE.size+6*(result["steps"]+4608+N),
               N*(2+REPORT.size+64*N)+4*result["steps"]]
    need(result["control"]==control,"service bytes")
    result.update(bytes=sent+sum(control),extra=sent,learned=useful,
                  empty=(576*N*len(adjacency(0,mode))-p)*16,
                  peer_ns=[row[6] for row in data],trace=ref["trace"],
                  states=[row[7].hex() for row in data],wire=sha256(b"".join(sum(tx,[]))).hexdigest())
    return result


def run(args,small=False):
    models,g,stream = build(args)
    ref = json.loads((HERE/"desk_discover.json").read_bytes())
    scores = models["7.distinct"]
    results = {}
    for turn,o in enumerate(ORDERS[:1] if small else ORDERS):
        for noise in range(1 if small else 2):
            items = list(reorder(stream,g,o,noise))
            for j in range(3):
                mode = (turn*2+noise+j)%3
                k = f"7.distinct.{o}.{noise}.{NETWORKS[mode]}.clique"
                start,cpu = time.perf_counter_ns(),time.process_time_ns()
                with ExitStack() as stack:
                    service,workers = launch(stack,mode)
                    record = session(service,mode,scores,items)
                    need(all(p.wait(timeout=20)==0 for p in workers),"exit")
                record[0].update(wall_ns=time.perf_counter_ns()-start,host_ns=time.process_time_ns()-cpu)
                results[k] = check(*record,mode,ref[k])
    return results


if __name__=="__main__":
    print(json.dumps(run(sys.argv[1:6],"--smoke" in sys.argv),separators=(",",":"),sort_keys=True))
