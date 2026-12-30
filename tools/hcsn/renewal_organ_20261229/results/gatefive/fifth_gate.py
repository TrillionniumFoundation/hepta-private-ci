"""Fifth experiment. Exact finite-roster selective-write certificate.

Use only on fixed, pre-ranked proposals and an independent uniform subset of
768 distinct IDs drawn from the 1536-ID roster. Each error means the proposed
subject or program is wrong, counted once, including when both are wrong.
No data access, inference, randomness, write or service call is performed.
"""
from math import comb

SIZES = (768,384,192,192)
TOTAL = 1536
DRAW = 768
ALPHA_DEN = 80
RISK_DEN = 20


def _check(condition, reason):
    if not condition:
        raise ValueError(reason)


def _tail_count(N, n, e, t):
    """Number of n-subsets containing at most e of t erroneous IDs."""
    lo, hi = max(0,n+t-N), min(n,e,t)
    return sum(comb(t,k)*comb(N-t,n-k) for k in range(lo,hi+1))


def _bound(N,n,e,den=ALPHA_DEN):
    _check(all(type(q) is int for q in (N,n,e,den)) and 0 <= e <= n <= N
           and den >= 2, 'invalid finite-population counts')
    d = comb(N,n)
    u = N-n
    lo, hi = 0, u+1
    while lo+1 < hi:
        mid = (lo+hi)//2
        if den*_tail_count(N,n,e,e+mid) > d:
            lo = mid
        else:
            hi = mid
    keep = _tail_count(N,n,e,e+lo)
    reject = _tail_count(N,n,e,e+lo+1) if lo < u else None
    _check(den*keep > d and (reject is None or den*reject <= d),
           'failed endpoint verification')
    # All counts are exact decimal strings so large combinations survive JSON.
    return lo, dict(denominator=str(d), numerator_at_R=str(keep),
                    numerator_at_next=None if reject is None else str(reject))


def _ids(items, count, ordered):
    _check(not isinstance(items,(dict,str,bytes,bytearray)), 'ID sequence required')
    if ordered:
        _check(isinstance(items,(list,tuple,range)), 'ranked input must preserve order')
    seq = list(items)
    _check(len(seq) == count and all((type(k) is int and k >= 0) or
           (type(k) is str and k != '') for k in seq), 'invalid ID count or type')
    _check(len(set(seq)) == count and len({type(k) for k in seq}) == 1,
           'duplicate or mixed ID types')
    return seq


def certify_fifth(ordered_ids, calibration_ids, counts):
    """Return the four certificates and accepted IDs in their original order.

    ordered_ids: frozen ordered list/tuple/range, unique homogeneous nonnegative
        integer IDs or nonempty strings, length 1536. IDs need not be zero based.
    calibration_ids: the 768 unique IDs actually labelled, never rank positions
        unless the ordered_ids explicitly use those positions as IDs.
    counts: four (n,e) pairs or four dictionaries with just keys 'n' and 'e'.
        n must match the intersection of the calibration set and the group.
    Entire unlabelled portions of accepted cells must be used for this rate
    claim. No statistical claim is made conditional on a particular pass.
    """
    order = _ids(ordered_ids,TOTAL,True)
    cal = set(_ids(calibration_ids,DRAW,False))
    _check(cal <= set(order), 'unknown calibration ID')
    _check(isinstance(counts,(tuple,list)) and len(counts)==len(SIZES),
           'need four ordered count pairs')
    start = 0
    cells, accepted = [], []
    for j, (size,pair) in enumerate(zip(SIZES,counts)):
        stop = start+size
        if isinstance(pair,dict):
            _check(set(pair) == {'n','e'}, 'expected just n and e')
            n,e = pair['n'],pair['e']
        else:
            _check(isinstance(pair,(tuple,list)) and len(pair)==2, 'invalid count pair')
            n,e = pair
        _check(type(n) is int and type(e) is int and 0 <= e <= n <= size,
               'noninteger or impossible counts')
        unlabelled = [k for k in order[start:stop] if k not in cal]
        u = len(unlabelled)
        _check(n+u == size, 'calibration IDs disagree with cell counts')
        upper,witness = _bound(size,n,e)
        ok = u > 0 and RISK_DEN*upper <= u
        if ok:
            accepted.extend(unlabelled)
        cells.append(dict(cell=j,start=start,stop=stop,size=size,n=n,e=e,u=u,R=upper,
                          accept=ok,witness=witness))
        start = stop
    total = len(accepted)
    err = sum(c['R'] for c in cells if c['accept'])
    _check(start == TOTAL and sum(c['n'] for c in cells)==DRAW and
           len(set(accepted))==total and not set(accepted)&cal and RISK_DEN*err<=total,
           'inconsistent aggregate')
    return dict(protocol='fifth_frozen_1536_v1', family_alpha='1/20',
                cell_alpha='1/80', max_error_fraction='1/20',
                cells=cells, accepted_count=total, rejected_count=TOTAL-DRAW-total,
                accepted_error_upper=err, accepted_correct_lower=total-err,
                accepted_ids=accepted)
