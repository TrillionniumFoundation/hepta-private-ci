"""Compare serialized tree training to fixed B-only dense fits."""
from hashlib import sha256
import json
from pathlib import Path
import resource
import sys
from time import perf_counter

import numpy as np

from ..corpus import load
from ..fit import BATCH,EPOCHS,SEEDS,signature,stamp
from ..model import Adam,bce,check,forward as dense,gradient,initialize
from .tree import backward,forward,limits,parts


HERE = Path(__file__).parent


def signatures():
    files = ("PLAN.md","fit.py","scoring.py","tree.py","../scoring.py","../frozen.json")
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in files}


def extract(saved,seed,name):
    prefix = f"{seed}_{name}_"
    return {k[len(prefix):]:v for k,v in saved.items() if k.startswith(prefix)}


def original(folder):
    frozen = json.loads((HERE.parent/"frozen.json").read_text())
    check(frozen["files"]==signature(),"old fitting program drift")
    with np.load(Path(folder)/"scratch.npz",allow_pickle=False) as f:
        saved = {k:f[k] for k in f.files}
    check(stamp(saved)==frozen["archive"],"old fit drift")
    return frozen,saved


def compare(x,y,p,score,grad):
    raw,central = dense(p,x,None)
    exact = gradient(p,central,raw,y)
    check(np.isfinite(score).all(),"nonfinite")
    return dict(logit=float(np.max(np.abs(score-raw))),
                gradients={k:float(np.max(np.abs(v-exact[k]))) for k,v in grad.items()})


def refit(data,rows,seed,reference):
    p = initialize(seed,2,True)
    check(stamp(p)==reference["initial"],"initial mismatch")
    shuffle = np.random.default_rng([seed,2,2])
    digest = sha256()
    optimizer = Adam(p)
    send = reply = 0
    curves = []
    for epoch in range(EPOCHS):
        idx = shuffle.permutation(rows)
        digest.update(idx.astype("<i8").tobytes())
        loss = 0.
        for j in range(0,len(idx),BATCH):
            take = idx[j:j+BATCH]
            x,y = data.x[take],data.y[take]
            score,tape,amount = forward(x,p)
            dp,response = backward(p,tape,score,y)
            if epoch==0 and j==0:
                initial = compare(x,y,p,score,dp)
                sample = x,y
            optimizer.update(p,dp)
            loss += len(y)*bce(score,y)
            send += amount
            reply += response
        curves.append(loss/len(rows))
    check(reference["order"]==digest.hexdigest() and optimizer.step==reference["optimization_steps"],
          "schedule drift")
    x,y = sample
    score,tape,_ = forward(x,p)
    dp,_ = backward(p,tape,score,y)
    final = compare(x,y,p,score,dp)
    check(send==reply==len(rows)*EPOCHS*140,"payload accounting")
    return p,dict(stamp=stamp(p),epochs=curves,initial_errors=initial,final_errors=final,
                  steps=optimizer.step,sent=send,reply=reply,order=digest.hexdigest())


def train(repo,relay,folder):
    t = perf_counter()
    frozen,saved = original(relay)
    data = load(repo,"train")
    check(data.meta==frozen["inputs"] and np.array_equal(data.histories,saved["histories"]),"data")
    b = data.rows(1)
    elapsed = dict(read=perf_counter()-t)
    archive,details = {},{}
    for seed in SEEDS:
        ref = frozen["trained"][str(seed)]["refit"]["mlp"]
        t = perf_counter()
        original_p = extract(saved,seed,"mlp")
        check(stamp(original_p)==ref["weights"],"reference")
        fp64 = {k:v.astype(float) for k,v in original_p.items()}
        _,values = parts(data.x[b].astype(float),fp64)
        hi = limits(values)
        archive[f"{seed}_limits"] = hi
        elapsed[f"{seed}_calibrate"] = perf_counter()-t
        t = perf_counter()
        p,meta = refit(data,b,seed,ref)
        elapsed[f"{seed}_refit"] = perf_counter()-t
        meta["limits_digest"] = sha256(hi.tobytes()).hexdigest()
        archive.update({f"{seed}_tree_{k}":v for k,v in p.items()})
        details[str(seed)] = meta
        print(seed,elapsed[f"{seed}_refit"],file=sys.stderr,flush=True)
    elapsed["peak_KiB"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    folder = Path(folder)
    folder.mkdir(exist_ok=True,parents=True)
    np.savez(folder/"fits.npz",**archive)
    (folder/"train.json").write_text(json.dumps(elapsed,sort_keys=True,indent=1))
    return dict(inputs=data.meta,previous=frozen["archive"],fits=details,program=signatures(),
                stamp=stamp(archive))


if __name__=="__main__":
    print(json.dumps(train(*sys.argv[1:]),sort_keys=True,indent=1,allow_nan=False))
