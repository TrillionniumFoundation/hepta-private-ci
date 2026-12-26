"""Attainable first passage times and a lower certificate from boxes of positive counts."""
from math import comb

import numpy as np

from . import precision as p

N,check = p.N,p.check


def reach(positive,weights,goal,reverse):
    # Strict exceedance is exact at a certified resolution.
    passed = 0
    order = range(3,-1,-1) if reverse else range(4)
    for j in order:
        n,v = positive[j],weights[j]
        if n*v>goal:
            return passed+(goal//v)+1
        goal -= n*v
        passed += n
    return None


def feasible(hist,weights,threshold,first):
    positive = hist[:4]
    score = sum(a*b for a,b in zip(positive,weights[:4],strict=True))
    if not first:
        return score+hist[4]*weights[4]<=threshold
    if first>sum(hist) or first<=0:
        return False
    for k in range(hist[4]+1):
        goal = threshold-k*weights[4]
        if goal>=score:
            return False
        lo = k+reach(positive,weights,goal,False)
        if first<lo:
            return False
        if first<=k+reach(positive,weights,goal,True):
            return True
    return False


def box_points(slack,width):
    # Four bounded nonnegative remainders and one unbounded remainder, total <= slack.
    return sum((-1)**j*comb(4,j)*comb(slack-j*width+5,5)
               for j in range(5) if slack>=j*width)


def boxes(total_bins,width):
    # Compositions of total_bins in four parts, by three nondecreasing cuts.
    i,j = np.triu_indices(total_bins+1)
    q = total_bins-j+1
    k = np.repeat(j-np.cumsum(q)+q,q)+np.arange(int(q.sum()))
    left,mid = np.repeat(i,q),np.repeat(j,q)
    check(len(k)==comb(total_bins+3,3))
    return np.column_stack((left,mid-left,k-mid,total_bins-k))*width


def edge(rows,w,goal,reverse):
    index = np.arange(3,-1,-1) if reverse else np.arange(4)
    remaining = np.full(len(rows),goal,dtype=np.int64)
    result = np.zeros(len(rows),dtype=np.int64)
    for j in index:
        count = np.minimum(rows[:,j],np.maximum(remaining//w[j]+1,0))
        result += count
        remaining -= count*w[j]
    check((remaining<0).all())
    return result


def count_lower(weights,threshold,cap,width):
    check(0<width<=cap and threshold>=0 and weights[0]>=weights[1]>=weights[2]>=weights[3]>0>weights[4])
    check(max(weights[0],-weights[4])*cap+threshold<2**63)
    w = np.array(weights[:4],dtype=np.int64)
    neg = -weights[4]
    lower = noncross = all_hist = 0
    for t in range(cap//width+1):
        rows = boxes(t,width)
        free = cap-t*width
        all_hist += len(rows)*box_points(free,width)
        positive = rows@w
        # All h in this box, with at least k negatives, can still terminate without a crossing.
        # Use the largest possible positive score in the box, even if that corner exceeds cap.
        upper = positive+(width-1)*int(w.sum())
        need = np.maximum(0,(upper-threshold+neg-1)//neg)
        eligible,number = np.unique(need[need<=free],return_counts=True)
        for k,count in zip(eligible,number,strict=True):
            noncross += int(count)*box_points(free-int(k),width)
        last = np.zeros(len(rows),dtype=np.int64)
        stop = min(free,(int(positive.max())-threshold-1)//neg)
        for k in range(stop+1):
            goal = threshold+k*neg
            valid = positive>goal
            current = rows[valid]
            early = k+edge(current,w,goal,False)
            late = k+edge(current,w,goal,True)
            added = late-np.maximum(early-1,last[valid])
            check((added>=0).all())
            lower += int(added.sum())*box_points(free-k,width)
            last[valid] = late
    check(all_hist==comb(cap+5,5) and noncross<=all_hist)
    return dict(width=width,positive=lower,zero=noncross,at_least=lower+noncross,
                lower_bits=(lower+noncross-1).bit_length(),histograms=all_hist)
