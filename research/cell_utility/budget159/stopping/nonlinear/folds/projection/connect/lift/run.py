"""Reconstruct the score path first. Evaluate full unmasked logits with both numeric formats."""
from pathlib import Path
import json
import sys
import numpy as np

from project import logits,matrix,run
HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from evaluate import decisions,fingerprint,require,sha,train,write
from learn import tick
sys.path.insert(0,str(HERE.parents[1]/"shift"))
from plane import solve


def one(x,s,table,ids,p):
    t = tick()
    direct = s.argmax(axis=1)
    first = tick()
    v,z = run(x,s,p,True)
    second = tick()
    y = logits(z,table)
    guess = y.argmax(axis=1)
    final = tick()
    require(np.array_equal(x,run(x,None,None,False)[1]))
    diff = np.abs(v@table[ids].T-s)
    a = np.take_along_axis(y,np.array(ids)[direct,None],axis=1)
    other = np.delete(y,ids,axis=1)
    gap = (a[:,0]-other.max(axis=1))
    tops = np.partition(y,-2,axis=1)[:,-2:]
    rec = dict(rows=len(x),count=int(np.sum(np.array(ids)[direct]!=guess)),
               uncalibrated=int(np.sum(logits(v,table).argmax(axis=1)!=np.array(ids)[direct])),
               replacement_error=float(diff.max()),worst_offmenu_gap=float(gap.min()),
               min_gap=float(np.min(tops[:,1]-tops[:,0])),
               offmenu=int(np.sum(~np.isin(guess,ids))))
    cost = dict(argmax=(first-t).tolist(),residual=(second-first).tolist(),vocabulary=(final-second).tolist())
    return rec,cost,y,guess,tops


def test(panel,widths,table,base):
    p,x,keys,h,ids,_,models = panel
    direction,info = solve(table,ids)
    coords = matrix(table,ids,direction)
    narrow = tuple(np.float32(u) for u in coords)
    tags = tuple(base["all"])
    predictions = {k:np.full(len(x),-1) for k in tags}
    per_fold,clocks = [],[]
    for use,params in models:
        results,measure = {},{}
        values = decisions(x[use],keys[use],params,widths)
        for k in tags:
            scores = values[k]
            predictions[k][use] = scores.argmax(axis=1)
            v,c,y,j,tops = one(h[use],scores,table,ids,coords)
            w,d,z,i,_ = one(h[use].astype(np.float32),scores.astype(np.float32),
                          table.astype(np.float32),ids,narrow)
            require(z.dtype==np.float32 and y.dtype==np.float64)
            err = np.max(np.abs(y-z),axis=1)
            slack = tops[:,1]-tops[:,0]-2*err
            prefer = np.array(ids)[scores.argmax(axis=1)]
            results[k] = dict(wide=v,narrow=w,narrow_vs_original=int(np.sum(i!=prefer)),
                flips=int(np.sum(i!=j)),certified=int(np.sum(slack>0)),
                gap_after_error=float(slack.min()),max_error=float(err.max()))
            require(not np.any((slack>0)&(j!=i)))
            measure[k] = dict(wide=c,narrow=d)
        per_fold.append(results)
        clocks.append(measure)
    for k,q in predictions.items():
        require(fingerprint(q)==base["digest"][k] and int((q==p.y).sum())==base["all"][k]["correct"])
    return dict(folds=per_fold,direction=info),clocks


if __name__=="__main__":
    root,folder = map(lambda path:Path(path).resolve(),sys.argv[1:])
    choices,_,panels,net,widths = train(root,folder,False)
    require(choices==json.loads((HERE.parent/"connect.json").read_bytes()))
    original = json.loads((HERE.parent/"connect_eval.json").read_bytes())
    pins = ("PLAN.md","run.py","project.py","../connect_eval.json","../connect.json",
            "../evaluate.py","../../shift/plane.py")
    output = dict(inputs={k:sha(HERE/k) for k in pins})
    clock = {}
    for domain,data in panels.items():
        output[domain],clock[domain] = test(data,widths,net.unembed,original[domain])
    write(root/"score_lift.json",output)
    write(root/"score_lift_time.json",clock)
