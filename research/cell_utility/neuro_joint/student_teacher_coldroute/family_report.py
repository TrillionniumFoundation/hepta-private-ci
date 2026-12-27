"""Gross, protected and billed order-level comparisons against the frozen and enlarged menus."""
from base64 import b64decode
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
import json
import sys
import zlib

import numpy as np
from .family import GATES
from .judge import FIELDS
from .orders import FRESH
from .report import paired
from .routes import HERE,CASES,PERMITS,BENCHMARK,encode,valid


def tables():
    actions=(HERE/"family_actions.json").read_bytes()
    scores=json.loads((HERE/"family_scores.json").read_bytes())
    valid(scores["actions"]==sha256(actions).hexdigest())
    valid(scores["prior"]==sha256((HERE/"fresh_scores.json").read_bytes()).hexdigest())
    valid(list(FIELDS)==scores["fields"] and list(GATES)==scores["gates"])
    valid(list(PERMITS[:-1])==scores["arms"])
    for name,(digest,entry) in scores["pages"].items():
        raw=zlib.decompress(b64decode(entry,validate=True))
        valid(sha256(raw).hexdigest()==digest)
        yield name,np.frombuffer(raw,dtype="<i4").reshape(FRESH,len(PERMITS)-1,len(GATES),len(FIELDS))


def baselines(values):
    rivals=values[:,[PERMITS.index(b) for b in BENCHMARK if b!="silent"],:,:]
    single=np.maximum(0,rivals[:,:,:,5].max(axis=1)).astype(np.int64)
    return single[:,0],single.max(axis=1),single


def report():
    summary={}
    for name,values in tables():
        den=CASES[name][4]
        frozen,all_controls,matched=baselines(values)
        by_arm={}
        for k,arm in enumerate(PERMITS[:-1]):
            by_gate={}
            for j,gate in enumerate(GATES):
                x=values[:,k,j,:].astype(np.int64)
                harm=x[:,2]
                sums=x.sum(axis=0)
                gross=int(sums[1])
                ticks=int(sums[5])
                by_gate[gate]=dict(totals=dict(zip(FIELDS[1:],map(int,sums[1:]))),
                    fee=str(F(gross*den-ticks,den)),net_mean=str(F(ticks,den*FRESH)),
                    harmed_orders=int((harm>0).sum()),positive_orders=int((x[:,5]>0).sum()),
                    safe_positive=int(((x[:,5]>0)&(harm==0)).sum()),
                    against_original=paired(x[:,5],frozen,den),
                    against_enlarged=paired(x[:,5],all_controls,den),
                    against_same=paired(x[:,5],matched[:,j],den))
            by_arm[arm]=by_gate
        summary[name]=by_arm
    return summary


if __name__=="__main__":
    with (Path(sys.argv[1])/"family_report.json").open("xb") as f:
        f.write(encode(report()))
