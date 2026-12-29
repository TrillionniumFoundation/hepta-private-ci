"""Post-hoc paired uncertainty of the loss contrasts. No test split is opened."""
from pathlib import Path
import sys,json,time
import numpy as np
from suffix_inputs import body,check,sha,SIZES
from tree_score import load_panel,PANEL
from tree_native_trial import store
from tree_mix import NAMES

PIN = "9e0d1c0e316ceef0ceb39caa8d2d65ea721068f3fa9e7bd95c5a2479e1b97784"
CONTRASTS = 12*4*4*2
REPS = 153600
RANK = REPS-REPS//(20*CONTRASTS)


def read(folder):
    raw = (folder/"tree_mixture.json").read_bytes()
    check(sha(raw)==PIN,"trial")
    trial = json.loads(raw)
    check(trial["panel"]==PANEL and trial["arms"]==list(NAMES),"trial schema")
    rows = []
    for n,r in zip(SIZES,trial["stages"],strict=True):
        check(n==r["size"],"sizes")
        samples = []
        for a in NAMES:
            blob = (folder/f"{n}-{a}.bin").read_bytes()
            check(sha(blob)==r["outputs"][a][0],"score binding")
            samples.append(np.frombuffer(blob,dtype="<f8").reshape(-1,6,5))
        rows.append(np.stack(samples,axis=2))
    return trial,np.stack(rows,axis=3)


def run(root,panel,out):
    start = time.perf_counter_ns()
    held,_ = load_panel(panel)
    trial,s = read(Path(root))
    rec = {a:dict(growth=0,baseline=0,details={}) for a in NAMES}
    seeds = []
    for k,(rows,name) in enumerate(((~held,"known"),(held,"held"))):
        # Reuse the same resample across all locales of one ID.
        v = s[rows,:,:,:,:2]
        groups = np.stack([v[:,:3].mean(axis=1),v[:,3:].mean(axis=1)],axis=1)
        delta = np.concatenate([np.diff(groups,axis=3),groups[:,:, :,3:4]-groups[:,:,0:1,3:4]],axis=3)
        n = len(delta)
        values = delta.reshape(n,-1).copy()
        seed = 528649+k
        rng = np.random.default_rng(seed)
        means = np.empty((REPS,values.shape[1]))
        for t in range(0,REPS,256):
            indices = rng.integers(0,n,size=(256,n))
            bins = np.bincount((indices+n*np.arange(256)[:,None]).ravel(),minlength=256*n)
            means[t:t+256] = bins.reshape(256,n).astype(float)@values/n
            if not t:
                check(np.max(np.abs(means[0]-values[indices[0]].mean(axis=0)))<1.e-12,"resample")
        upper = np.partition(means,RANK-1,axis=0)[RANK-1].reshape(delta.shape[1:])
        seeds.append(dict(slice=name,n=n,seed=seed,means=sha(means.astype("<f8").tobytes())))
        avg = delta.mean(axis=0)
        for j,tag in enumerate(("train","transfer")):
            group = tag+"_"+name
            for i,a in enumerate(NAMES):
                v = rec[a]
                v["growth"] += int((upper[j,i,:3]<0).sum())
                v["baseline"] += int((upper[j,i,3]<0).sum())
                v["details"][group] = dict(mean=avg[j,i].tolist(),upper=upper[j,i].tolist())
                ref = np.array(trial["curves"][group][a])
                check(np.max(abs(np.diff(ref[:,:2],axis=0)-avg[j,i,:3]))<1e-12,"growth")
                check(np.max(abs(ref[-1,:2]-trial["curves"][group][NAMES[0]][-1][:2]-avg[j,i,3]))<1e-12,
                      "versus primary")
        print(name,n,flush=True)
    store(Path(out),dict(trial=PIN,panel=PANEL,resampling=seeds,count=CONTRASTS,rank=RANK,
                         repetitions=REPS,arms=rec,post_hoc=True,elapsed_ns=time.perf_counter_ns()-start))
    print({a:(r["growth"],r["baseline"]) for a,r in rec.items()})


if __name__=="__main__":
    run(*sys.argv[1:])
