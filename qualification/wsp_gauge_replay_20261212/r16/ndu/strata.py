"""Preserve the original decision stream while splitting newly sealed clocks."""
from circuit import *
CUT=int(np.datetime64('2026-12-01','D').astype(int))
def strata(x):
    assert x.fresh.shape==(x.hr,)
    allh=np.ones(x.hr,bool)
    yield 'all',allh
    for s,j in [('fresh',x.fresh),('prior',~x.fresh)]:
        yield s,j
    if x.key=='F':
        for s,m in [('before_december',x.h<CUT),('from_december',x.h>=CUT)]:
            yield s,m
            yield s+'_fresh',m&x.fresh
            yield s+'_prior',m&~x.fresh
def description(x):
    return {n:dict(hours=m.sum(),dates=len(np.unique(x.h[m])),observed=m[x.ix//4].sum())for n,m in strata(x)}
