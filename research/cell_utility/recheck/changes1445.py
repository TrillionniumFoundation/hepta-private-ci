"""Exact arithmetic checks on risk, source transfer and measured action counts."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
from itertools import product
import json
import sys

from .changes1115 import changes,git,HERE,need


def metadata(repo,table):
    out,data = {},{}
    for key,(base,head) in table.items():
        need(head.startswith(key))
        delta = git(repo,"diff-tree","--no-renames","-r",base,head)
        count = Counter()
        seal = sha256()
        for row in delta.splitlines():
            fields,path = row.split(b"\t",1)
            name = path.decode()
            oid,action = fields.split()[3:]
            count["paths"] += 1
            count[action.decode()] += 1
            if action==b"D" or key=="69a5064c":
                continue
            if name.endswith(".chunk"):
                count["separately_streamed"] += 1
                continue
            raw = git(repo,"cat-file","blob",oid.decode())
            count["bytes"] += len(raw)
            count["read"] += 1
            seal.update(row+b"\0"+sha256(raw).digest())
            if name.endswith(".json"):
                data[key,name] = json.loads(raw)
                count["json"] += 1
        out[key] = dict(**count,delta=sha256(delta).hexdigest(),objects=seal.hexdigest())
    return out,data


def risk(r,eta):
    need(r["artificial_only"] and eta["artificial_only"])
    need(not any(meta[k] for k in ("Actor_calls","fit_calls","checkpoints_read") for meta in (r,eta)))
    grid = list(map(F,range(-1,4)))
    x = [F(-1),F(-19,20),F(0),F(1),F(3)]
    pmf = [[(v,F(n,4)) for v,n in zip(x,c,strict=True) if n]
            for c in product(range(5),repeat=5) if sum(c)==4]
    pmf.extend([[(F(i,20),F(1))] for i in range(-20,61)])
    def value(law,t):
        return -t/4-5*sum(w*max(F(0),z-t) for z,w in law)
    gap = [max(value(a,t) for t,_ in a)-max(value(a,t) for t in grid) for a in pmf]
    need(len(gap)==r["grid_bound_distributions"] and min(gap)==0)
    need(max(gap)==F(r["tight_grid_error"])==F(19,80))
    # Common payoff 1, one call. Rare payoff -3, seven calls.
    cost = F(203,50)
    for row in r["rare_switch_examples"]:
        p = F(row["switch_probability"])
        exact = cost*p+min(20*p,1)
        upper = (cost+20)*p
        need(exact==-F(row["delta_J"]) and F(row["coupling_bound"])==upper>=exact)
    v = eta["nonconcave_supremum_witness"]
    l,m,h = map(F,v["values"])
    a,b,c = map(F,v["etas"])
    need(a+c==2*b and m<(l+h)/2)
    # Minimum sample size for a zero-event test under a single iid Bernoulli risk.
    def min_count(p,alpha):
        lo,hi = 0,1
        while (1-p)**hi>alpha:
            lo,hi = hi,2*hi
        while lo+1<hi:
            mid = (lo+hi)//2
            if (1-p)**mid<=alpha:
                hi = mid
            else:
                lo = mid
        need((1-p)**(hi-1)>alpha>=(1-p)**hi)
        return hi
    return dict(distributions=len(pmf),sharp=str(max(gap)),nonconcavity=str((l+h)/2-m),
                zero_switch_miss_per_million=int((F(999,1000)**1024)*10**6),
                first_single=min_count(F(1,1000),F(1,20)),
                first_union_25=min_count(F(1,1000),F(1,500)))


def dialogue(doc):
    scores = {}
    for k,view in doc["methods"].items():
        d = view["all"]
        p,r = d["positive"],d["n"]-d["positive"]
        need(p==13239 and r==29058 and d["hit"]+d["miss"]==p and d["skip"]+d["false_call"]==r)
        value = (F(d["hit"],p)+F(d["skip"],r))/2
        need(abs(value-d["balanced"])<1e-12)
        scores[k] = value
    deltas = {}
    for k,row in doc["paired"].items():
        d = scores[k]-scores[row["base"]]
        need(abs(d-row["delta"])<1e-12)
        deltas[k] = str(d)
    for key,row in doc["caps"].items():
        need(abs(row["balanced"]-F(row["numerator"],row["denominator"]))<1e-12)
    return dict(methods=len(scores),deltas=deltas,wide_vs_bp=str(scores["wide"]-scores["bp"]))


def transfer(doc,chain):
    result = {}
    for target,s in chain["verified"].items():
        t = doc["transfer_"+target]
        x,y = s["observed"]
        a,b = s["popular"]
        need([x,y]==[t["rescued_learned"],t["extra_learned"]])
        need([a,b]==[t["rescued_global_top"],t["extra_global_top"]])
        need(t["advantage"]==x-a and t["calls_delta"]==y-b)
        need(t["first"]+t["retry"]==t["attempts"] and t["remaining"]==t["oracle"]-t["first"])
        edge = F(x)-F(t["rescued_same_degrees"])
        need(edge==F(t["edge_effect"]))
        c,d = s["cheapest_holding_count"][:2]
        need(c>=x and d<y and s["strict_both"]>0 and s["optimal_price_interval"] is None)
        cutoff = str(F(x-a,y-b)) if y>b else None
        need(["0",cutoff]==s["winner_price_vs_popular"])
        result[target] = dict(edge=str(edge),advantage=x-a,extra=y-b,
                maximum_vs_popular=cutoff,additional=c-x,saved=y-d,strict_dominators=s["strict_both"])
    return result


def main(hepta,chain):
    refs = json.loads((HERE/"changes1445_refs.json").read_bytes())
    h,data = changes(hepta,refs["hepta"],"39525389")
    c,public = metadata(chain,refs["chain"])
    def one(k,name):
        table = data if k in h else public
        value, = [v for (key,p),v in table.items() if key==k and p.endswith("/"+name+".json")]
        return value
    k = "3f5116a5"
    return dict(hepta=h,chain=c,risk=risk(one(k,"PAIRED_NDU_BOUNDS_QUALIFICATION"),
                one(k,"ETA_UPPER_ENVELOPE_QUALIFICATION")),
                dialogue=dialogue(one("b23d1738","dialogue_results")),
                transfer=transfer(one("bb0c512f","verified_result"),one("0118e55f","handoff")))


if __name__=="__main__":
    print(json.dumps(main(*sys.argv[1:]),sort_keys=True,indent=2))
