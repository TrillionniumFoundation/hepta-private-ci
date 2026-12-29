"""Cross the count and neural prefix states at the locked validation rate."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys

import numpy as np

from memory_fit import sources,save,digest,restore,fused,HERE,check,SEAL,SOURCE
from memory_windows import (LAGS,groups,stats,count_predictions,neural_predictions,delta)
from memory_verify import TRIAL,TAGS,KEYS,SEEDS

FACTOR = "63b15952131dc02d056592e81279f181d334bc6e"


def code(a):
    f = BytesIO()
    np.save(f,a,allow_pickle=False)
    return sha256(f.getvalue()).hexdigest()


def factor(cache,neural,beta):
    # [count assignment, neural assignment, lag, example]
    out = np.empty((3,3,4,len(cache[0])))
    for i in range(3):
        for j in range(3):
            loss = -np.log(fused(cache[i],neural[j],beta))
            for z,k in enumerate(LAGS):
                out[i,j,z] = loss[:,k:k+64].mean(1)
    check(np.isfinite(out).all(),"loss")
    return out


def decompose(t):
    parts = []
    for j in (1,2):
        count = t[j,0]-t[0,0]
        neural = t[0,j]-t[0,0]
        both = t[j,j]-t[0,0]
        parts.append(np.stack((count,neural,both,both-count-neural)))
    return np.stack(parts)


def run(root,trial,out):
    check(digest(trial)==TRIAL,"prior")
    old = json.loads(trial.read_bytes())
    source,classes,weights,bank,chapters,_ = sources(root)
    check(old["seal"]==SEAL and old["source"]==SOURCE,"seal")
    prep = json.loads((root/"PREPARATION.json").read_bytes())
    freeze = source.verify_freeze(root/"science_repo")[0]
    book,first,desc = source.load_confirmation(prep["confirmation_source"]["path"],
                                               freeze["confirmation_source_sha256"])
    data = groups(book,first,desc)
    out.mkdir(mode=0o700)
    summary,pooled,marks,sanity = {},{},[],[]
    for tag,(w,ids) in data.items():
        p = count_predictions(bank,w,old["alpha"])[1]
        check(code(stats(p,ids)[1])==old["vectors"][tag+"_cache"],"cache")
        cubes = {k:[] for k in KEYS}
        for r,prior in zip(weights,old["rows"],strict=True):
            s,k = r["seed"],r["arm"]
            check(s==prior["seed"] and k==prior["key"] and r["checkpoint_sha256"]==prior["check"],
                  "arm")
            key = k+"_"+str(s)+"_"+tag
            model = restore(root,source,classes,r)
            q = neural_predictions(model,w)
            t = factor(p,q,prior["beta"])
            diagonal = t[np.arange(3),np.arange(3)].transpose(1,0,2)
            check(code(stats(q,ids)[1])==old["vectors"][key+"_raw"] and
                  code(diagonal)==old["vectors"][key+"_mix"],"replay")
            path = out/(key+".npy")
            np.save(path,t,allow_pickle=False)
            cubes[k].append(t)
            marks.append([key,digest(path)])
            means = t.mean(-1)
            err = max(abs((means[i,i,j]-means[0,0,j])-v[m])
                      for j,v in enumerate(prior[tag+"_mix"]) for i,m in ((1,1),(2,6)))
            check(err<1.e-12,"means")
            sanity.append(err)
            summary[key] = means[:,:,2:].reshape(9,2).tolist()
        for k,v in cubes.items():
            check(len(v)==3,"seeds")
            parts = decompose(np.mean(v,axis=0))
            # crossed assignment, lag, component, diagnostic
            pooled[k+"_"+tag] = [[[delta(parts[j,part,i],ids) for part in range(4)]
                                 for i in (2,3)] for j in (0,1)]
        print(tag,len(w),len(marks),flush=True)
    save(out/"memory_factor.json",dict(plan=FACTOR,previous=TRIAL,means=summary,
        pooled=pooled,evidence=marks,error=max(sanity),seeds=SEEDS,arms=KEYS,
        scripts={k:digest(HERE/k) for k in ("memory_factor.py","memory_verify.py",
                "memory_windows.py","memory_fit.py","memory_count.py")},
        labels=["count","neural","both","interaction"],production=False,settlement=False))


if __name__=="__main__":
    run(*(Path(v).resolve() for v in sys.argv[1:]))
