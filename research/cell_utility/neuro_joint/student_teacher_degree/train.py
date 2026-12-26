"""Match each synthetic tape across seven nested peer sets. Emit no hidden utilities."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json
import sys

from . import laws as a,forest
from ..student_teacher_bit import train as bit

x,p,check,np,HERE = a.x,a.p,a.check,a.np,a.HERE
i,g,r,u,b,k,m = bit.i,bit.g,bit.r,bit.u,bit.b,bit.k,bit.m
K = a.DEGREES
FILES = ("lookup.json","laws.py","forest.py","forest.cc","test_forest.py","train.py",
         "evaluate.py","test_train.py","../student_teacher_bit/selection.json",
         "../student_teacher_bit/results.json","../student_teacher_bit/train.py",
         "../student_teacher_bit/infer.py","../student_teacher_bit/evaluate.py")


def identity():
    return {name:x.digest((HERE/name).read_bytes()) for name in FILES}


def sources():
    original,previous,results,seed = bit.sources()
    reference = json.loads((bit.HERE/"selection.json").read_bytes())
    outcome = json.loads((bit.HERE/"results.json").read_bytes())
    check(reference["files"]==bit.identity() and reference["seed"]==previous["seed"])
    check(outcome["selection"]==x.digest((bit.HERE/"selection.json").read_bytes()))
    model = json.loads((HERE/"lookup.json").read_bytes())
    check(model["files"]==a.identity() and model["threshold"]==original["selected"]==reference["threshold"])
    check(model["degree"]["47"]["lookup"]==original["lookup"])
    return model,previous,results,seed,reference,outcome


def choose(mass,weighted,peers,models,index):
    chosen = {}
    clock = {}
    first = index%len(K)
    for degree in K[first:]+K[:first]:
        start = x.source.timestamp()
        joint = mass*models[degree][peers[degree]] if degree else mass
        weights = b.rounded(joint/joint.sum(axis=1,keepdims=True))
        chosen[degree] = np.array([b.best(row)[0] for row in u.amounts(weights,weighted)],dtype=np.int32)
        clock[str(degree)] = p.interval(start)
    return np.column_stack([chosen[degree] for degree in K]),clock


def trial(draw,law,seed,category,j,table,peers,models):
    start = x.source.timestamp()
    people = g.profiles(seed,category,j)
    actors = g.initial(seed,category,j)
    prefix,current = g.draw(draw,law,seed,category,j,people,actors,g.PREFIX)
    elapsed = dict(generate=p.interval(start))
    start = x.source.timestamp()
    histograms = i.profiles(prefix)
    words = np.asarray([int.from_bytes(b.q.c.pack(h),"little") for h in histograms],dtype=np.int32)
    mass = np.stack([u.relative(h) for h in histograms])*(np.asarray(a.a.BASE,dtype=k.F)/a.a.D)
    indices = [rows[words] for rows in table.words]
    answers = np.stack([t[h] for t,h in zip(table.answers,indices,strict=True)],axis=1)
    weighted = answers.astype(np.int64)*np.asarray(b.a.MARGINS,dtype=np.int64)
    prices = np.column_stack([t[h] for t,h in zip(table.prices,indices,strict=True)])
    elapsed["common"] = p.interval(start)
    start = x.source.timestamp()
    flags = np.asarray([h[4]>=6 for h in histograms],dtype=np.uint8)
    elapsed["flags"] = p.interval(start)
    check(np.array_equal(flags.sum()-flags,peers[47][j]))
    arms,times = choose(mass,weighted,{v:data[j] for v,data in peers.items()},models,j)
    elapsed.update(times)
    start = x.source.timestamp()
    suffix,_ = g.draw(draw,law,seed,category,j,people,current,g.CONTINUE)
    possible,_ = b.decide(table.policy,prices,suffix[:,:-1])
    first = np.where(arms>=0,possible[np.arange(m.P)[:,None],arms],0)
    elapsed["suffix"] = p.interval(start)
    encoded = np.stack((first,arms+1),axis=-1).astype("<u2")
    return encoded,np.hstack((prefix,suffix)),elapsed


def endpoints(data,local,all_bits):
    n=len(data)
    check(data.shape==(n,m.P,len(K),2) and local.shape==(n,m.P,r.WIDTH) and all_bits.shape==(n,m.P,2))
    check(np.array_equal(data[:,:,0,0],local[:,:,u.METHODS.index(u.SOLO)]))
    check(np.array_equal(data[:,:,0,1],local[:,:,len(u.METHODS)+u.MODES.index(u.SOLO)]))
    check(np.array_equal(data[:,:,-1],all_bits))


def run(source,one,target):
    files = identity()
    start = x.source.timestamp()
    model,previous,_,seed,reference,_ = sources()
    projection,history,(earlier,_,_) = r.sources()
    law = g.tables(projection)
    models = {v:a.lookup(model["degree"][str(v)]["lookup"]) for v in K if v}
    clocks,reports = {},{}
    whole,bit_sum = sha256(),sha256()
    noted = x.source.timestamp()
    with g.library() as (draw,draw_cc), u.a.library() as (compute,response_cc), b.c.library() as (dll,risk_cc), forest.compiled() as (exe,cc):
        check(draw_cc==projection["compiler"] and response_cc==history["compiler"] and risk_cc==earlier["compiler"])
        clocks["build"] = p.interval(noted)
        table,report,clocks["prepare"] = b.prepare(dll,compute,earlier)
        check(report==history["profiles"])
        for category,n in g.PANEL.items():
            u.relative.cache_clear()
            old = bit.decode(source,n,previous["conditions"][category])
            ref = reference["conditions"][category]
            control = one.read(n*m.P*4)
            bit_sum.update(control)
            check(x.digest(control)==ref["choices"])
            begin = x.source.timestamp()
            bits = bit.messages(draw,law,seed,category,model["threshold"])
            costs = dict(bits_and_draw=p.interval(begin),tree={})
            check(x.digest(bits.tobytes())==ref["all_bits"])
            peers,ledger = {},{}
            for v in K:
                peers[v],costs["tree"][str(v)] = forest.run(exe,bits,v)
                ledger[str(v)] = dict(**forest.ledger(v,n),digest=x.digest(peers[v].tobytes()))
            check(ledger["47"]["digest"]==ref["peers"])
            observed = sha256()
            data = np.empty((n,m.P,len(K),2),dtype="<u2")
            for j in range(n):
                data[j],codes,clock = trial(draw,law,seed,category,j,table,peers,models)
                observed.update(codes.tobytes())
                for key,row in clock.items():
                    costs.setdefault(key,Counter()).update(row)
            check(observed.hexdigest()==previous["conditions"][category]["observations"])
            endpoints(data,old,np.frombuffer(control,dtype="<u2").reshape(n,m.P,2))
            raw = data.tobytes()
            target.write(raw)
            whole.update(raw)
            costs["total"] = p.interval(begin)
            clocks[category] = costs
            reports[category] = dict(choices=x.digest(raw),observations=observed.hexdigest(),ledger=ledger)
            print(category,n,round(costs["total"]["wall"]/1e9,3),file=sys.stderr,flush=True)
    check(bit_sum.hexdigest()==reference["choices"] and source.read(1)==one.read(1)==b"" and files==identity())
    clocks["all"] = p.interval(start)
    return dict(files=files,compiler=cc,seed=previous["seed"],threshold=model["threshold"],
                choices=whole.hexdigest(),degrees=K,conditions=reports),clocks


if __name__=="__main__":
    with Path(sys.argv[2]).open("rb") as old,Path(sys.argv[3]).open("rb") as bit_file,Path(sys.argv[4]).open("xb") as new:
        report,cost = run(old,bit_file,new)
    with Path(sys.argv[1]).open("x") as clock:
        print(json.dumps(cost,indent=2,sort_keys=True),file=clock)
    print(json.dumps(report,indent=2,sort_keys=True))
