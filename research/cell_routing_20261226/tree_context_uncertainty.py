"""Paired ID-level bootstrap for the ten directional endpoints in each cell."""
from pathlib import Path
import sys,json,time
import numpy as np
from suffix_inputs import check,sha,SIZES
from tree_native_trial import store
from tree_context import ARMS
from tree_score import PANEL,load_panel

PIN = "47e1caa0f099157444d4fd4cb019431964863d71e8aa33557258d9a282a8aaa6"


def resample(folder,trial,held,arms,reps,seed,post_hoc):
    start = time.perf_counter_ns()
    groups = trial["groups"]
    check(tuple(trial["arms"])==tuple(arms) and list(arms)[0]=="joint8S","arm order")
    samples = []
    for n,s in zip(SIZES,trial["stages"],strict=True):
        check(n==s["size"],"size")
        level = []
        for a in arms:
            b = (folder/f"{n}-{a}.bin").read_bytes()
            check(sha(b)==s["outputs"][a][0],"raw")
            level.append(np.frombuffer(b,dtype="<f8").reshape(len(held),6,7))
        samples.append(np.stack(level,axis=2))
    scores = np.stack(samples,axis=3)
    count = 4*len(arms)*10
    rank = reps-reps//(20*count)
    check(reps%128==0 and reps-rank>=20,"replications")
    out = {k:dict(growth=0,baseline=0,free=0,groups={}) for k in arms}
    records = []
    for h,(task,rows) in enumerate((("known",~held),("held",held))):
        rng = np.random.default_rng(seed+h)
        v = scores[rows]
        n = len(v)
        g = np.stack([v[:,:3].mean(axis=1),v[:,3:].mean(axis=1)],axis=1)
        y = g[:,:,:,3]-g[:,:,0:1,3]
        A = np.diff(g[:,:,:,:,:2],axis=3).reshape(n,2,len(arms),6)
        delta = np.concatenate((A,y[:,:,:,:2],-y[:,:,:,3:5]),axis=3)
        data = delta.reshape(n,-1).copy()
        means = np.empty((reps,data.shape[1]))
        for j in range(0,reps,128):
            i = rng.integers(0,n,size=(128,n))
            weights = np.bincount((i+n*np.arange(128)[:,None]).ravel(),minlength=128*n)
            means[j:j+128] = weights.reshape(128,n).astype(float)@data/n
            if j==0:
                check(abs(means[0]-data[i[0]].mean(axis=0)).max()<1e-12,"direct")
        records.append(dict(seed=seed+h,n=n,task=task,sha=sha(means.astype("<f8").tobytes())))
        upper = np.partition(means,rank-1,axis=0)[rank-1].reshape(2,len(arms),10)
        for j,prefix in enumerate(("train","transfer")):
            name = prefix+"_"+task
            for i,a in enumerate(arms):
                raw = np.array(trial["curves"][name][a])
                check(np.max(abs(g[:,j,i].mean(axis=0)-raw))<1e-12,"curve")
                report = out[a]
                t = upper[j,i]
                report["growth"] += int((t[:6]<0).sum())
                report["baseline"] += int((t[6:8]<0).sum())
                report["free"] += int((t[8:]<=0).sum())
                report["groups"][name] = dict(delta=delta[:,j,i].mean(axis=0).tolist(),
                                               upper=t.tolist(),distinct_IDs=(delta[:,j,i]!=0).sum(axis=0).tolist())
    return dict(panel=trial["panel"],post_hoc=post_hoc,arms=out,counts=count,rank=rank,
                repetitions=reps,resampling=records,elapsed_ns=time.perf_counter_ns()-start)


def run(folder,panel,path):
    root = Path(folder)
    raw = (root/"tree_context.json").read_bytes()
    trial = json.loads(raw)
    check(sha(raw)==PIN and trial["panel"]==PANEL,"trial pin")
    held,_ = load_panel(panel)
    report = resample(root,trial,held,ARMS,147456,528779,True)
    report["trial"] = PIN
    store(Path(path),report)
    print({k:(x["growth"],x["baseline"],x["free"]) for k,x in report["arms"].items()})


if __name__=="__main__":
    run(*sys.argv[1:])
