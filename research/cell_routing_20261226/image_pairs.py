"""Read private per-image residuals. Export paired summary statistics only."""
import json
from pathlib import Path
import sys

import numpy as np
import torch

from image_trial import PLAN,ORDERS,SUBSET,arrayid,require,digest,save,HERE


def summary(delta):
    require(delta.shape==(256,) and np.isfinite(delta).all(),"differences")
    leave = (delta.sum()-delta)/255
    return dict(wins=int((delta>0).sum()),ties=int((delta==0).sum()),
                losses=int((delta<0).sum()),mean=delta.mean(),deleted=[leave.min(),leave.max()],
                quantiles=np.quantile(delta,[.1,.5,.9]).tolist())


def run(folder,out):
    files = {}
    pairs = {}
    joint = []
    checks = 0
    for s in ORDERS:
        source = folder/("image_"+str(s)+".json")
        r = json.loads(source.read_bytes())
        files[source.name] = digest(source)
        require(r["seed"]==s and r["plan"]==PLAN and r["subset"]==SUBSET and
                r["order"]=="".join(a["key"] for a in r["rows"])==ORDERS[s],"inputs")
        root = folder/("img"+str(s))
        states = {}
        for row in r["rows"]:
            key = row["key"]
            path = root/key/"residuals.pt"
            v = torch.load(path,map_location="cpu",weights_only=True)
            require(v.shape==(256,) and v.dtype==torch.float64 and arrayid(v)==row["errors"] and
                    float(v.mean())==row["mse"] and float(torch.quantile(v,.9))==row["per_image_p90_mse"],
                    "image error")
            states[key] = v.numpy()
            checks += len(v)
        table = np.stack([states[k]-states["C"] for k in "ABDEFG"])
        if s!=2953:
            joint.append(table)
        pairs[str(s)] = {k:summary(q) for k,q in zip("ABDEFG",table,strict=True)}
    combined = {k:summary(v) for k,v in zip("ABDEFG",np.mean(joint,axis=0),strict=True)}
    save(out,dict(plan=PLAN,script=digest(HERE/"image_pairs.py"),files=files,
                  evaluated=checks,per_seed=pairs,pooled=combined,unit="per image after seed mean",
                  training_user_data=False,settlement=False))


if __name__=="__main__":
    run(*(Path(p).resolve() for p in sys.argv[1:]))
