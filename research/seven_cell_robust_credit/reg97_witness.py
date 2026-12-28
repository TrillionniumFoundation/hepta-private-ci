"""Export only the labeled feature vectors used in the infeasibility checks."""
from pathlib import Path
import json,sys
import numpy as np
from reg93_memory import rows,encode,restore,Cell
from lineage_source import check,digest,wire


def make():
    witness=json.loads(Path("reg97_proof.json").read_bytes())
    res={}
    for seed,p in witness.items():
        s=int(seed)
        case=rows(s)
        ordered=sorted(case[:24])+sorted(case[24:])
        keys,values,ids=zip(*ordered,strict=True)
        m=Cell.fit(keys[:24],values[:24],s,hidden=8,support_ids=[[e] for e in ids[:24]])
        parent=restore(m)
        labels=[x["factor"]-1 for x in values]
        check(labels==p["labels"] and len(set(labels))==8)
        x=encode(keys,64)
        raw=np.c_[np.tanh(x@parent.A+parent.a),np.ones(40)]
        result={}
        for name,h in (("real",raw),("fixed",np.rint(raw*4096.)/4096.)):
            vectors=[[float(v).hex() for v in t] for t in h]
            proof=p[name]
            check(digest(vectors)==proof["feature_digest"])
            active={i//7 for i,value in proof["items"]}
            result[name]={i:vectors[i] for i in sorted(active)}
        res[seed]=result
    return res


if __name__=="__main__":
    sys.stdout.buffer.write(wire(make()))
