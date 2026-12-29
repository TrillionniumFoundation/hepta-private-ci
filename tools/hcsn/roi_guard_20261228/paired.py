"""Discrete pathwise risk under the trial's shared potential outcomes."""
import numpy as np

from .model import need,select,update
from .tree import U,cost_index,draw


def joint(pa,pb,same):
    """Outcome columns are (0,0), (0,1), (1,0), (1,1). Denominator 10,000."""
    both = np.where(same,100*pa,pa*pb)
    wa,wb = 100*pa,100*pb
    return np.column_stack([10000-wa-wb+both,wb-both,wa-both,both])


def coupled(states,means,fees,allowed,h,i,t,a,b):
    """On each tick both policies see the same binary draw iff they query the same lane."""
    need(type(h) is int and 1<=h<=8 and len(i)>0,"paired window")
    need(np.all(t+h<=fees.shape[1]),"short schedule")
    rates = np.rint(100*means).astype(np.int64)
    need(np.array_equal(rates/100,means) and np.all((rates>=0)&(rates<=100)),"rates")
    prices = cost_index(fees)
    origins = np.arange(len(i))
    mass = np.ones(len(i),dtype=object)
    gain = np.zeros(len(i),dtype=np.int64)
    cost = gain.copy()
    sa = sb = states[i,t]
    for k in range(h):
        w,r = i[origins],t[origins]+k
        if k:
            a = select(qa,fees[w,r],allowed[w,r])
            b = select(qb,fees[w,r],allowed[w,r])
        pa,pb = draw(rates[w,r],a),draw(rates[w,r],b)
        table = joint(pa,pb,a==b)
        need(np.all(table>=0) and np.all(table.sum(axis=1)==10000),"coupling")
        parent,leaf = np.nonzero(table)
        mass = mass[parent]*table[parent,leaf].astype(object)
        origins = origins[parent]
        costs = draw(prices[w,r],a)-draw(prices[w,r],b)
        cost = (cost+costs)[parent]
        ya,yb = leaf//2,leaf%2
        gain = gain[parent]+U*(ya-yb)
        if k+1<h:
            sa,qa = update(sa[parent],a[parent],ya)
            sb,qb = update(sb[parent],b[parent],yb)
    denominator = 10000**h
    def sum_per_pair(v):
        prefix = np.flatnonzero(np.r_[True,origins[1:]!=origins[:-1]])
        need(np.array_equal(origins[prefix],np.arange(len(i))),"missing pair")
        return np.add.reduceat(v,prefix)
    need(np.all(sum_per_pair(mass)==denominator),"lost mass")
    net = gain-cost
    stressed = gain-2*cost
    expectation = [sum_per_pair(mass*v.astype(object)) for v in (net,stressed)]
    losses = [sum_per_pair(mass*(v<0)) for v in (net,stressed,np.minimum(net,stressed))]
    return denominator,expectation,losses


def risk(states,means,fees,allowed,h,i,t,a,b,nominal,stressed,selected):
    """Average risks over eligible prefixes. Counterfactuals use one common outcome table."""
    parts = []
    for start in range(0,len(i),6):
        s = slice(start,start+6)
        den,exp,loss = coupled(states,means,fees,allowed,h,i[s],t[s],a[s],b[s])
        for actual,expected in zip(exp,(nominal[s],stressed[s]),strict=True):
            np.testing.assert_array_equal(actual,expected*100**h)
        parts.append(np.stack(loss))
    probabilities = np.concatenate(parts,axis=1)
    def describe(v):
        return dict(opportunities=len(v),with_downside=int((v>0).sum()),
                    probability_above_half=int((2*v>den).sum()),
                    mean_probability=float(sum(v)/(den*len(v))),worst_probability=float(max(v)/den))
    return {key:describe(values[selected]) for key,values in zip(
            ("nominal","double_fee","either_endpoint"),probabilities,strict=True)}
