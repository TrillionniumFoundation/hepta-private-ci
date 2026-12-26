"""Post-lock evaluation with per-dialogue cluster bootstrap and exact duplicate controls."""
from pathlib import Path
import json
import sys
import numpy as np
from threadpoolctl import threadpool_limits

from .fit import digest,infer,jobs,name,SEEDS
from .source import need,get,inputs,K

HERE=Path(__file__).parent


def model(out,key,pins):
    with np.load(Path(out)/"models"/(key+".npz"),allow_pickle=False) as z:
        p=(z["b"] if z["b"].size else None,z["w"])
    need(digest(p)==pins[key])
    return p


def group(gold,pred,start):
    need(len(gold)==len(pred)==start[-1] and start[0]==0 and np.all(np.diff(start)>0))
    def total(v):
        return np.add.reduceat(v.astype(np.int64),start[:-1])
    hit=gold==pred
    return np.column_stack([total(~hit)==0,total(hit),np.diff(start),total((gold>0)&hit),
                            total(gold>0),total((gold==0)&(pred>0)),total(gold>=K)]).astype(np.int64)


def summarize(a):
    s=a.sum(axis=0)
    return dict(rows=len(a),complete=int(s[0]),correct=int(s[1]),steps=int(s[2]),
                api_correct=int(s[3]),calls=int(s[4]),false_calls=int(s[5]),unknown=int(s[6]))


def masks(known,keys):
    seen=set()
    result=[]
    for k in keys:
        fresh=k not in seen and k not in known
        result.append(fresh)
        seen.add(k)
    return np.array(result,dtype=bool)


def bounds(d,l,b):
    need(len(d)==len(l)==len(b)>0 and np.array_equal(d[:,4],b[:,4]))
    m=np.column_stack([d[:,0]-l[:,0],d[:,0]-b[:,0],d[:,3]-b[:,3],d[:,4]])
    rng=np.random.default_rng(607)
    record=[]
    for _ in range(64):
        k=rng.integers(0,len(d),size=(64,len(d)))
        r=m[k].sum(axis=1)
        need(np.min(r[:,3])>0)
        record.append(np.column_stack([r[:,0]/len(d),r[:,1]/len(d),r[:,2]/r[:,3]]))
    draws=np.vstack(record)
    lower=np.sort(draws,axis=0)[len(draws)//60]
    v=m.sum(axis=0)
    actual=[v[0]/len(d),v[1]/len(d),v[2]/v[3]]
    return dict(actual=actual,lower=lower.tolist(),gates=[bool(lower[0]>0),
                bool(lower[1]>=-.01),bool(lower[2]>=-.02)],index=len(draws)//60)


def evaluate(out):
    def read(path):
        return json.loads(path.read_bytes())
    pins=read(HERE/"fixed.json")
    need(pins==read(out/"models/fixed.json"))
    need(read(HERE/"train.json")==read(out/"train/manifest.json"))
    timings=read(HERE/"timing.json")["fit_ns"]
    known=set()
    for i in range(16):
        known.update(get(out,i)["keys"])
    data=[get(out,j) for j in range(16,20)]
    keys=np.concatenate([q["keys"] for q in data])
    keep=masks(known,keys)
    files=np.repeat(np.arange(16,20),[len(v["keys"]) for v in data])
    tables={}
    for kind in [0,1]:
        tasks=[name(x) for x in jobs(kind)]
        if not kind:
            tasks+=["minus","rebuilt"]
        for history in (True,False):
            pairs=[inputs(q,kind,history) for q in data]
            for k in tasks:
                p=model(out,k,pins)
                values=[]
                for (x,y),q in zip(pairs,data,strict=True):
                    v=infer(p,x.astype(np.float64))
                    values.append(group(y,v,q["offset"]))
                tables[k if history else "mask_"+k]=np.vstack(values)
    need(len(tables)==2*len(pins))
    for prefix in ("","mask_"):
        need(np.array_equal(tables[prefix+"minus"],tables[prefix+"rebuilt"]))
    report={}
    for k,z in tables.items():
        report[k]=dict(all=summarize(z),primary=summarize(z[keep]),
                       per_file=[summarize(z[keep&(files==i)]) for i in range(16,20)])
    cols=[tables["all_16_41_"+m][keep] for m in ("direct","linear","bp")]
    status=bounds(*cols)
    speed=[timings[f"all_16_{seed}_direct"][0]<timings[f"all_16_{seed}_bp"][0] for seed in SEEDS]
    status.update(faster=speed,passed=all(status["gates"]) and all(speed))
    return dict(models=report,training_keys=len(known),test_rows=len(keys),primary=int(keep.sum()),
                seen_in_training=sum(k in known for k in keys),unique_in_test=len(set(keys)),
                gate=status,production=False,payment=False)


if __name__=="__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(evaluate(Path(sys.argv[1])),sort_keys=True,indent=2))
