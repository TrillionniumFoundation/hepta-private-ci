"""Local posterior selection among seven frozen arms and the option not to switch."""
from collections import Counter
from dataclasses import dataclass

from . import curve as a

prev,p,x,k,l,c,check,np = a.prev,a.p,a.x,a.k,a.l,a.c,a.check,a.np
t,m,q = p.t,p.m,p.q
POP,SOLO,PEER = LEARNED = ("population_value","local_value","fast_value")
FIXED = tuple(f"after_{rate}" for rate in x.RATES)
STAY = -1
RADIUS = l.SHORT*max(map(abs,a.MARGINS))*(k.SCALE+2*a.COUNT*a.VALUES)


@dataclass
class Curves:
    policy: p.Plan
    words: tuple
    prices: tuple
    answers: tuple


def prepare(dll,fn,selection):
    clocks = {key:Counter() for key in ("calibration","expectation","compress")}
    start = x.source.timestamp()
    limits = p.every_limit()
    law = a.frequencies()
    clocks["prefixes"] = p.interval(start)
    lines,steps,words,prices,answers = [],[],[],[],[]
    summary = []
    for j,rate in enumerate(x.RATES):
        old = selection["methods"][p.DYNAMIC][j]
        check(rate==old["rate"])
        start = x.source.timestamp()
        line = np.asarray(old["cutoff"],dtype=np.int32)
        table,full = c.intervals(dll,rate,line)
        check(old["short_array"]==p.summarize(table) and old["full_array"]==p.summarize(full))
        original,distinct,index = a.remap(table,limits)
        check(p.summarize(original)==old["short"]["prices"] and (distinct[index]==original).all())
        clocks["calibration"].update(p.interval(start))
        start = x.source.timestamp()
        raw = a.curves(fn,rate,line[:l.SHORT+1],law)
        clocks["expectation"].update(p.interval(start))
        start = x.source.timestamp()
        values = a.shrink(raw,distinct)
        profile = l.steps(rate)
        work = 8*(raw.shape[1]+int(profile[0]-profile[-1]))
        summary.append(dict(rate=rate,reachable=len(distinct),raw=p.summarize(raw),restricted=p.summarize(values),
                            words=p.summarize(index),price=p.summarize(distinct),kernel_working_bytes=work))
        steps.append(profile)
        lines.append(line)
        words.append(index)
        prices.append(distinct)
        answers.append(values)
        del raw
        clocks["compress"].update(p.interval(start))
    plan = p.Plan(np.stack(lines),np.stack(steps),None,None)
    return Curves(plan,tuple(words),tuple(prices),tuple(answers)),summary,clocks


def rounded(probabilities):
    check(probabilities.shape==(m.P,a.COUNT) and (probabilities>=0).all())
    values = probabilities*k.SCALE
    whole = np.floor(values).astype(np.int64)
    for i,row in enumerate(whole):
        remain = k.SCALE-int(row.sum())
        check(0<=remain<=len(row))
        fractions = np.rint((values[i]-row)*(1<<24)).astype(np.int64)
        row[np.argsort(-fractions,kind="stable")[:remain]] += 1
    check((whole.sum(axis=1)==k.SCALE).all() and np.abs(whole-values).max()<k.F("1.000001"))
    return whole


def prefix(fn,known):
    check(known.shape==(m.P,m.B))
    frames = [q.c.pack(tuple(map(int,np.bincount(row,minlength=5)))) for row in known]
    hist = [q.c.unpack(v) for v in frames]
    words = np.asarray([int.from_bytes(v,"little") for v in frames],dtype=np.int32)
    ratios = k.array([q.p.prior.relative(row) for row in hist])
    one,solo = k.known(ratios)
    loose = k.evaluate(fn,ratios,False)
    fast,_ = k.average(one,loose,solo)
    population = np.broadcast_to(np.asarray(q.p.prior.BASE,dtype=k.F)/576,ratios.shape)
    estimates = {POP:population,SOLO:solo[1],PEER:fast}
    nearest = {name:[p.closest(v) for v in k.means(row)] for name,row in estimates.items()}
    return words,{key:rounded(row) for key,row in estimates.items()},nearest


