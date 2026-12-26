"""Compare integer service choices and causal replay to the two original floating heads."""
import json
from pathlib import Path
import sys

import numpy as np

from choice_compare import test_tape
from choice_eval import load
from federated_peer import D,Q,FINAL,digest
from method_data import directory,relation,join,NONE
from method_eval import replay,timeline,stats,paired
from prefix import HERE,require


def rounds(scores,shift=FINAL+12-30):
    base = scores>>shift
    left = scores-(base<<shift)
    mid = 1<<(shift-1)
    return base+((left>mid)|((left==mid)&((base&1)==1)))


def predict(d,gate,rel,words):
    require(words.dtype==np.int64 and len(words) in (D,D-10) and
            sum(abs(int(v)) for v in words)*Q<2**62,"accumulator")
    state = np.full(int(d.group.max())+1,NONE,np.int32)
    history = np.empty(len(d.label),np.int32)
    scores = np.empty(d.base.shape[:2],np.int64)
    for indices in timeline(d.group,d.depth):
        for j in range(0,len(indices),512):
            take = indices[j:j+512]
            history[take] = state[d.group[take]]
            x = join(d.base[take],rel,history[take])[:,:,:len(words)]
            scores[take] = rounds(x.astype(np.int64)@words)
            a = take[gate[take]]
            state[d.group[a]] = scores[a].argmax(axis=1)
    return scores,history


def evaluate(work,root,folder,ref):
    models = load(work)
    d,gate = test_tape(root,folder)
    rel = relation(d.catalog)
    seen = {a.service for a in directory(root,"train")}
    previous = json.loads((HERE/"choice_eval1.json").read_text())["methods"]
    exact = json.loads((work/"fedref.json").read_text())
    versions = {}
    docs,paired_data,diffs = {},{},{}
    for n,k in [(D,"pair"),(D-10,"blind_pair")]:
        x,h = replay(d.base,rel,d.group,d.depth,models[k],gate=gate)
        v,_ = stats(d,seen,x,h,gate)
        prior = dict(previous[k])
        prior.pop("logged")
        require(prior==v,"earlier replay")
        versions[n] = x,h
    with np.load(ref/"words.npz",allow_pickle=False) as arrays:
        require(set(arrays.files)==set(exact["models"]),"certificate roster")
        for k in sorted(arrays.files):
            words = arrays[k]
            require(digest(words.astype("<i8").tobytes())==exact["models"][k]["digest"],"word identity")
            x,h = predict(d,gate,rel,words)
            docs[k],paired_data[k] = stats(d,seen,x,h,gate)
            u,old = versions[len(words)]
            top = x.argmax(axis=1)!=u.argmax(axis=1)
            diffs[k] = dict(history=int((h!=old).sum()),top=int(top.sum()),acted=int((top&gate).sum()),
                            score_entries=int((x!=u).sum()),max_ticks=int(np.max(np.abs(x-u))))
    effects = {}
    for n in (D,D-10):
        allrows = paired_data[f"all_{n}"]
        for i in range(4):
            k = f"drop{i}_{n}"
            effects[k] = paired(allrows,paired_data[k],52836)
    return dict(results=docs,full_minus_removal=effects,versus_float_full=diffs)


if __name__=="__main__":
    print(json.dumps(evaluate(*(Path(p) for p in sys.argv[1:])),sort_keys=True,indent=2))
