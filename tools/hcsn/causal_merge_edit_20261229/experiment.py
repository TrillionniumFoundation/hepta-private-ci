"""Executable retrospective diagnostic. No category field enters the analysis."""
import argparse
import io
import json
from pathlib import Path
import tempfile
import time
import numpy as np
import assembly as a
from features import (examples,subspace,extract,Stem,F,TAGS,REPOS,HERE,STEM,VERIFY,sha,
                      digest,PIN,check)


def drift(v):
    return dict(peak=a.peak(v),rms=float(np.sqrt(np.mean(v**2))),squared=a.energy(v))


def classify(m,h):
    return m.predict(h)[:,4].astype("d")


def archive(array):
    buf = io.BytesIO()
    np.save(buf,np.ascontiguousarray(array),allow_pickle=False)
    return buf.getvalue()


def witness(k,z,protect,h,unrelated):
    # The witness is constructed centrally *after* estimation, outside the allowed 24-column basis.
    dim = h.shape[1]
    unique = np.unique(h,axis=0)
    restricted = unique-(unique@protect)@protect.T
    restricted[:,-1] = 0
    s = np.linalg.svd(restricted,compute_uv=False)
    rank = int((s>s[0]*a.RC).sum())
    basis = np.vstack((k,np.eye(1,dim,dim-1),unique,z.T))
    q,_ = np.linalg.qr(basis.T,mode="reduced")
    u = unrelated[0].astype("d")
    v = u-q@(q.T@u)
    v /= a.norm(v)
    update = np.array([1.,-1.,0.,0.])[:,None]*v
    check(a.peak(basis@update.T)<1e-8 and a.peak(u@update.T)>1e-3,"null witness")
    capacity = dim-1-protect.shape[1]
    return dict(full_features=dim,unique_support_features=len(unique),protected_rank=protect.shape[1]+1,
                ambient_contrast_rank=rank,ambient_observable=3*rank,ambient_allowed=4*capacity,
                ambient_common=capacity,ambient_hidden_contrast=3*(capacity-rank),
                excluded_by_basis=4*(capacity-z.shape[1]),basis_columns=z.shape[1],
                witness=dict(norm=a.norm(update),support=a.peak(h@update.T),
                             protected=a.peak(k@update.T),outside_basis=a.peak(z.T@update.T),
                             first_unrelated=a.peak(u@update.T)))


def evaluate(m,base,w,h,cal,k,subsets,history,teacher):
    m.head = base.copy()
    old = m.predict(h)
    probe = cal[49:].reshape(-1,h.shape[-1])
    old_u = classify(m,probe)
    old_k = classify(m,k.astype(F))
    m.head[VERIFY] = w.astype(F)
    new = m.predict(h)
    new_u = classify(m,probe)
    new_k = classify(m,k.astype(F))
    other = np.arange(7)!=4
    check(np.array_equal(new[:,other],old[:,other]),"other readouts")
    delta = new[:,4].astype("d")-old[:,4].astype("d")
    out = dict(other_outputs_changed=int((old[:,other]!=new[:,other]).sum()),
               changed_rows=np.flatnonzero((m.head!=base).any(axis=1)).tolist(),
               bias_changed=int(np.count_nonzero(m.head[VERIFY,-1]!=base[VERIFY,-1])),
               weight_norm=a.norm(m.head[VERIFY].astype("d")-base[VERIFY]),
               protected_raw=drift(new_k-old_k),unrelated_raw=drift(new_u-old_u),
               unrelated_argmax=int(np.count_nonzero(old_u.argmax(1)!=new_u.argmax(1))),
               unrelated_strong_margin_flips=int(np.sum((old_u.argmax(1)!=new_u.argmax(1))&
                   (np.diff(np.sort(old_u,axis=1)[:,-2:],axis=1).ravel()>=.04))),
               raw_mean_change=a.peak(delta.mean(axis=1)),output=digest(new))
    for name,subset in subsets.items():
        change = delta[subset]
        out[name] = dict(rows=len(change),
            history_contract=drift(a.center(change-history[subset])),
            physical_teacher=drift(a.center(change-teacher[subset])),
            order_change=int(np.count_nonzero(new[subset,4].argmax(1)!=old[subset,4].argmax(1))))
    m.head = base.copy()
    return out


