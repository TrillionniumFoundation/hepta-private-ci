"""Evaluate one fixed decision at a time, without seeing any future action at inference."""
from pathlib import Path
import json
import sys

from select_window import COSTS, NONE, SEARCH, FIXED, bill, meter, pack, region, select

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from study import ROOT, assignment, candidates, digest, load_data, need, sha, sources, subset, traces, verified, write


def examples(raw,ids,p):
    from compact import batch
    frames = batch(raw,ids)
    return [(int(frames.teacher[s.start]),pack(frames.group[s.start],z))
            for s,z in zip(frames.blocks(),traces(raw,ids,p),strict=True)]


def lock(raw,n,k,record,prior):
    ids,data,_ = subset(raw,n,k)
    _,params,_ = next(candidates(data,"lift"))
    need(digest(params)==record["arms"]["lift"]["digest"] and ids==record["columns"])
    dev = raw.subset((assignment(n,k)[raw.group]==1)&raw.success&(raw.source<3))
    rows = [r for _,r in examples(dev,ids,params)]
    choices = select(rows)
    need(len(rows)==prior["trials"])
    out = {}
    for c in COSTS:
        p = dict(none=NONE,first=(1,1,None),second=(2,2,None),
                 gap=(1,17,prior["choices"]["1"]["threshold"]),**choices[c])
        stats = {name:meter(rows,pol,c) for name,pol in p.items()}
        need(stats["window"][2]>=max(z[2] for z in stats.values()))
        need(stats["robust"][3]>=max(z[3] for z in stats.values()))
        out[str(c)] = dict(policy=p,development=stats)
    return out,params


def evaluate(raw,n,spec,parts,policies,previous):
    counts = {str(c):[] for c in COSTS}
    for k,p in enumerate(parts):
        data = raw.subset((assignment(n,k)[raw.group]==2)&raw.success)
        rows = examples(data,spec[k]["columns"],p)
        for c in COSTS:
            rule = policies[k][str(c)]["policy"]
            checks = previous[k]["rows"]["1"]["policies"]
            for name,baseline in (("first","early"),("second","after"),("gap","gap")):
                sample = [r for _,r in rows]
                a,b,_,_ = meter(sample,rule[name],c)
                need(a==checks[baseline]["gain"] and b==checks[baseline]["paid"])
            for source,r in rows:
                counts[str(c)].append((source,r[0],{name:bill(r,policy) for name,policy in rule.items()}))
    scores = {}
    for price,all_rows in counts.items():
        c = int(price)
        def aggregate(rows):
            data = {}
            for m in FIXED+SEARCH:
                a,b = map(sum,zip(*(z[m] for _,_,z in rows),strict=True))
                sums = {}
                for _,g,z in rows:
                    sums[g] = sums.get(g,0)+64*z[m][0]-c*z[m][1]
                need(sum(sums.values())==64*a-c*b)
                data[m] = dict(gain=a,paid=b,net=64*a-c*b,deleted=64*a-c*b-max(sums.values()))
            for m in SEARCH:
                def value(name):
                    return (data[name]["gain"],data[name]["paid"])
                data[m]["region"] = region(value(m),[value(other) for other in FIXED])
                data[m]["best_fixed_gap"] = data[m]["net"]-max(data[u]["net"] for u in FIXED)
                data[m]["delete_gap"] = min(data[m]["net"]-data[u]["net"]-
                    max(sum(64*(z[m][0]-z[u][0])-c*(z[m][1]-z[u][1])
                        for _,j,z in rows if j==g) for g in {i for _,i,_ in rows}) for u in FIXED)
            return dict(trials=len(rows),methods=data)
        scores[price] = dict(all=aggregate(all_rows),
            sources=[aggregate([r for r in all_rows if r[0]==s]) for s in range(4)])
    return scores


def main(mode,root):
    verified(root)
    from prefix import DOMAINS
    specs = json.loads((ROOT/"folds.json").read_bytes())
    old = json.loads((HERE.parent/"questions.json").read_bytes())
    need(specs["files"]==sources())
    first = {"files":{f:sha(HERE/f) for f in ("PLAN.md","select_window.py","run.py","test_window.py",
             "../questions.json","../study.py","../../../folds.json")}}
    table = {}
    for dom in DOMAINS:
        raw,n,_ = load_data(root,dom)
        choices,params = zip(*(lock(raw,n,k,specs[dom][k],old[dom][k]) for k in range(5)),strict=True)
        first[dom] = choices
        table[dom] = raw,n,params
        print(dom,"frozen",flush=True)
    if mode=="train":
        write(root/"windows.json",first)
        return
    need(mode=="score" and json.loads(json.dumps(first))==json.loads((HERE/"windows.json").read_bytes()))
    inputs = json.loads((HERE.parent/"questions_eval.json").read_bytes())
    scored = {"choices":sha(HERE/"windows.json"),"previous":sha(HERE.parent/"questions_eval.json")}
    for dom,(raw,n,parts) in table.items():
        scored[dom] = evaluate(raw,n,specs[dom],parts,first[dom],inputs[dom])
    write(root/"windows_eval.json",scored)


if __name__=="__main__":
    main(sys.argv[1],Path(sys.argv[2]).resolve())
