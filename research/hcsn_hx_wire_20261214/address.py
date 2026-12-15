"""Quantized wire transport and rank-one, last-write-wins memory."""
import os
os.environ["OPENBLAS_NUM_THREADS"] = "1"
from fractions import Fraction as F
import json
from pathlib import Path
import numpy as np
import flow
import lossless


def bounds(table,maximum):
    """Rational Bernstein hulls and sum of possible jumps of stored cubics."""
    dx = F(1,1024)
    last = None
    jump = F(0)
    for a,b,c,d in table.c.T:
        a,b,c,d = map(lambda x:F(float(x)),(a,b,c,d))
        if last is not None: jump += abs(last-d)
        last = ((a*dx+b)*dx+c)*dx+d
        controls = [d,d+c*dx/3,d+2*c*dx/3+b*dx**2/3,last]
        if not all(-F(1,10**10)<=u<=1+F(1,10**10) for u in controls):
            raise ValueError("hull")
        for s in (c,c+b*dx,c+2*b*dx+3*a*dx**2):
            if abs(s)>maximum: raise ValueError("derivative")
    if jump>F(1,10**10): raise ValueError("jumps")
    return float(jump)


def proof():
    C = bounds(flow._CALL,F(84,100))
    P = bounds(flow._PANIC,F(158,100))
    # e^1.622 < (1+.671)/(1-.671) by Taylor with geometric remainder.
    val,u = F(1),F(1)
    for j in range(1,17):
        u *= F(1622,1000)/j
        val += u
    tail = u*F(1622,17000)/(1-F(1622,18000))
    assert val+tail<F(1671,329)
    # Allow <=1e-9 additive defect on x,a,m at each full update.
    err = F(1,10**9)
    slack = F(1,10**10)
    assert F(62,100)*F(3051,1000)+F(38,100)*(F(26,10)*(1+2*slack)+err/F(152,1000)+F(45,100))+err<F(3051,1000)
    assert F(35,100)*F(1221,100)+F(26,10)*F(3051,1000)+err<F(1221,100)
    assert F(1,5)+F(5,100)*F(1221,100)<F(811,1000)
    m = F(1,256) # rounding to a grid with 7 binary fractional bits
    x = (F(135,100)*m+err)/F(26,10)
    dc,dp = F(84,100)*x+slack,F(158,100)*x+slack
    a = F(18,10)*dp+err/F(152,1000)
    dv = ((2/F(38,100)-1)*x+F(8,10)*dc+F(18,10)*dp+a+err/F(38,100))/F(45,100)
    vv = F(671,1000)+dv
    assert vv<1
    total = dv/(1-vv**2)+F(5,100)*m
    assert total < F(12,100)
    return dict(total_jumps=[C,P],margin_error=float(x),activation_error=float(dv),
                drive_error=float(total),gap=float(F(1,5)-total))


def signs(x,n):
    return 2.*((x[...,None]>>np.arange(n))&1)-1.


def soften(z):
    t = np.clip((z+.08)/.16,0,1)
    return t*t*(3-2*t)


def recover(wire,w):
    m = np.pad(wire[:,:-1],((0,0),(1,0),(0,0)))
    x = .32+(wire-.35*m)/2.6
    old = np.pad(x[:,:-1],((0,0),(1,0),(0,0)),constant_values=.32)
    c,p,_,_ = flow.forces(old)
    r = 1.8*(p-flow.P0)
    a = np.zeros_like(x)
    for j in range(1,x.shape[1]):
        a[:,j] = .848*a[:,j-1]+.152*r[:,j-1]
    v = ((x-old)/.38+old-.32+.8*(c-flow.C0)+r-a)/.45
    if np.abs(v).max()>=1: return None
    return np.arctanh(v)-m@w


def exercise(seed,n=4):
    rng = np.random.default_rng(seed)
    # 4096 distinct writes, 512 marked overwrites and 4096 queries.
    ids = np.stack([rng.permutation(4096) for _ in range(n)])
    edits = np.stack([rng.choice(4096,512,replace=False) for _ in range(n)])
    queries = np.stack([rng.permutation(4096) for _ in range(n)])
    values = rng.integers(16,size=ids.shape)
    truth = np.empty_like(values)
    batch = np.arange(n)[:,None]
    truth[batch,ids] = values
    replacements = (truth[batch,edits]+rng.integers(1,16,edits.shape))%16
    truth[batch,edits] = replacements
    keys = np.column_stack((ids,edits,queries))
    vals = np.column_stack((values,replacements,np.zeros_like(queries)))
    symbols = np.concatenate([signs(keys,12),signs(vals,4)],2)
    p = lossless.params(16,1.)
    p["win"] = np.eye(16)
    h = lossless.encode(symbols,p)
    result = dict(streams=n,seed=seed,shape=list(symbols.shape),down=h["down_per_cell_step"],rates=[])
    for bits in (7,6,5,4,3):
        wire = np.rint(h["wire"]*(2**bits))/(2**bits)
        drive = recover(wire,p["w"])
        row = dict(bits=bits)
        if drive is None:
            row["inverse_outside_domain"] = True
            result["rates"].append(row)
            continue
        data = soften(drive)
        row.update(max_drive_error=float(abs(drive-.2*symbols).max()),
                   interior=int(((data>0)&(data<1)).sum()),
                   bit_disagreements=int(((drive>0)!=(symbols>0)).sum()))
        if not row["interior"]:
            # Exact fast path of the multilinear key expansion at vertices.
            address = (data[:,:,:12]@2.**np.arange(12)).astype(int)
            payload = data[:,:,12:]
            memory = np.zeros((n,4096,4))
            lanes = np.arange(n)
            for j in range(4096+512):
                k = address[:,j]
                memory[lanes,k] += payload[:,j]-memory[lanes,k]
            output = memory[batch,address[:,4608:]]
            answer = (output@2.**np.arange(4)).astype(int)
            ok = answer==truth[batch,queries]
            overwritten = np.zeros((n,4096),bool)
            overwritten[batch,edits] = True
            overwrites = overwritten[batch,queries]
            row.update(correct=int(ok.sum()),updated_correct=int(ok[overwrites].sum()),
                       retained_correct=int(ok[~overwrites].sum()))
        result["rates"].append(row)
    assert result["rates"][0]["correct"]==n*4096
    return result


if __name__=="__main__":
    out = dict(bounds=proof(),runs=[exercise(s) for s in (14,26,999)])
    Path("address.json").write_text(json.dumps(out,indent=2,allow_nan=False)+"\n")
