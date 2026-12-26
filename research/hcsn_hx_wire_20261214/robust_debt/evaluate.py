"""Paired held-out deployment test. No calibration or parameter updates here."""
import base64
from collections import defaultdict
import sys
import zlib

from models import (np,arc,SEEDS,MODES,DOMAINS,datasets,digest,restore,HERE,json,
                    threadpool_limits)
import stress as s
from scipy.special import logsumexp


def pack(counts):
    return base64.b64encode(zlib.compress(np.asarray(counts,dtype="<u2").tobytes(),9)).decode("ascii")


def unpack(text):
    return np.frombuffer(zlib.decompress(base64.b64decode(text)),dtype="<u2").astype(float)


def evaluate(mode,domain,panel,sets,models):
    x,y,g = sets[domain][panel]
    sensor = s.Sensor(sets[domain][0][0])
    n = len(x)
    if g is not None:
        units,inverse = np.unique(g,return_inverse=True)
    else:
        units,inverse = np.arange(n),np.arange(n)
    sizes = np.bincount(inverse)
    if len(set(sizes))!=1:
        raise ValueError("unequal unit weights")
    predictions = defaultdict(list)
    losses = defaultdict(list)
    raw_mse = defaultdict(list)
    def record(label,z):
        if not np.isfinite(z).all():
            raise FloatingPointError(label)
        ok = (z.argmax(1)==y).astype(int)
        predictions[label].append(np.bincount(inverse,weights=ok,minlength=len(units)))
        losses[label].append(float((logsumexp(z,axis=1)-z[np.arange(n),y]).mean()))
    for k,(p,plan) in enumerate(models):
        codecs = {int(b):(np.array(desc["levels"]),desc["feedback"]) for b,desc in plan.items()}
        visible = s.channels(x,p,mode,domain)
        def infer(name,bar):
            z = s.upper(bar,p,mode)
            record(name,z)
            return z
        z=infer("clean",visible)
        reference=arc.network(p,domain,x,mode)[0]
        np.testing.assert_allclose(z,reference,atol=1e-11,rtol=0)
        if not np.array_equal(z.argmax(1),reference.argmax(1)):
            raise ValueError("clean prediction mismatch")
        for bits in s.BITS:
            infer(f"q{bits}",s.codec(visible,s.levels(bits)))
            if bits in (1,2):
                infer(f"endpoint{bits}",s.codec(visible,s.levels(bits,True)))
                infer(f"fit{bits}",s.codec(visible,*codecs[bits]))
        for case,profile in s.CASES.items():
            if panel==1 and case not in ("joint","drop2","jitter50","noise65"):
                continue
            for j in range(s.DRAWS):
                damaged,starts = s.corruption(x,case,domain,j,panel)
                corrected = sensor.restore(damaged,starts,profile)
                if k==0:
                    raw_mse[case].append([float(np.mean((v-x)**2)) for v in (damaged,corrected)])
                a = s.channels(damaged,p,mode,domain)
                b = s.channels(corrected,p,mode,domain)
                if case=="joint":
                    infer("joint",s.codec(a,s.levels(2)))
                    infer("joint_q",s.codec(a,*codecs[2]))
                    infer("joint_sensor",s.codec(b,s.levels(2)))
                    infer("joint_both",s.codec(b,*codecs[2]))
                    infer("joint_full",b)
                else:
                    infer(case,a)
                    infer(case+"_fit",b)
                    if case.startswith("drop"):
                        linear = s.fill_linear(damaged,starts,profile[0])
                        infer(case+"_interp",s.channels(linear,p,mode,domain))
                    if case in ("jitter25","noise25"):
                        assumed = s.CASES["jitter50" if case=="jitter25" else "noise65"]
                        mismatch = sensor.restore(damaged,starts,assumed)
                        infer(case+"_wrong",s.channels(mismatch,p,mode,domain))
        print(mode,domain,panel,SEEDS[k],"evaluated",flush=True)
    table = {}
    grouped = []
    for key,counts in predictions.items():
        ar = np.asarray(counts,dtype=int)
        draws = len(ar)//len(SEEDS)
        if draws not in (1,s.DRAWS):
            raise ValueError("unexpected repeats")
        raw = ar.reshape(len(SEEDS),draws,len(units))
        score = raw.mean(1).sum(1)/n
        grouped.append(ar.sum(0))
        table[key] = [round(float(np.mean(score))*100,5),round(np.mean(losses[key]),6),
                      *np.round(score*100,5).tolist(),draws]
    return dict(split=panel,n=n,units=len(units),unit_size=int(sizes[0]),fields="accuracy_pct nll pct_13 pct_41 pct_97 draws",
                mse={key:np.round(np.mean(v,0),7).tolist() for key,v in raw_mse.items()},
                table=table,correct_u16_zlib=pack(grouped))


def run(mode,sets):
    plans=json.loads((HERE/f"calibration_{mode}.json").read_text())
    models=[]
    for seed,entry in zip(SEEDS,plans):
        p = restore(mode,seed,sets)
        if seed!=entry["seed"] or digest(p)!=entry["weights_sha"]:
            raise ValueError("calibration does not belong to this model")
        models.append((p,entry["plans"]))
    if len(models)!=len(SEEDS):
        raise ValueError("missing model")
    result={}
    for panel in (2,1):
        for d in DOMAINS:
            result[("test" if panel==2 else "dev")+"_"+d] = evaluate(mode,d,panel,sets,models)
    (HERE/f"result_{mode}.json").write_text(json.dumps(result,separators=(",",":"),allow_nan=False)+"\n")


if __name__=="__main__":
    with threadpool_limits(limits=1):
        sets=datasets()
        for mode in sys.argv[1:] or MODES:
            run(mode,sets)
