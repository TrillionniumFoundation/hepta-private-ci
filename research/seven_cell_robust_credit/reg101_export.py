"""Extract the old input weights, signed code labels and nonnegative radius witnesses."""
from base64 import b64encode
import json,sys
from pathlib import Path
import numpy as np
from reg101_core import reproduce,try_bit,lower,MULT
from lineage_source import check,digest,wire


def export(record,outcome):
    seed,n,group,parent,c,x,w,s=reproduce(record)
    check(seed==outcome["seed"] and n==outcome["n"])
    codes="".join(str(k) for k in ((s>0)@np.array([1,2,4])).tolist())
    vec=b64encode(w.astype("<f4").tobytes()).decode("ascii")
    bits=[try_bit(x,w[:,j],s[:,j]) for j in range(3)]
    mu=np.stack([b[1] for b in bits],axis=1)
    bound=lower(x,w,s,mu)
    check(bound==outcome["lower"] and bound>10000000)
    mult=np.rint(np.maximum(0,mu)*MULT).astype(np.int64)
    check(int(mult.max())<1<<53)
    return [seed,codes,vec,mult.tolist()]


def run():
    head={}
    for group in ("known","fresh"):
        cases=sum([json.loads(Path(f"reg100_{group}{j}.json").read_bytes()) for j in range(8)],[])
        data=json.loads(Path(f"reg101_{group}.json").read_bytes())
        check(len(cases)==len(data)==128)
        proofs=[export(r,t) for r,t in zip(cases,data,strict=True) if t["status"] in ("dependency","bounded")]
        for j in range(0,len(proofs),12):
            file=f"reg101_{group}_proof{j//12}.json"
            chunk=proofs[j:j+12]
            with Path(file).open("xb") as dest:
                dest.write(wire(chunk))
            head[file]=digest(chunk)
    return head


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run()))
