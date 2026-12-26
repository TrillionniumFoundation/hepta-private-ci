"""Train only on prior sources; expose the energy contrast and output calibration cost."""
import json
import sys
from pathlib import Path
import numpy as np

from represent import HERE, MODES, assignment, fingerprint, need, prepare, sha, tick, write
from scale import energy, solution
from trial import choose, guard, rms

sys.path.insert(0,str(HERE.parent/"shift"))
from plane import calibration, direction, solve

METHODS = ("direct","variation","bp")


def native(mode,k,model,q,anchors,info,ids,x,h,data,fit,dev,pre,old):
    train = (x[fit],h[fit],data.y[fit])
    validate = (x[dev],h[dev],data.y[dev])
    vectors = model.unembed[ids].T
    t = tick()
    v = direction(train[0],q)
    dot = train[0]@v
    times = {"direction":(tick()-t).tolist()}
    total,var = energy((train[0]@q)/rms(train[1]))
    record = dict(energy=float(total),variation=float(var),ratio=float(var/total),arms={})
    params = {}
    for method in METHODS if k%2==0 else METHODS[::-1]:
        if method=="variation":
            t = tick()
            d = q@solution(train[0]@q,train[1],train[2],vectors)
            elapsed = (tick()-t).tolist()
            timing = dict(until=elapsed,all=elapsed)
            t = tick()
            z = (validate[1]+validate[0]@d)@vectors
            r = dict(chosen=1,dev_hits=[int(np.sum(z.argmax(axis=1)==validate[2]))],
                     steps=[1],sha=fingerprint(d))
            timing["validation"] = (tick()-t).tolist()
        else:
            name = "protected_"+method
            d,r,timing = choose(train,validate,name,vectors,q)
            if mode=="bytes":
                target = info["parts"][k]["fits"][name]
                need(all(target[key]==val for key,val in r.items()))
        t = tick()
        scale = calibration(train[1]+train[0]@d,model.unembed,ids,pre,dot)
        w = d+scale["multiplier"]*np.outer(v,pre)
        timing["calibration"] = (tick()-t).tolist()
        if mode=="bytes" and method!="variation":
            need(fingerprint(w)==old["folds"][k][name]["digest"])
        retention = guard(model,*anchors,w)
        need(retention[0]["max_logp_change"]<1e-7)
        record["arms"][method] = dict(**r,norm_before=float(np.linalg.norm(d)),scale=scale,
               norm_after=float(np.linalg.norm(w)),final=fingerprint(w),retention=retention)
        times[method] = timing
        params[method] = d,w
    return record,times,params


def study(root,folder):
    model,q,a,b,table = prepare(root,folder,False)
    prior = json.loads((HERE.parent/"shift/shifts.json").read_bytes())
    files = ("PLAN.md","scale.py","fit.py","represent.py","test_scale.py","var_features.json",
             "../update.py","../trial.py","../shift/shifts.json","../shift/plane.py")
    doc = dict(pins={name:sha(HERE/name) for name in files})
    clock,states = {},{}
    for domain,(data,n,bits,modes,spec) in table.items():
        ids = spec["actions"]
        start = tick()
        u,info = solve(model.unembed,ids)
        need(fingerprint(u)==prior[domain]["digest"])
        clock[domain] = dict(plane=(tick()-start).tolist(),parts=[])
        doc[domain] = dict(plane=info,parts=[])
        parts = []
        x = np.column_stack((bits,np.ones(len(bits))))
        for k in range(5):
            phase = assignment(n,k)[data.group]
            fit = (phase==0)&(data.source<3)
            dev = (phase==1)&(data.source<3)
            need(int(fit.sum())==spec["parts"][k]["train"])
            need(int(dev.sum())==spec["parts"][k]["dev"])
            t = tick()
            z = x[fit]
            head = np.linalg.solve(z.T@z+4*np.eye(z.shape[1]),z.T@np.eye(len(ids))[data.y[fit]])
            timing = {"bits":(tick()-t).tolist()}
            trained = {"bits":head}
            records = {"bits":fingerprint(head)}
            for mode in MODES:
                records[mode],timing[mode],trained[mode] = native(
                    mode,k,model,q,(a,b),spec,ids,*modes[mode],data,fit,dev,u,prior[domain])
            parts.append(trained)
            clock[domain]["parts"].append(timing)
            doc[domain]["parts"].append(records)
            print(domain,k,"fit",flush=True)
        states[domain] = (data,n,x,modes,ids,parts)
    return doc,clock,states,model


if __name__=="__main__":
    root,folder = (Path(s).resolve() for s in sys.argv[1:])
    doc,clock,_,_ = study(root,folder)
    write(root/"var_train.json",doc)
    write(root/"var_clock.json",clock)
