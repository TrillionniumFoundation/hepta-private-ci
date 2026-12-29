"""Post-hoc design diagnostic. Preserve the original 18 calibration keys."""
import json
import sys
import tempfile
from increment import (HERE, Native, F, PINS, load, check, digest, BUDGET, TAU,
                       edit, calibration, targets, tests, score, np)


def paired(size,op):
    m = load(size)
    x,protected = calibration()
    h,s = m.run(x,native=op)
    tail,_ = m.run(np.zeros_like(x),s,native=op)
    all_keys = np.concatenate((h,tail),1)
    all_targets = targets(np.pad(x,((0,0),(0,2),(0,0))))
    def odd(a):
        return ((a[5:33]-a[37:65])*.5).reshape(112,-1)
    old = np.load(HERE/(size+"-aux.npy"),allow_pickle=False)
    weights = {"first_two":old}
    result = dict(size=size,threshold=TAU,budget=BUDGET)
    try:
        w,stats = edit(np.zeros_like(old),odd(all_keys),odd(all_targets),
                       h[protected].reshape(18,-1),max_norm=BUDGET)
        weights["odd_four"] = w
        result.update(status="evaluated",edit=stats,stored=digest(w))
    except ValueError as problem:
        result.update(status="rejected",reason=str(problem))
    x,groups = tests()
    i,t,j = np.indices((16,6,32))
    pattern = ((((29*i+19*t+23*j+7*i*t+13*j*t+11*i*j)%43)-21)/32).astype(F)
    pattern[:,2,4:] = 0
    pattern[:,5] = 0
    x = np.concatenate((x,pattern))
    groups["delayed_combination"] = slice(80,96)
    pair = np.concatenate((x,-x))
    features,_ = m.run(pair,native=op)
    y = targets(x)
    report = {}
    for name,matrix in weights.items():
        out = features@matrix.T
        for mode,got in (("single",out[:len(x)]),("two_calls",(out[:len(x)]-out[len(x):])*.5)):
            scores = {key:score(y[idx],got[idx]) for key,idx in groups.items()}
            report[name+"_"+mode] = dict(groups=scores,
                all_groups_pass=all(v["normalized"]<=TAU for v in scores.values()))
    result["methods"] = report
    return result


if __name__=="__main__":
    if "--weights" in sys.argv:
        HERE = HERE / sys.argv[sys.argv.index("--weights")+1]
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        op = Native(tmp)
        studies = []
        for name in PINS:
            studies.append(paired(name,op))
            print(name,studies[-1]["status"],file=sys.stderr,flush=True)
    print(json.dumps(dict(results=studies,native=op.report),indent=2,sort_keys=True,allow_nan=False))
