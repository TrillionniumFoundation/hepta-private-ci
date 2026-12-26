"""Run a real local tree, bind each count to a frozen prefix, then replay selected arms."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

from . import infer as i,tree

a,g,r,u,b,k,m,x,check,np,p = i.a,i.g,i.r,i.u,i.b,i.k,i.m,i.x,i.check,i.np,i.p
HERE = a.HERE
FILES = ("lookup.json","law.py","solve.py","tree.py","tree.cc","test_tree.py","infer.py",
         "train.py","evaluate.py","test_infer.py","../student_teacher_exchange/selection.json",
         "../student_teacher_exchange/train.py","../student_teacher_exchange/evaluate.py",
         "../student_teacher_exchange/policies.py","../student_teacher_exchange/results.json")


def identity():
    return {name:x.digest((HERE/name).read_bytes()) for name in FILES}


def sources():
    model = json.loads((HERE/"lookup.json").read_bytes())
    check(model["files"]==a.identity())
    previous = json.loads((r.HERE/"selection.json").read_bytes())
    results = json.loads((r.HERE/"results.json").read_bytes())
    check(results["selection"]==x.digest((r.HERE/"selection.json").read_bytes()))
    seed,digest = g.seed()
    check(previous["files"]==r.identity() and previous["seed"]==digest)
    return model,previous,results,seed


def messages(fn,law,seed,category,threshold):
    # Each row is independent. The workers process each panel under a barrier.
    bits = []
    for j in range(g.PANEL[category]):
        people = g.profiles(seed,category,j)
        actors = g.initial(seed,category,j)
        prefix,_ = g.draw(fn,law,seed,category,j,people,actors,g.PREFIX)
        bits.append((prefix==4).sum(axis=1)>=threshold)
    return np.asarray(bits,dtype=np.uint8)


def decode(source,n,reference):
    raw = source.read(n*r.PANEL_BYTES)
    check(x.digest(raw)==reference["choices"] and len(raw)==n*r.PANEL_BYTES)
    return np.frombuffer(raw,dtype="<u2").reshape(n,m.P,r.WIDTH)


def run(source,target):
    files = identity()
    start = x.source.timestamp()
    model,previous,results,seed = sources()
    projection,history,(earlier,_,(_,structure,archive)) = r.sources()
    law = g.tables(projection)
    lookup = a.restore(model["lookup"])
    clocks = {}
    reports = {}
    whole = sha256()
    noted = x.source.timestamp()
    with g.library() as (draw,draw_cc), u.a.library() as (compute,response_cc), b.c.library() as (dll,risk_cc), tree.compiled() as (exe,cc):
        check(draw_cc==projection["compiler"] and response_cc==history["compiler"] and risk_cc==earlier["compiler"])
        clocks["build"] = p.interval(noted)
        table,report,clocks["prepare"] = b.prepare(dll,compute,earlier)
        check(report==history["profiles"])
        for category,n in g.PANEL.items():
            u.relative.cache_clear()
            old = decode(source,n,previous["conditions"][category])
            begin = x.source.timestamp()
            bits = messages(draw,law,seed,category,model["selected"])
            costs = dict(bits_and_draw=p.interval(begin))
            peers,costs["tree"] = tree.exchange(exe,bits)
            fresh,observed = sha256(),sha256()
            for j in range(n):
                output,codes,phases = i.trial(draw,law,seed,category,j,table,peers[j],lookup,old[j])
                raw = output.tobytes()
                target.write(raw)
                whole.update(raw)
                fresh.update(raw)
                observed.update(codes.tobytes())
                for key,row in phases.items():
                    costs.setdefault(key,Counter()).update(row)
            check(observed.hexdigest()==previous["conditions"][category]["observations"])
            costs["total"] = p.interval(begin)
            clocks[category] = costs
            reports[category] = dict(choices=fresh.hexdigest(),all_bits=x.digest(bits.tobytes()),
                                     peers=x.digest(peers.tobytes()),emitted=int(bits.sum()),ledger=tree.traffic(n))
            print(category,n,round(costs["total"]["wall"]/1e9,3),file=sys.stderr,flush=True)
    check(source.read(1)==b"" and files==identity())
    clocks["all"] = p.interval(start)
    return dict(files=files,compiler=cc,seed=previous["seed"],threshold=model["selected"],
                choices=whole.hexdigest(),conditions=reports),clocks


if __name__=="__main__":
    with Path(sys.argv[2]).open("rb") as old,Path(sys.argv[3]).open("xb") as new:
        report,cost = run(old,new)
    with Path(sys.argv[1]).open("x") as clock:
        print(json.dumps(cost,indent=2,sort_keys=True),file=clock)
    print(json.dumps(report,indent=2,sort_keys=True))
