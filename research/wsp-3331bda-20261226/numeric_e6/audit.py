"""Representable-neighbor, midpoint and threshold audit for the arithmetic profile."""
import json
from storage import np, store, encode, decode, activate
from stress import quantized, digest, HERE
from inverse import A, B, S, corrupt, valid_words


def sweep():
    """Adjacent raw FP32 arguments in the bounded activation range, both signs."""
    n = int(encode(128., "f32"))
    stats = {k: dict(decreases=0, first_bad=None, largest_drop=0)
             for k in ("native", "wide")}
    for start in range(0, n, 1 << 19):
        last = min(n, start + (1 << 19))
        u = np.arange(start, last+1, dtype=np.uint32).view(np.float32)
        for x in (u, -u[::-1].copy()):
            for k in stats:
                y = activate(x, "f32", native=k == "native")
                bad = np.flatnonzero(y[1:] < y[:-1])
                if len(bad):
                    c = stats[k]
                    c["decreases"] += len(bad)
                    if c["first_bad"] is None:
                        i = bad[0]
                        c["first_bad"] = [float(t) for t in (x[i], x[i+1], y[i], y[i+1])]
                    c["largest_drop"] = max(c["largest_drop"],
                        float(np.max(y[bad] - y[bad+1])))
    return dict(argument_limit=128, adjacent_pairs=2*n, results=stats)


def ties():
    out = {}
    for kind in ("f16", "bf16", "f32"):
        base = int(encode(1, kind))
        i = np.arange(base, base+256, dtype=np.int64)
        low = decode(i, kind).astype(float)
        high = decode(i+1, kind).astype(float)
        midpoint = (high + low)/2
        # FP32 uses direct casts from FP64. FP16/BF16 values here are exact in FP32.
        rounded = store(midpoint, kind)
        correct = np.where(i % 2 == 0, low, high)
        assert np.array_equal(rounded, correct) and np.array_equal(store(-midpoint, kind), -correct)
        row = dict(ties_checked=2*len(i))
        if kind != "bf16":
            vals = low.astype("e" if kind == "f16" else "f")
            a, b = quantized.bins(vals)
            rejected = (a.astype(vals.dtype) != vals) | (b.astype(vals.dtype) != vals)
            row["legacy_closed_bin_with_rejected_endpoint"] = int(rejected.sum())
            z, _ = quantized.bins(np.zeros(1, dtype=vals.dtype))
            row["half_width_zero"] = float(abs(z[0]))
            row["legacy_pad_over_half_width_zero"] = float(1.e-12 / abs(z[0]))
            z, _ = quantized.bins(np.array([0.00001], dtype=vals.dtype))
            row["legacy_pad_over_half_width_1e_5"] = float(1.e-12 / abs(float(vals.dtype.type(1e-5))-z[0]))
        out[kind] = row
    return out


def lattice():
    # When q and r are fixed, more than one integer dose can map to a *single* repair.
    out = {}
    for kind in ("f32", "f16", "bf16"):
        r = float(store(0.125, kind))
        q = corrupt(r, S//16, kind)
        ds = np.arange(A-1, B+2)
        matches = ds[corrupt(r, ds, kind) == q]
        code = int(encode(r, kind))
        witnesses = valid_words(code, code, q, 1, kind)
        assert len(witnesses) == 1
        out[kind] = dict(q=float(q), r=r, matching_doses=int(len(matches)),
                         matching_words=len(witnesses))
    return out


if __name__ == "__main__":
    print(json.dumps(dict(ties=ties(), lattice=lattice(), monotonicity=sweep(),
        numpy=np.__version__, sha256=digest(HERE / "audit.py")), indent=1))