def best(totals):
    check(len(totals)==m.K and all(type(v)==int for v in totals))
    options = [0]+totals
    index = max(range(len(options)),key=options.__getitem__)
    second = max(v for j,v in enumerate(options) if j!=index)
    return index-1,options[index],options[index]-second


def forecast(weights,answers,nearest):
    check(len(weights)==len(answers)==len(nearest)==m.P)
    totals,chosen,values,gaps,former = [],[],[],[],[]
    for prob,curves,close in zip(weights.tolist(),answers.tolist(),nearest,strict=True):
        weighted = [v*d for v,d in zip(prob,a.MARGINS,strict=True)]
        utility = [sum(scale*gain for scale,gain in zip(row,weighted,strict=True)) for row in curves]
        i,top,gap = best(utility)
        totals.append(utility)
        chosen.append(i)
        values.append(top)
        gaps.append(gap)
        former.append(utility[close])
    return dict(arms=chosen,value=values,gap=gaps,nearest=former,
                scores=x.digest(b"".join(v.to_bytes(16,"little",signed=True) for row in totals for v in row)))


def select(table,words,probability,nearest):
    # The returned choices are finalized before any suffix is passed to decide().
    check(words.shape==(m.P,) and (words>=0).all() and (words<q.c.LIMIT).all())
    lookup = [index[words] for index in table.words]
    answers = np.stack([t[i] for t,i in zip(table.answers,lookup,strict=True)],axis=1)
    prices = np.column_stack([t[i] for t,i in zip(table.prices,lookup,strict=True)])
    check(answers.shape==(m.P,m.K,a.COUNT) and prices.shape==(m.P,m.K))
    selected = {name:forecast(probability[name],answers,nearest[name]) for name in LEARNED}
    return prices,selected


def decide(plan,prices,tape):
    check(tape.shape==(m.P,l.SHORT) and prices.shape==(m.P,m.K))
    first = []
    flags = []
    for i in range(m.K):
        arms = np.full(m.P,i,dtype=np.int32)
        stops,above = p.decisions(plan,arms,prices[:,i],tape)
        first.append(stops)
        flags.append(above)
    return np.column_stack(first),np.stack(flags,axis=1)


def replay(table,fn,codes,previous):
    start = x.source.timestamp()
    words,probability,nearest = prefix(fn,codes[:,:m.B])
    clock = dict(prefix=p.interval(start))
    start = x.source.timestamp()
    prices,selected = select(table,words,probability,nearest)
    clock["selection"] = p.interval(start)
    start = x.source.timestamp()
    first,above = decide(table.policy,prices,codes[:,m.B:l.PERIODS])
    rows = np.arange(m.P)
    for key,comparison in ((SOLO,prev.SOLO),(PEER,prev.SHARE),(None,prev.ANCHOR)):
        which = nearest[key] if key else [m.ANCHOR]*m.P
        baseline = previous[comparison]
        check(baseline["arms"]==which and baseline["price"]==prices[rows,which].tolist())
        check(baseline["first"]==first[rows,which].tolist())
        check(baseline["flags"]==x.digest(np.packbits(above[rows,which]).tobytes()))
    records = {name:dict(first=first[:,j].tolist()) for j,name in enumerate(FIXED)}
    for key,record in selected.items():
        index = record["arms"]
        check(all(STAY<=i<m.K for i in index))
        record["first"] = [int(first[j,i]) if i!=STAY else 0 for j,i in enumerate(index)]
        record["weights"] = p.summarize(probability[key])
        records[key] = record
    clock["replay"] = p.interval(start)
    return dict(records=records,prices=p.summarize(prices),all=x.digest(np.packbits(above).tobytes())),clock
