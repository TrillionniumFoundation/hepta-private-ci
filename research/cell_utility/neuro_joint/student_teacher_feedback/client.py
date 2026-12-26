"""Learner knows the two-candidate constraint and costs. No population weights or seed here."""
from collections import Counter
from dataclasses import dataclass
from fractions import Fraction as F
from functools import lru_cache
from itertools import product

from ..student_teacher_optional import rules

z,check = rules.z,rules.z.check
FEE = F(1,100)
CAP = 3
Q_CODES = ("ask","go","stop")
I_CODES = ("check","stop","defer")
FAMILY = tuple((q1,q2,i1,i2,tie) for q1,q2 in product(Q_CODES,repeat=2)
               for i1,i2 in product(I_CODES,repeat=2)
               for tie in ((True,False) if "defer" in (i1,i2) else (True,)))
CONTROL = rules.NAMES
POLICIES = FAMILY+CONTROL


def choose(s,code):
    if isinstance(code,str):
        return rules.choose(s,CAP,code,FEE)
    if s.many or any(s.marks):
        return rules.choose(s,CAP,"never",FEE)
    valid = tuple(i for i,row in enumerate(s.rows) if row[1]==s.before)
    more = s.j<CAP and len(valid)<2
    if not valid:
        return z.READ if more else 0
    if s.query==0:
        return 1<<valid[0]
    if more and s.query<0 and not any(row[4] or row[5] for row in s.rows):
        mode = code[s.j-1]
        return z.QUERY if mode=="ask" else z.READ if mode=="go" else 1<<valid[0]
    dual = []
    for i in valid:
        row = s.rows[i]
        if row[-1]==1:
            return 1<<i
        if row[-1]<0 and row[4] and row[5]:
            dual.append(i)
    if not dual:
        if more:
            return z.READ
        return 1<<max(valid,key=lambda i:(s.rows[i][4],s.rows[i][5]))
    if more:
        if dual[0]<s.j-1:
            return z.READ
        mode = code[s.j+1]
        return z.item(dual[0]) if mode=="check" else z.READ if mode=="defer" else 1<<dual[0]
    if len(dual)>1 and code[-1]:
        return z.item(dual[0])
    return 1<<dual[0]


@dataclass(frozen=True)
class Tape:
    query:int
    rows:tuple


def infer(candidates,chosen,success):
    check(len(candidates)==2 and chosen in candidates and success in (0,1))
    return 1<<(chosen if success else next(i for i in candidates if i!=chosen))


def probe(api,full):
    start = api.start()
    check(not any(start.marks) and not start.many and start.j==0 and start.query<0)
    actual = tuple(api.call(z.READ) for _ in range(CAP))
    query = api.call(z.QUERY) if full or not any(row[4] or row[5] for row in actual) else 1
    payload = []
    for i,row in enumerate(actual):
        eligible = int(row[1]==start.before)
        if full or (eligible and row[4] and row[5]):
            match = api.call(z.item(i))
        else:
            # An incompatible order with two hits is deliberately left unknown.
            match = -1 if row[4] and row[5] else 0
        payload.append((0,eligible,1-eligible,*row[3:],match))
    observed = tuple(i for i,row in enumerate(payload) if row[1])
    check(1<=len(observed)<=2)
    candidates = observed if len(observed)==2 else (*observed,3)
    chosen = observed[0]
    ok,label,bill = api.finish(1<<chosen)
    if full:
        check(label is not None)
        target = label
    else:
        check(label is None)
        target = infer(candidates,chosen,ok)
    return Tape(query,tuple(payload)),target,ok,bill


def replay(tape,target,code):
    state = z.State(1,0,(False,)*4)
    for _ in range(8):
        action = choose(state,code)
        if action>=0:
            check(action<1<<state.j)
            return 100*int(action==target)-2*state.j-sum(state.bought)
        check(action in state.available(CAP,"both"))
        if action==z.READ:
            result = tape.rows[state.j][:6]
        elif action==z.QUERY:
            result = tape.query
        else:
            row = tape.rows[z.position(action)]
            check(row[1] and row[4] and row[5] and row[-1]>=0)
            result = row[-1]
        state = state.advance(action,result)
    raise AssertionError("overspending")


@lru_cache(maxsize=8192)
def rewards(tape,target):
    return tuple(replay(tape,target,code) for code in POLICIES)


class Learner:
    def __init__(self):
        self.scores = [0]*len(POLICIES)
        self.stats = Counter()

    def feedback(self,result):
        tape,target,ok,bill = result
        outcomes = rewards(tape,target)
        self.scores = [x+y for x,y in zip(self.scores,outcomes,strict=True)]
        self.stats.update(n=1,correct=ok,reads=CAP,bits=bill-2*CAP,points=100*ok-bill)
        return outcomes

    def leaders(self):
        family = max(range(len(FAMILY)),key=self.scores.__getitem__)
        control = max(range(len(FAMILY),len(POLICIES)),key=self.scores.__getitem__)
        return family,control
