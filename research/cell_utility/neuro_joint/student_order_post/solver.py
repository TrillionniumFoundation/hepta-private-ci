"""Late stochastic actions and an exact envelope for deterministic questionnaires."""
from dataclasses import dataclass
from fractions import Fraction as F
from functools import cache
from itertools import product

from ..student_order_pooled import solver as old

m, check, f = old.m, old.check, old.prior.c.f
s = m.s
LIMIT = s.LIMIT
TOP = LIMIT/m.E
KINK = LIMIT/m.P
HALF = TOP/2
SCALE = 85
GRID = (TOP,TOP-KINK,HALF,KINK,F(0))


@dataclass(frozen=True)
class Row:
    numerator: int
    policy: s.Node
    default: s.Node
    rates: frozenset


def optimize(labels, cue, unique, cap):
    """Optimize the necessary per-leaf restrictions before checking global exposure."""
    prior = f.prior(cue)
    right, wrong = (20,0) if unique else (17,1)
    check(cap in GRID and m.P==F(17,20) and m.E==F(1,20))
    choices = sorted(set(labels))

    @cache
    def visit(depth, error):
        weights = tuple(n*17**(depth-e) for n,e in zip(prior,error,strict=True))
        amount = {a:20**(3-depth)*sum(w*(right*s.reward(a,y)-10*wrong*int(a in s.c.env.WRITES))
                                      for w,y in zip(weights,labels,strict=True))
                  for a in choices}
        base = max((a for a in choices if a not in s.c.env.WRITES),key=amount.get)
        best = Row(amount[base]*SCALE,s.Node(base),s.Node(base),frozenset())
        # Abstention is dominated by a non-writing label. At most one write is profitable.
        writes = [a for a in choices if a in s.c.env.WRITES and amount[a]>amount[base]]
        check(len(writes)<=1)
        if writes and cap:
            a, = writes
            direct = any(e==0 and y!=a for e,y in zip(error,labels,strict=True))
            rate = min(KINK,cap) if direct else cap
            share = rate*SCALE
            check(share.denominator==1)
            gain = share.numerator*(amount[a]-amount[base])
            best = Row(best.numerator+gain,s.Node(a),s.Node(base),frozenset([rate]))
        if depth<3:
            cost = SCALE*(right+wrong)*22*sum(weights)*20**(2-depth)
            for mask in s.c.MASKS:
                rows = []
                for u in range(2):
                    state = tuple(e+s.wrong(mask,u,i) for i,e in enumerate(error))
                    rows.append(visit(depth+1,state))
                value = sum(row.numerator for row in rows)-cost
                if value>best.numerator:
                    best = Row(value,s.question(mask,*(row.policy for row in rows)),
                               s.question(mask,*(row.default for row in rows)),
                               rows[0].rates | rows[1].rates)
        return best

    row = visit(0,(0,)*4)
    val = F(row.numerator,SCALE*20*10*20**3*sum(prior))
    return val,row


def same_questions(t,u):
    return t.mask==u.mask and all(same_questions(a,b) for a,b in zip(t.children,u.children,strict=True))


def exposure(t, labels, bank, generate):
    bounds = []
    for bits in f.event_vector(t,labels):
        w = tuple((bits>>k)&1 for k in range(27))
        lo,hi = m.b.private.exposure(w,3,bank,generate)
        check(lo==hi)
        bounds.append(hi)
    return bounds


def identifier(i,c,unique,cap):
    return f"{i},{c},{int(unique)},{cap}"


def quotes(labels, bank, generate):
    table = {}
    for i,c,unique,cap in product(range(3),m.CUES,(False,True),GRID):
        y = labels[i]
        val,row = optimize(y,c,unique,cap)
        record = dict(value=str(val),rates=sorted(map(str,row.rates)))
        # Every final witness happens to use either 0 or TOP, with a uniform rate at writing leaves.
        if cap in (0,TOP):
            t,u = row.policy,row.default
            check(same_questions(t,u) and not old.w.writing(u))
            check(row.rates<=frozenset([cap]) and bool(row.rates)==old.w.writing(t))
            x = cap if row.rates else F(0)
            def score(a):
                return m.opt.utility(a,y,f.prior(c)) if unique else f.exact_value(a,y,c)
            check(x*score(t)+(1-x)*score(u)==val)
            costs = exposure(t,y,bank,generate)
            good = [x*min(p,F(1) if unique else m.P) for p in costs[:4]]
            bad = [x*min(p,m.E) for p in costs[4:]]
            check(max(good+bad)<=LIMIT)
            record.update(policy=t.code(), default=u.code(), x=str(x),
                          right=list(map(str,good)), wrong=list(map(str,bad)))
        table[identifier(i,c,unique,cap)] = record
    return table


def contexts():
    for counts,cue in m.contexts():
        yield m.code(counts,cue),counts,cue
    for i,cue in product(range(3),m.CUES):
        yield f"{i},{cue}",tuple(int(i==k) for k in range(3)),cue


def bind(table,counts,cue):
    states = [i for i,n in enumerate(counts) for _ in range(n)]
    n = len(states)
    unique = n==1
    fixed = -F(4,50) if unique else -F(4,50)-(1+m.R)/10
    options = {}
    for i,largest in product(sorted(set(states)),(TOP,) if unique else (TOP,TOP-KINK,HALF)):
        lead = states.index(i)
        V = sum(F(table[identifier(k,cue,unique,largest if j==lead else TOP-largest)]["value"])
                for j,k in enumerate(states))/n
        options[i,largest] = V+fixed
    hi = max(options.values())
    leaders = [i for (i,x),v in options.items() if v==hi and x==TOP]
    check(leaders)
    risk = F(0)
    for i in leaders:
        terms = [table[identifier(k,cue,unique,TOP if j==states.index(i) else F(0))]
                 for j,k in enumerate(states)]
        active = terms[states.index(i)]
        if unique:
            risk = max(risk,*map(F,active["right"]))
        else:
            worst = max(F(t["right"][g])+F(u["wrong"][g]) for g in m.GOALS
                        for j,t in enumerate(terms) for k,u in enumerate(terms) if j!=k)
            risk = max(risk,worst)
        lo = sum(F(z["value"]) for z in terms)/n+fixed
        check(lo==hi)
    check(risk<=LIMIT)
    return dict(leaders=leaders,lower=str(hi),upper=str(hi),worst=str(risk),
                caps={f"{i},{x}":str(v) for (i,x),v in options.items()})


def route(data,states,cue,reverse=False):
    """The only tie-break is the first (or last) visible position in the optimal set."""
    unique = len(states)==1
    counts = tuple(states.count(i) for i in range(3))
    key = f"{states[0]},{cue}" if unique else m.code(counts,cue)
    tags = data["certificates"][key]["leaders"]
    positions = [j for j,i in enumerate(states) if i in tags]
    active = positions[-1] if reverse else positions[0]
    return [data["quotes"][identifier(i,cue,unique,TOP if j==active else F(0))]
            for j,i in enumerate(states)]
