"""Independent aggregation of exact test counts by participant; no training or model selection."""
import collections
import gzip
import hashlib
import json
from pathlib import Path

import numpy as np


def read(name):
    return json.loads(gzip.decompress(Path(name).read_bytes()))


def avg(d, name, who, metric):
    pair = d["reports"][name][who]
    assert len(pair)==2 and all(k[2]>0 for k in pair)
    if metric==0:
        for err,_,n in pair:
            assert abs(err*n-round(err*n))<1.e-8
    return sum(k[metric] for k in pair)*.5


def main():
    train,held=read("train.json.gz"),read("held.json.gz")
    assert train["checkpoint_sha256"]==hashlib.sha256(Path("trained.npz").read_bytes()).hexdigest()
    seen=set()
    trn=set(train["train_subjects"])
    people=sorted(map(str,held["test_subjects"]),key=int)
    assert len(people)==9 and trn.isdisjoint(map(int,people))
    options=set(held["conditions"][0]["reports"])
    required={"legacy","positive","optional","svd_pca","svd_raw","centroid","shared_grid","shared_zero","private_grid","private_zero"}
    assert options==required
    fits=0
    for r,h in zip(train["conditions"],held["conditions"],strict=True):
        key=(r["seed"],r["task"],r["size"])
        assert key==(h["seed"],h["task"],h["size"]) and key not in seen
        seen.add(key)
        roles=[set(k) for k in r["roles"]]
        assert set.union(*roles)==trn and list(map(len,roles))==[12,4,5]
        assert not any(roles[i]&roles[j] for i in range(3) for j in range(i))
        alloc=r["allocations"]
        blocks=[set(alloc["old"][0]+alloc["old"][1]),set(alloc["fit"]),set(alloc["inner"]),set(alloc["cal"])]
        assert not any(blocks[i]&blocks[j] for i in range(4) for j in range(i))
        assert all(set(h["reports"][n])==set(people) for n in required)
        t=r["candidates"]; fits+=2*len(t)
        for v in t:
            assert v["strength"]>=0 and v["fit_and_inner_mac"]>0
            if v["strength"]>0:
                assert v["positive_diagonal_adds"]==2+min(r["size"],17) and v["positive_scalar_multiplies"]==2
            else:assert v["positive_diagonal_adds"]==v["positive_scalar_multiplies"]==0
        for name,(j,organization) in r["picked"].items():
            assert [j,organization]==h["selected"][name]
            if name in ("legacy","private_zero","shared_zero"):assert j==0
            else:
                grid=range(1 if name=="positive" else 0,len(t))
                c=[(t[i]["calibration"][t[i]["selected"] if name in ("optional","positive") else organization],i) for i in grid]
                assert min(c)[1]==j
    assert len(seen)==72 and fits==train["counts"]["native_proposal_fits"]==720
    res={}
    rng=np.random.default_rng(430901)
    bidx=rng.integers(0,len(people),size=(9999,len(people)))
    for size in [8,16]:
        cells=[r for r in held["conditions"] if r["size"]==size]
        assert len(cells)==36
        rows={}
        for n in sorted(options):
            person_mean=np.asarray([[np.mean([avg(c,n,p,i) for c in cells]) for i in (0,1)] for p in people])
            rows[n]=dict(subject_berr=person_mean[:,0].tolist(),subject_mse=person_mean[:,1].tolist(),
                         berr=float(person_mean[:,0].mean()),mse=float(person_mean[:,1].mean()))
        compares={}
        for a,b in [("positive","legacy"),("optional","legacy"),("private_grid","private_zero"),
                    ("shared_grid","shared_zero"),("optional","svd_raw"),("private_grid","svd_pca")]:
            ab={}
            for metric in ("berr","mse"):
                delta=np.asarray(rows[a]["subject_"+metric])-np.asarray(rows[b]["subject_"+metric])
                boots=np.mean(delta[bidx],axis=1)
                ab[metric]=dict(delta=float(np.mean(delta)),bootstrap95=np.quantile(boots,[.025,.975]).tolist(),
                    subjects=delta.tolist(),leave_one_out=[float(np.delete(delta,i).mean()) for i in range(9)])
            compares[a+" minus "+b]=ab
        chosen={arm:dict(collections.Counter(f"{c['selected'][arm][0]}-{c['selected'][arm][1]}" for c in cells)) for arm in ["optional","positive","legacy","svd_pca","svd_raw"]}
        tr=[v for v in train["conditions"] if v["size"]==size]
        costs={w:sum(sum(k[w] for k in r["candidates"]) for r in tr) for w in
               ["fit_and_inner_mac","calibration_mac","positive_diagonal_adds","positive_scalar_multiplies"]}
        costs["legacy_standalone_fit_and_inner_mac"]=sum(r["candidates"][0]["fit_and_inner_mac"] for r in tr)
        res[str(size)]=dict(arms=rows,comparisons=compares,selected_counts=chosen,native_costs=costs)
    report=dict(results=res,subjects=people,number_of_paired_bootstrap_replicates=len(bidx),conditions_verified=len(seen),
                fit_counts=train["counts"],held_forwards=held["counts"],
                cold_maxerr=held["max_native_svd_prediction_abs_error"],train_maxerr=train["max_private_weight_abs_error"])
    Path("summary.json").write_text(json.dumps(report,indent=2,sort_keys=True,allow_nan=False)+"\n")
    print("READBACK",len(seen),fits,flush=True)


if __name__=="__main__":main()
