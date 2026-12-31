"""Post-hoc localization of all bottom-level D discrepancies, no task labels."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from reset_scope import START,H,build,tape,decide,contract,np,check,save,tv,replay
from reset_check import primary
from offline import FREEZE,get


def witnesses(fn):
    sha,(lm,m,h) = tape("D",FREEZE)
    old = get("D_LOCK")
    check(sha==old["tape"])
    base = decide(fn,lm,m,h,contract)
    check(base["trace"]==old["seal"]["recursive"] and base["sealed"]==old["seal"]["persistent"])
    real = primary(lm,m,h)
    n,t,_ = lm.shape
    ref = np.tile(np.array(START,"<u4"),(n,1))
    changed = []
    for j in range(t):
        x = np.exp(lm[:,j]-lm[:,j].max(1,keepdims=True))
        a,b = real["series"][j],base["means"][j]
        handoff = (abs(a)<.125)!=(abs(b)<.125)
        bare = (a>0)!=(b>0)
        final = real["persistent"][j]!=base["raw"][j]
        indices = np.flatnonzero(handoff|bare|final)
        for i in indices:
            lo,hi = float(a[i]),float(b[i])
            raw = bool(base["raw"][j,i])
            target = bool(real["persistent"][j,i])
            restored = bool(base["result"][j,i])
            check(restored==target)
            drift = int(tv(ref[i:i+1],base["history"][j,i:i+1])[0])
            changed.append(dict(step=j,stream=int(i),real_mean=lo,quant_mean=hi,
               h_positive=bool(h[i,j]>0),input_tv_units=drift,
               mean_upper=float(base["cert"][j,i]/(2*H)+2**-40),
               gate_changed=bool(handoff[i]),bare_changed=bool(bare[i]),vote_changed=bool(final[i]),
               quant_positive=raw,real_positive=target,protected_positive=restored,
               recovered=bool(base["recovery"][j,i]),meta_use=bool(real["use"][j,i])))
        ref = replay(ref,x).astype("<u4")
    report = get("D_REVIEW")["original"]
    for name,key in [("gate_changed","gate_changed"),("bare_changed","bare_changed"),
                     ("vote_changed","raw_changed")]:
        check(sum(v[name] for v in changed)==report[key]["count"])
    check(all(abs(v["real_mean"]-v["quant_mean"])<=v["mean_upper"] for v in changed))
    check(all(v["recovered"] for v in changed if v["vote_changed"]))
    return changed


if __name__=="__main__":
    with build() as (fn,receipt):
        rows = witnesses(fn)
        save("D_CASES.json",dict(post_hoc=True,rows=rows,freeze=FREEZE,build=receipt))
        print(len(rows),sum(r["meta_use"] for r in rows),flush=True)
        for row in rows:
            if row["vote_changed"]:
                print(row)
