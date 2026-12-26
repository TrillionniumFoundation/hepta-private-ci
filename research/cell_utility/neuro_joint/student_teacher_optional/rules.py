"""Human-specified read and information decisions made solely from the acquired state."""
from fractions import Fraction as F
from . import graph as z

NAMES = ("fixed","never","query","item","both","price")


def choose(s,cap,rule,price):
    z.check(rule in NAMES)
    if rule=="fixed":
        if s.j<cap and (not any(s.marks) or any(s.marks[s.j:])):
            return z.READ
        text = ("cancel" if s.before else "return")+(" also" if s.many else "")
        rows = tuple(z.p.g.host.Visible(*row[:6]) for row in s.rows)
        state = z.p.a.State(text,s.marks,rows)
        indices = z.p.a.fixed(state,"mention_first")
        return sum(1<<i for i in indices)
    if any(s.marks):
        required = sum(s.marks)
        if required>cap:
            return 0
        if s.j<required:
            return z.READ
        return (1<<required)-1
    compatible = tuple(i for i,row in enumerate(s.rows) if row[1]==s.before)
    more = s.j<cap and len(compatible)<2
    if not compatible:
        return z.READ if more else 0
    if s.many:
        if more:
            return z.READ
        return sum(1<<i for i in compatible if s.rows[i][4])
    if s.query==0:
        return 1<<compatible[0]
    cue = any(row[4] or row[5] for row in s.rows)
    if s.query<0 and not cue and more and (rule in ("query","both") or (rule=="price" and price<F(1,50))):
        return z.QUERY
    possible = []
    for i in compatible:
        _,_,_,_,name,color,joint = s.rows[i]
        if joint==1:
            return 1<<i
        if name and color and joint<0:
            possible.append(i)
    if possible:
        limit = F(1,4) if len(possible)>1 else F(1,20)
        if (more or len(possible)>1) and (rule in ("item","both") or (rule=="price" and price<limit)):
            return z.item(possible[0])
        return 1<<possible[0]
    if more:
        return z.READ
    best = max(compatible,key=lambda i:(s.rows[i][4],s.rows[i][5]))
    return 1<<best
