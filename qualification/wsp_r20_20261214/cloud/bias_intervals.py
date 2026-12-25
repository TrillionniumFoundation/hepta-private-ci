"""Exact finite float32 bias sweep on the public SCAN readout. C only."""
import hashlib
import json
import os
from pathlib import Path
import sys

os.environ.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1")
import numpy as np


def rank(x):
    u = int(np.float32(x).view(np.uint32))
    return u ^ (0xffffffff if u & 0x80000000 else 0x80000000)


def real(k):
    a = np.asarray(k, dtype=np.uint32)
    return np.bitwise_xor(a, np.where(a >= 0x80000000, 0x80000000, 0xffffffff).astype(np.uint32)).view(np.float32)


MIN, MAX = rank(-32), rank(32)
J = 3


def intervals(z, y):
    """Return [lower, upper) float indices for every exact sequence match."""
    assert z.dtype == np.float32 and np.isfinite(z).all() and z.shape[:-1] == y.shape
    fixed = z.copy()
    fixed[...,J] = -np.inf
    other = fixed.argmax(-1)
    alt = fixed.max(-1)
    intercept = z[...,J]
    def wins(k):
        candidate = intercept + real(k)
        return (candidate > alt) | ((candidate == alt) & (J < other))
    # Monotone, including rounding plateaus. MIN-1 and MAX+1 are sentinels.
    lo = np.full(y.shape, MIN-1, dtype=np.int64)
    hi = np.full(y.shape, MAX+1, dtype=np.int64)
    for _ in range(32):
        mid = (lo + hi)//2
        good = wins(mid) & (mid >= MIN)
        hi = np.where(good, mid, hi)
        lo = np.where(good, lo, mid)
    assert np.all(hi == lo+1) and np.all((hi > MAX) | wins(hi))
    assert np.all((lo < MIN) | ~wins(lo))
    possible = ((y == J) | (y == other) | (y == -1)).all(1)
    lower = np.where(y == J, hi, MIN).max(1)
    upper = np.where((y != J) & (y != -1), hi, MAX+1).min(1)
    upper[~possible] = MIN
    return lower, upper


def curve(a, b):
    cuts = np.unique(np.concatenate(([MIN,MAX+1], *a, *b)))
    def counts(interval):
        lo, hi = interval
        ok = lo < hi
        return (np.searchsorted(np.sort(lo[ok]),cuts[:-1],side="right")
                - np.searchsorted(np.sort(hi[ok]),cuts[:-1],side="right"))
    return cuts, counts(a), counts(b)


def choose(pair, training):
    cuts, n, o = curve(*pair)
    if training:
        # Maximize total training commands, then old hits, then real interval width.
        keep = np.where(n+o == max(n+o))[0]
        keep = keep[o[keep] == max(o[keep])]
    else:
        keep = np.where(o >= 992)[0]
        if not keep.size:
            return None
        keep = keep[n[keep] == max(n[keep])]
        keep = keep[o[keep] == max(o[keep])]
    widths = real(cuts[keep+1]-1).astype(np.float64)-real(cuts[keep]).astype(np.float64)
    i = int(keep[np.argmax(widths)])
    lo, hi = float(real(cuts[i])), float(real(cuts[i+1]-1))
    val = np.float32((lo+hi)/2)
    return dict(bias=float(val), lower=lo, upper=hi, new=int(n[i]), old=int(o[i]),
                cells=len(cuts)-1)


def score(x, b):
    lo, hi = x
    return int(np.count_nonzero((lo <= rank(b)) & (rank(b) < hi)))


def predict(z, b):
    out = z.copy()
    out[...,J] += np.float32(b)
    pred = out.argmax(-1)
    return pred, hashlib.sha256(np.ascontiguousarray(pred,dtype="<i8").tobytes()).hexdigest()


def logits(inst, model, part):
    x = part["x"]
    return np.concatenate([inst.forward(model, x[i:i+64]) for i in range(0,len(x),64)])


