"""Missing paired prompts under frozen policy marginals. Never refit a controller."""

import math
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Layout:
    extra: int
    begin: np.ndarray
    cells: np.ndarray


def layout(extra):
    """Index allocations for ONE question by the four shared signal counts."""
    if type(extra) is not int or extra<0:
        raise ValueError("recordings")
    groups=np.asarray([
        (a,b,c,extra-a-b-c)
        for a in range(extra+1)
        for b in range(extra-a+1)
        for c in range(extra-a-b+1)
    ],dtype=np.int64)
    count=(1+groups).prod(1)
    begin=count.cumsum()-count
    if count.sum()!=math.comb(extra+7,7):
        raise ArithmeticError("composition identity")
    idx=np.repeat(np.arange(len(groups)),count)
    ordinal=np.arange(len(idx))-begin[idx]
    split=np.empty((len(idx),2,4),dtype=np.int64)
    for z in range(4):
        n=groups[idx,z]
        split[:,0,z]=ordinal%(n+1)
        split[:,1,z]=n-split[:,0,z]
        ordinal//=n+1
    if ordinal.any() or not np.all(split.sum((1,2))==extra):
        raise ArithmeticError("split")
    return Layout(extra,begin,split)


def phi(counts, total):
    # count * T(total/count), extended continuously to a vacant cell.
    return total-total*total/np.maximum(counts,1)


def envelope(rows,mass,fee,grid):
    """Each fee is E[exp(actual amount / 32) | root, joint signal]."""
    if (
        rows.shape!=(4,4) or rows.dtype.kind not in "iu" or (rows<0).any()
        or rows.sum()==0 or mass.ndim!=3 or mass.shape[1:]!=(4,4)
        or not len(mass) or mass.shape!=fee.shape
        or not np.isfinite(mass).all() or np.any(mass[:,rows==0]!=0)
        or not ((fee>=1-1e-12)&(fee<=math.exp(2/32)+1e-12)).all()
    ):
        raise ValueError("mass or fee")
    bounds=np.stack(((1-fee)/4,(1-math.exp(-4)*fee)/4))
    if (
        np.any(mass<bounds[0]*rows-1e-9)
        or np.any(mass>bounds[1]*rows+1e-9)
    ):
        raise ValueError("outside reward interval")
    result=np.zeros((2,2,len(grid.cells)))
    for cue in (0,1):
        sel=slice(cue*2,cue*2+2)
        for offset in range(0,len(grid.cells),8192):
            sl=slice(offset,offset+8192)
            x=grid.cells[sl]
            n=rows[sel]+x
            for side in (0,1):
                for cur,add in zip(mass[:,sel],bounds[side,:,sel],strict=True):
                    a=phi(n,cur+x*add).sum(-1)
                    result[cue,side,sl]+=phi(n.sum(-1),a).sum(-1)
    result/=len(mass)*(rows.sum()+2*grid.extra)
    if not np.isfinite(result).all() or (result[:,0]>result[:,1]+1e-14).any():
        raise ArithmeticError("envelope")
    return result


def interval(left,right,grid):
    """Allow any joint z shared by the two prompts. Their confidence bits may differ."""
    if left.shape!=right.shape or left.shape!=(2,2,len(grid.cells)):
        raise ValueError("layout")
    low=left[:,0]-right[:,1]
    high=left[:,1]-right[:,0]
    worst=np.minimum.reduceat(low,grid.begin,axis=1).sum(0)
    best=np.maximum.reduceat(high,grid.begin,axis=1).sum(0)
    return [float(worst.min()),float(best.max())]


def ranges(rows,records,comparisons,extra):
    """records[label] = (seed by root by signal sums, corresponding fee moments)."""
    grid=layout(extra)
    summaries={k:envelope(rows,m,f,grid) for k,(m,f) in records.items()}
    intervals={}
    for a,b in comparisons:
        if len(records[a][0])!=len(records[b][0]):
            raise ValueError("unpaired seeds")
        intervals[a+" minus "+b]=interval(summaries[a],summaries[b],grid)
    return {
        "missing_recordings":extra,
        "signal_allocations":len(grid.begin),
        "allocations_per_question":len(grid.cells),
        "paired_histograms":int(np.square(np.diff(np.r_[grid.begin,len(grid.cells)])).sum()),
        "outer_intervals":intervals,
    }
