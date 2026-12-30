"""Lock quantizer decisions to training data before exposing reporting panels."""
from models import MODES, SEEDS, DOMAINS, datasets, restore, digest, HERE, np, arc, json, threadpool_limits
import stress
import sys


def calibrate(mode,sets):
    rows=[]
    for seed in SEEDS:
        p = restore(mode,seed,sets)
        err={}
        for d in DOMAINS:
            x,y,g = sets[d][0]
            b = stress.channels(x,p,mode,d)
            z = stress.upper(b,p,mode)
            ref=arc.network(p,d,x,mode)[0]
            err[d]=float(np.max(abs(z-ref)))
            if err[d]>1e-11:
                raise ValueError("deployment parity")
        plans={}
        for bits in (1,2):
            (q,alpha),desc = stress.calibrate(p,mode,sets,bits)
            desc["levels"] = q.tolist()
            desc["feedback"] = alpha
            plans[str(bits)] = desc
        row=dict(seed=seed,weights_sha=digest(p),parity=err,plans=plans)
        rows.append(row)
        print(mode,seed,[v["name"] for v in plans.values()],flush=True)
    (HERE/f"calibration_{mode}.json").write_text(json.dumps(rows,indent=1,allow_nan=False)+"\n")


if __name__=="__main__":
    with threadpool_limits(limits=1):
        sets = datasets()
        for mode in sys.argv[1:] or MODES:
            calibrate(mode,sets)
