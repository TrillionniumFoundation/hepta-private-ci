"""Current-symbol evidence, decided before revealing any new service result."""
from collections import Counter, defaultdict
import json
from pathlib import Path
import sys
from .desk_online import priorities, action, shuffled, update, ORDERS
from .desk_proposals import build
from .wide_archive import digest
from .wide_peer import need

HERE = Path(__file__).resolve().parent


def pack(mask):
    no,yes = mask&31,mask>>5
    need(0<mask<1024 and no!=31 and yes.bit_count()<=1 and not no&yes,"mask")
    return bytes([(yes.bit_length()<<5)|no])


def unpack(b):
    need(len(b)==1 and b[0]<192,"one byte")
    c = b[0]>>5
    m = (b[0]&31) | ((16<<c) if c else 0)
    need(pack(m)==b,"canonical")
    return m


def proposal(ranks,x,used,g,local):
    a = action(ranks[x],g,used)
    return pack(g) if a!=action(ranks[x],local,used) else b""


def light(ranks,x,used,g,confirmed):
    if not g or confirmed>>x&1:
        return b""
    return pack(g) if action(ranks[x],g,used)!=action(ranks[x],0,used) else b""


def minimum(order,rows):
    # Arbitrary advance delivery, including every proper subset of old evidence.
    dp = {0:0}
    for g,used,target,own in rows:
        nxt = {}
        for local,cost in dp.items():
            extra = g&~local
            subset = extra
            while True:
                z = local|subset
                good = z>>5
                if good:
                    choice = good.bit_length()-1
                else:
                    choice = next(i for i in order if not (z|used)&(1<<i))
                if choice==target:
                    key = z|own
                    nxt[key] = min(nxt.get(key,len(rows)+1),cost+int(bool(subset)))
                if subset==0:
                    break
                subset = (subset-1)&extra
        dp = nxt
    return min(dp.values())


def play(table,paths,o,model,lite,base):
    ids = shuffled(o,len(paths))
    r = priorities(table,model)
    glob = [0]*60
    locals_ = [[0]*60 for _ in range(8)]
    confirmed = [0]*8
    archive = []
    rows = defaultdict(list)
    sent = Counter()
    hits = calls = steps = bits = 0
    for start in range(0,len(ids),8):
        fresh = set()
        for i,idx in enumerate(ids[start:start+8]):
            p = paths[idx][1]
            need(len({x for x,_ in p})==len(p),"distinct symbols")
            used = 0
            seq = []
            peer = locals_[i]
            for x,goal in p:
                g,k = glob[x],peer[x]
                need((k&~g)==0 and bool(confirmed[i]>>x&1)==bool(k>>5),"prior")
                packet = (light(r,x,used,g,confirmed[i]) if lite else proposal(r,x,used,g,k))
                if packet:
                    m = unpack(packet)
                    need(not m&~g,"premature")
                    bits += (m&~k).bit_count()
                    peer[x] |= m
                    sent[i,x] += 1
                a = action(r[x],peer[x],used)
                need(a==action(r[x],g,used),"action")
                steps += 1
                seq.append(a)
                calls += a!=4
                ok = a==goal
                v = a+5*int(ok)
                rows[i,x].append((g,used,a,1<<v))
                fresh.add((x,v))
                update(peer,[(x,v)])
                if peer[x]>>5:
                    confirmed[i] |= 1<<x
                if not ok or a==4:
                    break
                used |= 1<<a
            hits += ok
            archive.append([idx,seq,int(ok)])
        update(glob,fresh)
    trace = digest(archive)
    need([hits,calls,trace]==[base[k] for k in ("wins","calls","trace")],"prior trace")
    optimum = {(i,x):minimum(r[x],events) for (i,x),events in rows.items()}
    need(all(sent[k]>=v if lite else sent[k]==v for k,v in optimum.items()),"optimality")
    missing = [sum((g&~p).bit_count() for g,p in zip(glob,peer)) for peer in locals_]
    total = sum(sent.values())
    return dict(hits=hits,calls=calls,steps=steps,net=100*hits-calls,trace=trace,
                bytes=total,minimum=sum(optimum.values()),new_facts=bits,absent=missing,
                streams=len(rows),served=len(sent),knowledge=sum(x.bit_count() for x in glob),
                deployed=base["bytes"]-base["traffic"]["feedback"][1]+total)


def run(args):
    table,paths,lock = build(args)
    need(lock==json.loads((HERE/"desk_proposals.json").read_bytes()),"prior")
    base = json.loads((HERE/"desk_pipe.json").read_bytes())
    out = {}
    for o in ORDERS:
        for model in ("five","bp_m"):
            k = str(o)+"."+model+".2"
            out[k] = {tag:play(table,paths,o,model,j,base[k])
                      for j,tag in enumerate(("lazy","light"))}
    return out


if __name__=="__main__":
    print(json.dumps(run(sys.argv[1:]),sort_keys=True,separators=(",",":")))
