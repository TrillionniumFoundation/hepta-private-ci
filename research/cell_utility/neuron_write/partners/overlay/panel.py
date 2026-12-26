"""Replay logical queries independent of forwarding. Entirely public, no learned labels in the addresses."""
from hashlib import sha256

from ...context.boundary import Clause
from ...context.route import EMPTY
from ...directory.routing import entry,need,request,resolve,serve
from ..policy import SIZE,WIDTH,MODES,demand
from .book import Book,MODES as INDEX,register
from .topology import ALL


def source(folder,model,repo):
    from ..train import train,identity,HERE
    from ..run import evidence,lookups
    import json
    lock,(cases,table,net,tok) = train(folder,model,repo)
    del net,tok
    prior = json.loads((HERE/"results.json").read_bytes())
    need(identity(lock)==prior["lock"])
    ext,old,sig = evidence(folder)
    need(sig==prior["test_examples"])
    def make(e):
        take = SIZE*WIDTH
        group = cases[e*take:(e+1)*take]
        gates = [Clause(group[i*WIDTH:i*WIDTH+WIDTH],table) for i in ALL]
        inputs = list(lookups(group,table,ext))
        need(len(inputs)==take*12)
        return gates,inputs
    return lock["seed"],make


def batches(rows,seed,e,mode):
    calls = demand(seed,mode,e)
    tasks = [[] for _ in ALL]
    expected = {}
    for q,(o,j,kind,text,hits) in enumerate(rows):
        i = calls[o,j] if kind=="remote" else o
        tasks[i].append((q,text))
        expected[q] = hits
    need(all(len(g)==WIDTH*12 for g in tasks))
    return tasks,expected


def receipt(rows):
    digest = sha256()
    for j,x in sorted(rows.items()):
        digest.update(str((j,sorted(x.items()))).encode())
    return digest.hexdigest()


def logical(gates,rows,seed,e):
    v = e+1
    local = {i:(v,g) for i,g in enumerate(gates)}
    expected = {q:hits for q,(*_,hits) in enumerate(rows)}
    old = receipt(expected)
    for key in INDEX:
        regs = [register(key,i,v,g) for i,g in enumerate(gates)]
        index = Book(key,regs,v)
        full = [index.query(o,text)|{o} for o,_,_,text,_ in rows]
        # Reconstruct the caller-independent matching set using only the directory.
        # A registering owner is not automatically present for neighboring queries.
        for q,(o,_,_,text,_) in enumerate(rows):
            if o not in index.query((o+1)%SIZE,text):
                full[q].discard(o)
        for mode in MODES:
            tasks,_ = batches(rows,seed,e,mode)
            packets,observed = [],{}
            for i in ALL:
                for q,text in tasks[i]:
                    peers = full[q]-{i}
                    plan = dict.fromkeys(sorted(peers),v)
                    frames = []
                    for j in sorted(peers):
                        body = request(q,i,j,v,text.encode("utf8"))
                        reply = serve(body,local)
                        frames.append(reply)
                        packets.append((i,j,len(body),len(reply)))
                    merged = resolve(q,i,plan,frames)
                    own = entry(gates[i],i,text)
                    if own!=EMPTY:
                        merged[i] = own
                    need(merged==expected[q] and q not in observed)
                    observed[q] = merged
            need(receipt(observed)==old)
            yield key,mode,tuple(map(len,regs)),packets,old
