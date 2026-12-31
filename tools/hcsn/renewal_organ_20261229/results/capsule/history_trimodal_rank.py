"""Integer order coding for the sealed linear head on finite binary64 scores.
Independent structural test. No history data or per-example outputs.
"""
import argparse, hashlib, json, os, pathlib, runpy
os.environ.update(OPENBLAS_NUM_THREADS="1",CUDA_VISIBLE_DEVICES="")
import numpy as np
ROOT = pathlib.Path(__file__).resolve().parent


def check(ok):
    if not ok:
        raise ValueError("order coding")


def sealed(name,digest):
    data = (ROOT/name).read_bytes()
    check(hashlib.sha256(data).hexdigest()==digest)
    return data


def order(x):
    check(x.dtype==np.float64 and x.ndim==2 and x.shape[1]==90 and np.isfinite(x).all())
    perm = np.argsort(x,axis=1,kind="stable")
    z = np.take_along_axis(x,perm,axis=1)
    step = np.zeros(x.shape,np.int64)
    step[:,1:] = z[:,1:]>z[:,:-1]
    result = np.empty_like(step)
    np.put_along_axis(result,perm,np.cumsum(step,axis=1),axis=1)
    return result


def audit():
    src = "history_trimodal_stream.py"
    sealed(src,"3ed86187a73bde47d8e82403c7c889ed8e9e2d51b195723ed9329243a791969c")
    T = runpy.run_path(str(ROOT/src))["grammar"]()
    q = np.frombuffer(sealed("history_trimodal_route.i8",
        "3c836d23cea44210a88bcf6ad291dcf6cc0ca3d14a3724a8f7274af0ee933b57"),"i1").astype(np.int64)
    B = np.frombuffer(sealed("history_trimodal_linear.i16",
        "13f4f5383119dc466a00fb4d909a7a60db8f75f486b13e56a8e2f8c1bf2740d9"),"<i2").reshape(90,2).astype(np.int64)
    tiny = np.nextafter(0.,1.)
    large = np.finfo(float).max
    special = [-large,-1.,-tiny,-0.,0.,tiny,1.,np.nextafter(1.,2.),large]
    rng = np.random.default_rng(77261)
    raw = np.vstack([rng.choice(special,(128,90)),rng.normal(size=(128,90)),
                     np.zeros(90),np.full(90,large),np.full(90,-large)])
    rejected = 0
    for bad in (np.nan,-np.inf,np.inf):
        try:
            order(np.full((1,90),bad))
        except ValueError:
            rejected += 1
    check(rejected==3)
    trials = collapsed = 0
    for j,u in enumerate(q):
        valid = T[j]!=-2
        ids = np.flatnonzero(valid)
        x = raw.copy()
        shift = 65536*(u*B[:,0]+B[:,1])
        if len(ids)>1 and u!=0:
            edge = np.full(90,-1.)
            edge[ids[:2]] = [0.,tiny]
            check(edge.argmax()==ids[1] and (edge-shift).argmax()==ids[0])
            collapsed += 1
            x = np.vstack([x,edge])
        code = order(x)
        check(0<=code.min() and code.max()<=89)
        masked = ids[x[:,valid].argmax(1)]
        output = (code-shift).argmax(1)
        check(np.array_equal(masked,output))
        trials += len(x)
    check(collapsed>0)
    return dict(seed=77261,states=len(T),scores_per_trial=90,trials=trials,
                naive_float_shift_counterexamples=collapsed,ordered_mismatches=0,
                nonfinite_rejections=rejected,historical_model_runs=0)


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check",action="store_true")
    args = p.parse_args()
    data = json.dumps(audit(),sort_keys=True,separators=(",",":")).encode()+b"\n"
    out = pathlib.Path(__file__).with_suffix(".json")
    if args.check:
        check(out.read_bytes()==data)
    else:
        with out.open("xb") as f:
            f.write(data)
    print(data.decode())
