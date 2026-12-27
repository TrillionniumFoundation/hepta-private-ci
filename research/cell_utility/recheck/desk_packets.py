"""Independent implementation with explicit per-recipient serialization."""
from collections import Counter
from fractions import Fraction as F
from pathlib import Path
import struct
import json
import sys
from random import Random
from .desk_proposals import build
from .wide_archive import digest
from .wide_peer import need

HERE = Path(__file__).parent
HEAD = struct.Struct("<4sIHHI")
HUB = 65535
FIVE = ("local","joined","s","q","m")


def pack(round_no,src,dst,facts):
    if not facts:
        return b""
    payload = bytes(v for p in sorted(facts) for v in p)
    return HEAD.pack(b"DCK1",round_no,src,dst,len(facts))+payload


def unpack(wire,round_no,src,dst):
    if not wire:
        return set()
    need(len(wire)>=HEAD.size,"short")
    tag,r,i,j,n = HEAD.unpack_from(wire)
    need((tag,r,i,j)==(b"DCK1",round_no,src,dst) and 0<n<=300 and len(wire)==16+2*n,"boundary")
    values = list(zip(wire[16::2],wire[17::2]))
    need(all(x<60 and a<10 for x,a in values) and sorted(set(values))==values,"facts")
    return set(values)


def pick(opts,state,x,used,mode):
    possible = [k for k in range(5) if k not in used and (x,k) not in state]
    cert = [k for k in range(5) if (x,5+k) in state]
    if cert:
        need(len(cert)==1 and cert[0] in possible,"inconsistent")
        return cert[0]
    need(possible,"empty")
    votes = [] if mode=="blind" else [opts[k][x] for k in ([mode] if mode in opts else FIVE)]
    if mode=="one_vote":
        votes = list(dict.fromkeys(votes))
    top = max(votes.count(v) for v in possible)
    return next(v for v in votes+possible if v in possible and votes.count(v)==top)


def replay(opts,paths,order,n,shared,mode):
    idx = list(range(4608))
    if order=="reverse":
        idx.reverse()
    elif order!="forward":
        Random(int(order)).shuffle(idx)
    sent = [0]*n
    unique = [0]*n
    memory = [set() for _ in range(n)]
    seen = [set() for _ in range(n)]
    net = packets = calls = hits = repeat = held = observed = first = wrong = cold = 0
    logs = []
    styles = [[0,0] for _ in range(12)]
    steps = [[0,0] for _ in range(12)]
    wires = []
    for rd in range(4608//n):
        tx = []
        for i in range(n):
            j = rd*n+i
            path = idx[j]
            label,sequence = paths[path]
            here = memory[i]
            own = set()
            used = set()
            acts = []
            c = 0
            for x,want in sequence:
                if not any((x,k) in here for k in range(10)):
                    cold += 1
                held += any((x,k) in here for k in range(5,10))
                observed += 1
                a = pick(opts,here,x,used,mode)
                ok = a==want
                if x not in seen[i]:
                    first += 1
                    wrong += not ok
                    seen[i].add(x)
                if mode!="frozen" and (mode!="success" or ok):
                    own.add((x,a+5*int(ok)))
                acts.append(a)
                c += a!=4
                if not ok or a==4:
                    break
                used.add(a)
            tx.append(own-here)
            sent[i] += len(tx[-1])
            logs.append([path,acts,int(ok)])
            for row in (styles[label],steps[j//384]):
                row[0] += ok
                row[1] += c
            calls += c
            hits += ok
        if shared and n>1:
            up = [pack(rd,i,HUB,x) for i,x in enumerate(tx)]
            counter = Counter(p for i,w in enumerate(up) for p in unpack(w,rd,i,HUB))
            repeat += sum(k-1 for k in counter.values())
            down = []
            for i,own in enumerate(tx):
                unique[i] += sum(counter[p]==1 for p in own)
                wire = pack(rd,HUB,i,set(counter)-own)
                down.append(wire)
                memory[i].update(own)
                memory[i].update(unpack(wire,rd,HUB,i))
            for w in up+down:
                net += len(w)
                if w:
                    packets += 1
                    wires.append(w.hex())
            need(all(x==memory[0] for x in memory),"synchronization")
        else:
            for i,row in enumerate(tx):
                unique[i] += len(row)
                memory[i].update(row)
    result = dict(hits=hits,calls=calls,net=100*hits-calls,cold=cold,first=first,
                  first_error=wrong,confirmed=held,observed=observed,announced=sent,
                  exclusive=unique,duplicate=repeat,packets=packets,bytes=net,
                  styles=styles,blocks=steps,trace=digest(logs))
    return result,digest(wires)


def verify(inputs):
    opts,paths,lock = build(inputs)
    need(lock==json.loads((HERE/"desk_proposals.json").read_bytes()),"source")
    prior = json.loads((HERE/"desk_online.json").read_bytes())
    results = {}
    checks = 0
    for order,runs in prior.items():
        wires = {}
        for key,old in runs.items():
            n,shared,mode = key.split(".")
            rec,h = replay(opts,paths,order,int(n),int(shared),mode)
            need(rec==old,key)
            if int(n)>1 and shared=="1":
                wires[key] = h
            checks += 1
        b,local = runs["8.1.five"],runs["8.0.five"]
        margin = b["net"]-local["net"]
        best = max((x["net"],k) for k,x in runs.items() if k.startswith("8.1.") and k!="8.1.five")
        changes = [100*(u-v)+y-x for (u,x),(v,y) in zip(b["styles"],local["styles"],strict=True)]
        need(sum(changes)==margin and margin==100*(b["hits"]-local["hits"])+local["calls"]-b["calls"],
             "net cost")
        results[order] = dict(shared_gain=margin,groups=changes,best=best[1],relative=b["net"]-best[0],
                              limit=str(F(margin,b["bytes"])),packets=wires)
    need(checks==120 and len(results)==5,"suite")
    return dict(results=results,paths=4608*checks,checks=checks,network=False)


if __name__=="__main__":
    print(json.dumps(verify(sys.argv[1:]),indent=2,sort_keys=True))
