from hashlib import sha256
import json
from math import lcm
from pathlib import Path
import sys

from prefix import DOMAINS,root
from stream_owner import require
from ..direct_cut.run import MODES,WEIGHTS,key
from ..direct_cut_transfer.assess import partition
from ..direct_cut_transfer.run import HERE as PRIOR,TEACHERS,cohort,delta,read,tick,train
from .classes import solve


HERE = Path(__file__).resolve().parent
FILES = ("PLAN.md","PROOF.md","run.py","classes.py","test_strict.py","../direct_cut_transfer/source.json",
         "../direct_cut_transfer/results.json","../direct_cut_transfer/training.json","../direct_cut/run.py")
RELATIONS = ("text","bits")
MODES_USED = tuple(k for k in MODES if k!="privileged")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def extract(archive,records):
    groups = {}
    for d in DOMAINS:
        for j,t in enumerate(TEACHERS):
            u = TEACHERS[(j+1)%len(TEACHERS)]
            a,b = records[d][t],records[d][u]
            split = partition(archive,d,t,u,a,b)
            groups[d,t] = [(left,right,y,z,[v["bits"] for v in a[i:i+4]],[v["bits"] for v in b[i:i+4]])
                           for i,(left,right,y,z) in zip(range(0,len(a),4),split,strict=True)]
    return groups


def inputs(groups,weight,mode,relation):
    unit = lcm(*(len(rows) for rows in groups.values()))
    data = []
    for (d,t),rows in groups.items():
        w = 1 if weight=="trial" else unit//len(rows)
        for first,other,y,z,bits,next_bits in rows:
            keys = [key(mode,d,t,value,0) for value in bits]
            x,v = (first,other) if relation=="text" else (bits,next_bits)
            data.append((w,keys,x,v,y,z))
    return data


def compare(groups,weight,relation,trained):
    records,times = {},{}
    for mode in MODES_USED:
        enabled = trained[mode][1]
        data = inputs(groups,weight,mode,relation)
        records[mode],times[mode] = solve(data,enabled)
    return records,times


def run(archive,clock):
    start = tick()
    source = lock()
    require(source==read(HERE/"source.json"),"code")
    frozen,tables,_ = train(archive)
    prior = read(PRIOR/"results.json")
    require(frozen==read(PRIOR/"training.json") and root(frozen)==prior["training"],"transfer lock")
    fitted = tick()
    records,roster = cohort(archive,False)
    require(all(roster[d]["held"]==frozen["roster"][d]["held"] for d in DOMAINS),"split")
    groups = extract(archive,records)
    loaded = tick()
    results,panels,times = {},{},{}
    for relation in RELATIONS:
        results[relation],panels[relation],times[relation] = {},{},{}
        for w in WEIGHTS:
            values,clocks = compare(groups,w,relation,tables["4"])
            results[relation][w] = values
            times[relation][w] = clocks
        for pair,rows in groups.items():
            name = "_".join(pair)
            dataset = inputs({pair:rows},"trial","teacher",relation)
            values,clocks = solve(dataset,tables["4"]["teacher"][1])
            panels[relation][name] = values
            times[relation][name] = clocks
            if relation=="text":
                audit = values["results"]["trained"]
                known = prior["panels"][name]["scores"]["4"]["teacher"]
                require(all(audit[k]==known[k] for k in ("switches","maximum","impossible")) and
                        [audit["low"],audit["high"]]==known["maximum_bounds"],"earlier table")
        trial = results[relation]["trial"]
        for head in ("strict_low","strict_high","partial_low","partial_high"):
            require(sum(v["results"][head]["units"] for v in panels[relation].values())==
                    trial["panel"]["results"][head]["units"],"separate tables")
    end = tick()
    clocks = dict(total=delta(start,end),refit=delta(start,fitted),projection=delta(fitted,loaded),cases=times)
    Path(clock).write_text(json.dumps(clocks,sort_keys=True,separators=(",",":")))
    return dict(source=source,results=results,panels=panels)


if __name__=="__main__":
    v = lock() if len(sys.argv)==1 else run(*sys.argv[1:])
    print(json.dumps(v,sort_keys=True,separators=(",",":"),allow_nan=False))
