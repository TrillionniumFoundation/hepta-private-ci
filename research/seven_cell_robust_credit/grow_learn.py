"""Learn how a station will refit on B. Generation uses no C observations."""
from collections import defaultdict
from datetime import date
from fractions import Fraction
from statistics import median_low

from deferred_check import wire
from grow_numeric import RULES,WIDTH,leaves
from hour_numeric import scoring
from scale_audit import check
from settle_split_check import digest

# Number, sum of prediction, sum of observed error, and three second moments.
ZERO = (0,)*6


def describe(requests,cut,kernel):
    # One batch per day. No current truth is passed to this function.
    by_hour = defaultdict(list)
    days = scoring(requests,[(28,0,16)],kernel)
    cached = dict(requests)
    out = []
    for day in days:
        t = date.fromisoformat(day[0][0][:10])
        j = t.toordinal()
        today = []
        for stamp,keys in day:
            h = int(stamp[11:])
            x,r = cached[stamp],keys[1]
            weekend = t.isoweekday()>5
            past = by_hour[h,weekend]
            hist = [v for k,v in past if 0<j-k<=28]
            m = len(hist)
            bits = [weekend,h>=12,h in (7,8,9,16,17,18),x>cut,m*x<sum(hist),r>keys[0],m<8,
                    bool(hist and max(hist)-min(hist)>x+20),r>20*4096,t.isoweekday() in (1,5)]
            state = sum(int(b)<<i for i,b in enumerate(bits))
            today.append((stamp,state,r))
            past.append((j,x))
        out.append(today)
    return out


def threshold(requests):
    check(requests)
    return median_low([x for _,x in requests if x>0] or [0])


def moments(days,errors):
    stats = defaultdict(lambda:[0]*6)
    for day in days:
        for stamp,state,r in day:
            y = errors[stamp]*4096
            a = stats[state]
            a[0] += 1
            a[1] += r
            a[2] += y
            a[3] += r*r
            a[4] += y*y
            a[5] += r*y
    return dict(stats)


def plus(x,y):
    return tuple(a+b for a,b in zip(x,y,strict=True))


def minus(x,y):
    return tuple(a-b for a,b in zip(x,y,strict=True))


def sumup(rows):
    v = ZERO
    for a in rows:
        v = plus(v,a)
    return v


def panel(requests,errors,kernel):
    check(len(requests)==len(errors) and set(errors)=={s for s,x in requests})
    dates = sorted({s[:10] for s,x in requests})
    check(len(dates)>=10)
    m = 6*len(dates)//10
    cut = threshold([(s,x) for s,x in requests if s[:10]<dates[m]])
    records = describe(requests,cut,kernel)
    tuning = (moments(records[:m],errors),moments(records[m:],errors))
    all_cut = threshold(requests)
    full = moments(describe(requests,all_cut,kernel),errors)
    check(sum(row[0] for row in full.values())==len(requests))
    return dict(train=tuning,cut=all_cut,full=full)


def costs(fit,test,mode):
    # Exact unrounded quadratic surrogate. Prediction is (a * r + b) / c.
    n,s,d = fit[:3]
    m,u,v,rr,yy,ry = test
    k,prior = RULES[mode]
    a,b,c = ((1,0,1),(n+prior,d-s,n+prior),(prior,d,n+prior))[k]
    numer = a*a*rr+m*b*b+c*c*yy+2*(a*b*u-a*c*ry-b*c*v)
    check(numer>=0)
    return Fraction(numer,c*c)


def batch(route,stats):
    code,modes = route
    groups = [ZERO for _ in modes]
    for state,record in stats.items():
        i = code[state]
        groups[i] = plus(groups[i],record)
    return groups


def predict(machine,route,weights,days):
    code,modes = route
    rows = []
    for day in days:
        predicted = []
        for stamp,state,base in day:
            i = code[state]
            key = machine.adjust(base,weights[i],modes[i])
            predicted.append((-key,stamp))
        rows.append(sorted(stamp for _,stamp in sorted(predicted)[:len(predicted)//4]))
    return sum(rows,[])


def proposals(program,route,sources):
    # One terminal split per proposal. Independent refits for the two sides.
    blocks = leaves(program)
    code,modes = route
    check(modes==[k for m,v,k in blocks] and sources)
    active = [(i,f) for i,(mask,_,_) in enumerate(blocks) for f in range(WIDTH) if not (mask>>f)&1]
    choice = {(i,f):[[Fraction(0)]*len(RULES) for _ in range(2)] for i,f in active}
    parent = [Fraction(0)]*len(blocks)
    for task in sources:
        pre,post = task["train"]
        left,right = batch(route,pre),batch(route,post)
        ref = max(1,costs(sumup(left),sumup(right),0))
        for slot,rule in enumerate(modes):
            parent[slot] += costs(left[slot],right[slot],rule)/ref
        # Sums within a region are enough for all proposed regularizers.
        for i,f in active:
            lo = [sumup(t for state,t in tab.items() if code[state]==i and (state>>f)&1==0)
                  for tab in (pre,post)]
            hi = [minus(left[i],lo[0]),minus(right[i],lo[1])]
            for side,records in enumerate((lo,hi)):
                for rule in range(len(RULES)):
                    choice[i,f][side][rule] += costs(*records,rule)/ref
    by_feature = {}
    evidence = []
    for (i,f),values in choice.items():
        a,b = [min(range(len(row)),key=row.__getitem__) for row in values]
        gain = parent[i]-values[0][a]-values[1][b]
        item = (-gain,i,f,a,b)
        evidence.append([str(gain),i,f,a,b])
        by_feature[f] = min(item,by_feature.get(f,item))
    ordered = sorted(by_feature.values())
    check(len(ordered)>=5)
    selected = [program+[[i,f,a,b]] for value,i,f,a,b in ordered[:5]]
    return selected,dict(decisions=len(choice),directions=len(ordered),digest=digest(wire(evidence)),
                         gain_ppb=[int(-v[0]*10**9/len(sources)) for v in ordered[:5]])


def synthesize(program,training,machine):
    base = machine.compile(program)
    others,steps = proposals(program,base,list(training.values()))
    output = []
    for index,p in enumerate([program]+others):
        route = base if index==0 else machine.compile(p)
        fits = {key:batch(route,t["full"]) for key,t in training.items()}
        summary = dict(program=p,code=digest(wire(route)),fits=digest(wire(fits)))
        output.append((route,fits,summary))
    frozen = dict(candidates=[x[-1] for x in output],search=steps,
                  sources={key:digest(wire(tab)) for key,tab in training.items()})
    return output,frozen
