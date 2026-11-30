"""Keep Walsh demodulation explicit at deployment instead of fusing an ill-conditioned affine map."""
import json
from pathlib import Path

import numpy as np
from scipy.special import expit

from spectrum import HERE,BITS,CUBE,H,compile_readout,bits_per_label
from conditioning import kernel


def deploy_bank(source, lo, hi):
    # Rebuild the two-symbol affine sender for each port instead of XOR-indexing a rounded kernel.
    a = np.log(lo/(1-lo)).astype(np.float32)
    b = np.log(hi/(1-hi)).astype(np.float32)
    w = np.where(BITS, a-b, b-a)
    bias = np.where(BITS,b,a)
    p = expit(BITS.astype(np.float32)[:,None,:]*w[None]+bias[None])
    def words(pp):
        return np.prod(np.where(BITS[:8,-3:].astype(bool),pp[...,None,:],1-pp[...,None,:]), axis=-1)
    return ((words(p[:,:,:3])@source.reshape(8,8))*words(p[:,:,3:])).sum(axis=2).astype(np.float16)


def butterfly(values):
    y = values.astype(np.float32).copy()
    step=1
    while step < 64:
        z=y.reshape(len(y),-1,2,step)
        plus=z[:,:,0].copy();minus=z[:,:,1].copy()
        z[:,:,0]=plus+minus;z[:,:,1]=plus-minus
        step*=2
    return y


def test():
    table=json.loads((HERE/"tables.json").read_text())
    s=json.loads((HERE/"conditioning.json").read_text())
    raw=(np.array(table["full"],np.float32)-np.float32(table["center"]))/np.float32(table["scale"])
    with np.load(HERE/"coefficients.npz") as f:
        targets=f["fitted_logits"];test_counts=f["test_counts"]
    out={}
    for name,lo,hi in (("centered",np.full(6,.25),np.full(6,.75)),("calibrated",np.array(s["low"]),np.array(s["high"]))):
        matrix=deploy_bank(raw,lo,hi)
        # No label is used to find the reference receiver gains.
        orbit=matrix[0][CUBE[:,None]^CUBE]
        gain=(matrix[0].astype(np.float64) @ H).astype(np.float32)
        keep=abs(gain[1:])>1e-12
        walsh=butterfly(matrix)
        decoded=walsh[:,1:][:,keep]/gain[1:][keep]
        row=dict(nonconstant_rank=int(sum(keep)),
                 orbit_breaks=int((orbit!=matrix).sum()),
                 max_feature_error=float(abs(decoded-H[:,1:][:,keep]).max()))
        for title,goal in (("one_unit_edits",np.eye(64)),("corpus",targets)):
            weights=((H.T@goal/64)[1:][keep]).astype(np.float16)
            bias=goal.mean(0).astype(np.float16)
            logits=decoded@weights.astype(np.float32)+bias.astype(np.float32)
            err=abs(logits-goal)
            if title=="one_unit_edits":
                row[title]=dict(max_error=float(err.max()),
                                passes=int((err.max(axis=0)<1e-3).sum()),
                                old_shift=float(err[~np.eye(64,dtype=bool)].max()))
            else:
                row[title]=dict(held_bits=bits_per_label(logits,test_counts),
                                max_logit_error=float(err.max()))
        out[name]=row
    (HERE/"factored.json").write_text(json.dumps(out,indent=2)+"\n")


if __name__=="__main__":
    test()