def main(d, patch):
    from weightcode.baselines.instance_io import load_instance
    from weightcode.common.identity import params_sha256
    from weightcode.data import scan as S
    from weightcode.evalkit import scanskill as K
    from weightcode.harness.seqskill import scan_experience
    from weightcode.examples.scan import CHILD_SHA256, PROGRAM_SHA256
    inst = load_instance(d / "hf/weights/instances/ncc5c260f")
    base = inst.params
    assert params_sha256(base) == patch["base_sha256"]
    assert patch["program_sha256"] == PROGRAM_SHA256
    for fn, expected in S.RAW_SHA256.items():
        assert hashlib.sha256((d / "scan" / fn).read_bytes()).hexdigest() == expected
    child = {k:v.copy() for k,v in base.items()}
    for k,m in patch["patch"].items():
        child[k].reshape(-1)[m["indices"]] = np.array(m["child_f32_bits"],dtype=np.uint32).view(np.float32)
    assert params_sha256(child) == CHILD_SHA256 == patch["child_sha256"]
    exp, meta = scan_experience(inst)
    assert meta["content_sha256"] == "9806cdd3425e394089f2083f147c6a3957e97e54fac2923dee346838f3504255"
    train = [dict(x=exp["x_"+k], y=exp["y_"+k]) for k in ("prim","old")]
    assert [len(p["x"]) for p in train] == [1,64]
    results = dict(base=patch["base_sha256"], child=patch["child_sha256"], F_evaluated=False,
                   experience=meta["content_sha256"], bounds=[-32,32], arms={})
    models = {}
    for bits in ("00","01","10","11"):
        m = dict(base)
        for bit,k in zip(bits,("tok_emb.weight","head.weight")):
            if bit == "1":
                m[k] = child[k]
        m["head.bias"] = base["head.bias"].copy()
        m["head.bias"][J] = 0
        models[bits] = m
        intervals65 = [intervals(logits(inst,m,p), p["y"]) for p in train]
        fitted = choose(intervals65, True)
        assert [score(x, fitted["bias"]) for x in intervals65] == [fitted["new"],fitted["old"]]
        results["arms"][bits] = {"fitted65":fitted}
    print("fixed_before_C",json.dumps(results["arms"],sort_keys=True),flush=True)
    spl = S.build_condition_splits(d / "scan","addprim_jump").private
    data = [spl["V_select"],spl["old_select"]]
    assert [len(p["x"]) for p in data] == [2569,1000]
    assert not set(S.decode(np.concatenate([p["x"] for p in train]))) & set(S.decode(np.concatenate([p["x"] for p in data])))
    for bits, m in models.items():
        r = results["arms"][bits]
        zs = [logits(inst,m,p) for p in data]
        allowed = [intervals(z, p["y"]) for z,p in zip(zs,data)]
        oracle = choose(allowed, False)
        assert oracle
        r["C_ceiling"] = oracle
        for tag,b in [("base",base["head.bias"][J]),("published",child["head.bias"][J]),
                      ("train65",r["fitted65"]["bias"]),("ceiling",oracle["bias"])]:
            counts, hashes = [], []
            for z, p, interval in zip(zs, data, allowed):
                pred, digest = predict(z,b)
                actual = int(K.rows_right(p["y"],pred).sum())
                assert actual == score(interval,b)
                counts.append(actual)
                hashes.append(digest)
            model = {**m,"head.bias":m["head.bias"].copy()}
            model["head.bias"][J] = b
            r[tag] = dict(bias=float(b), new=counts[0],old=counts[1],
                          params_sha256=params_sha256(model), prediction_sha256=hashes)
            if tag == "train65" or (bits == "11" and tag == "ceiling"):
                for idx,p in enumerate(data):
                    check = K.predict(inst.forward,model,p["x"],64)
                    assert np.array_equal(check,predict(zs[idx],b)[0])
                r[tag]["full_forward_rechecked"] = True
        assert [r["ceiling"][k] for k in ("new","old")] == [oracle[k] for k in ("new","old")]
        print("validated",bits,r["train65"]["new"],r["ceiling"]["new"],flush=True)
    assert params_sha256(base) == patch["base_sha256"]
    return results


if __name__ == "__main__":
    result = main(Path(sys.argv[1]),json.loads(Path(sys.argv[2]).read_bytes()))
    print("complete",json.dumps(result,allow_nan=False,separators=(",",":")))
