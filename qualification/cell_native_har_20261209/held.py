"""Cold participant-level testing of the frozen heads and preselected models."""
import time
from pathlib import Path

import numpy as np

from study import NAMES, design, dump, forward, intake, load, sha, stats, target


def test():
    begin, cpu = time.monotonic(), time.process_time()
    x, y, person, usable = intake("test")
    frozen = load("train.json.gz")
    assert len(x) == 2947 and len(np.unique(person)) == 9
    assert set(frozen["train_subjects"]).isdisjoint(set(person))
    assert sha(Path("trained.npz").read_bytes()) == frozen["checkpoint_sha256"]
    trials, maxerr, nfor, nsvd = [], 0., 0, 0
    with np.load("trained.npz", allow_pickle=False) as ck:
        for row in frozen["conditions"]:
            pair, seed, task, size = row["pair"], row["seed"], row["task"], row["size"]
            tag = f"s{seed}-t{task}"
            pref = tag+"-n"+str(size)
            ids = usable[np.isin(y[usable],pair)]
            xx = design((x[ids] - ck[tag+"-mean"]) @ ck[tag+"-transform"])
            rr = design(x[ids])
            yy, people = target(y,ids,pair), person[ids]
            outputs = {}
            for k,cand in enumerate(row["candidates"]):
                key = pref+"-j"+str(k)+"-"
                for arm in ("shared","private"):
                    factors=[ck[key+arm+"-"+str(i)] for i in range(3)]
                    outputs[k,arm]=forward(factors,xx)
                    nfor += 1
                for arm,features in [("svd_pca",xx),("svd_raw",rr)]:
                    outputs[k,arm]=features @ ck[key+arm]
                    nsvd += 1
                dif=np.abs(outputs[k,"private"]-outputs[k,"svd_pca"])
                maxerr=max(maxerr,float(dif.max()))
                assert np.allclose(outputs[k,"private"],outputs[k,"svd_pca"],rtol=1e-6,atol=1e-6)
            centers = ck[pref+"-centers"]
            # Normalized signed difference. Its zero class boundary is nearest centroid.
            axis = centers[1]-centers[0]
            mid = .5*(centers[1]+centers[0])
            centre_output = 2*((x[ids]-mid)@axis)/(axis@axis)
            assert float(axis@axis)>0
            per = {nm:stats(yy,outputs[tuple(addr)],people) for nm,addr in row["picked"].items()}
            per["centroid"] = stats(yy,centre_output,people)
            assert set(per)==set(NAMES)
            trials.append(dict(seed=seed,task=task,size=size,reports=per,rows=len(ids),
                     selected=row["picked"],test_rows_sha256=sha(np.asarray(ids,dtype="<i4").tobytes())))
    dump("held.json.gz",dict(test_subjects=np.unique(person).tolist(),eligible_windows=len(usable),
         conditions=trials,counts=dict(native_head_forwards=nfor,svd_forwards=nsvd,centroid_forwards=len(trials)),
         max_native_svd_prediction_abs_error=maxerr,wall=time.monotonic()-begin,cpu=time.process_time()-cpu))
    print("TEST",len(trials),nfor,nsvd,maxerr,flush=True)
