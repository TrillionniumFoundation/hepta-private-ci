"""Post hoc test diagnostics for fixed quadratic models and the original ReLU comparison."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from dialogue_data import HERE,fingerprint,make,record,require
from dialogue_eval import rates,reopen,trials
from dialogue_fit import digest
from dialogue_model import predict
from quadratic import forward

PINS = ("78e05c0fe1a82c6d2658da545fdad85899770dd11717041090ca4aee16869b9e",
        "b2312975e02929a59cc4dfabca37dde60da3908fcfa80e9f51dccb3a4a694df5")


def locked(archive):
    docs = []
    for i,pin in enumerate(PINS,1):
        raw = (HERE/f"quadratic_fit{i}.json").read_bytes()
        require(sha256(raw).hexdigest()==pin,"fit version")
        doc = json.loads(raw)
        doc.pop("ns")
        docs.append(doc)
    require(docs[0]==docs[1],"fit repeat")
    for f,h in doc["code"].items():
        require(sha256((HERE/f).read_bytes()).hexdigest()==h,"component")
    result = {}
    with np.load(archive,allow_pickle=False) as weights:
        for kind,row in doc["methods"].items():
            params = [weights[f"{kind}_{i}"] for i in range(3)]
            require(digest(params)==row["digest"],"parameters")
            result[kind] = params,row["threshold"]
    return result


def contrast(panel,a,b):
    y,g = panel.y,panel.group
    diff = a.astype(int)-b.astype(int)
    n = int(g.max()+1)
    matrix = np.stack([np.bincount(g,weights=col) for col in (y,1-y,diff*y,-diff*(1-y))],axis=1)
    rng = np.random.default_rng(5282026)
    sampled = []
    for _ in range(20):
        idx = rng.integers(n,size=(100,n))
        draw = np.stack([np.bincount(z,minlength=n) for z in idx])@matrix
        require((draw[:,:2]>0).all(),"degenerate samples")
        sampled.extend((draw[:,2:]/draw[:,:2]).mean(axis=1))
    delta = rates(y,a)["balanced"]-rates(y,b)["balanced"]
    lo,hi = np.quantile(sampled,[.025,.975])
    ea,eb = [np.bincount(g,weights=y!=p) for p in (a,b)]
    return dict(delta=delta,lower=float(lo),upper=float(hi),draws=len(sampled),
                dialogue_wins=int((ea<eb).sum()),dialogue_losses=int((ea>eb).sum()),
                now_perfect=int(((ea==0)&(eb>0)).sum()),lost_perfect=int(((eb==0)&(ea>0)).sum()))


def main(root,archive,original):
    models = locked(archive)
    panel = make(root,"test")
    past = json.loads((HERE/"dialogue_results.json").read_bytes())
    require(fingerprint(record(panel))==past["inputs"],"test split")
    estimates = {k:forward(panel.x,p).ravel()>=t/100 for k,(p,t) in models.items()}
    for k,(p,t) in reopen(original).items():
        if k not in ("bp","wide","construct","shared"):
            continue
        z = predict(k,p,panel)>=t/100
        require(sha256(np.packbits(z).tobytes()).hexdigest()==past["methods"][k]["choices"],
                "prior control")
        estimates[k] = z
    y = panel.y
    known = panel.known.astype(bool)
    result = dict(locks=PINS,program=sha256(Path(__file__).read_bytes()).hexdigest(),
                  methods={},direct_minus={})
    for k,z in estimates.items():
        r = dict(all=rates(y,z),seen=rates(y[known],z[known]),unseen=rates(y[~known],z[~known]),
                 dialogues=trials(y,z,panel.group),choices=sha256(np.packbits(z).tobytes()).hexdigest())
        if k!="wide":
            require(r["all"]["balanced"]<=past["caps"]["full"]["balanced"],"capacity")
        result["methods"][k] = r
        if k!="direct":
            result["direct_minus"][k] = contrast(panel,estimates["direct"],z)
    print(json.dumps(result,sort_keys=True,indent=2))


if __name__=="__main__":
    main(*(Path(x) for x in sys.argv[1:]))
