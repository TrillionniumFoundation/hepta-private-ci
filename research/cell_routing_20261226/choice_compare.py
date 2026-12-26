"""Post hoc paired episode diagnosis. Test panels were used previously."""
import json
from pathlib import Path
import sys

import numpy as np

from choice_eval import load
from dialogue_data import make,fingerprint,record
from method_data import build,directory,relation,NONE,Batch
from method_eval import gate_controls,reopen,stats,replay,paired
from prefix import HERE,require

NAMES = ("bp","direct","pair","no_action","blind_mix","newton","softmax")


def cache(work,root,out):
    panel = make(root,"test")
    require(fingerprint(record(panel))==json.loads((HERE/"dialogue_results.json").read_text())["inputs"],
            "timing")
    d = build(root,"test",False)
    require(d.identity()==json.loads((HERE/"method_eval1.json").read_text())["features"],"features")
    z = gate_controls(panel,work)
    require(np.array_equal(panel.group,d.group) and np.array_equal(panel.y,d.label!=NONE),"alignment")
    out.mkdir(exist_ok=False)
    arrays = {k:getattr(d,k) for k in ("base","prev","group","depth","label")}
    for k,v in {**arrays,**z}.items():
        np.save(out/k,v,allow_pickle=False)


def test_tape(root,folder):
    read = lambda k:np.load(folder/(k+".npy"),mmap_mode="r",allow_pickle=False)
    d = Batch(directory(root,"test"),*(read(k) for k in ("base","prev","label","group","depth")))
    report = json.loads((HERE/"method_eval1.json").read_text())
    require(d.identity()==report["features"],"test")
    z = read("logistic512")
    require(z.dtype==np.bool_ and z.shape==d.label.shape,"timing shape")
    return d,z


def summarize(work,root,folder):
    models = {**reopen(work),**load(work)}
    known = {a.service for a in directory(root,"train")}
    d,gate = test_tape(root,folder)
    reference = json.loads((HERE/"choice_eval1.json").read_text())["methods"]
    call = d.label!=NONE
    groups = int(d.group.max())+1
    ct = lambda take:np.bincount(d.group[take],minlength=groups)
    clean = ct(call!=gate)==0
    valid = clean[d.group]
    names,totals = {},{}
    for name in NAMES:
        q,h = replay(d.base,relation(d.catalog),d.group,d.depth,models[name],gate=gate)
        a,totals[name] = stats(d,known,q,h,gate)
        check = dict(reference[name])
        check.pop("logged",None)
        require(a==check,"baseline")
        wrong = call&gate&(q.argmax(axis=1)!=d.label)
        w = ct(wrong)
        clean_lost = int((clean&(w>0)).sum())
        clean_wrong = int(w[clean].sum())
        dirty_wrong = int(w[~clean].sum())
        hist = np.bincount(w[clean]).tolist()
        require(hist[0]==a["perfect"] and hist[0]+clean_lost==int(clean.sum()) and
                clean_wrong+dirty_wrong==a["wrong"],"lost")
        names[name] = dict(clean_histogram=hist,clean_lost=clean_lost,clean_wrong=clean_wrong,
                           dirty_wrong=dirty_wrong,extra=clean_wrong-clean_lost)
    pairs = [(i,"bp") for i in ("blind_mix","newton","direct","pair","softmax")]
    return dict(clean=int(clean.sum()),dirty=groups-int(clean.sum()),methods=names,
                clean_calls=int((valid&call).sum()),dirty_calls_both_positive=int((~valid&call&gate).sum()),
                paired={i+" minus "+j:paired(totals[i],totals[j]) for i,j in pairs})


if __name__=="__main__":
    work,root,folder = [Path(p) for p in sys.argv[1:]]
    if not folder.exists():
        cache(work,root,folder)
    print(json.dumps(summarize(work,root,folder),indent=2,sort_keys=True))
