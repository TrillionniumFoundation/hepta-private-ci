"""Matched outcomes, paired effects and per-device CPU and payload prices."""
from fractions import Fraction as Q
from hashlib import sha256
from pathlib import Path
import json
import sys

from . import train as f

K,x,m,g,u,check,np,e = f.K,f.x,f.m,f.g,f.u,f.check,f.np,f.i.previous


def network(clock,ledger,degree):
    bill = ledger[str(degree)]
    time = clock["tree"][str(degree)]
    devices = m.P*bill["panels"]
    units = 10**9*devices
    check(all(bill[key]==v for key,v in f.forest.ledger(degree,bill["panels"]).items()))
    message = Q(clock["flags"]["cpu"],units) if degree else Q(0)
    tree = Q(time["children"]+time["cpu"],units)
    select = Q(clock[str(degree)]["cpu"],units)
    return dict(wire=Q(bill["tree"],devices),unicast=Q(bill["direct"],devices),
                driver_bytes=Q(bill["host"],devices),flag_cpu=message,exchange_cpu=tree,
                choice_cpu=select,cpu=select+tree+message,exchange_wall=Q(time["wall"],units))


def difference(ours,reference,gap):
    diff = {key:ours[key]-reference[key] for key in ours}
    ratios = {key:str(gap/diff[key]) if diff[key]>0 else None for key in ("wire","unicast","cpu")}
    return dict(increment={key:str(v) for key,v in diff.items()},break_even=ratios)


def group(category,seed,gains,raw,clock,summary,prior,old):
    n = g.PANEL[category]
    data = np.frombuffer(raw,dtype="<u2").reshape(n,m.P,len(K),2).astype(np.int64)
    population = np.stack([g.profiles(seed,category,j) for j in range(n)])
    local = gains[population]
    benefits,stops,arms,reports,fees,pairs = {},{},{},{},{},{}
    limit = e.REMAINING*int(np.abs(gains).max())
    for j,k in enumerate(K):
        t = stops[k] = data[:,:,j,0]
        a = arms[k] = data[:,:,j,1]-1
        check(a.min()>=-1 and a.max()<m.K and ((a!=-1)|(t==0)).all())
        benefits[k],stats = e.evaluate(local,t)
        stats["allocation"] = np.bincount(a.ravel()+1,minlength=m.K+1).tolist()
        fees[k] = network(clock,summary["ledger"],k)
        reports[k] = dict(stats=stats,costs={key:str(v) for key,v in fees[k].items()})
    check(reports[0]["stats"]==prior["methods"][u.SOLO] and reports[47]["stats"]==old["bit"])
    for j,k in enumerate(K):
        pairs[k] = {}
        for other in dict.fromkeys((0,47,K[max(0,j-1)])):
            if k==other:
                continue
            diff = e.difference(benefits[k],benefits[other],limit,(arms[k],arms[other]),(stops[k],stops[other]))
            diff["costs"] = difference(fees[k],fees[other],Q(diff["delta"]))
            pairs[k][other] = diff
    check(all(pairs[47][0][key]==v for key,v in old["pairs"][u.SOLO].items()))
    return dict(devices=n*m.P,panels=n,events=n*m.P*m.N,methods=reports,pairs=pairs)


def run(stream):
    raw,timing = [(f.HERE/file).read_bytes() for file in ("selection.json","runtime.json")]
    selection,clocks = json.loads(raw),json.loads(timing)
    check(selection["files"]==f.identity() and selection["degrees"]==list(K))
    model,previous,earlier,seed,_,full = f.sources()
    check(previous["seed"]==selection["seed"] and model["threshold"]==selection["threshold"])
    gains,whole,results = e.gain_table(),sha256(),{}
    for category,n in g.PANEL.items():
        block = stream.read(n*m.P*len(K)*4)
        row = selection["conditions"][category]
        check(x.digest(block)==row["choices"])
        whole.update(block)
        results[category] = group(category,seed,gains,block,clocks[category],row,
                                  earlier["classes"][category],full["classes"][category])
    check(whole.hexdigest()==selection["choices"] and stream.read(1)==b"")
    check(f.identity()==selection["files"] and (f.HERE/"selection.json").read_bytes()==raw)
    return dict(selection=x.digest(raw),runtime=x.digest(timing),classes=results)


if __name__=="__main__":
    with Path(sys.argv[1]).open("rb") as stream:
        print(json.dumps(run(stream),indent=2,sort_keys=True))
