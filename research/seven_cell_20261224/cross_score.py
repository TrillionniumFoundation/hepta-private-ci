"""Terminal scorer. Verify every prediction against the earlier, public freeze."""
from hashlib import sha256
import json
import math
from pathlib import Path
import sys

import numpy as np

from cross import BASES, Q
from cross_transfer import DATA, PIN, path
from fashion import save
from writers import ensure, identity

NAMES = ("raw","global_emp","local_emp","isotonic","fixed","archive","flat","exhaustive")
CONTRASTS = [("initial","g1"),("g1","g2")]+[(k,"g2") for k in NAMES]
UNIT = Q**2*500


def contrast(x,y):
    d = (x-y)/UNIT
    m = float(d.mean())
    se = float(d.std(ddof=1))/math.sqrt(len(d))
    return dict(mean=m,paired_se=se,three_se=[m-3*se,m+3*se],
                positive=int((d>0).sum()),negative=int((d<0).sum()),ties=int((d==0).sum()))


def score(data,root,pin):
    raw = (root/"cross_freeze.json").read_bytes()
    ensure(sha256(raw).hexdigest()==pin,"prediction freeze")
    freeze = json.loads(raw)
    ensure(freeze["selection"]==PIN and freeze["inputs"]==DATA and freeze["q"]==Q,"inputs")
    checked = {}
    expected = {*NAMES,"initial","g1","g2","predicted_class"}
    with np.load(root/"frozen.npz",allow_pickle=False) as f:
        ensure(set(f.files)=={f"{base}_{k}" for base in BASES for k in expected},"roster")
        for base in BASES:
            checked[base] = {}
            digests = freeze["predictions"][base]["digests"]
            ensure(set(digests)==expected,"freeze roster")
            for k in sorted(expected):
                a = f[f"{base}_{k}"]
                ensure(a.shape==(20,500) and a.dtype==np.dtype("<i8") and identity(a)==digests[k],
                       "changed prediction")
                ensure(a.min()>=0 and a.max()<=(9 if k=="predicted_class" else Q),"out of range")
                checked[base][k] = a
    truth = np.loadtxt(path(data,"test"),delimiter=",",skiprows=1,usecols=(0,),dtype=np.int64)
    ensure(truth.shape==(10000,) and truth.min()>=0 and truth.max()<=9,"truth")
    reports = {}
    for base,values in checked.items():
        target = truth.reshape(20,500)==values.pop("predicted_class")
        # Each block sum is at most 500 * 2^44, safely within int64.
        blocks = {k:((a-Q*target)**2).sum(1) for k,a in values.items()}
        diffs = {x+"_minus_"+y:contrast(blocks[x],blocks[y]) for x,y in CONTRASTS}
        same = sorted(k for k,v in values.items() if k!="g2" and np.array_equal(v,values["g2"]))
        required = [x+"_minus_"+y for x,y in CONTRASTS
                    if x not in ("flat","exhaustive") and
                    (x in ("initial","g1","raw","global_emp","local_emp","isotonic")
                     or freeze["rule_ids"][x]!=freeze["rule_ids"][y])]
        reports[base] = dict(passed=all(diffs[k]["three_se"][0]>0 for k in required),
                             required=required,identical_to_g2=same,correct=int(target.sum()),
                             mean={k:float(a.mean()/UNIT) for k,a in blocks.items()},
                             blocks={k:a.tolist() for k,a in blocks.items()},differences=diffs)
    return dict(freeze=pin,unit=UNIT,passed=all(r["passed"] for r in reports.values()),bases=reports)


if __name__=="__main__":
    folder = Path(sys.argv[2])
    record = score(Path(sys.argv[1]),folder,sys.argv[3])
    save(folder/"cross_score.json",record)
    print(record["passed"])
    for key,v in record["bases"].items():
        print(key,v["correct"],v["identical_to_g2"])
        for name,d in v["differences"].items():
            print(name,round(d["mean"],7),round(d["three_se"][0],7),d["positive"])
