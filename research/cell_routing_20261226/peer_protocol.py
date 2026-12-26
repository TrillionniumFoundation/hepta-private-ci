"""Single-process synchronous simulator over independently executed, immutable episodes."""
from base64 import b64decode
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys
import zlib

from peer_agent import (Codec,accept,acknowledge,basis_for,canonical,digest,require,response,task)

HERE = Path(__file__).resolve().parent
SOURCE = "285043fd6f9011a2d7db9d7060353a0e0e79bfe5a0c6e645cd06c1080085d539"
SCHEDULES = ("none","full","adjacent","random","cube","cached","loss")
WIDTHS = (1,4,16,64)
DIST = ("stream","grouped")
BLOCK = 512
COUNTS = ("success","questions","calls","writes","contacts","packets","delivered",
          "offered","received","new","payload","acks","bytes","complete","id","dev","long","retry")
LOG = (*COUNTS,"round","states","steps")


def load():
    data = (HERE/"peer_data.json").read_bytes()
    require(sha256(data).hexdigest()==SOURCE,"transitions")
    f = json.loads(data)
    r = f["rows"]
    raw = zlib.decompress(b64decode(r["packed"],validate=True))
    require(sha256(raw).hexdigest()==r["digest"] and len(raw)==8*BLOCK*38,"projection")
    require(r["panels"]==["id","dev","long","retry"],"panels")
    return [Codec(basis_for(f["basis"],i)) for i in range(3)],raw,r["final"]


def assignments(raw,mode,group,n):
    require(group in range(8) and mode in DIST and n in WIDTHS,"assignment")
    a = list(range(BLOCK*group,BLOCK*(group+1)))
    rounds = BLOCK//n
    if mode=="grouped":
        a.sort(key=lambda t:raw[38*t:38*t+2])
        a = [a[i*rounds+j] for j in range(rounds) for i in range(n)]
    return [a[i:i+n] for i in range(0,BLOCK,n)]


def frame(raw,event,model):
    start = event*38+2+12*model
    return raw[start:start+12]


def draw(group,n,r,a,b=0):
    return sha256(canonical([52859,group,n,r,a,b])).digest()


def contacts(rule,group,n,r):
    if n==1 or rule=="none":
        return []
    if rule=="full":
        return [(i,j,True) for i in range(n) for j in range(i+1,n)]
    if rule in ("random","adjacent"):
        order = (sorted(range(n),key=lambda i:draw(group,n,r,i)) if rule=="random"
                 else [(i+r%2)%n for i in range(n)])
        return [(i,j,True) for i,j in zip(order[::2],order[1::2])]
    require(rule in ("cube","cached","loss"),"rule")
    dimension = 1<<(r%(n.bit_length()-1))
    return [(i,i^dimension,rule!="loss" or draw(group,n,r,i,i^dimension)[0]>=64)
            for i in range(n) if i<i^dimension]


def replay(world,mode,group,n,rule,observer=None):
    models,raw,held = world
    plan = assignments(raw,mode,group,n)
    ids = [(group+i)%3 for i in range(n)]
    nodes = [models[i] for i in ids]
    weights = [(0,0)]*n
    acked = [[0]*n for _ in range(n)]
    cache = rule in ("cached","loss")
    metrics = Counter()
    first = None
    history = sha256()
    for r,batch in enumerate(plan):
        feed = []
        for i,t in enumerate(batch):
            weights[i],log = task(nodes[i],weights[i],frame(raw,t,ids[i]))
            feed.append([t,*log])
            metrics["success"] += log[1]
            metrics["questions"] += int(bool(log[2]))
            metrics["calls"] += log[3]
            metrics["writes"] += log[4]
        # Snapshot is immutable through all sends. No forwarded arrival in the same round.
        snapshot = tuple(weights)
        links = contacts(rule,group,n,r)
        metrics["contacts"] += len(links)
        sends = []
        for a,b,ok in links:
            for i,j in ((a,b),(b,a)):
                p = response(nodes[i],snapshot[i],i,j,r,acked[i][j] if cache else 0)
                if p:
                    sends.append((i,j,p,ok))
        wire = []
        for i,j,packet,ok in sends:
            metrics["packets"] += 1
            metrics["payload"] += len(packet)
            size = (len(packet)-24)//16
            metrics["offered"] += size
            ack = b""
            if ok:
                before = nodes[j].inspect(weights[j])
                weights[j],bits,ack = accept(nodes[j],weights[j],i,j,r,packet)
                require(ack==acknowledge(i,j,r),"ack")
                metrics["delivered"] += 1
                metrics["received"] += size
                metrics["new"] += (bits&~before).bit_count()
                metrics["acks"] += len(ack)
                if cache:
                    acked[i][j] |= bits
                    acked[j][i] |= bits
            if observer is not None:
                wire.append([i,j,packet.hex(),ack.hex()])
        states = [c.inspect(w) for c,w in zip(nodes,weights)]
        history.update(canonical([feed,states]))
        if first is None and min(states)==3:
            first = r+1
        if observer is not None:
            observer(dict(turn=r,events=feed,local=list(snapshot),states=states,links=links,wire=wire))
    metrics["bytes"] = metrics["payload"]+metrics["acks"]
    metrics["complete"] = states.count(3)
    require(metrics["questions"]+metrics["new"]==sum(m.bit_count() for m in states),"inventory")
    require(metrics["bytes"]==24*metrics["packets"]+16*metrics["offered"]+8*metrics["delivered"],"traffic")
    for i,state in enumerate(states):
        for p,succ in zip(COUNTS[-4:],held[4*ids[i]+state]):
            metrics[p] += succ
    return [*[metrics[k] for k in COUNTS],first,bytes(states).hex(),history.hexdigest()]


def run(world):
    data = {}
    for mode in DIST:
        for n in WIDTHS:
            for rule in SCHEDULES:
                key = f"{mode}_{n}_{rule}"
                lines = [replay(world,mode,g,n,rule) for g in range(8)]
                data[key] = lines
                if rule=="cached" or n==1:
                    base = data[f"{mode}_{n}_"+("cube" if rule=="cached" else "none")]
                    for v,b in zip(lines,base):
                        require(v[:4]==b[:4] and v[13:]==b[13:] and v[12]<=b[12],"equivalence")
    return dict(fields=LOG,runs=data)


def summarize(obj):
    require(tuple(obj["fields"])==LOG,"format")
    for key,rows in obj["runs"].items():
        require(len(rows)==8,"group")
        sums = {k:sum(v[j] for v in rows) for j,k in enumerate(COUNTS)}
        times = [v[LOG.index("round")] for v in rows]
        yield key,dict(**sums,rounds=times,censored=times.count(None))


if __name__=="__main__":
    if len(sys.argv)==1:
        print(canonical(run(load())).decode())
    else:
        print(canonical(dict(summarize(json.loads(Path(sys.argv[1]).read_bytes())))).decode())
