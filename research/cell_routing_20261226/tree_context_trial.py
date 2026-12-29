"""Bound all prefixes and keep prior predictions pinned independently of the new methods."""
import json
import sys
import time
from pathlib import Path
import numpy as np
from suffix_inputs import check,sha,SIZES,LANG
from tree_fit import levels
from tree_panel import train
from tree_score import PANEL,METRICS,load_panel,matrices
from tree_mix import Bank
from tree_mix_resample import PIN
from tree_native_trial import store
from tree_context import ARMS,fit
from tree_context_score import run


def reduce(records,held):
    groups = {}
    for name,sl in (("train",slice(0,3)),("transfer",slice(3,None))):
        for task,index in (("known",~held),("held",held)):
            groups[name+"_"+task] = {
                key:np.stack([v[key].reshape(-1,6,7)[index,sl,:].mean(axis=1).mean(axis=0)
                            for v in records]) for key in ARMS}
    review = {}
    for a in ARMS:
        curves = np.stack([g[a] for g in groups.values()])
        delta = np.stack([g[a][-1]-g["joint8S"][-1] for g in groups.values()])
        counts = [int((np.diff(curves[:,:,:2],axis=1)<0).sum()),int((delta[:,:2]<0).sum()),
                  int((delta[:,3:5]>=0).sum())]
        review[a] = dict(passed=counts,success=counts==[24,8,8],final_changes=delta.tolist())
    return dict(groups=list(groups),curves={n:{k:v.tolist() for k,v in r.items()}
                   for n,r in groups.items()},comparison=review)


def trial(folder,ref,panel,prior,dest):
    root = Path(dest)
    root.mkdir()
    old = Path(prior)
    manifest = (old/"tree_mixture.json").read_bytes()
    check(sha(manifest)==PIN,"reference")
    history = json.loads(manifest)["stages"]
    held,texts = load_panel(panel)
    y,lengths = matrices(texts)
    source = train(folder)
    banks = []
    records = []
    stages = []
    for k,(n,cells) in enumerate(levels(folder,ref)):
        check(n==history[k]["size"]==SIZES[k],"training sizes")
        print(n,"fit",flush=True)
        banks.append([Bank(c) for c in cells])
        start = time.perf_counter_ns()
        context = [fit(source[lang][:n],c) for lang,c in zip(LANG,cells,strict=True)]
        nodes = [[len(t.keys) for t in m] for m in context]
        ready = time.perf_counter_ns()
        print(n,"score",list(map(sum,nodes)),flush=True)
        scores,generated,proof = run(banks,context,y,lengths)
        end = time.perf_counter_ns()
        del context
        rows = {}
        outputs = {}
        prior_check = {}
        for i,name in enumerate(ARMS):
            v = np.ascontiguousarray(scores[:,i],dtype="<f8")
            blob = v.tobytes()
            label = f"{n}-{name}.bin"
            with (root/label).open("xb") as f:
                f.write(blob)
            outputs[name] = [sha(blob),generated[name]]
            rows[name] = v
            if name in ("joint8S","D"):
                digest,gen = history[k]["outputs"][name]
                original = (old/label).read_bytes()
                check(sha(original)==digest,"old bytes")
                comp = np.frombuffer(original,dtype="<f8").reshape(-1,5)
                prior_check[name] = dict(generation=generated[name]==gen,
                                        max_error=float(abs(v[:,:2]-comp[:,:2]).max()),
                                        discrete=int((v[:,2:5]!=comp[:,2:]).sum()))
        item = dict(size=n,nodes=nodes,fit_ns=ready-start,score_ns=end-ready,
                    proof=proof,checks=prior_check,outputs=outputs)
        store(root/f"{n}.json",item)
        print(n,proof,prior_check,flush=True)
        for c in prior_check.values():
            check(c["generation"] and c["max_error"]<1e-11 and not c["discrete"],"comparison")
        stages.append(item)
        records.append(rows)
    check(len(stages)==len(SIZES),"complete")
    study = reduce(records,held)
    study.update(panel=PANEL,prior=PIN,metrics=METRICS+("first_six","after_six"),
                 arms=ARMS,sizes=SIZES,stages=stages)
    store(root/"tree_context.json",study)
    print({name:r["passed"] for name,r in study["comparison"].items()})


if __name__=="__main__":
    trial(*sys.argv[1:])
