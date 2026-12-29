"""Run frozen scales with prior score checks and per-slice accounting."""
import json
from pathlib import Path
import sys
import time
import numpy as np

from suffix_inputs import body,check,sha,SIZES
from tree_fit import levels
from tree_native_trial import PRIOR,store
from tree_score import load_panel,matrices,METRICS,PANEL
from tree_mix import Bank,run_stage,verify_regret,NAMES


def reduce(records,held):
    groups = {}
    for name,sl in (("train",slice(0,3)),("transfer",slice(3,None))):
        for task,index in (("known",~held),("held",held)):
            groups[name+"_"+task] = {
                key:np.stack([v[key].reshape(-1,6,5)[index,sl,:].mean(axis=1).mean(axis=0)
                            for v in records]) for key in NAMES}
    review = {}
    for a in NAMES:
        curves = np.stack([g[a] for g in groups.values()])
        delta = np.stack([g[a][-1]-g["joint8S"][-1] for g in groups.values()])
        counts = [int((np.diff(curves[:,:,:2],axis=1)<0).sum()),int((delta[:,:2]<0).sum()),
                  int((delta[:,3:]>=0).sum())]
        review[a] = dict(passed=counts,success=counts==[24,8,8],final_changes=delta.tolist())
    return dict(groups=list(groups),curves={n:{k:v.tolist() for k,v in r.items()}
                   for n,r in groups.items()},comparison=review)


def run(folder,receipts,panel,old,root):
    ref = Path(old)
    target = Path(root)
    target.mkdir()
    manifest = (ref/"run.json").read_bytes()
    check(sha(manifest)==PRIOR,"prior run")
    old_scores = json.loads(manifest)["records"]
    held,texts = load_panel(panel)
    y,lengths = matrices(texts)
    control = []
    banks,records,history = [],[],[]
    start = time.perf_counter_ns()
    for n,parts in levels(folder,receipts):
        banks.append([Bank(counts) for counts in parts])
        print(n,"banks",len(banks),flush=True)
        point = time.perf_counter_ns()
        values,generated,proof = run_stage(banks,y,lengths,history)
        duration = time.perf_counter_ns()-point
        digests = {}
        checks = {}
        for a,score in values.items():
            raw = score.astype("<f8").tobytes()
            with (target/f"{n}-{a}.bin").open("xb") as f:
                f.write(raw)
            digests[a] = [sha(raw),generated[a]]
            if a in ("joint8S","joint64S"):
                arm = a[:-1]
                v, = [x for x in old_scores if x["size"]==n and x["arm"]==arm]
                baseline = (ref/f"{n}-{arm}.bin").read_bytes()
                check(sha(baseline)==v["score_digest"],"old score")
                comp = np.frombuffer(baseline,dtype="<f8").reshape(-1,5)
                checks[a] = dict(generation=generated[a]==v["free_digest"],
                                 maximum=float(np.max(abs(comp[:,:2]-score[:,:2]))),
                                 discrete=int((comp[:,2:]!=score[:,2:]).sum()))
        result = dict(size=n,proof=proof,prior_check=checks,outputs=digests,score_ns=duration)
        store(target/f"{n}.json",result)
        print(n,checks,duration,flush=True)
        verify_regret(proof)
        for v in checks.values():
            check(v["generation"] and v["maximum"]<1.e-11 and v["discrete"]==0,"prior output")
        records.append(values)
        control.append(result)
    check([v["size"] for v in control]==list(SIZES),"complete")
    answer = reduce(records,held)
    answer.update(panel=PANEL,prior=PRIOR,metrics=METRICS,arms=NAMES,sizes=SIZES,
                  stages=control,elapsed_ns=time.perf_counter_ns()-start)
    store(target/"tree_mixture.json",answer)
    print({k:v["passed"] for k,v in answer["comparison"].items()})


if __name__=="__main__":
    run(*sys.argv[1:])
