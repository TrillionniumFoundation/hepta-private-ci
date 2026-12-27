"""Count real socket bytes for eight independent interpreters on a synchronous desk."""
from collections import Counter
from contextlib import ExitStack
from hashlib import sha256
import json
from pathlib import Path
import socket
import struct
import subprocess as sp
import sys
import time
from .desk_node import HEAD,MSG,HUB,deliver,take,encode,parse
from .desk_online import simulate,shuffled,update,ORDERS,PROPOSE
from .desk_proposals import build
from .wide_peer import need
from .wide_archive import digest

HERE = Path(__file__).resolve().parent
N = 8


def proof(frame,t,i,approved):
    items = parse(frame,t,i,HUB)
    need(items==approved,"unsupported peer statement")
    return items


def stop(proc):
    if proc.poll() is None:
        proc.terminate()
    proc.wait(timeout=10)


def play(peers,proposals,task,order,model,mode,stamp):
    ranks = PROPOSE if model=="five" else (model,)
    ids = shuffled(order,len(task))
    traffic = Counter()
    messages = Counter()
    sizes = []
    frames = bytearray()

    def account(kind,direction,b,extra=0):
        traffic[kind,direction] += len(b)-extra
        messages[kind,direction] += 1
        traffic["feedback","down"] += extra
        if extra:
            messages["attached","down"] += 1
        sizes.append(len(b))
        frames.extend(struct.pack("<H",len(b)))
        frames.extend(b)
        return b

    def send(i,kind,data,extra=0):
        deliver(peers[i],account(kind,"down",data,extra))

    def recv(i,kind):
        return account(kind,"up",take(peers[i]))

    for i in range(N):
        send(i,"setup",bytes([65,i,mode,len(ranks)])+
             bytes(proposals[k][x] for x in range(60) for k in ranks))
    for i in range(N):
        need(recv(i,"setup")==b"OK","startup")
    ready = time.perf_counter_ns()
    pending = [b""]*N
    state = [[0]*60 for _ in range(N)]
    selective = mode in (3,4)
    if selective:
        from .desk_lazy import proposal,light,unpack,priorities
        rank = priorities(proposals,model)
        common = [0]*60
        confirmed = [0]*N

    def advise(i,x):
        g = common[x]
        used = sum(1<<a for a in played[i])
        d = (proposal(rank,x,used,g,state[i][x]) if mode==3 else
             light(rank,x,used,g,confirmed[i]))
        if d:
            state[i][x] |= unpack(d)
            if state[i][x]>>5:
                confirmed[i] |= 1<<x
        return d

    calls = wins = 0
    log,ns = [],[]
    for t in range(576):
        start = time.perf_counter_ns()
        paths = [task[k][1] for k in ids[N*t:N*t+N]]
        played = [[] for _ in range(N)]
        success = [False]*N
        delta = [set() for _ in range(N)]
        for i,(p,extra) in enumerate(zip(paths,pending)):
            if selective:
                extra = advise(i,p[0][0])
            send(i,"session",MSG.pack(b"S",t,p[0][0])+extra,len(extra))
        active = list(range(N))
        while active:
            follow = []
            for i in active:
                code,rd,a = MSG.unpack(recv(i,"service"))
                need(code==b"A" and rd==t and a<=4,"requested step")
                p = paths[i]
                x,want = p[len(played[i])]
                played[i].append(a)
                calls += a!=4
                ok = a==want
                v = a+5*int(ok)
                if not state[i][x]>>v&1:
                    delta[i].add((x,v))
                if not ok:
                    reply = 254
                elif a==4:
                    reply = 255
                    success[i] = True
                else:
                    reply = p[len(played[i])][0]
                    follow.append(i)
                extra = advise(i,reply) if selective and reply<60 else b""
                send(i,"service",MSG.pack(b"R",t,reply)+extra,len(extra))
            active = follow
        if mode==1:
            for i in range(N):
                proof(recv(i,"feedback"),t,i,delta[i])
        full = set().union(*delta)
        if selective:
            update(common,full)
        for i in range(N):
            if selective:
                for x,v in delta[i]:
                    if v>=5:
                        confirmed[i] |= 1<<x
            elif mode:
                d = encode(t,HUB,i,full-delta[i])
                if mode==1:
                    send(i,"feedback",d)
                else:
                    pending[i] = d[16:]
            update(state[i],full if mode in (1,2) else delta[i])
            log.append([ids[N*t+i],played[i],int(success[i])])
        wins += sum(success)
        ns.append(time.perf_counter_ns()-start)
    finish = time.perf_counter_ns()
    cpu = []
    for i,p in enumerate(pending):
        send(i,"finish",MSG.pack(b"Z",576,255)+p,len(p))
    for i in range(N):
        end = recv(i,"finish")
        need(end[:32]==sha256(struct.pack("<60H",*state[i])).digest(),"final state")
        cpu.append(struct.unpack("<Q",end[32:])[0])
    need(sum(sizes)==sum(traffic.values()),"bytes")
    def table(counter):
        return {k:[counter[k,"up"],counter[k,"down"]] for k in
                ("setup","session","service","feedback","finish","attached")}
    return dict(traffic=table(traffic),messages=table(messages),bytes=sum(sizes),count=len(sizes),
                startup=ready-stamp,active=finish-ready,rounds=ns,peer_cpu=cpu,trace=digest(log),
                receipts=sha256(frames).hexdigest(),wins=wins,calls=calls)


