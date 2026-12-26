from hashlib import sha256
import json
from math import lcm
from pathlib import Path
import sys

from prefix import DOMAINS,root
from stream_owner import require
from ..direct_gain.model import decisions,forecasts
from ..direct_gain.run import HERE as GAIN,TEACHERS,cohort,delta,tick
from ..direct_matching.run import HERE as MATCH,group,inventory,lock as earlier
from .ceiling import optimize


HERE = Path(__file__).resolve().parent
FILES = ("PLAN.md","PROOF.md","flow.py","ceiling.py","run.py","test_cut.py","../direct_matching/source.json",
         "../direct_matching/results.json","../direct_gain/training.json")
MODES = ("global_constant","panel_constant","global","domain","teacher","panel","privileged")
WEIGHTS = ("trial","balanced")


def lock():
    require(earlier()==json.loads((MATCH/"source.json").read_bytes()),"prior lock")
    return {name:sha256((HERE/name).read_bytes()).hexdigest() for name in FILES}


def key(mode,d,t,bits,i):
    if bits is None:
        return None
    return {"global_constant":(),"panel_constant":(d,t),"global":bits,"domain":(d,bits),
            "teacher":(t,bits),"panel":(d,t,bits),"privileged":(d,t,i)}[mode]


def reconstruct(archive,records,parameters,matched):
    panels = {}
    for d in DOMAINS:
        for j,t in enumerate(TEACHERS):
            u = TEACHERS[(j+1)%3]
            k = d+"_"+t
            a,b = records[d][t],records[d][u]
            m = parameters[k]["models"]
            gate = decisions(forecasts(a,m),m,10)["mix"]
            src,dst = inventory(archive,d,t),inventory(archive,d,u)
            observed = matched[k]["mix"]
            original = switched = equal = 0
            rows = []
            for pos in range(0,len(a),4):
                first,second = a[pos:pos+4],b[pos:pos+4]
                require(all(x["task"]==y["task"]==first[0]["task"] and x["trial"]==y["trial"]==idx
                            for idx,(x,y) in enumerate(zip(first,second,strict=True))),"matching")
                s = group(first,src)["text"]
                q = group(second,dst)["text"]
                block = []
                y = z = count = 0
                for i,(x,r) in enumerate(zip(first,second,strict=True)):
                    same = s[i] is not None and s[i]==q[i]
                    block.append((x["bits"],x["success"],r["success"],same))
                    g = int(gate[pos//4,i])
                    y += x["success"]*g
                    z += r["success"]
                    count += g
                    equal += same
                switched += count
                original += 10*(max(0,count+z-4)-y)-count
                rows.append(block)
            require(observed["free"]["maximum"]["low_units"]==original and
                    observed["free"]["switches"]==switched,"prior gate")
            panels[d,t] = dict(rows=rows,original=original,equal=equal,switches=switched)
    return panels


def inputs(panels,weight,mode):
    factor = lcm(*(len(v["rows"]) for v in panels.values()))
    records = []
    baseline = 0
    for (d,t),data in panels.items():
        blocks = data["rows"]
        w = 1 if weight=="trial" else factor//len(blocks)
        baseline += w*data["original"]
        for i,group_rows in enumerate(blocks):
            entries = [(key(mode,d,t,b,4*i+j),y,z,same) for j,(b,y,z,same) in enumerate(group_rows)]
            records.append((w,entries))
    return records,baseline


def suite(panels,weight):
    facts,timing = {},{}
    for mode in MODES:
        rows,prior = inputs(panels,weight,mode)
        facts[mode],timing[mode] = optimize(rows)
    units = {k:v["certificate"]["units"] for k,v in facts.items()}
    require(units["privileged"]>=units["panel"]>=prior,"original feasible")
    require(units["panel"]>=units["panel_constant"]>=units["global_constant"],"constant class")
    for level in ("domain","teacher"):
        require(units["panel"]>=units[level]>=units["global"]>=units["global_constant"],"information")
    return dict(classes=facts,earlier=prior/facts["panel"]["certificate"]["denominator"]),timing


def run(archive,clock):
    start = tick()
    source = lock()
    require(source==json.loads((HERE/"source.json").read_bytes()),"code")
    trained = json.loads((GAIN/"training.json").read_bytes())
    matched = json.loads((MATCH/"results.json").read_bytes())
    require(matched["source"]==earlier() and
            root(trained)==json.loads((GAIN/"results.json").read_bytes())["training"],"upstream")
    records,info = cohort(archive,False)
    require(info==trained["rosters"],"rosters")
    panels = reconstruct(archive,records,trained["models"],matched["panels"])
    ready = tick()
    results,timings = {},{}
    for weight in WEIGHTS:
        results[weight],timings[weight] = suite(panels,weight)
    individual = {}
    for (d,t),record in panels.items():
        name = d+"_"+t
        dataset,baseline = inputs({(d,t):record},"trial","global")
        v,timings[name] = optimize(dataset)
        require(v["certificate"]["units"]>=baseline,"separate bound")
        individual[name] = dict(v,prior_units=baseline,same_text=record["equal"])
    for weight in WEIGHTS:
        cert = results[weight]["classes"]["panel"]["certificate"]
        scale = lcm(*(v["trials"] for v in individual.values()))
        require(cert["units"]==sum(v["certificate"]["units"]*(1 if weight=="trial" else scale//v["trials"])
                                    for v in individual.values()),"separate decompositions")
    end = tick()
    Path(clock).write_text(json.dumps(dict(total=delta(start,end),load=delta(start,ready),clocks=timings),
                                      sort_keys=True,separators=(",",":")))
    return dict(source=source,results=results,panels=individual)


if __name__=="__main__":
    data = lock() if len(sys.argv)==1 else run(*sys.argv[1:])
    print(json.dumps(data,sort_keys=True,separators=(",",":"),allow_nan=False))
