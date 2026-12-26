"""Recompute every fit optimum and every test ceiling via the public interpreter."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from threadpoolctl import threadpool_limits

from .cold import pools
from .interval import quantized, selected, L
from .fit import bp, pack, SEEDS
from .stream import fresh, init, insert
from .score import HERE
from .source import get, need


def public(path):
    p = path/"abstention_edit.py"
    need(sha256(p.read_bytes()).hexdigest()=="d3a738d3b817df0c52d616a18d411b70ff216dddbf0dea9e170b43819ef87e67")
    sys.path.insert(0,str(path.resolve()))
    import abstention_edit
    need(Path(abstention_edit.__file__).resolve()==p.resolve())
    return abstention_edit


def traces(q,y,o):
    points = list(zip(y.tolist(),q.tolist(),strict=True))
    for a,b in zip(o[:-1],o[1:],strict=True):
        yield points[a:b]


def verify(out,api):
    source = (HERE/"interval.json").read_bytes()
    expected = json.loads(source)
    windows,test = pools(out)
    blocks = pack(out,0)
    o = [get(out,i)["offset"] for i in range(16)]
    counts = dict(fits=0,ceilings=0,train_traces=0,train_positions=0,seen=0)
    for seed in SEEDS:
        base = bp(blocks[:1],seed)
        s,head = init(base[0],blocks,range(1))
        m = dict(initial=base,frozen=head,increment=head,once=base,eight=base)
        cached = {"initial":[], "frozen":[]}
        for n in range(1,17):
            for k,p in m.items():
                chunks = cached.get(k,[])
                for j in range(len(chunks),n):
                    x,y = blocks[j]
                    q,_ = quantized(p,x)
                    chunks.append(api.summarize(traces(q,y,o[j]),L))
                a = api.join(chunks)
                b,c = api.solve(a)
                gold = expected[str(seed)]["batches"][str(n)][k]
                need(dict(trace=list(b),step=list(c))==gold["learned"])
                panel = windows[n] if n<16 else test
                q,y,offset,_ = selected(panel,p)
                z = api.summarize(traces(q,y,offset),L)
                need(list(api.solve(z)[0])==gold["retrospective"])
                d = gold["deficit"]
                need(z["possible"]+d["wrong_class"]+d["conflict"]==z["traces"])
                counts["fits"]+=1
                counts["ceilings"]+=1
                counts["train_traces"]+=a["traces"]
                counts["train_positions"]+=a["positions"]
                counts["seen"]+=z["traces"]
            if n<16:
                m["increment"] = insert(s,n,blocks[n])
                m["once"] = fresh(m["once"],blocks[n],seed,n,epochs=1)
                m["eight"] = fresh(m["eight"],blocks[n],seed,n)
        print("verified",seed,file=sys.stderr,flush=True)
    need(counts["fits"]==counts["ceilings"]==240)
    return dict(sha256=sha256(source).hexdigest(),counts=counts)


if __name__=="__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(verify(Path(sys.argv[1]),public(Path(sys.argv[2]))),indent=2,sort_keys=True))
