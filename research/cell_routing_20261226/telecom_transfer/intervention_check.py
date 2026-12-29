"""Independent aggregate checks. No public corpus or original messages needed."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from math import isfinite, log

from workflow_collect import items

NAMES = ("preserve","support","original")
HERE = Path(__file__).resolve().parent


def require(x):
    if not x:
        raise ValueError("inconsistent intervention aggregate")


def review(folder):
    r = json.loads((folder/"intervention_summary.json").read_bytes())
    require(r["plan"]=="e6cb9f56a1161d8f646de80b9fbb796f264c6091")
    require(r["external_users"]==r["training_payments"]==0)
    require(set(r["files"])=={"intervention_gpt.json","intervention_o4.json"})
    for root,files in ((folder,r["files"]),(HERE,r["scripts"])):
        for f,d in files.items():
            require(Path(f).name==f and sha256((root/f).read_bytes()).hexdigest()==d)
    records = {}
    totals = {k:[0]*25 for k in NAMES}
    for f in r["files"]:
        x = json.loads((folder/f).read_bytes())
        require(len(x)==7 and all(k.startswith(f[13:-5]+"/") for k in x))
        records.update(x)
    require(len(records)==14 and {v["blob"] for v in records.values()}=={x["git_blob"] for x in items()})
    m = r["overlap"]
    require(set(m)==set(records) and all(set(v)==set(m) for v in m.values()))
    scored = 0
    for key,data in records.items():
        teacher = key.split("/")[0]
        dim = data["coverage"]
        require(dim["trials"]==4*dim["tasks"] and m[key][key]==dim["tasks"] and
                0<=data["overlap"]<=min(dim["tasks"],r["controls"][teacher]))
        require(all(m[key][k]==m[k][key] and 0<=m[key][k]<=dim["tasks"] for k in m))
        scored += dim["scored"]
        require(len(data["path"])==25)
        counts = dict.fromkeys(NAMES,0)
        for i,row in enumerate(data["path"]):
            require((row is None)==(dim["scored"]==0))
            if row is None:
                continue
            base,forecasts = row
            require(set(forecasts)==set(NAMES))
            for k,(delta,n,flips,size) in forecasts.items():
                require(type(n) is type(flips) is int and 0<=flips<=n<=dim["scored"] and
                        0<=size<=1 and (n==0)==(size==0))
                require(len(base)==len(delta)==3)
                for a,b,c in zip(base,delta,(log(128),1,1),strict=True):
                    require(isfinite(a) and isfinite(b) and
                            0<=a<=c+1e-12 and -1e-12<=a-b<=c+1e-12)
                if k=="preserve":
                    require(flips==0 and delta[2]==0 and
                            n+forecasts["support"][2]==forecasts["support"][1])
                ok = delta[0]>0 and delta[1]>0 and delta[2]>=0 and n>0
                totals[k][i] += ok
                counts[k] += ok and i>0
        require(counts==data["counts"])
    require(totals==r["summary"] and r["passes"] is (totals["preserve"][0]==14) and
            r["stable"] is (min(totals["preserve"])==14))
    print("positions",scored)
    for k,z in totals.items():
        print(k,z[0],min(z[1:]),max(z[1:]),z[1:].count(14))


if __name__=="__main__":
    review(Path(sys.argv[1]))
