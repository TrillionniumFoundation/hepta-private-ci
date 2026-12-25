"""Chronological AER countercheck. Run 'fit' and publish before 'test'."""
import csv
from fractions import Fraction as F
from hashlib import sha256
import io
import json
from pathlib import Path
import sys

from coupled import direct
from coupled_inputs import BASE
from coupled_int import Q, W, DELAYS, Step, nearest, signal, trunc
from evaluate import require
import lineage
from paid import write
from replay import HERE, digest, read, same
from swap import encode
from wide_replay import future, trajectory

CONTROL=("last","slope","season","ridge")
BANKS=(0,3)
PIN_FILES=("WIDE_PLAN.md","wide_inputs.json","wide_state.py","wide_replay.py","wide_external.py",
           "paid.py","replay.py","swap.py")


def identity():
    return {**lineage.pins(),**{k:digest(HERE/k) for k in PIN_FILES}}


def table(root,name,meta,fit):
    data=(root/(name+".csv")).read_bytes()
    same(sha256(data).hexdigest(),meta["raw_sha256"],"source")
    lines=data.decode().splitlines()
    n=len(lines)-1
    a,b=2*n//5,7*n//10
    end=b if fit else n
    require(a>4 and b-a>4 and n-b>4,"segment size")
    reader=csv.DictReader(io.StringIO("\n".join(lines[:end+1])))
    x=[F(row[meta["column"]]) for row in reader]
    same(len(x),end,"single-line observations")
    lo,hi=min(x[:a]),max(x[:a])
    require(hi>lo,"constant A")
    truth=[(v-lo)/(hi-lo) for v in x]
    seq=[(2*u*Q+1)//2 for u in truth]
    small=[max(-4*Q,min(4*Q,v)) for v in seq]
    same(small[:a],seq[:a],"identical training")
    return truth,seq,small,dict(n=n,a=a,b=b)


def lag(seq,t):
    return [Q,*[seq[max(0,t-i)] for i in range(4)]]


def train_ridge(train):
    # Exact rational normal equations in Q24 integer units.
    result=[]
    for h in DELAYS:
        x=[lag(train,t)+[train[t+h]-train[t]] for t in range(len(train)-h)]
        rows=[[F(sum(r[j]*r[k] for r in x)+(Q*Q//64 if j==k and j>0 else 0))
               for k in range(6)] for j in range(5)]
        for j in range(5):
            rows[j]=[v/rows[j][j] for v in rows[j]]
            for k in range(5):
                if k!=j:
                    rows[k]=[v-rows[k][j]*u for u,v in zip(rows[j],rows[k],strict=True)]
        result.append([nearest(r[-1].numerator*Q,r[-1].denominator) for r in rows])
    numeric,_=direct(train,None,0)
    require(max(abs(w/Q-v) for u,r in zip(result,numeric,strict=True)
                for w,v in zip(u,r,strict=True))<=0.51/Q,"ridge crosscheck")
    return result


def controls(seq,season,weights):
    require(season>=max(DELAYS),"future seasonal lag")
    predictions={k:[] for k in CONTROL}
    for j,h in enumerate(DELAYS):
        predictions["last"].append(seq)
        predictions["slope"].append([u+h*(u-seq[max(0,t-1)]) for t,u in enumerate(seq)])
        predictions["season"].append([seq[max(0,t+h-season)] for t in range(len(seq))])
        predictions["ridge"].append([u+trunc(sum(v*w for v,w in zip(lag(seq,t),weights[j],strict=True)),Q)
                                     for t,u in enumerate(seq)])
    return predictions


def replay(seq,model,api):
    if max(map(abs,seq))<=12*Q:
        return trajectory(seq,model,api)
    m,w=model
    states=signal(seq,m)
    return [[u+trunc((states[i][j]-u)*w[j],W) for i,u in enumerate(seq)] for j in range(2)]


def choose(candidates):
    return min(candidates,key=candidates.__getitem__)


def fit_one(root,name,meta,api,pick):
    truth,seq,small,split=table(root,name,meta,True)
    a=split["a"]
    weights=train_ridge(seq[:a])
    costs={k:future(f,truth,a) for k,f in controls(seq,meta["season"],weights).items()}
    rows=[]
    for init in BASE:
        # fit_parent generates the library on A. Its capped B choices are discarded.
        bank=lineage.fit_parent(small,a,init,api,pick)["candidates"]
        options={}
        for program in BANKS:
            pool={str(k):bank[str(k)] for k in (-1,*lineage.slots(program))}
            decisions={}
            for method,values in (("original",small),("reselected",seq)):
                scores={tag:future(replay(values,model,api),truth,a) for tag,model in pool.items()}
                selected=choose(scores)
                decisions[method]=dict(slot=int(selected),model=pool[selected],B=str(scores[selected]),
                                       score_map=sha256(encode({k:str(v) for k,v in scores.items()})).hexdigest())
            options[str(program)]=decisions
        rows.append(options)
    return dict(split=split,ridge=weights,control=choose(costs),B={k:str(v) for k,v in costs.items()},
                clipped_B=sum(u!=v for u,v in zip(seq,small,strict=True)),native_B=max(map(abs,seq))<=12*Q,
                slots=rows)


def fit(root,lib,selector):
    api,pick=Step(lib),lineage.Choice(selector)
    rows={k:fit_one(root,k,v,api,pick) for k,v in read("wide_inputs.json").items()}
    return dict(sources=rows,versions=identity(),native_calls=api.calls,library=digest(lib),selector=digest(selector))


def score_one(root,name,meta,record,api):
    truth,seq,small,split=table(root,name,meta,False)
    same(split,record["split"],"same segments")
    b=split["b"]
    score=lambda forecast:future(forecast,truth,b)
    refs={k:score(f) for k,f in controls(seq,meta["season"],record["ridge"]).items()}
    refs["selected"]=refs[record["control"]]
    starts=[]
    for row in record["slots"]:
        opts={}
        for key,pair in row.items():
            first=pair["original"]["model"]
            opts[key]=dict(original=score(replay(small,first,api)),
                           widened=score(replay(seq,first,api)),
                           reselected=score(replay(seq,pair["reselected"]["model"],api)))
        starts.append(opts)
    return dict(clipped_C=sum(u!=v for u,v in zip(seq[b:],small[b:],strict=True)),
                native=max(map(abs,seq))<=12*Q,forecasts=[len(seq)-b-d for d in DELAYS],
                controls=refs,starts=starts)


def compare(rows,program,i):
    affected=[k for k,r in rows.items() if r["clipped_C"]]
    n=len(rows)
    def measure(method,opponent):
        delta={}
        for name,r in rows.items():
            choices=r["starts"][i][str(program)]
            base=r["controls"][opponent] if opponent in r["controls"] else choices[opponent]
            delta[name]=choices[method]-base
        mean=sum(delta.values())/n
        return dict(mean_delta=mean,worst=max(delta.values()),improved=sum(v<0 for v in delta.values()),
                    improved_affected=sum(delta[k]<0 for k in affected),ties=sum(v==0 for v in delta.values()))
    fixed=measure("widened","original")
    passed=bool(affected and fixed["mean_delta"]<0 and fixed["worst"]<=F(1,100)
                and 2*fixed["improved_affected"]>=len(affected))
    direct={k:measure("widened",k) for k in (*CONTROL,"selected")}
    return dict(fixed=fixed,affected=len(affected),fixed_pass=passed,direct=direct,
                direct_pass=direct["selected"]["improved"]>=4 and direct["selected"]["mean_delta"]<0,
                new_B=measure("reselected","original"),new_B_direct=measure("reselected","selected"))


def numbers(obj):
    if isinstance(obj,F):
        return float(obj)
    if isinstance(obj,dict):
        return {k:numbers(v) for k,v in obj.items()}
    if isinstance(obj,list):
        return list(map(numbers,obj))
    return obj


def test(root,lib,path):
    frozen=json.loads(path.read_bytes())
    same(frozen["versions"],identity(),"software")
    same(digest(lib),frozen["library"],"artifact")
    api=Step(lib)
    rows={k:score_one(root,k,v,frozen["sources"][k],api) for k,v in read("wide_inputs.json").items()}
    summaries={str(p):[compare(rows,p,i) for i in range(2)] for p in BANKS}
    native=all(row["native"] for row in rows.values())
    return numbers(dict(sources=rows,comparison=summaries,bank0_pass=all(s["fixed_pass"] for s in summaries["0"]),
                        bank0_vs_selected=all(s["direct_pass"] for s in summaries["0"]),
                        native_all=native,native_calls=api.calls,lock=digest(path),
                        rational_scores_digest=sha256(json.dumps(rows,default=str,sort_keys=True).encode()).hexdigest()))


if __name__=="__main__":
    fn={"fit":fit,"test":test}[sys.argv[1]]
    report=fn(*map(Path,sys.argv[2:-1]))
    write(Path(sys.argv[-1]),(json.dumps(report,sort_keys=True,indent=2)+"\n").encode())
