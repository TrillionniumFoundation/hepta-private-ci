"""Stress-test unknown global gain and a closed-form intercept correction."""
import sys
sys.dont_write_bytecode = True
import probe as q
import runtime
import jet
import summarize_pairs as sp
import numpy as np

HOMOGENEOUS = ("jet", "compact_square", "kernel")
SCALES = (.1,.25,1.,4.,10.)


def rms(x):
    radius = np.sqrt((x*x).mean((1,2),keepdims=True))
    return np.divide(x,radius,out=np.zeros_like(x),where=radius>0)


def record(z,y):
    ok = z.argmax(1)==y
    return dict(n=len(y), acc=float(ok.mean()), correct=np.packbits(ok).tobytes().hex())


def run(name):
    (x,y,_),_,(test,target,groups) = q.exp.load_data(name, q.HERE.parents[1]/"audio")
    power = (x*x).sum((1,2)).mean()
    rows = {}
    for k in (*HOMOGENEOUS,"compact_hx"):
        predictor = runtime.direct(k,x,y)
        intercept = predictor(np.zeros_like(x[:1]))
        radial = runtime.direct(k,rms(x),y)
        base, unit = predictor(test), radial(rms(test))
        energy = (test*test).sum((1,2))[:,None]/power
        shift = base+(energy-1.)*intercept
        raw = {}
        max_error = 0.
        for scale in SCALES:
            z = predictor(test*scale)
            flipped = predictor(-test*scale)
            np.testing.assert_allclose(z,flipped,atol=1e-9)
            normalized = radial(rms(-test*scale))
            np.testing.assert_allclose(normalized,unit,atol=1e-8,rtol=1e-10)
            assert np.array_equal(normalized.argmax(1),unit.argmax(1))
            if k in HOMOGENEOUS:
                corrected = (z+(energy*scale*scale-1.)*intercept)/scale**2
                max_error = max(max_error,float(abs(corrected-shift).max()))
                np.testing.assert_allclose(corrected,shift,atol=1e-8,rtol=1e-10)
                assert np.array_equal(corrected.argmax(1),shift.argmax(1))
            raw[str(scale)] = record(z,target)
        row = dict(raw=raw,normalize=record(unit,target))
        if k in HOMOGENEOUS:
            row.update(shift=record(shift,target), max_abs=max_error)
        comparisons = {}
        for mode in ("normalize","shift"):
            if mode in row:
                for scale in (.25,1.,4.):
                    comparisons[mode+"_"+str(scale)] = jet.diff(row[mode],raw[str(scale)],groups)
        row["contrasts"] = comparisons
        rows[k] = row
    return rows


if __name__=="__main__":
    data = {name:run(name) for name in ("audio","digits")}
    sp.holm([r for s in data.values() for z in s.values() for r in z["contrasts"].values()])
    for name,rows in data.items():
        for k,row in rows.items():
            print(name,k, *(round(100*r["acc"],2) for r in row["raw"].values()),
                  round(100*row["normalize"]["acc"],2), round(100*row.get("shift",{"acc":0})["acc"],2))
    q.save(q.HERE/"radial.json",data)
