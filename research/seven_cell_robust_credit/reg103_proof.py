"""Export dual witnesses for the nine points with different successful-update flags."""
from base64 import b64encode
from pathlib import Path
import json,sys
import numpy as np
from lineage_source import check,wire,digest
import reg101_core as base
from reg100_core import LEVEL


def run():
    base.LEVEL=LEVEL
    results=json.loads(Path("reg103_solver.json").read_bytes())
    proofs=[]
    for group in ("known","fresh"):
        data=sum([json.loads(Path(f"reg100_{group}{j}.json").read_bytes()) for j in range(8)],[])
        old=json.loads(Path(f"reg101_{group}.json").read_bytes())
        check(results[group]["prior"]==digest(old))
        for case,row,record in zip(data,results[group]["rows"],old,strict=True):
            if row[2]!="open" or record["status"]!="passed":
                continue
            seed,n,items,c,proposed,x,w,s=base.reproduce(case)
            check([seed,n]==row[:2] and row[4]>100000000)
            bits=[base.try_bit(x,w[:,j],s[:,j]) for j in range(3)]
            mu=np.stack([z[1] for z in bits],axis=1)
            check(base.lower(x,w,s,mu)==row[5])
            mult=np.rint(np.maximum(mu,0)*base.MULT).astype(np.int64)
            vec=b64encode(w.astype("<f4").tobytes()).decode("ascii")
            codes="".join(str(k) for k in ((s>0)@np.array([1,2,4])).tolist())
            proofs.append([seed,codes,vec,mult.tolist()])
    return proofs


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run()))
