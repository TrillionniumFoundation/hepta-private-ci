"""Stop fitting before service test replay. Test data have prior disclosures."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from choice_fit import ARMS,CODES
from dialogue_data import fingerprint,make,record
from lexical_fit import clock
from method_data import sha,directory,build,relation,NONE
from method_eval import gate_controls,reopen,stats,replay,paired
from method_stage import sources
from prefix import HERE,require

PINS = ["10786e33c4ac77868232598e5512a4cb4bbc5ac323db092b61276578b16e46f6","918d5b334042d23b31adb120aa91d525a0d59a6429ad9ca39c8a0b5f93c140a9"]
REFS = ("choice_eval.py","method_eval1.json","dialogue_results.json")


def load(work):
    docs,models = [],[]
    for j,pin in enumerate(PINS,1):
        raw = (HERE/f"choice_fit{j}.json").read_bytes()
        require(sha256(raw).hexdigest()==pin,"fit")
        info = json.loads(raw)
        info.pop("ns")
        require(info["source"]==sources(CODES) and set(info["chosen"])==set(ARMS),"versions")
        docs.append(info)
        params = {}
        with np.load(work/f"choice{j}.npz",allow_pickle=False) as f:
            require(set(f.files)==set(ARMS),"parameters")
            for k,item in info["chosen"].items():
                require([sha(f[k])]==item["parameters"],"parameter identity")
                params[k] = [f[k]]
        models.append(params)
    require(docs[0]==docs[1],"repetition")
    return models[0]


def run(work,root,reverse):
    older = reopen(work)
    heads = load(work)
    old = ("direct","no_action","bp","softmax")
    heads.update({k:older[k] for k in old})
    known = {a.service for a in directory(root,"train")}
    panel = make(root,"test")
    baseline = json.loads((HERE/"method_eval1.json").read_text())
    require(fingerprint(record(panel))==json.loads((HERE/"dialogue_results.json").read_text())["inputs"],
            "gate panel")
    gate = gate_controls(panel,work)["logistic512"]
    d = build(root,"test",False)
    require(d.identity()==baseline["features"] and np.array_equal(d.label!=NONE,panel.y),"test identity")
    rel = relation(d.catalog)
    result,totals,ns = {},{},{}
    names = (*ARMS,*old)
    for name in names[::-1] if reverse else names:
        t = clock()
        scores,states = replay(d.base,rel,d.group,d.depth,heads[name],gate=gate)
        ns[name] = (clock()-t).tolist()
        v,totals[name] = stats(d,known,scores,states,gate)
        if name in old:
            require(v==baseline["results"]["logistic512/"+name+"/self"],"control")
        else:
            q,h = replay(d.base,rel,d.group,d.depth,heads[name],history=d.prev)
            logged,teacher = stats(d,known,q,h,gate)
            require(np.array_equal(teacher[:,-1],totals[name][:,-1]),"perfect identity")
            v["logged"] = logged
        result[name] = v
    keys = [("pair","direct"),("pair","bp"),("mix","direct"),("mix","softmax"),
            ("mix","bp"),("blind_mix","no_action"),("blind_mix","mix"),
            ("newton","softmax"),("newton","bp"),("terminal","newton")]
    compare = {i+" minus "+j:paired(totals[i],totals[j]) for i,j in keys}
    return dict(fits=PINS,source=sources(REFS),methods=result,paired=compare,ns=ns)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1]),Path(sys.argv[2]),bool(int(sys.argv[3]))),
                     indent=2,sort_keys=True))
