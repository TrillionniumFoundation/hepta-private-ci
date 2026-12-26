"""Check the two frozen predictions and compare to the locked lexical controls."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from dialogue_data import make,fingerprint,record
from dialogue_fit import digest
from host_eval import compare
from lexical_eval import frozen,summarize
from lexical_fit import clock,predict
from moment import evaluate,NAMES
from prefix import HERE,require

PINS = ("0b7cfe46618576ed09b16b74267e4b851bd3c31f9b3480f46dac13c624751ef5",
        "741aa032f54c78f60a28184be1d021bb4d8ef3b076aa8a743b4774779eea22aa")


def recover(work):
    docs = []
    for i,pin in enumerate(PINS,1):
        raw = (HERE/f"moment_fit{i}.json").read_bytes()
        require(sha256(raw).hexdigest()==pin,"moment lock")
        doc = json.loads(raw)
        doc.pop("ns")
        require(set(doc["arms"])==set(NAMES),"arm set")
        for k,h in doc["code"].items():
            require(sha256((HERE/k).read_bytes()).hexdigest()==h,"source")
        docs.append(doc)
        models = {}
        with np.load(work/f"moment{i}.npz",allow_pickle=False) as arrays:
            require(len(arrays.files)==len(NAMES)*5,"array count")
            for name,m in doc["arms"].items():
                u = arrays[name+"_projection"]
                for key in ("direct","joint"):
                    w = arrays[name+"_w"+key[0]]
                    v = arrays[name+"_v"+key[0]]
                    params = [w,u,v]
                    require(digest(params)==m["params"][key],"parameter identity")
                    models[name+"_"+key] = params,name.split("_")[-1],m[key]["threshold"]
    require(docs[0]==docs[1],"fit repeat")
    return models


def main(work,public,reverse):
    models = recover(work)
    earlier,control = frozen(work)
    test = make(public,"test")
    require(fingerprint(record(test))==json.loads((HERE/"dialogue_results.json").read_text())["inputs"],
            "test identity")
    previous = json.loads((HERE/"lexical_eval1.json").read_text())
    x = test.wide.astype(float)
    pred,ns,summary = {},{},{}
    for name in ("bp","diagonal","logistic60","logistic512"):
        pred[name] = predict(name,x,control[name,"picked"])>=earlier[name]["chosen"]["threshold"]/100
        require(summarize(test,pred[name])==previous["methods"][name]["readout"],"reference")
    for name in sorted(models,reverse=reverse):
        p,activation,threshold = models[name]
        t = clock()
        values = evaluate(x,p,activation)
        z = values>=threshold/100
        ns[name] = (clock()-t).tolist()
        require(np.isfinite(values).all(),"finite")
        pred[name] = z
        summary[name] = summarize(test,z)
    paired = {}
    for name in ("raw_spectral_square","raw_spectral_relu","scaled_spectral_square","scaled_spectral_relu"):
        key = name+"_joint"
        paired[key] = {}
        for comp in (name.replace("spectral","random")+"_joint","bp","diagonal","logistic512",name+"_direct"):
            paired[key][comp] = compare(test.y,test.group,pred[key],pred[comp],52829)
    out = dict(locks=PINS,methods=summary,paired=paired,ns=ns,
               code={k:sha256((HERE/k).read_bytes()).hexdigest() for k in (
                   "moment_eval.py","lexical_eval.py","lexical_eval1.json","host_eval.py","dialogue_eval.py")})
    print(json.dumps(out,sort_keys=True,separators=(",",":")))


if __name__=="__main__":
    main(Path(sys.argv[1]),Path(sys.argv[2]),bool(int(sys.argv[3])))
