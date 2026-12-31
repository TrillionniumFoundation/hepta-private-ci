"""Previously scored rows only. The label and saved forecast members are never requested."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from compute import Native,tempfile
from binding import *
from integer import fixed,exact,recover,effects
from proof import budget

def diff(s,ref):
    err=abs(s-ref)
    wrong=(s>0)!=(ref>0)
    first=np.flatnonzero(wrong)
    info=dict(diff=int(np.count_nonzero(s!=ref)),maximum=float(err.max()),mean=float(err.mean()),
              disagree=int(wrong.sum()),ties=int((s==0).sum()),
              max_mismatched_margin=float(abs(s[wrong]).max()) if wrong.any() else None,
              first=None)
    if len(first):
        i=int(first[0])
        info["first"]=dict(index=i,score=float(s[i]),reference=float(ref[i]))
    return info

def decide(raw,bits,n,x,H,w):
    pos,neg=raw.astype("<i8").T
    signed=pos-neg
    threshold=budget(bits,n)["margin_integer"]
    redirect=abs(signed)<=threshold
    score=np.ldexp(signed.astype(float),-bits-29)
    result=score.copy()
    if redirect.any():
        # Recompute from the signed symbols, never substitute an audited score.
        result[redirect]=reference(H[redirect],x[redirect],w)[0]
    return score,result,redirect

def measure(i,meta,x,cells,models,w,mag,ph):
    n=x.shape[1]
    h=features(cells,x)
    packed=package(x,h)
    # Run the integer predictions and their own fallbacks before any comparison.
    z=models["joint"].run(packed)
    direct={}
    frozen={}
    for k,bits in enumerate(TYPES):
        pair=z[:,48+2*k:50+2*k]
        solo=models[str(bits)].run(packed)
        need(np.array_equal(solo[:,:48],z[:,:48]) and np.array_equal(solo[:,48+2*k:50+2*k],pair))
        direct[bits]=decide(pair,bits,n,x,h,w)
        frozen[bits]=digest(pair.tobytes())
    f64,a,d=reference(h,x,w)
    stamp=digest(f64.astype("<f8").tobytes())
    need(stamp==meta["arms"][BIND]["score"],"reference digest")
    words,_,_,_=fixed(x,ph)
    need(np.array_equal(words,z[:,:48]),"state mismatch")
    a2,d2=recover(words)
    error=float(max(abs(a2-a).max(),abs(d2-d).max()))
    result=dict(scene=meta["scene"],horizon=n,rows=len(x),symbols=meta["symbols"],
                state=digest(words.tobytes()),reference=stamp,features=digest(h.tobytes()),
                joint_error=error,zeros_after_alignment=int((words[:,:48:4]==0).sum()+(words[:,1:48:4]==0).sum()),
                static_shared_scale=effects(x,h,ph,f64,w),cases={})
    for k,bits in enumerate(TYPES):
        proof=budget(bits,n)
        need(error<proof["observer_bound"])
        pair=z[:,48+2*k:50+2*k]
        need(np.array_equal(exact(words,h,mag,bits),pair),"terminal mismatch")
        scores,safe,redirect=direct[bits]
        raw=diff(scores,f64)
        check=diff(safe,f64)
        need(raw["maximum"]<proof["real_bound"] and not check["disagree"])
        need(not np.any(((f64>0)!=(scores>0))&(~redirect)))
        result["cases"][str(bits)]=dict(proof=proof,raw=raw,protected=check,redirect=int(redirect.sum()),
            integer=frozen[bits],protected_score=digest(safe.tobytes()))
    return result
def main():
    need(all(os.environ.get(k)=="1" for k in ["OMP_NUM_THREADS","OPENBLAS_NUM_THREADS"]))
    B.mkdir(exist_ok=True,parents=True)
    cells=load()
    w,mag,ph,source=collect()
    need(abs(w.astype(float)).sum()<35)
    with tempfile.TemporaryDirectory(dir=B) as temp:
        models={"joint":Native(temp,source)}
        for bits in TYPES:models[str(bits)]=Native(temp,source,(bits,))
        rows=[]
        for j,meta,x in panels():
            row=measure(j,meta,x,cells,models,w,mag,ph)
            print(j,row["joint_error"],row["static_shared_scale"],flush=True)
            print([(k,v["raw"]["disagree"],v["redirect"],v["raw"]["maximum"]) for k,v in row["cases"].items()],flush=True)
            rows.append(row)
        results=dict(field="hcsn_DMR",compiled={k:v.receipt for k,v in models.items()},
                     payload=digest(source),rows=rows)
        raw=encode(results)
        dest=D/"RESULTS.json"
        if sys.argv[1:]==["--write"]:
            with dest.open("xb") as f:f.write(raw)
        else:need(dest.read_bytes()==raw)
        print(len(raw),digest(raw),flush=True)
if __name__=="__main__":main()
