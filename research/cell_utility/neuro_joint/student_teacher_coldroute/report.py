"""Order-level comparisons, exact sign tail and overlap adjustment."""
from base64 import b64decode
from fractions import Fraction as F
from hashlib import sha256
from math import comb,factorial
from pathlib import Path
import sys
import json
import zlib
import numpy as np

from .routes import HERE,BENCHMARK,CASES,encode,valid
from .orders import FRESH


def tail(n,wins,groups):
    direct=F(sum(comb(n,i) for i in range(wins,n+1)),1<<n)
    excluded=F(n*(n+1),factorial(groups))
    return [str(direct),str(excluded),str(min(F(1),direct+excluded))]


def paired(p,q,den):
    diff=p-q
    return dict(total=str(F(int(diff.sum()),den)),mean=str(F(int(diff.sum()),den*len(p))),
                wins=int((diff>0).sum()),ties=int((diff==0).sum()),
                losses=int((diff<0).sum()),minimum=str(F(int(diff.min()),den)),
                maximum=str(F(int(diff.max()),den)))


def report(mode):
    data=json.loads((HERE/(mode+"_scores.json")).read_bytes())
    lock=(HERE/(mode+"_actions.json")).read_bytes()
    valid(sha256(lock).hexdigest()==data["actions"])
    sizes=json.loads(lock)["cases"]
    names=data["arms"]
    fields=data["fields"]
    output={}
    for case,(topic,_,_,_,den,*_) in CASES.items():
        digest,packed=data["pages"][case]
        raw=zlib.decompress(b64decode(packed,validate=True))
        valid(sha256(raw).hexdigest()==digest)
        m,history=sizes[topic]
        valid(len(history)==(FRESH if mode=="fresh" else 2 if mode=="old" else 0))
        table=np.frombuffer(raw,dtype="<i4").reshape((len(history),len(names),len(fields)))
        if not len(history):
            output[case]=None
            continue
        gains=table[:,:,fields.index("net_scaled")].astype(np.int64)
        primary=gains[:,names.index("candidate")]
        bench=gains[:,[names.index(k) for k in BENCHMARK]].max(axis=1)
        stress=gains[:,[names.index(k) for k in ("best_single","best_double","silent")]].max(axis=1)
        valid(np.all(stress>=bench))
        score=paired(primary,bench,den)
        result=dict(against_frozen=score,against_per_order=paired(primary,stress,den),policies={},
                    permutations=len(history),families=m,rejections=sum(row[1] for row in history))
        for i,name in enumerate(names):
            losses=table[:,i,fields.index("losses")]
            codes=table[:,i,0].tolist()
            frequencies={str(code):codes.count(code) for code in sorted(set(codes))}
            totals=table[:,i,:].astype(np.int64).sum(axis=0)
            result["policies"][name]=dict(choices=frequencies,net=str(F(int(gains[:,i].sum()),den)),
                harmed_units=int(losses.sum()),harmed_orders=int((losses>0).sum()),max_harmed=int(losses.max()),
                compared=paired(primary,gains[:,i],den),sum_fields=dict(zip(fields[1:],map(int,totals[1:]))))
        if mode=="fresh" and case=="mms":
            bound=tail(FRESH,score["wins"],m)
            success=F(bound[2])<=F(1,20) and F(score["mean"])>0
            result.update(sign_tail=bound,strict_test=success,
                          protected_test=success and result["policies"]["candidate"]["harmed_units"]==0)
        if mode=="old":
            result["old_order_rows"]=table.tolist()
        output[case]=result
    return output


if __name__=="__main__":
    mode=sys.argv[2]
    with (Path(sys.argv[1])/(mode+"_report.json")).open("xb") as f:
        f.write(encode(report(mode)))
