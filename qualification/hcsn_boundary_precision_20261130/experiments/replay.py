"""Save and replay the affine readouts on the initial panel plus a previously untouched interval."""
import json
from pathlib import Path
import tempfile
import numpy as np
from edit_study import data, features, problem, ridge, solve
from clock_and_ce import cross_entropy

HERE = Path(__file__).resolve().parent


def main():
    images, labels, old, support, anchors, held = data()
    initial = json.loads((HERE/"results.json").read_text())
    ce = json.loads((HERE/"cold_and_ce.json").read_text())["physical"]
    keep = {}
    with tempfile.TemporaryDirectory() as tmp:
        for seed in [17,41,73]:
            path=Path(tmp)/'ce.npz'
            cross_entropy(seed,"physical",path)
            with np.load(path) as model:
                parent,mu,sd=(model[k].copy() for k in ("parent","mu","sd"))
                cols=[model["extra"].copy()]
            raw,_=features(images[np.r_[old,support]],"physical",seed)
            full=np.c_[(raw-mu)/sd,np.ones(len(raw))]
            xo,xs=full[:len(old)],full[len(old):]
            assert np.array_equal(parent,ridge(xo,labels[old],9))
            p=problem(xo,xs,anchors,(xs@parent).max(1)+.1)
            for method in ("equality","inequality"):
                cols.append(solve(method,p)[0])
            for name,array in [("head",parent),("mu",mu),("sd",sd),("rows",np.stack(cols))]:
                keep[f"s{seed}_{name}"]=array
        np.savez_compressed(HERE/"physical_heads.npz",**keep)
    reports=[]
    with np.load(HERE/"physical_heads.npz",allow_pickle=False) as model:
        for seed in [17,41,73]:
            head,mu,sd,rows=(model[f"s{seed}_{k}"] for k in ("head","mu","sd","rows"))
            for name,ix in [("untouched_250",np.arange(1000,1250)),("initial_547",held)]:
                raw,_=features(images[ix],"physical",seed)
                inputs=np.c_[(raw-mu)/sd,np.ones(len(raw))]
                prev=inputs@head
                y=labels[ix]; isold=y!=9
                for w,method in zip(rows,("logistic","equality","inequality")):
                    pred=np.c_[prev,inputs@w].argmax(1)
                    measures=dict(novel_correct=int((pred[~isold]==9).sum()),
                                  old_flips=int((pred[isold]!=prev[isold].argmax(1)).sum()),
                                  old_correct=int((pred[isold]==y[isold]).sum()))
                    if name=="initial_547":
                        if method=="logistic":
                            expected=next(r['measure'] for r in ce if r['seed']==seed and r['method']==method)
                        else:
                            expected=next(r['rows'][method] for r in initial if r['arm']=='physical' and r['seed']==seed)
                        assert all(expected[k]==v for k,v in measures.items())
                    # Independent batching of original floating cell computation; same native outputs -> same decisions.
                    raw2,_=features(images[ix],"physical",seed,batch_size=29)
                    x2=np.c_[(raw2-mu)/sd,np.ones(len(raw2))]
                    pred2=np.c_[x2@head,x2@w].argmax(1)
                    assert np.array_equal(pred,pred2)
                    reports.append(dict(panel=name,seed=seed,method=method,old_n=int(isold.sum()),
                        novel_n=int((~isold).sum()),parent_old_correct=int((prev[isold].argmax(1)==y[isold]).sum()),
                        independent_batch_same_decisions=True,**measures))
    (HERE/"replay.json").write_text(json.dumps(reports,indent=2)+"\n")

if __name__=="__main__":main()
