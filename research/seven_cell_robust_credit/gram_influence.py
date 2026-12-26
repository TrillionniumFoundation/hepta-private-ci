"""Post-hoc mechanism check on A only. Do splits change when no training label has multiple bits?"""
from collections import Counter
import json
from pathlib import Path
import sys

import numpy as np
from gram_train import MODELS,SEEDS,inputs,represent,train_one
from sense_prepare import HERE,check,digest,pin,dump


def run(path):
    packet,x = inputs(path,"A")
    labels = packet["labels"]
    lengths = [v.bit_count() for v in labels]
    many = [i for i,s in enumerate(lengths) if s>=2]
    placebo = [i for i,s in enumerate(lengths) if s==1][:len(many)]
    check(len(many)==len(placebo)==4 and set(many).isdisjoint(placebo),"controls")
    fit = json.loads((HERE/"gram_train.json").read_bytes())
    result = {}
    names = ("padded","identity","dice")
    for test,drop in [("single_only",many),("remove_four_single",placebo)]:
        sel = [i for i in range(len(labels)) if i not in drop]
        y = [labels[i] for i in sel]
        features = x[sel]
        code,gram,ids,stats = represent(y)
        check(len(y)==376,"equal exposure")
        width = fit["geometry"]["padded"]
        for k in names:
            pad = width-code[k].shape[1]
            check(pad>=0,"dimensions")
            code[k] = np.pad(code[k],((0,0),(0,pad)))
        if test=="single_only":
            check(all(np.array_equal(gram["dice"],gram[k]) for k in names),"same Gram matrix")
        trials = []
        for source in MODELS:
            for seed in SEEDS:
                models,roots = [],[]
                for k in names:
                    info,data,witness = train_one(source,k,seed,features,y,code[k],gram[k],ids)
                    models.append(info["model"])
                    roots.append(info["roots"])
                trials.append(dict(source=source,seed=seed,models=models,roots=roots))
        result[test] = dict(sizes=stats["sizes"],targets=len(y),width=width,
             different_models=sum(len(set(x["models"]))>1 for x in trials),
             different_root_receipts=sum(len(set(x["roots"]))>1 for x in trials),
             model_pair_differences=[sum(x["models"][i]!=x["models"][2] for x in trials) for i in (0,1)],
             combined=pin(dump(trials)),counts=Counter(v.bit_count() for v in y))
    return dict(source=digest(Path(__file__)),trainer=digest(HERE/"gram_train.py"),
                fits=2*len(names)*len(MODELS)*len(SEEDS),controls=result)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),indent=2,sort_keys=True))