def case(table,paths,o,model,mode,ref):
    start = time.perf_counter_ns()
    cpu = time.process_time_ns()
    with ExitStack() as stack:
        peers,workers = [],[]
        for _ in range(N):
            left,right = socket.socketpair(socket.AF_UNIX,socket.SOCK_SEQPACKET)
            peers.append(stack.enter_context(left))
            left.settimeout(15)
            with right:
                args = [sys.executable,"-IB",str(HERE/("desk_lazy_node.py" if mode>=3 else "desk_node.py")),str(right.fileno())]
                p = sp.Popen(args,pass_fds=(right.fileno(),),stdin=sp.DEVNULL,stdout=sp.DEVNULL)
            stack.callback(stop,p)
            workers.append(p)
        result = play(peers,table,paths,o,model,mode,start)
        need(all(p.wait(timeout=10)==0 for p in workers),"exit")
    result["host_cpu"] = time.process_time_ns()-cpu
    result["wall"] = time.perf_counter_ns()-start
    need([result[k] for k in ("wins","calls","trace")]==[ref[k] for k in ("hits","calls","trace")],"decision")
    changed = sum(result["traffic"]["feedback"])
    unique = sum(ref["announced"])-ref["duplicate"]
    if mode>=3:
        plan = json.loads((HERE/"desk_lazy.json").read_bytes())
        want = plan[str(o)+"."+model+".2"][("lazy","light")[mode-3]]
        expected = want["bytes"]
        need(result["bytes"]==want["deployed"],"overall")
    else:
        expected = [0,2*576*N*16+2*N*unique,2*(N*unique-sum(ref["announced"]))][mode]
    need(changed==expected,"traffic")
    return result


def run(args,pilot,demand=False):
    table,paths,lock = build(args)
    need(lock==json.loads((HERE/"desk_proposals.json").read_bytes()),"inputs")
    old = json.loads((HERE/"desk_online.json").read_bytes())
    order = [(model,m) for m in ((2,3,4) if demand else range(3)) for model in ("five","bp_m")]
    tests = {}
    for turn,o in enumerate(ORDERS[:1] if pilot else ORDERS):
        for model,m in order[turn:]+order[:turn]:
            name = str(o)+"."+model+"."+str(m)
            ref = simulate(table,paths,o,N,bool(m),model)
            if m or model=="five":
                need(ref==old[str(o)][f"8.{int(bool(m))}.{model}"],"locked reference")
            tests[name] = case(table,paths,o,model,m,ref)
    return tests


if __name__=="__main__":
    print(json.dumps(run(sys.argv[1:6],"--smoke" in sys.argv,"--demand" in sys.argv),separators=(",",":")))
