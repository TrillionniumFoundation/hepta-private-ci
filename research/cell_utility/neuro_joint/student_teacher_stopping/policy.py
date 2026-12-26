"""Compute decisions from visible prefix counts and each receiver's own suffix."""
from collections import Counter
from dataclasses import dataclass

import numpy as np

from . import calibrate as c

l,x,check = c.l,c.x,c.check
prior = l.prior
q,k,m = prior.q,prior.k,prior.m
t = q.t
FLAT,DYNAMIC = FORMS = ("flat","dynamic")
ANCHOR,SOLO,PEER = CONDITIONAL = ("after_244","after_local","after_fast")
FIXED = tuple("first_"+str(rate) for rate in x.RATES)
METHODS = tuple(f"{form}_{label}" for form in FORMS for label in FIXED+CONDITIONAL)


@dataclass
class Plan:
    cuts: np.ndarray
    steps: np.ndarray
    price: np.ndarray
    tails: tuple


def interval(start):
    return x.source.interval(start,x.source.timestamp())


def summarize(a):
    return dict(bytes=a.nbytes,sha256=x.digest(a.tobytes()))


def every_limit():
    return np.asarray([(c.bound(q.c.unpack(code.to_bytes(2,"little")))*l.RISK)//1
                       for code in range(q.c.LIMIT)],dtype=np.uint64)


def coverage(tail,limits):
    num = len(tail)
    index = num-np.searchsorted(tail[::-1,1],limits,side="right")
    check((index>0).all() and (index<num).all())
    check((tail[index,1]<=limits).all() and (tail[index-1,1]>limits).all())
    return dict(prefixes=len(limits),below_unit=int((limits==0).sum()),
                ambiguous=int((tail[index-1,0]<=limits).sum()),
                max_width=int((tail[:,1]-tail[:,0]).max()),min_price=int(index.min()),max_price=int(index.max()),
                never=int((tail[index,1]==0).sum()),prices=summarize(index.astype("<i4")))


def prepare(dll):
    costs = {}
    start = x.source.timestamp()
    limits = every_limit()
    costs["prefixes"] = interval(start)
    data = {}
    tables = {}
    for form in FORMS:
        costs[form] = dict(shape=Counter(),risk=Counter(),audit=Counter())
        summaries = []
        cuts,steps,prices,tails = [],[],[],[]
        for rate in x.RATES:
            start = x.source.timestamp()
            score = l.steps(rate)
            line = c.shape(dll,rate) if form==DYNAMIC else np.zeros(l.PERIODS+1,dtype=np.int32)
            costs[form]["shape"].update(interval(start))
            start = x.source.timestamp()
            short,long = c.intervals(dll,rate,line)
            costs[form]["risk"].update(interval(start))
            start = x.source.timestamp()
            entry = c.choose(long)
            check(entry.price-int(line.max())>int(score.max())*m.B)
            summary = dict(rate=rate,steps=score.tolist(),full=entry.record(),
                           cutoff=line.tolist(),short=coverage(short,limits),
                           full_array=summarize(long),short_array=summarize(short))
            summaries.append(summary)
            cuts.append(line)
            steps.append(score)
            prices.append(entry.price)
            tails.append(short)
            costs[form]["audit"].update(interval(start))
        tables[form] = Plan(np.stack(cuts),np.stack(steps),np.asarray(prices,dtype=np.int32),tuple(tails))
        data[form] = summaries
    return tables,data,costs


def closest(value):
    check(type(value)==int and 0<=value<=k.SCALE)
    numerator = 256*(k.SCALE-value)
    return min(range(m.K),key=lambda i:abs(numerator-x.RATES[i]*k.SCALE))


def prefix(dll,known):
    check(known.shape==(m.P,m.B))
    # All histograms are serialized before peer estimation. Never take any later columns here.
    frames = [q.c.pack(tuple(map(int,np.bincount(row,minlength=5)))) for row in known]
    histograms = [q.c.unpack(word) for word in frames]
    limits = [c.bound(h) for h in histograms]
    matrix = k.array([q.p.prior.relative(h) for h in histograms])
    one,solo = k.known(matrix)
    relaxed = k.evaluate(dll,matrix,False)
    mixed,_ = k.average(one,relaxed,solo)
    estimates = {SOLO:k.means(solo[1]),PEER:k.means(mixed)}
    chosen = {ANCHOR:np.full(m.P,m.ANCHOR,dtype=np.int32)}
    for label,y in estimates.items():
        chosen[label] = np.asarray(list(map(closest,y)),dtype=np.int32)
    return limits,chosen,estimates


def decisions(plan,arms,prices,tape):
    n = tape.shape[1]
    check(n in (l.PERIODS,l.SHORT) and len(tape)==len(arms)==len(prices)==m.P)
    check((arms>=0).all() and (arms<m.K).all() and (prices>0).all())
    steps = plan.steps[arms[:,None],tape]
    score = steps.cumsum(axis=1,dtype=np.int64)
    # For every time j, comparison uses the sum through j and a fixed boundary.
    threshold = prices[:,None]-plan.cuts[arms,n:0:-1]
    stop = score>=threshold
    first = np.where(stop.any(axis=1),m.N-n+stop.argmax(axis=1),0)
    check((first<m.N).all())
    return first,stop


def apply(plan,limits,chosen,raw):
    result = {}
    for j,label in enumerate(FIXED+CONDITIONAL):
        if j<m.K:
            arms = np.full(m.P,j,dtype=np.int32)
            prices = plan.price[arms]
            tape = raw[:,:l.PERIODS]
            ambiguous = 0
        else:
            arms = chosen[label]
            choices = [c.choose(plan.tails[i],v) for i,v in zip(arms,limits,strict=True)]
            prices = np.asarray([v.price for v in choices],dtype=np.int32)
            ambiguous = sum(v.previous_lower<=v.cost*l.RISK for v in choices)
            tape = raw[:,m.B:l.PERIODS]
        first,over = decisions(plan,arms,prices,tape)
        result[label] = dict(first=first.tolist(),arms=arms.tolist(),price=prices.tolist(),
                             ambiguous=ambiguous,flags=x.digest(np.packbits(over).tobytes()))
    return result
