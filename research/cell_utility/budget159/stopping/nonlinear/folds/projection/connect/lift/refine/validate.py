"""Rebuild the six score paths, replay the old disagreements and recalculate only uncertain rows."""
from pathlib import Path
import sys
import json
import numpy as np
from witness import forward,witness
HOME = Path(__file__).resolve().parent
sys.path.insert(0,str(HOME.parent))
from run import decisions,fingerprint,matrix,require,run,sha,solve,tick,train,write


def refine(h,s,table,ids,params):
    narrow = tuple(np.float32(a) for a in params)
    begin = tick()
    y,norm = forward(h.astype(np.float32),s.astype(np.float32),table.astype(np.float32),narrow,run)
    start = tick()
    keep = witness(y,norm,s,ids)
    label = y.argmax(axis=1)
    first = label.copy()
    check = tick()
    confirmed = keep.copy()
    if not keep.all():
        z,r = forward(h[~keep],s[~keep],table,params,run)
        confirmed[~keep] = witness(z,r,s[~keep],ids)
        label[~keep] = z.argmax(axis=1)
    end = tick()
    truth = np.array(ids)[s.argmax(axis=1)]
    error = label!=truth
    require(np.array_equal(first[keep],label[keep]) and not np.any(error&confirmed))
    row = dict(count=len(h),narrow=int(keep.sum()),fallback=int(sum(~keep)),
               narrow_errors=int(np.sum(first!=truth)),rejected=int(sum(~confirmed)),
               changed=int(sum(label!=first)),accepted_errors=int(sum(error&confirmed)),
               first=fingerprint(first),last=fingerprint(label),indices=np.flatnonzero(~keep).tolist())
    return row,dict(narrow=(start-begin).tolist(),check=(check-start).tolist(),
                    fallback=(end-check).tolist())


def study(root,folder):
    config,_,data,net,widths = train(root,folder,False)
    require(config==json.loads((HOME.parents[1]/"connect.json").read_bytes()))
    base = json.loads((HOME.parents[1]/"connect_eval.json").read_bytes())
    prior = json.loads((HOME.parent/"score_lift.json").read_bytes())
    names = ["PLAN.md","witness.py","validate.py","../project.py","../score_lift.json",
             "../../connect_eval.json"]
    output = dict(sources={k:sha(HOME/k) for k in names})
    timings = {}
    for d,(p,x,keys,h,ids,_,models) in data.items():
        table = net.unembed
        direction,_ = solve(table,ids)
        params = matrix(table,ids,direction)
        preds = {k:np.full(len(x),-1) for k in base[d]["all"]}
        output[d],timings[d] = [],[]
        for i,(use,weights) in enumerate(models):
            rec,clock = {},{}
            for k,s in decisions(x[use],keys[use],weights,widths).items():
                preds[k][use] = s.argmax(axis=1)
                rec[k],clock[k] = refine(h[use],s,table,ids,params)
                require(rec[k]["narrow_errors"]==prior[d]["folds"][i][k]["narrow_vs_original"])
            output[d].append(rec)
            timings[d].append(clock)
        require(all(fingerprint(x)==base[d]["digest"][k] for k,x in preds.items()))
    return output,timings


if __name__=="__main__":
    root,folder = map(lambda s:Path(s).resolve(),sys.argv[1:])
    doc,times = study(root,folder)
    write(root/"refine.json",doc)
    write(root/"refine_time.json",times)