def measure(tag,cache,solvers):
    x,used,ids,group,seen,history = examples()
    train = group<4
    test = ~train
    check((group[1:]>=group[:-1]).all() and train.sum()==686 and (test&~seen).sum()==80,"cohort order")
    with np.load(cache/(tag+".npz"),allow_pickle=False) as data:
        src = json.loads(str(data["source"]))
        h,cal = data["h"],data["cal"]
    h64 = h.astype("d")
    check(digest(h)==src["hidden"] and digest(cal)==src["calibration"] and src["inputs"]==digest(x),"keys")
    original = STEM/"results"/tag/"weights.npz"
    check(sha(original.read_bytes())==src["release"],"weights changed")
    m = Stem.load(original)
    base = m.head.copy()
    w = base.astype("d")
    w0 = w[VERIFY]
    k,z,p,s,t = subspace(cal)
    # Four contrasts, with a common shift retained from the original VERIFY field.
    raw = .5*w[4:8]-.125*w[:4]
    transfer = a.center((raw@z).T).T@z.T
    target = h64@transfer.T
    all_support = np.flatnonzero(train)
    small = all_support[a.greedy(h64[train]@z,group[train])]
    rows = dict(all_exact=(all_support,target),budget_exact=(small,target),history_ls=(all_support,history))
    result = dict(tag=tag,source=src,subspace=dict(input_rank_spectrum=s.tolist(),basis_spectrum=t.tolist(),
                      Z=digest(z),K=digest(k),interference=a.peak(k@z)),
                  row_support=digest(ids[train]),pivot_indices=small.tolist(),
                  dimensions=witness(k,z,p,h64[train],cal[49:].reshape(-1,h.shape[1])),
                  merges={},physical={})
    candidates = dict(parent=w0,unprotected=w0+a.center(raw.T).T,direct=w0+transfer)
    for name,(subset,deltas) in rows.items():
        field,report = a.write(solvers,src,k,z,w0,h64[subset],deltas[subset],ids[subset],group[subset],name)
        result["merges"][name] = report
        candidates[name] = field
        check((report["strict"]=="accepted")==name.endswith("_exact"),"fit status")
    check(result["merges"]["budget_exact"]["leaf_ranks"]==[12]*4 and
          result["merges"]["budget_exact"]["merged"]["rank"]==24,"distributed rank")
    candidates["bounded"],result["bounded"] = a.bounded(solvers,src,k,z,w0,h64[train],history[train],
                                                       ids[train],group[train],candidates["direct"])
    strata = dict(support=train,replay=test,repeated=test&seen,novel=test&~seen)
    for name,field in candidates.items():
        result["physical"][name] = evaluate(m,base,field,h,cal,k,strata,history,target)
    fp32 = candidates["budget_exact"].astype(F)
    check(a.peak(candidates["budget_exact"]-candidates["direct"])<1e-8,"reconstruct declared teacher")
    result["recovery"] = dict(peak_against_direct=a.peak(candidates["budget_exact"]-candidates["direct"]),
        fp32_weight_differences=int((fp32!=candidates["direct"].astype(F)).sum()),
        fp32_mean_drift=a.peak((fp32.astype("d")-w0).mean(axis=0)))
    check(result["physical"]["budget_exact"]["changed_rows"]==[16,17,18,19] and
          result["physical"]["budget_exact"]["bias_changed"]==0,"edit scope")
    # Physically write a transient full model, then reload it. The compact patch alone is retained.
    m.head[VERIFY] = fp32
    with tempfile.TemporaryDirectory(dir=cache) as tmp:
        f = Path(tmp)/"successor.npz"
        m.save(f)
        refreshed = Stem.load(f)
        check(np.array_equal(m.head,refreshed.head) and np.array_equal(m.book,refreshed.book)
              and np.array_equal(m.predict(h),refreshed.predict(h)),"serialized model")
    payload = archive(fp32)
    result["patch"] = dict(sha256=sha(payload),head=digest(m.head),bytes=len(payload),
                           parent_head=digest(base),mode="budget_exact")
    return result,payload


def load_successor(tag):
    check(tag in TAGS,"size")
    record = next(x for x in json.loads((HERE/"EVIDENCE.json").read_bytes())["sizes"] if x["tag"]==tag)
    src = STEM/"results"/tag/"weights.npz"
    patch = (HERE/(tag+"_VERIFY.npy")).read_bytes()
    check(sha(src.read_bytes())==record["source"]["release"] and sha(patch)==record["patch"]["sha256"],"identity")
    model = Stem.load(src)
    weights = np.load(io.BytesIO(patch),allow_pickle=False)
    check(weights.shape==(4,model.d+1) and weights.dtype==F and np.isfinite(weights).all(),"patch")
    model.head[VERIFY] = weights
    check(digest(model.head)==record["patch"]["head"],"successor")
    return model


def produce(cache,api_dir,save,elapsed):
    solvers = a.api(api_dir)
    assets = {}
    evidence = dict(corpus=PIN,sources=REPOS[:4],replay=REPOS[4],pft_commit=a.COMMIT,pft_sources=a.PINS,
                    cutoff=a.RC,sizes=[])
    clocks = dict(extract=elapsed,analysis={})
    for tag in TAGS:
        c,t = time.process_time(),time.monotonic()
        row,assets[tag+"_VERIFY.npy"] = measure(tag,cache,solvers)
        clocks["analysis"][tag] = dict(cpu=time.process_time()-c,elapsed=time.monotonic()-t)
        evidence["sizes"].append(row)
        print(tag,"complete",flush=True)
    def pack(obj):
        return (json.dumps(obj,indent=2,allow_nan=False,sort_keys=True)+"\n").encode()
    assets["EVIDENCE.json"] = pack(evidence)
    if save:
        assets["TIMING.json"] = pack(clocks)
    for name,body in assets.items():
        if save:
            with (HERE/name).open("xb") as f:
                f.write(body)
        else:
            check((HERE/name).read_bytes()==body,"replay changed "+name)
    for tag in TAGS:
        load_successor(tag)
    print("recorded" if save else "identical",list(assets))


if __name__=="__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("action",choices=("record","verify"))
    cli.add_argument("--api-dir",type=Path,default=HERE.parents[1]/"parameter_field")
    args = cli.parse_args()
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        cache = Path(tmp)/"cache"
        clocks = extract(cache)
        produce(cache,args.api_dir,args.action=="record",clocks)
