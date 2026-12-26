"""Calibrate a rank-one addition using only train keys for the selected protected edits."""
from pathlib import Path
import json
import sys
import numpy as np

from plane import calibration, check, direction, dynamic, routed, solve

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from trial import (assignment, candidates, encode, fingerprint, guard, load_data, null_basis,
                   pretrained, sha, tick, verified, write)

ARMS = ("protected_direct","protected_bp")


def prepare(root,folder):
    verified(root)
    from prefix import DOMAINS
    config = json.loads((HERE.parent/"projection.json").read_bytes())
    check(all(sha(HERE.parent/name)==x for name,x in config["inputs"].items()))
    model,token,a,b = pretrained(folder)
    q = null_basis(a[:64])
    check(fingerprint(q)==config["basis"])
    result = dict(inputs={name:sha(HERE/name) for name in
                  ("PLAN.md","run.py","plane.py","test_plane.py","../projection.json")})
    calls,elapsed = {},{}
    for dom in DOMAINS:
        data = config[dom]
        raw,n,_ = load_data(root,dom)
        old = raw.subset(raw.success & (raw.source<3))
        x,h,replay = encode(model,old)
        check(replay==data["representations"])
        ids = data["actions"]
        vectors = model.unembed[ids].T
        check(ids==[token.id[bytes([65+i])] for i in range(raw.actions)])
        start = tick()
        u,info = solve(model.unembed,ids)
        elapsed[dom] = dict(solve=(tick()-start).tolist(),folds=[])
        result[dom] = dict(separator=info,digest=fingerprint(u),folds=[])
        cases = []
        for k,row in enumerate(data["parts"]):
            lock,params,times = {},{},{}
            use = assignment(n,k)[old.group]==0
            keys,base = x[use],h[use]
            start = tick()
            v = direction(keys,q)
            times["direction"] = (tick()-start).tolist()
            for method in ARMS:
                target = row["fits"][method]
                d, = [change for j,change in selected(method,keys,base,old.y[use],vectors,q,target["chosen"])]
                check(fingerprint(d)==target["sha"])
                start = tick()
                scale = calibration(base+keys@d,model.unembed,ids,u,keys@v)
                w = d+scale["multiplier"]*np.outer(v,u)
                times[method] = (tick()-start).tolist()
                retention = guard(model,a,b,w)
                check(retention[0]["max_logp_change"]<1e-8)
                check(np.array_equal(routed(a,b,w,False),b))
                lock[method] = dict(scale=scale,digest=fingerprint(w),ungated=retention)
                params[method] = (d,w)
            elapsed[dom]["folds"].append(times)
            cases.append((v,params))
            result[dom]["folds"].append(lock)
        calls[dom] = (raw,n,ids,u,cases)
        print(dom,"calibrated",flush=True)
    return result,calls,model,elapsed


def selected(method,x,h,y,c,q,step):
    for j,d in candidates(method,x,h,y,c,q):
        if j==step:
            yield j,d
            return


def measures(states,table,ids,target,teacher,groups):
    z = states@table.T
    selected = z.argmax(axis=1)
    actions = z[:,ids]
    diff = actions.max(axis=1)-np.delete(z,ids,axis=1).max(axis=1)
    answers = np.array(ids)[teacher]
    matches = selected==answers
    return dict(rows=len(selected),correct=int(matches.sum()),
                exact=int(np.sum(np.bincount(groups,weights=~matches)==0)),
                recovered=int(np.sum(selected==target)),
                inside=int(np.isin(selected,ids).sum()),minimum=float(diff.min()),
                reordered=int(np.sum(np.array(ids)[actions.argmax(axis=1)]!=target)))


def test(model,raw,n,ids,u,cases,old):
    from prefix import BASE
    p = raw.subset(raw.success)
    x,h,representation = encode(model,p)
    check(representation==old["inputs"])
    all_rows = []
    for k,(v,params) in enumerate(cases):
        use = assignment(n,k)[p.group]==2
        keys,base = x[use],h[use]
        data = p.subset(use)
        groups = np.unique(np.column_stack((data.group,data.source,data.trial)),
                           axis=0,return_inverse=True)[1].ravel()
        part = dict(nonpositive=int(np.sum(keys@v<=0)),trials=len(set(groups)),arms={})
        for method,(d,w) in params.items():
            initial = routed(keys,base,d,True)
            static = routed(keys,base,w,True)
            target = np.array(ids)[(initial@model.unembed[ids].T).argmax(axis=1)]
            reference = old["folds"][k]["methods"][method]
            check(np.sum(target==np.array(ids)[data.y])==reference["actions"])
            # The cached affine relation is checked against direct full-model execution.
            error = 0.
            for i in np.linspace(0,len(keys)-1,8,dtype=int):
                ctx = [1,*(3+np.flatnonzero(data.x[i,1:BASE])).tolist(),258]
                key,out = model.forward(ctx,w)
                check(np.max(abs(key[-1]-keys[i]))<1e-9)
                error = max(error,float(np.max(abs(out[-1]-static[i]))))
            check(error<1e-8)
            dyn = dynamic(initial,model.unembed,u,ids)
            approx = routed(keys.astype("f"),base.astype("f"),w.astype("f"),True)
            scores = dict(full_replay_error=error)
            for name,states in (("static",static),("dynamic",dyn),("float32",approx)):
                table = model.unembed.astype(states.dtype)
                scores[name] = measures(states,table,ids,target,data.y,groups)
                if name!="float32":
                    check(np.array_equal((states@table.T).argmax(axis=1),model.logits(states).argmax(axis=1)))
            part["arms"][method] = scores
        all_rows.append(part)
    return all_rows


def main(mode,root,folder):
    spec,calls,model,elapsed = prepare(root,folder)
    if mode=="train":
        write(root/"shifts.json",spec)
        write(root/"shifts_cost.json",elapsed)
        return
    check(mode=="score" and spec==json.loads((HERE/"shifts.json").read_bytes()))
    old = json.loads((HERE.parent/"projection_eval.json").read_bytes())
    check(old["choices"]==spec["inputs"]["../projection.json"])
    result = dict(selection=sha(HERE/"shifts.json"),baseline=sha(HERE.parent/"projection_eval.json"))
    for dom,call in calls.items():
        result[dom] = test(model,*call,old[dom])
        print(dom,"scored",flush=True)
    write(root/"shifts_eval.json",result)


if __name__=="__main__":
    main(sys.argv[1],*[Path(p).resolve() for p in sys.argv[2:]])
