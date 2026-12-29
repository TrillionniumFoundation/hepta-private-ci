"""Exhaust the basis entries, probe every matrix and benchmark cached products."""
from pathlib import Path
import sys
import json
import math
import numpy as np
from benchmark import SIZES,timed,STEM,F,Stem,Structured,check,digest
from structured import Cosine,Indexed,basis


def matrix_error(dense,op):
    d = dense.shape[0]
    result = {}
    for transpose in (False,True):
        peak = 0.
        rounded = zeros = 0
        for i in range(0,d,64):
            j = min(d,i+64)
            x = np.zeros((j-i,d))
            x[np.arange(j-i),np.arange(i,j)] = 1
            val = op.apply(x,transpose)
            expected = (dense if transpose else dense.T)[i:j]
            peak = max(peak,float(abs(val-expected).max()))
            mismatch = val.astype("f") != expected
            zeros += int(np.count_nonzero(mismatch&(expected==0)))
            rounded += int(mismatch.sum())
        result["Ct" if transpose else "C"] = dict(peak=peak,round_differences=rounded,
                                                    zero_positions_in_differences=zeros,entries=d*d)
    return result


def cost(m,paths):
    # Cache the same individual layer matrix for all trials. No model outputs cached.
    rng = np.random.default_rng(707)
    report = {}
    for site in (0,3):
        dense,build = timed(lambda:m.matrix(0,site))
        fixed = {"cached_dense":dense,**{key:obj.matrix(0,site) for key,obj in paths.items()}}
        rows = {}
        for n in (1,8,192):
            x = rng.uniform(-1,1,(n,m.d)).astype(F)
            loop = {1:12,8:5,192:1}[n]
            counts = {}
            for name,matrix in fixed.items():
                _ = x@matrix.T
                def repeat():
                    for _ in range(loop):
                        out = x@matrix.T
                    return out
                times = [timed(repeat)[1] for _ in range(5)]
                counts[name] = {k:float(np.median([record[k]/loop for record in times]))
                                for k in ("elapsed","cpu")}
            rows[n] = dict(repeat=loop,measure=counts)
        report[site] = dict(build=build,bytes=dense.nbytes,rows=rows)
    return report


def validate(size):
    f = STEM/"results"/size/"weights.npz"
    m = Stem.load(f)
    paths = {k:Structured(f,k) for k in ("cos","table")}
    d = m.d
    exact = np.cos(np.arange(4*d)*np.pi/(2*d))*math.sqrt(2/d)
    exact[[d,3*d]] = 0
    source = basis(np.r_[exact,1/math.sqrt(d)],d)
    delta = abs(source-m.C)
    record = dict(size=size,peak_cosine_entry_difference=float(delta.max()),
                  cosine_l1_row_max=float(delta.sum(axis=1).max()),
                  cosine_l1_col_max=float(delta.sum(axis=0).max()))
    del delta
    table = paths["table"].op
    cos = paths["cos"].op
    record["table"] = matrix_error(m.C,table)
    record["analytic"] = matrix_error(m.C,cos)
    check(max(row["peak"] for row in record["table"].values())<1e-12,"book reconstruction")
    x = np.random.default_rng(20261229).uniform(-1,1,(4,d)).astype("f")
    diagnostics = {}
    for name in paths:
        diagnostics[name] = dict(peak_dense64=0.,peak_dense32=0.)
    for layer in range(m.layers):
        for site in range(4):
            dense = m.matrix(layer,site)
            y = x@dense.T
            yy = x.astype("d")@dense.T.astype("d")
            for key,fast in paths.items():
                k = diagnostics[key]
                out = x@fast.matrix(layer,site).T
                k["peak_dense64"] = max(k["peak_dense64"],float(abs(out-yy).max()))
                k["peak_dense32"] = max(k["peak_dense32"],float(abs(out-y).max()))
    for k in diagnostics.values():
        check(k["peak_dense32"]<1e-4 and k["peak_dense64"]<1e-5,"matrix product")
    record["positions_checked"] = 4*m.layers
    record["sites"] = diagnostics
    # A direct codebook edit violates analytic-cosine assumptions, but the
    # exact index representation works even with non-symmetric, non-cosine rows.
    book = m.book.copy()
    book[1::11] += F(1/256)
    book[-1] += F(1/1024)
    try:
        Cosine(book,d)
    except ValueError:
        pass
    else:
        raise AssertionError("modified cosine admitted")
    target = basis(book,d)
    mixed = matrix_error(target,Indexed(book,d))
    check(max(r["peak"] for r in mixed.values())<1e-12,"edited basis")
    record["edited"] = dict(table=mixed,rejected_analytic=True,changed=int((target!=m.C).sum()))
    record["indexed_positions"] = table.positions
    record["dense_core_ops_per_event"] = 4*m.layers*d*(2*d-1)
    record["analytic_real_transforms_per_event"] = 4*m.layers
    record["indexed_real_transforms_per_event"] = 8*m.layers*len(table.parts)
    return record,cost(m,paths)


if __name__=="__main__":
    rows = []
    times = {}
    for size in SIZES:
        record,elapsed = validate(size)
        rows.append(record)
        times[size] = elapsed
        print(size,record["table"],file=sys.stderr,flush=True)
    Path(sys.argv[1]).write_text(json.dumps(times,sort_keys=True,indent=2,allow_nan=False))
    print(json.dumps(rows,sort_keys=True,indent=2,allow_nan=False))
