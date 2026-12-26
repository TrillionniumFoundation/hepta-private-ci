"""Chronological public outcome replay, single-observation feedback, no test labels in priors."""
from hashlib import sha256
from fractions import Fraction as F
from bisect import bisect_right
from collections import Counter
import json
import sys
from hub_fit import transfers
from verified_graph import validate,HERE,require
from prefix_cell import Cell,NONE,MODES,BUDGET

FIELDS = "n win calls retries denials distinct peak Bmin Pmin Bfinal diff".split()
BASE = ("frozen","pair","mean","stop")


def stream(p,seed,rotation,cluster):
    def key(purpose,u):
        h = sha256(f"prefix-v1/{purpose}/{seed}/{u}".encode()).digest()
        return h,u
    ranks = sorted(range(len(p.tasks)),key=lambda i:key("source",p.tasks[i]))
    def order(k):
        u = p.tasks[k]
        return (u.rsplit("-",1)[0] if cluster else "",key("order",u))
    sources = {k:(x+rotation)%10 for x,k in enumerate(ranks)}
    return [(k,sources[k]) for k in sorted(ranks,key=order)]


def wealth(values,m):
    k,u = divmod(len(values),20)
    ordered = sorted(values)
    return 4*sum(values)-8*m+20*sum(ordered[:k])+u*ordered[k]


def replay(table,p,items,mode,controller=Cell):
    K = len(p.tasks)
    state = controller(table,K,mode)
    win,calls = 0,0
    loads = Counter()
    edges = set()
    choices,rewards = [],[]
    bmin,pmin = 0,0
    D = MODES[mode][0]
    for k,i in items:
        bit,c = p.responses[i][k]
        if bit:
            continue
        n = len(choices)+1
        j = state.request(i,bisect_right((16,32,64,128),c))
        choices.append(j)
        if j==NONE:
            z = 0
        else:
            require(i!=j and j in MODES[mode][-1],"peer")
            y,v = p.responses[j][k]  # Only the submitted action receives feedback.
            loads[j] += 1
            require(4*loads[j]<=n+3,"prefix cap")
            edges.add((i,j))
            win += y
            calls += v
            state.reply(j,y,v)
            z = 200*y-v
        rewards.append(z)
        b = wealth(rewards,sum(loads.values()))
        require(state.n==n and state.pending==NONE and state.potential<=b,"receipt")
        require(D is None or state.potential>=-D,"budget")
        bmin,pmin = min(bmin,b),min(pmin,state.potential)
    return choices,[len(choices),win,calls,sum(loads.values()),state.denials,len(edges),
                    max(loads.values(),default=0),bmin,pmin,b]


def block(p,table,cluster,controller=Cell):
    seq = []
    digests = {name:sha256() for name in MODES}
    for seed in range(4):
        coverage = Counter()
        for rot in range(10):
            items = stream(p,seed,rot,cluster)
            coverage.update(items)
            require(len({k for k,i in items})==len(items)==len(p.tasks),"single appearance")
            rows = {}
            for name in MODES:
                choices,stats = replay(table,p,items,name,controller)
                if name=="learn":
                    primary = choices
                diff = sum(i!=j for i,j in zip(choices,primary,strict=True))
                rows[name] = stats+[diff]
                digests[name].update(bytes(x+1 for x in choices))
            seq.append(rows)
        require(len(coverage)==10*len(p.tasks) and max(coverage.values())==1,"rotation")
    return seq,{k:v.hexdigest() for k,v in digests.items()}


def summarize(seq):
    out = {}
    for mode in MODES:
        cols = dict(zip(FIELDS,zip(*(row[mode] for row in seq),strict=True),strict=True))
        s = {k:sum(values) for k,values in cols.items() if k not in ("peak","Bmin","Pmin","distinct")}
        s["peak"] = max(cols["peak"])
        s["edges_per_stream"] = str(F(sum(cols["distinct"]),len(seq)))
        s["J"] = F(s["Bfinal"],800*s["n"])-F(1,100)
        s["worst_realized"] = min(cols["Bmin"])
        s["worst_padded"] = min(cols["Pmin"])
        s["below_main_bound"] = sum(v<-BUDGET for v in cols["Bmin"])
        s["below_stop"] = sum(v<0 for v in cols["Bfinal"])
        s["order_wlt"] = [sum(((r["learn"][9]>r[mode][9])-(r["learn"][9]<r[mode][9]))==z
                              for r in seq) for z in (1,0,-1)]
        out[mode] = s
    return dict(arms=out,passed={m:out["learn"]["J"]>out[m]["J"] for m in BASE})


def run(root,controller=Cell):
    _,panels = validate(root)
    prior = json.loads((HERE/"prefix_priors.json").read_bytes())
    out,raw = {},{}
    for domain,_,_,p,_ in transfers(panels):
        for cluster in (False,True):
            key = domain+("_project" if cluster else "_order")
            seq,h = block(p,prior[domain],cluster,controller)
            raw[key] = dict(decisions=h,steps=[[r[m] for m in MODES] for r in seq])
            out[key] = summarize(seq)
    return out,dict(fields=FIELDS,modes=list(MODES),blocks=raw)


if __name__=="__main__":
    out,raw = run(sys.argv[1])
    if sys.argv[2:]==["streams"]:
        print(json.dumps(raw,separators=(",",":"),sort_keys=True))
    else:
        print(json.dumps(out,default=str,indent=2,sort_keys=True))
