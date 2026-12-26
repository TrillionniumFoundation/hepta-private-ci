"""Cross-check six policy choices and all 24 arrival orders on fixed snapshots."""
from fractions import Fraction as F
from hashlib import sha256
from itertools import permutations
from math import factorial
from pathlib import Path
import sys
import json
from .changes1115 import need,git

HERE=Path(__file__).resolve().parent


def selection(counts):
    negative,neutral,positive=counts
    m=positive-negative
    out={"clear":F(1,2) if m==0 else int(m>0)}
    for rate in (1,F(3,2),2,3,9,27):
        r=F(rate)
        x=abs(m)
        tail=1/((r+1 if x%2 else 2)*r**(x//2))
        out["central/"+str(rate)]=1-tail if m>0 else tail
        # Track the vote margin in unnormalised integer mass.
        a,b=r.numerator,r.denominator
        dist={0:1}
        for n,up,down in ((negative,b,a),(neutral,1,1),(positive,a,b)):
            for _ in range(n):
                other={}
                for j,v in dist.items():
                    other[j+1]=other.get(j+1,0)+v*up
                    other[j-1]=other.get(j-1,0)+v*down
                dist=other
        out["local/"+str(rate)]=F(sum(v*(2 if j>0 else int(j==0)) for j,v in dist.items()),
                                 2*sum(dist.values()))
    return out


def ballot(h,c):
    result={}
    checked=0
    need(not c["accept"] and not h["release"] and len(h["folds"])==8)
    for k,summary in h["summary"].items():
        task,kind=k.split("/")
        base,proposal=task.split("-")
        probabilities=[]
        for fold in h["folds"]:
            vote=fold["choices"][task][kind]
            law=selection(vote["counts"])
            need(law=={q:F(p) for q,p in vote["select"].items()},"law "+k)
            checked+=len(law)
            probabilities.append(law)
        for method in probabilities[0]:
            for metric in ("balanced","tools","false_tool","hits"):
                total=F()
                for fold,law in zip(h["folds"],probabilities,strict=True):
                    row=fold["quality"]
                    total+=(1-law[method])*F(row[base][metric])+law[method]*F(row[proposal][metric])
                if metric in ("balanced","tools"):
                    total/=8
                need(total==F(summary[method][metric]),k+"/"+method+"/"+metric)
        compare=c["comparisons"][k]
        ref=F(summary["baseline"]["balanced"])
        need(ref==F(compare["reference"]))
        changes={}
        for mode in ("local","central"):
            v=F(summary[mode+"/3"]["balanced"])
            need(v==F(compare[mode]))
            changes[mode]=[round(float((score-ref)*100),6) for score in
                            (v,F(compare["extremes"][mode+"/withdraw"]["lower"]))]
        result[k]=changes
    need(checked==c["probabilities"]==624)
    return dict(laws=checked,metric_checks=4*checked//8,gain_pp=result)


def optimize(dev,mode):
    values={}
    policy={}
    for seen in range(15,-1,-1):
        for held in range(16):
            if held&~seen:
                continue
            alternatives=[]
            for i in range(4):
                bit=1<<i
                if seen&bit:
                    continue
                factor=factorial(3-seen.bit_count()) if mode=="expect" else 1
                def score(action):
                    x,y=values[seen|bit,action]
                    gain=dev[str(action)]["requests"]
                    fee=dev[str(action)]["bytes"]-dev[str(held)]["bytes"]
                    return x+factor*gain,y-factor*fee
                picked=max((held,held|bit),key=score)
                policy[seen,held,i]=picked
                alternatives.append(score(picked))
            if mode=="expect":
                values[seen,held]=tuple(map(sum,zip(*alternatives))) if alternatives else (0,0)
            else:
                values[seen,held]=min(alternatives,default=(0,0))
    return policy,values


def arrivals(h,w,c):
    dev=h["observations"]
    table=w["rows"]
    for mode in ("expect","guard"):
        policy,values=optimize(dev,mode)
        recorded=h["dp"][mode]
        need([list(k)+[v] for k,v in sorted(policy.items())]==recorded["choices"],"actions "+mode)
        need([list(k)+list(v) for k,v in sorted(values.items())]==recorded["values"],"values "+mode)
        need(len(policy)==108 and len(values)==81)
        visits=[]
        for order in permutations(range(4)):
            seen=held=0
            route=[]
            for i in order:
                held=policy[seen,held,i]
                seen|=1<<i
                route.append(held)
            visits.append(route)
        need(visits==h["visits"][mode])
    for mode,paths in h["visits"].items():
        for field,info in c["outcomes"][mode].items():
            if field=="bytes":
                arr=[dev[str(15 if mode=="reselect" else path[-1])]["bytes"] for path in paths]
            else:
                rows=dev if field=="requests" else table
                arr=[sum(rows[str(idx)][field] for idx in path) for path in paths]
            need(len(arr)==24 and arr==info["orders"] and min(arr)==info["minimum"]
                 and max(arr)==info["maximum"] and sum(arr)==info["total"]
                 and F(sum(arr),24)==F(info["mean"]),mode+"/"+field)
    result={}
    for field,row in c["outcomes"]["expect"].items():
        other=c["outcomes"]["all"][field]
        delta=[a-b for a,b in zip(row["orders"],other["orders"],strict=True)]
        need(sum(delta)==c["expect_minus"]["all"][field]["total"])
        result[field]=[sum(delta),row["minimum"]-other["minimum"],sum(d<0 for d in delta)]
    return result


def extras(z):
    lazy=z["lazy_reads"]
    credit=z["credit_replay"]
    for record,summary in [(lazy,"totals"),(credit,"total")]:
        for key,total in record[summary].items():
            fields=[r["cost"][key] for r in record["folds"]]
            need((max if key.startswith("max_") else sum)(fields)==total,key)
    a=lazy["totals"]
    b=credit["total"]
    need(a["n"]==b["positions"] and a["hits"]==b["hits"] and a["omissions"]==b["single"])
    need(not lazy["deployed"] and not credit["production"])
    saved=[a["eager_"+k]-a["delayed_"+k] for k in ("reads","ticks","end")]
    totals=z["retention_compare"]["totals"]
    ref=totals["G"]
    improvements={}
    for key in ("H","K0","K1","K2","K4","K8"):
        row=totals[key]
        need(row["reads"]==ref["reads"])
        improvements[key]=[ref["loss"]-row["loss"],row["hits"]-ref["hits"]]
    return dict(saved=saved,retention=improvements,positions=a["n"],hits=a["hits"],
                retractions=b["retractions"],media_totals=z["repeat_outcomes_v1"]["totals"])


def analyze(raw):
    hashes={name:sha256(data).hexdigest() for name,data in raw.items()}
    source=raw["partial"]
    try:
        json.loads(source)
    except json.JSONDecodeError as error:
        need(error.pos==len(source)==4086)
    else:
        raise ValueError("incomplete plan unexpectedly parsed")
    z={name:json.loads(data) for name,data in raw.items() if name!="partial"}
    need(z["restored"]["schema"]=="hepta.risk-policy-portfolio.preexecution-plan.v1"
         and z["restored"]["actual"] is None)
    need(hashes["ballot"]==z["ballot_check"]["source"])
    for k in ("arrival","field_wire"):
        need(hashes[k]==z["arrival_value"]["pins"][k])
    return dict(hashes=hashes,ballot=ballot(z["ballot"],z["ballot_check"]),
                delta=arrivals(z["arrival"],z["field_wire"],z["arrival_value"]),
                other=extras(z),plan_sizes=[len(source),len(raw["restored"])])


def run(h,c):
    repos={"hepta":h,"chain":c}
    refs=json.loads((HERE/"pins1954.json").read_text())
    raw={k:git(repos[repo],"cat-file","blob",rev+":"+path)
         for k,(repo,rev,path) in refs.items()}
    return analyze(raw)


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
