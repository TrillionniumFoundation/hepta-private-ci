"""One-bit posterior vs the self-only and 47-full-prefix methods on identical tapes."""
from fractions import Fraction as Q
from hashlib import sha256
from pathlib import Path
import json
import sys

from . import train as f

i,u,g,p,r,np,check,m,x = f.i,f.u,f.g,f.p,f.r,f.np,f.check,f.m,f.x
e = i.previous


def cost(n,clock,bill,gap):
    devices = n*m.P
    cpu = clock["bit_selection"]["cpu"]-clock["local_selection"]["cpu"]
    network = clock["tree"]["children"]+clock["tree"]["cpu"]
    tau = Q(cpu+network,10**9*devices)
    needed = Q(bill["wire_bytes"],devices)
    return dict(bytes_per_device=str(needed),increment_cpu_seconds=str(tau),
                selection_delta_cpu_seconds=str(Q(cpu,10**9*devices)),tree_cpu_seconds=str(Q(network,10**9*devices)),
                byte_break_even=str(gap/needed),cpu_break_even=str(gap/tau) if tau>0 else None,
                wall_seconds=str(Q(clock["tree"]["wall"],10**9)))


def group(category,seed,gains,old,raw,clock,summary,prior):
    n = g.PANEL[category]
    fresh = np.frombuffer(raw,dtype="<u2").reshape(n,m.P,2).astype(np.int64)
    starts = fresh[:,:,0]
    arms = fresh[:,:,1]-1
    check(arms.min()>=-1 and arms.max()<m.K and ((arms!=-1)|(starts==0)).all())
    population = np.stack([g.profiles(seed,category,j) for j in range(n)])
    local = gains[population]
    score,results = e.evaluate(local,starts)
    results["allocation"] = np.bincount(arms.ravel()+1,minlength=m.K+1).tolist()
    pairs = {}
    limit = e.REMAINING*int(np.abs(gains).max())
    for name in (u.SOLO,u.PEER,u.FIXED,u.HALF):
        other = old[:,:,u.METHODS.index(name)].astype(np.int64)
        reference,data = e.evaluate(local,other)
        check(all(prior["methods"][name][key]==v for key,v in data.items()))
        selections = None
        if name in u.MODES:
            selections = arms,old[:,:,len(u.METHODS)+u.MODES.index(name)].astype(np.int64)-1
        pairs[name] = e.difference(score,reference,limit,selections,(starts,other))
    return dict(devices=n*m.P,panels=n,events=n*m.P*m.N,bit=results,pairs=pairs,
                cost=cost(n,clock,summary["ledger"],Q(pairs[u.SOLO]["delta"])))


def run(original,new):
    raw = (f.HERE/"selection.json").read_bytes()
    timing = (f.HERE/"runtime.json").read_bytes()
    selection = json.loads(raw)
    clocks = json.loads(timing)
    check(selection["files"]==f.identity())
    _,previous,earlier,seed = f.sources()
    check(previous["seed"]==selection["seed"])
    scores = e.gain_table()
    whole = sha256()
    data = {}
    for category,n in g.PANEL.items():
        old = f.decode(original,n,previous["conditions"][category])
        block = new.read(n*m.P*4)
        row = selection["conditions"][category]
        check(x.digest(block)==row["choices"])
        whole.update(block)
        data[category] = group(category,seed,scores,old,block,clocks[category],row,earlier["classes"][category])
    check(whole.hexdigest()==selection["choices"] and original.read(1)==new.read(1)==b"")
    check(f.identity()==selection["files"] and (f.HERE/"selection.json").read_bytes()==raw)
    return dict(selection=x.digest(raw),runtime=x.digest(timing),classes=data)


if __name__=="__main__":
    with Path(sys.argv[1]).open("rb") as old,Path(sys.argv[2]).open("rb") as latest:
        print(json.dumps(run(old,latest),indent=2,sort_keys=True))
