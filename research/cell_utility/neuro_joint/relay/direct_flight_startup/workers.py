"""Isolated synthetic sessions over existing ordered socket pairs."""
import json
from multiprocessing import get_context
import socket
from ..direct_flight.run import tick,elapsed
from ..direct_flight.simulator import check,encode,digest
from ..direct_flight_delta.codec import combine
from ..direct_flight_ipc.workers import child_cpu
from ..direct_flight_mesh.workers import Line
from .codec import start,scatter,LIMIT


def changes(i,t):
    return ((3*i+t)%8) << (3*((t*7+i)%128))


def traffic(i,lines,initial):
    state = initial
    bids = (),{},{}
    history = []
    for t in range(1,145):
        if i:
            ch = lines[0]
            value = changes(i,t)
            ch.data(t,bids,value)
            msg = ch.get(t)
            check(msg[:4]==("data",*bids),"support response")
            state ^= value ^ msg[4]
        else:
            values = [changes(i,t)]+[None]*7
            for peer,line in lines.items():
                msg = line.get(t)
                check(msg[:4]==("data",*bids),"support input")
                values[peer] = msg[4]
            state,_,*masks = combine(state,values)
            for peer,line in lines.items():
                line.data(t,bids,masks[peer])
        history.append(state)
    for ch in lines.values():
        ch.finish()
    return digest(history)


def execute(i,mode,tape,streams,omit,reverse):
    records = []
    clocks = [0,0]
    for ordinal,seed,active,full in tape:
        tag = bytes.fromhex(digest(["startup",mode,ordinal]))
        lines = {k:Line(s,i,k,{}) for k,s in streams.items()}
        before = tick()
        value,suppliers = start(i,mode,lines,tag,seed,active,omit)
        clocks = [a+b for a,b in zip(clocks,elapsed(before),strict=True)]
        path = traffic(i,lines,value) if full else None
        for line in lines.values():
            line.phase = "close"
            if i:
                line.consume(6,tag)
            else:
                line.publish(6,tag)
        opening = [sum(l.count[k][j] for l in lines.values() for k in ("open","close")) for j in (0,1)]
        total = [sum(l.stats[k] for l in lines.values()) for k in ("sent","received")]
        records.append([value,suppliers,path,*opening,*total])
    return [records,clocks]


def peer(i,mode,tape,pairs,sender,omit,reverse):
    try:
        for j,(a,b) in enumerate(pairs,1):
            a.close()
            if j!=i:
                b.close()
        out = execute(i,mode,tape,{0:pairs[i-1][1]},omit,reverse)
        sender.send_bytes(encode(out))
    except (OSError,EOFError,ValueError) as e:
        try:
            sender.send_bytes(encode({"failed":str(e)}))
        except OSError:
            pass
    finally:
        sender.close()


def scenario(count):
    check(2<=count<=256,"session count")
    tape = [[] for _ in range(8)]
    expected = []
    for j in range(count):
        # The assignment tape is evaluator-side. The worker API receives its own bit.
        mask = (137*j+19)%256
        value = 0
        full = j in (0,1,127,255)
        for i in range(8):
            word = (0 if j==0 else LIMIT-1 if j==1 else
                    (3797100137*(j+1)*(i+191)+2799271*(i+7))%LIMIT)
            shard = scatter(i,word)
            tape[i].append((j,shard,bool(mask>>i&1),full))
            value |= shard
        expected.append((mask,value,full))
    return tape,expected


def launch(mode,count,reverse=False,omitted=0):
    tape,expected = scenario(count)
    if reverse:
        for row in tape:
            row.reverse()
        expected.reverse()
    ctx = get_context("fork")
    before,kids = tick(),child_cpu()
    pairs = [socket.socketpair(socket.AF_UNIX,socket.SOCK_STREAM) for _ in range(7)]
    workers,readers = [],[]
    try:
        for i in range(1,8):
            rx,tx = ctx.Pipe(duplex=False)
            p = ctx.Process(target=peer,args=(i,mode,tape[i],pairs,tx,i==omitted,reverse))
            p.start()
            tx.close()
            workers.append(p)
            readers.append(rx)
        for a,b in pairs:
            b.close()
        order = range(7,0,-1) if reverse else range(1,8)
        streams = {i:pairs[i-1][0] for i in order}
        outputs = [execute(0,mode,tape[0],streams,False,reverse)]
        for reader in readers:
            check(reader.poll(60),"late instrumentation")
            row = json.loads(reader.recv_bytes())
            check(type(row) is list,"child failed")
            outputs.append(row)
        for p in workers:
            p.join(60)
            check(p.exitcode==0,"worker status")
    finally:
        for a,b in pairs:
            a.close()
            b.close()
        for pipe in readers:
            pipe.close()
        for p in workers:
            if p.is_alive():
                p.terminate()
                p.join()
    wall,cpu = elapsed(before)
    times = dict(wall=wall,parent=cpu,children=child_cpu()-kids,
                 root_start=outputs[0][1][0],start_cpu=sum(v[1][1] for v in outputs))
    summary = []
    for j,(mask,value,full) in enumerate(expected):
        records = [o[0][j] for o in outputs]
        check(all(v[0]==value for v in records),"common warm support")
        check(all(v[1] is None for v in records[1:]),"no status broadcast")
        check(records[0][1]==(mask if mode not in ("dense","packed") else None),"status")
        check(all(v[2]==records[0][2] and bool(v[2])==full for v in records),"matching support history")
        check(sum(x[5] for x in records[1:])==records[0][6] and
              sum(x[6] for x in records[1:])==records[0][5],"read all bytes")
        amount,operations,total = (sum(v[a] for v in records) for a in (3,4,5))
        expected_amount = 3080-336*int(mode not in ("dense","dense_status"))+14*int(mode.endswith("_status"))
        check(amount==expected_amount and operations==56+14*int(mode.endswith("_status")),"all costs")
        check((total>amount)==full,"support-only exchanges")
        summary.append([mask,value,records[0][2],total-amount])
    return dict(receipt=digest(sorted(summary)),bytes=amount,writes=operations,
                full=sum(bool(r[2]) for r in summary),sessions=count,
                subsequent=sum(v[3] for v in summary)),times
