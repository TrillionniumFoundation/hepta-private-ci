"""Pre-outcome sharp differences. Only prediction disagreement and frozen decisions enter."""
from pathlib import Path
import sys

import numpy as np

from disc_data import HERE,check,NAMES,BASES,h,js
from disc_fit import design
from disc_rule import Update
from payoff_native import Payoff,EMPTY,BIAS,SIZE


def extrema(api,first,second,different):
    word=EMPTY
    for n,(a,b,d) in enumerate(zip(first,second,different,strict=True)):
        word=api.tick(word,n,int(a),int(b),int(d))
    w=first-second
    fixed=-int(w.sum())
    span=int(16*abs(w[different]).sum())
    check(word%SIZE-BIAS==fixed-span and word//SIZE-BIAS==fixed+span,"summed sharp extrema")
    return dict(changed=int(np.count_nonzero(w)),informative=int(np.count_nonzero(w[different])),
                net_more=int(w.sum()),low=fixed-span,high=fixed+span)


def arms(choice):
    menu=choice["rows"]
    last=menu[3]
    diag=[row["cross"][j] for j,row in enumerate(menu)]
    pairs={"operator":(diag[3],last["cross"][0]),"uniform":(diag[3],last["exact_random"]),
           "parent":(last["cross"][0],diag[0]),"total":(diag[3],diag[0]),
           "unchanged":(diag[3],last["hold"]),"all_six":(diag[3],last["all_six"]),
           "exhaustive":(diag[3],choice["exhaustive"])}
    for j,name in enumerate(("first","second","third")):
        pairs[name]=diag[j+1],diag[j]
    for j,name in enumerate(("never","always","constant","threshold")):
        pairs[name]=diag[3],j
    return pairs


def predict(folder,lib,freeze):
    api=Payoff(lib)
    local=Update(lib)
    summaries={}
    for name in NAMES[3:]:
        data,meta=design(local,folder,name)
        expected=freeze["panels"][name]
        check(meta==expected["meta"],"mask lock")
        subset=expected["support"]
        result={}
        for j,base in enumerate(BASES):
            mask=data[4][subset:,j].transpose(1,0,2).reshape(len(data[4][0,j]),-1).astype(np.int64)
            diff=np.concatenate([pair[j].cheap!=pair[j].full for pair in data[3][subset:]])
            def cnt(index):
                return mask[index].sum(axis=0) if isinstance(index,list) else mask[index]*20
            bounds={k:extrema(api,cnt(a),cnt(b),diff)
                    for k,(a,b) in arms(expected["choice"]).items()}
            result[base]=dict(pairs=bounds,disagreements=int(diff.sum()),rows=len(diff))
        summaries[name]=result
    check(local.report()==freeze["calls"],"same updates")
    return dict(lock=h(js(freeze)),panels=summaries,scale=20,native=api.report())


if __name__=="__main__":
    from disc_data import load
    sys.stdout.buffer.write(js(predict(*map(Path,sys.argv[1:]),load(HERE/"disc_freeze.json"))))
