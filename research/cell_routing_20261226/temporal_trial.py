"""Fixed image support. No decoded pixels or private states in the record."""
import json
from pathlib import Path
import sys
from time import perf_counter_ns as clock

import torch

from image_trial import ORDERS,REPLAY,SUBSET,setup,draws,digest,arrayid,save,require,HERE
from temporal_state import ARMS,extract,Project,intervene,mse

PLAN = "aaf5d0b6c865744a6cfbdc95bb1bae20a4d3b488"
HISTORY = "3220fcb6bd59dd33c499064f8075028b46aa5a89a53b31dc30bf2c5920a851fd"


def one(seed,old,module,types,data,out):
    torch.manual_seed(seed)
    model = module.make_model("hcsn_state",types)
    model.eval()
    model.requires_grad_(False)
    indices,stream = draws(seed)
    require(old["training_index"]==stream and old["subset"]==SUBSET,"presentations")
    source = data["train"][0]
    train = source[indices.flatten()]
    valid = data["validation"][0]
    target = data["test"][0]
    start = clock()
    zt,_ = extract(model,train)
    zv,_ = extract(model,valid)
    elapsed = clock()-start
    # Training features are computed without test images.
    fitted = {}
    stats = {}
    projections = {}
    for arm in ARMS:
        kernel = Project(arm,seed)
        fit,meta = kernel.solve(zt,train,zv,valid)
        fitted[arm] = kernel,fit
        stats[arm] = meta
        projections[arm] = arrayid(kernel.W)
    del zt,zv
    seq,delta = extract(model,target,True)
    fitted_preds = {}
    errors = {}
    for arm,(kernel,fit) in fitted.items():
        base = kernel.predict(fit,kernel.features(seq))
        fitted_preds[arm] = base
        errors[arm] = (base-target.double()).square().reshape(-1,4,7,28).mean((2,3))
        stats[arm].update(mse(base,target),projection=projections[arm],
                         output=arrayid(base),error=arrayid(errors[arm]),interventions=[])
    torch.save(errors,out/("errors_"+str(seed)+".pt"))
    mean = source.mean(0)
    swapped = torch.cat([v.roll(1,0) for v in target.split(32)])
    require((target-swapped).abs().sum((1,2)).gt(0).all(),"derangement")
    for kind,template in (("mean",mean),("swap",swapped)):
        for j in range(4):
            proposal = intervene(target,j,template)
            alt,_ = extract(model,proposal)
            for arm,(kernel,fit) in fitted.items():
                pred = kernel.predict(fit,kernel.features(alt))
                state_change = kernel.state_values(seq)-kernel.state_values(alt)
                output_change = pred-fitted_preds[arm]
                r = mse(pred,target)
                stats[arm]["interventions"].append(dict(kind=kind,segment=j,
                    state_ms=float(state_change.double().square().mean()),
                    output_ms=float(output_change.square().mean()),
                    mse=r["mse"],local_delta=r["bands"][j]-stats[arm]["bands"][j]))
    for key in ("C","E","G"):
        row = next(r for r in old["rows"] if r["key"]==key)
        name = {"C":"frozen","E":"pixel","G":"pca"}[key]
        stats[name] = dict(mse=row["mse"])
    print(seed,round(delta,10),[round(q["mse"],7) for q in stats.values()],flush=True)
    return dict(seed=seed,step_error=delta,training_index=stream,shared_extract_ns=elapsed,
                states=arrayid(seq),profiles=stats)


def run(src,subset,proof,original,pairs,out):
    train,types,data = setup(src,subset,proof)
    require(digest(pairs)==HISTORY,"previous")
    files = json.loads(pairs.read_bytes())["files"]
    out.mkdir(mode=0o700)
    reports = []
    for s in ORDERS:
        path = original/("image_"+str(s)+".json")
        require(files[path.name]==digest(path),"prior")
        r = one(s,json.loads(path.read_bytes()),train,types,data,out)
        reports.append(r)
    joint = []
    for r in reports[1:]:
        scores = torch.load(out/("errors_"+str(r["seed"])+".pt"),map_location="cpu",weights_only=True)
        for k,v in scores.items():
            require(arrayid(v)==r["profiles"][k]["error"],"residuals")
        joint.append(scores["last"]-scores["four"])
    d = torch.stack(joint).mean(0)
    by = []
    for diff in (d.mean(1),d[:,:2].mean(1),d[:,2:].mean(1),*d.T):
        leave = (diff.sum()-diff)/255
        by.append(dict(won=int((diff>0).sum()),lost=int((diff<0).sum()),
                       mean=float(diff.mean()),deleted=[float(leave.min()),float(leave.max())]))
    save(out/"temporal.json",dict(plan=PLAN,previous=HISTORY,replay=REPLAY,rows=reports,pairs=by,
         sources={k:digest(HERE/k) for k in ("temporal_state.py","temporal_trial.py",
                                           "image_trial.py","image_readout.py")},
         production=False,settlement=False))


if __name__=="__main__":
    run(*(Path(p).resolve() for p in sys.argv[1:]))
