"""Additional non-target histories. Do not use media hidden by the protocol."""
from history import m, c, np, sys, json, Path, V10
from review import observed, prior, aggregate
from acquire_intensity import LEVELS, suffixes
from personal import models, output, evaluate
from mixture import calibrate, D, LEVELS as TICKETS
from certify_mix import scales, inspect, summarize


def intensity_files(folder, expected):
    raw, meta = [(folder / f).read_bytes() for f in ("events.npz", "sources.json")]
    digest = [m.sha(x) for x in (raw,meta)]
    if expected is not None and expected!=digest:
        raise ValueError("intensity cache hash mismatch")
    doc = json.loads(meta)
    assert doc["words"] == ["IEO"] and tuple(doc["emotions"])==m.LABELS
    assert doc["revision"]=="1658cd342dff90010aa843eaeebd53610a08b1dc"
    assert doc["summary_sha256"]=="fb0e382700d32c0d9adc0c6815292215a36bcf912f2657048862c91e3bd2b317"
    with np.load(m.io.BytesIO(raw),allow_pickle=False) as src:
        ids,a,v = [src[k] for k in ("labels","A","V")]
    assert a.shape==(len(ids),48,40) and v.shape==(len(ids),13,10,10)
    assert a.dtype == v.dtype == np.uint8
    out, hashes = {},set()
    for i,((p,w,e),row) in enumerate(zip(ids.tolist(),doc["clips"],strict=True)):
        name,h,_,na,nv,n,iv = row
        level = name.split("_")[-1]
        assert 0<=p<91 and w==0 and level in suffixes(m.LABELS[e])
        assert name==f"{1001+p}_IEO_{m.LABELS[e]}_{level}"
        assert h not in hashes and n==min(na,nv*8000//24)
        assert len(set(iv))==13 and max(iv[:5])<iv[12]<min(iv[6:12])
        assert int(n*19.5/48)+160<=min(n/2,int(n*24.5/48)-160)
        hashes.add(h)
        key = p,e,level
        assert key not in out
        out[key] = a[i]/255.,v[i]/255.
    return out,digest


def quadrant(samples, person, level):
    # A pooled set requires all intensities. The neutral reference has weight one.
    labels = []
    for e in range(4):
        levels = ("XX",) if e==3 else LEVELS if level=="pooled" else (level,)
        keys = [(person,e,z) for z in levels]
        if not all(k in samples for k in keys):
            return None
        labels.append([np.mean([samples[k][j] for k in keys],axis=0) for j in (0,1)])
    return tuple(np.stack(t) for t in zip(*labels,strict=True))


def attach(samples, actor, seen, level):
    by = {}
    used = 0
    for person in np.unique(actor):
        orig = seen[np.flatnonzero(actor==person)[0]]
        more = quadrant(samples,person,level)
        if more is None:
            by[person] = orig
        else:
            by[person] = tuple(np.concatenate([v,x[None]]) for v,x in zip(orig,more,strict=True))
            used += 1
    return [by[p] for p in actor],used


def contexts(cache, extra, archive, intensity, lock=None):
    bags,views,coverage,digest = observed(cache,extra,archive,lock and lock["archive"])
    inputs = dict(archive=digest,intensity=None)
    result, available = {},{}
    if archive:
        result["archive"] = views["archive"]
        available["archive"] = [c["extra_complete"] for c in coverage["archive"]]
    if intensity:
        for folder in (None,extra):
            groups,_=m.load_cache(cache,folder)
            if any("IEO" in group[1] for group in groups):
                raise ValueError("target phrase overlap")
        rows,inputs["intensity"] = intensity_files(intensity,lock and lock["intensity"])
        keys = [*LEVELS,"pooled"]+(["combined"] if archive else [])
        for key in keys:
            level = "pooled" if key=="combined" else key
            source = views["archive" if key=="combined" else "original"]
            refs = [attach(rows,b[0],s,level) for b,s in zip(bags,source,strict=True)]
            result[key] = [r for r,_ in refs]
            available[key] = [n for _,n in refs]
    if not result or (lock is not None and inputs!=lock):
        raise ValueError("missing or mismatched auxiliary inputs")
    return bags,result,available,inputs


def select(bags,sources,available,identity):
    tr,dev = bags[:2]
    cap = json.loads((V10/"cap_lock.json").read_text())["cap"]
    plans = {}
    for key,seen in sources.items():
        model = models(tr,seen[0])
        h,r = evaluate(tr,model,seen[1],dev[0],dev[2],np.arange(4*D))
        plans[key] = {name:calibrate(h,r,dev[0],limit)
                      for name,limit in (("limited",cap),("free",5.))}
    return dict(inputs=identity,coverage=available,cap=cap,plans=plans)


def assess(bags,sources,lock):
    tr = bags[0]
    exact = scales(tr[2])
    actor = np.concatenate([b[0] for b in bags[2:]])
    y = [np.concatenate(g) for g in zip(bags[2][2],bags[3][2],strict=True)]
    _,first,ix = np.unique(actor,return_index=True,return_inverse=True)
    records = {}
    base = prior(bags)
    for key,seen in sources.items():
        model = models(tr,seen[0])
        context = seen[2]+seen[3]
        laws = output(model,[context[i] for i in first])
        plans = lock["plans"][key]
        records[key] = {}
        for name,plan in plans.items():
            if not plan["feasible"]:
                continue
            counts = np.array(plan["counts"])
            assert counts.dtype.kind=="i" and counts.min()>=0 and np.all(counts.sum(1)==TICKETS)
            if name=="limited":
                assert plan["moment"]<=lock["cap"]
            u = counts.ravel()/(4*TICKETS)
            keep = np.flatnonzero(u)
            h,r = evaluate(tr,model,context,actor,y,keep)
            q = u[keep]
            scores = np.column_stack([h@q@q,r@q])
            bounds = [inspect([x[j] for x in laws],[t[i] for t in y],exact,counts)
                      for i,j in enumerate(ix)]
            assert all(float(low)<=v<=float(high)
                       for (_,low,high),v in zip(bounds,scores[:,0],strict=True))
            proof = summarize(bounds,actor)
            result = aggregate(scores,actor,base)
            assert proof["border"]==0 and proof["pass"]==len(actor)-result["all"]["above"]
            result["proof"] = proof
            records[key][name] = result
    return records


if __name__=="__main__":
    import argparse
    cli = argparse.ArgumentParser()
    cli.add_argument("cache",type=Path)
    cli.add_argument("extra",type=Path)
    cli.add_argument("--archive",type=Path)
    cli.add_argument("--intensity",type=Path)
    cli.add_argument("--lock",type=Path)
    args = cli.parse_args()
    lock = json.loads(args.lock.read_text()) if args.lock else None
    inputs = contexts(args.cache,args.extra,args.archive,args.intensity,lock and lock["inputs"])
    if lock:
        assert lock["coverage"]==inputs[2]
        report = assess(inputs[0],inputs[1],lock)
    else:
        report = select(*inputs)
    print(json.dumps(report,allow_nan=False))
