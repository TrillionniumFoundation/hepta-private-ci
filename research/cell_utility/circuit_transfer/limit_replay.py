"""Test five caps in precommitted orders. The receiver sees no uncensored peer result."""
from collections import Counter
from fractions import Fraction as F
from bisect import bisect_right
from hashlib import sha256
import json
import sys

from prefix_replay import stream,wealth,validate,transfers,HERE,require,NONE,FIELDS
from limit_cell import Limited,censor,LIMITS,ARMS

NAMES = FIELDS[:-1]+["expired","lost"]


def replay(p,items,prior,mode,L,controller=Limited):
    K = len(p.tasks)
    cell = controller(prior,K,mode,L)
    hits,cost,expired,lost,bmin,pmin = (0,)*6
    choices = []
    z = []
    loads = Counter()
    edges = set()
    for k,i in items:
        bit,c = p.responses[i][k]
        if bit:
            continue
        proposal = cell.request(i,bisect_right((16,32,64,128),c))
        choices.append(proposal)
        if proposal!=NONE:
            j = proposal
            require(j!=i and (mode!="pair" or j in (1,3)) and 0<=j<10,"action")
            loads[j] += 1
            require(4*loads[j]<=len(choices)+3,"cumulative load")
            edges.add((i,j))
            original,uncut = p.responses[j][k]
            y,t = censor(original,uncut,L)
            cell.reply(j,y,t)
            hits += y
            cost += t
            expired += uncut>L
            lost += original-y
            z.append(200*y-t)
        else:
            z.append(0)
        b = wealth(z,sum(loads.values()))
        require(cell.n==len(choices) and cell.pending==NONE and -12016<=cell.potential<=b,"guard")
        bmin = min(bmin,b)
        pmin = min(pmin,cell.potential)
    return bytes(j+1 for j in choices),[len(choices),hits,cost,sum(loads.values()),cell.denials,
             len(edges),max(loads.values(),default=0),bmin,pmin,b,expired,lost]


def report(rows):
    columns = dict(zip(NAMES,zip(*rows,strict=True),strict=True))
    result = {k:sum(v) for k,v in columns.items() if k not in ("peak","Bmin","Pmin","distinct")}
    result["Bmin"] = min(columns["Bmin"])
    result["Pmin"] = min(columns["Pmin"])
    result["peak"] = max(columns["peak"])
    result["below_stop"] = sum(t<0 for t in columns["Bfinal"])
    result["J"] = F(result["Bfinal"],800*result["n"])-F(1,100)
    return result


def run(root,controller=Limited):
    _,panels = validate(root)
    priors = json.loads((HERE/"limit_priors.json").read_bytes())
    original = json.loads((HERE/"prefix_streams.json").read_bytes())
    results = {}
    for key,_,_,p,_ in transfers(panels):
        for c in (False,True):
            name = key+("_project" if c else "_order")
            ref = original["blocks"][name]
            items = [stream(p,s,r,c) for s in range(4) for r in range(10)]
            values = {}
            for L in LIMITS:
                prior = [[d,None,z] for d,z in priors[key][str(L)]]
                values[str(L)] = arms = {}
                for a in ARMS:
                    d = sha256()
                    rows = []
                    for t,order in enumerate(items):
                        x,s = replay(p,order,prior,a,L,controller)
                        d.update(x)
                        rows.append(s)
                        if L==250:
                            arm = "learn" if a=="reserve250" else a
                            pos = original["modes"].index(arm)
                            require(ref["steps"][t][pos][:-1]==s[:-2] and s[-2:]==[0,0],"uncapped metrics")
                    if L==250:
                        require(ref["decisions"][arm]==d.hexdigest(),"uncapped choices")
                    arms[a] = dict(report(rows),digest=d.hexdigest())
            base = values["32"]["learn"]["J"]
            compare = {a:values["32"][a]["J"] for a in ARMS if a!="learn"}
            compare.update(stop=F(-1,100),old=values["250"]["learn"]["J"])
            results[name] = dict(values=values,passed={a:base>v for a,v in compare.items()})
    return results


if __name__=="__main__":
    print(json.dumps(run(sys.argv[1]),default=str,sort_keys=True,indent=2))
