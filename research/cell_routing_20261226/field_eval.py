"""Frozen test replay after choosing every smoothing level and training point on development."""
from pathlib import Path
import json
import sys

import numpy as np

from argument_eval import read,diagnose
from argument_fit import recover
from argument_model import pick,decode
from field_fit import ARMS,open_fit
from field_message import MODES,message,extend
from field_planes import Native
from lexical_fit import clock
from method_data import sha
from method_eval import paired
from method_stage import sources
from prefix import HERE,require

FITS = ("field_fit1.json","field_fit2.json")
FILES = (*FITS,"field_eval.py","field_fit.py","argument_eval.py","argument_eval1.json",
         "argument_eval2.json","field_message.py","field_planes.cc","field_planes.py")
PAIRS = (("both","bp"),("both","old"),("both","ordinal"),("both","pooled"),("both","ridge"),
         ("bp","old_bp"),("ridge","old_direct"),("ridge","bp"),("old","old_bp"),
         ("ordinal","old"),("pooled","old"))


def frozen(src,reverse):
    out = []
    for f in FITS:
        a,b = [json.loads((p/f).read_text()) for p in (HERE,src)]
        a.pop("ns")
        b.pop("ns")
        require(a==b,"frozen")
        out.append(a)
    require(out[0]==out[1],"two sweeps")
    return open_fit(src/FITS[int(reverse)])


def run(folder,work,src,lib,reverse):
    native = Native(lib)
    d,route,_ = read(folder,work)
    models = frozen(src,reverse)
    earlier = recover(work/("argument_fit2.json" if reverse else "argument_fit1.json"))
    reference = json.loads((HERE/"argument_eval1.json").read_text())["models"]
    t = clock()
    aux = message(d.x,d.bound)
    doc = dict(code=sources(FILES),aux=sha(aux),models={},pairs={},ns=dict(message=(clock()-t).tolist()))
    totals,exact,whole = {},{},{}
    allkeys = (*ARMS,"old_direct","old_bp","old_default")
    for k in reversed(allkeys) if reverse else allkeys:
        a = clock()
        if k in MODES:
            v = extend(d,aux,k)
            idx = native.keys(v.x)
            pred,ties = pick(native.score(idx,models[k][0]),d.bound)
        elif k.startswith("old_"):
            pred,ties = decode(d,earlier[k[4:]])
        else:
            pred,ties = decode(extend(d,aux,"both"),models[k])
        b = clock()
        result,totals[k] = diagnose(d,route,pred)
        report = dict(ties=ties,**result)
        if k.startswith("old_"):
            require(report==reference[k[4:]],"earlier model")
        doc["models"][k] = report
        doc["ns"][k] = (b-a).tolist()
        exact[k] = (report["scores"]["routed"]["exact"],report["scores"]["given"]["exact"])
        whole[k] = report["scores"]["routed"]["perfect"]
    for left,right in PAIRS:
        l,r = totals[left]["routed"],totals[right]["routed"]
        pair = paired(l,r,52849)
        pair.update(requests=exact[left][0]-exact[right][0],given=exact[left][1]-exact[right][1],
                    dialogues=whole[left]-whole[right])
        if left=="both" and right=="bp":
            rng = np.random.default_rng(52849)
            delta = l[:,3]-r[:,3]
            ds = np.concatenate([delta[rng.integers(len(l),size=(100,len(l)))].sum(axis=1) for _ in range(20)])
            pair["request_interval"] = np.quantile(ds,[0.025,0.975]).tolist()
        doc["pairs"][left+"/"+right] = pair
    return doc


if __name__=="__main__":
    print(json.dumps(run(*(Path(v) for v in sys.argv[1:5]),bool(int(sys.argv[5]))),
                     sort_keys=True,separators=(",",":")))
