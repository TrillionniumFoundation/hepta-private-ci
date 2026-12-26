"""Full path probabilities on public synthetic support, including unseen boundary outcomes."""
from collections import defaultdict
from fractions import Fraction as F
from functools import lru_cache
from itertools import product
from math import comb

import numpy as np

from . import online as a

check,d,s = a.check,a.d,a.s
o = a.obs.o
N = len(d.i.c.POLICIES)
SIZES = tuple(product((1,2,3),repeat=4))
MASS = 24*o.law.z.DEN**3
MODES = (a.PRE,a.POST)
PACK = 6


@lru_cache(maxsize=200000)
def choose(state,teacher):
    return d.i.c.choose(state,d.i.c.POLICIES[teacher])


def execute(world,teacher):
    device = s.Device(world,False)
    state = device.start()
    check(not state.many and not any(state.marks))
    moves = []
    for _ in range(8):
        action = choose(state,teacher)
        if action>=0:
            frame = a.Frame(state.before,tuple(moves),action,None)
            ok,label,bill = device.finish(action)
            check(label is None and bill==2*state.j+sum(state.bought))
            post = a.Frame(state.before,tuple(moves),action,ok)
            return (frame,post),(ok,state.j,*state.bought)
        value = device.call(action)
        moves.append((action,value))
        state = state.advance(action,value)
    raise ArithmeticError("teacher did not finish")


def weights(worlds):
    blind = np.array([o.law.z.DEN**3 if w.kind=="blind" else 0 for w in worlds],dtype=np.int64)
    color = np.array([[o.law.weights(w,sizes) if w.kind=="color" else 0 for sizes in SIZES]
                      for w in worlds],dtype=np.int64)
    check(blind.sum()==MASS and (color.sum(axis=0)==MASS).all())
    scale = np.array([[2**(sum(sizes[:j])-j) for sizes in SIZES] for j in range(4)],dtype=np.int64)
    return blind,color,scale


def classify(frames,mode,parent,probability):
    blind,color,scale = probability
    paths = defaultdict(list)
    for index,frame in enumerate(frames):
        paths[frame].append(index)
    codes = []
    unseen = shared = 0
    tags = np.empty(len(frames),dtype=np.uint8)
    for frame,indices in paths.items():
        code = a.classify(frame,mode,True,mode==a.POST)
        # An identical public trace obtained by a different *public-history* teacher
        # has the same set of compatible worlds.
        check(parent.setdefault(frame,tuple(indices))==tuple(indices))
        codes.append(code)
        tags[indices] = code
    lengths = np.array([len(x) for x in paths.values()])
    order = np.fromiter((v for row in paths.values() for v in row),dtype=np.intp)
    starts = np.cumsum(lengths)-lengths
    u = np.add.reduceat(blind[order],starts)
    v = np.add.reduceat(color[order],starts,axis=0)
    for row,(frame,code) in enumerate(zip(paths,codes,strict=True)):
        if code==a.C:
            check(u[row]==0)
            unseen += int(v[row,0]==0)
            continue
        reads = sum(op==s.z.READ for op,value in frame.moves)
        r = a.RATIOS[code]
        check(u[row]>0 and (v[row]*r.denominator*scale[reads]==u[row]*r.numerator).all())
        shared += int(r>0)
        # Independently check the direction of the LR at every nonzero boundary path.
        q0mass = a.Q0*int(u[row])+(1-a.Q0)*int(v[row,0])
        q1mass = a.Q1*int(u[row])+(1-a.Q1)*int(v[row,0])
        check(q0mass>0 and q1mass==a.FACTORS[code]*q0mass)
    masses = np.stack([color[tags==k].sum(axis=0) for k in range(len(a.FACTORS))])
    def expectation(values):
        return sum(f*int(x) for x,f in zip(values,a.FACTORS,strict=True))/MASS
    m = expectation([blind[tags==k].sum() for k in range(len(a.FACTORS))])
    alternatives = [expectation(row) for row in masses.T]
    high = max(alternatives)
    check(high==alternatives[0] and m>=high and a.Q0*m+(1-a.Q0)*high==1)
    check(len(paths)==len(codes))
    return tags,(len(paths),shared,unseen),m,high


def failures(moments):
    # All four contrasts are mathematical generators, not experiments with actual users.
    q = a.Q0
    early = a.FACTORS[a.B]
    neutral = a.FACTORS[-2]
    count = next(j for j in range(1,129) if early**j>=960)
    repeated = q*F(5,6)
    # An illustrative public interface outside the menu. A private gate emits a query
    # only on blind worlds. The other action immediately chooses an empty mask.
    hidden = q*early+(1-q)*neutral
    horizon = 128
    probability = sum(comb(horizon,k)*q**k*(1-q)**(horizon-k) for k in range(count,horizon+1))
    check(hidden>1 and probability>F(99,100))
    # A second private gate only selects from the frozen bank.
    best_blind = max(range(N),key=lambda t:moments[t][0])
    best_color = max(range(N),key=lambda t:moments[t][1])
    bad = q*moments[best_blind][0]+(1-q)*moments[best_color][1]
    check(bad>1)
    # Teacher zero. Reuse one coin across all otherwise ambiguous feedback events.
    # Each single observed path has the correct marginal law, not the conditional law.
    ambiguous = q/6+(1-q)/96
    coin = (q/12)/ambiguous
    other = q*F(5,6)*early+(1-q)*F(95,96)*a.FACTORS[a.C]
    on = other+ambiguous*early
    off = other+ambiguous*a.factor(F(1,8))
    check(on>1>off and coin*on+(1-coin)*off==1)
    return dict(replay=dict(repetitions=count,lower=str(repeated)),
                gate=dict(expectation=str(hidden),horizon=horizon,cross=a.p.decimal(probability)),
                bank=dict(blind=best_blind,color=best_color,expectation=str(bad)),
                feedback=dict(coin=str(coin),conditional_yes=str(on),conditional_no=str(off),marginal="1"))


def compile_table():
    reference = o.law.Population().lookup
    worlds = tuple(reference)
    probability = weights(worlds)
    memories = {mode:{} for mode in MODES}
    reports = {mode:[] for mode in MODES}
    moments = {mode:[] for mode in MODES}
    storage = np.empty((len(worlds),N,PACK),dtype=np.uint8)
    for teacher in range(N):
        before,after = [],[]
        for index,world in enumerate(worlds):
            (first,second),bill = execute(world,teacher)
            before.append(first)
            after.append(second)
            ok,reads,q,item = bill
            check(100*ok-2*reads-q-item==reference[world][teacher])
            storage[index,teacher,2:] = bill
        for j,(mode,frames) in enumerate(zip(MODES,(before,after),strict=True)):
            tags,summary,m,high = classify(frames,mode,memories[mode],probability)
            storage[:,teacher,j] = tags
            reports[mode].append(summary)
            moments[mode].append((m,high))
    result = {}
    for mode,rows in reports.items():
        total,shared,unseen = map(sum,zip(*rows,strict=True))
        result[mode] = dict(paths=total,shared=shared,zero_boundary=unseen,distinct=len(memories[mode]),
                            moments=[[str(x),str(y)] for x,y in moments[mode]])
    check(N==132 and len(worlds)==3024)
    report = dict(worlds=len(worlds),teachers=N,vertices=len(SIZES),modes=result,
                  violations=failures(moments[a.PRE]),factors=list(map(str,a.FACTORS)))
    menu = {world:tuple(bytes(row) for row in data) for world,data in zip(worlds,storage,strict=True)}
    return report,menu
