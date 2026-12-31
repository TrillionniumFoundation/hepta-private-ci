"""Data-dependent contraction for online certification, with outward integer bounds."""
from pathlib import Path
import json
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from online import evaluate,H,P,C,D,build,save,np,check,FREEZE,ROUND,ceil

B = 2**19


def contract(old,u,x):
    fixed = ceil(248*old,249)
    mass = u*x
    posterior = mass/mass.sum(1,keepdims=True)
    top = np.partition(posterior,14,axis=1)[:,14:]
    # Subtract or add one grid cell to cover binary64 posterior evaluation.
    first_lo = np.maximum(0,np.floor(top[:,1]*B).astype("<i8")-1)
    second_hi = np.minimum(B,np.ceil(top[:,0]*B).astype("<i8")+1)
    check(((0<=first_lo)&(first_lo<=B)&(second_hi>=0)&(second_hi<=B)).all())
    bounded = np.minimum(H,old)
    b = B-ceil(bounded,H//B)
    numerator = first_lo*b*b
    denominator = B*(b+(P//C)*second_hi)
    saving = numerator//np.maximum(1,denominator)
    check(((0<=saving)&(saving<=B)).all())
    reduced = ceil((B-saving)*bounded,B)
    return np.where(old>=H,fixed,np.minimum(fixed,reduced))


if __name__=="__main__":
    baseline = json.loads((D/"ONLINE.json").read_text())
    with build() as (fn,receipt):
        data = dict(build=receipt,freeze=FREEZE,round_h=ROUND,scale=B)
        for name in ("grid","shift"):
            current = evaluate(fn,name,contract)
            base = baseline[name]
            for field in ("result_sha256","trace_sha256","rows","protected_changes"):
                check(current[field]==base[field])
            check(current["uncertain"]["nonzero"]<=base["uncertain"]["nonzero"])
            check(current["replayed_updates"]<=base["replayed_updates"])
            data[name] = current
            print(name,current,flush=True)
        save("ADAPTIVE.json",data)
