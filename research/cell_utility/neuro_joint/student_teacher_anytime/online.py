"""Identity-free evidence from a completed public event, with optional terminal feedback."""
from dataclasses import dataclass
from fractions import Fraction as F

from ..student_teacher_passive import likelihood as one

obs,p,check = one.obs,one.p,one.check
s,d = obs.s,obs.d
PRE,POST = obs.MODES
Q0,Q1 = F(47,55),F(15,16)
BUDGET = 960
LOOKS = (128,512)
RATIOS = (F(0),F(1,16),F(1,8),F(1,4),F(1,2),F(1),None)
B,C = 0,len(RATIOS)-1


def factor(r):
    if r is None:
        return (1-Q1)/(1-Q0)
    return (Q1+(1-Q1)*r)/(Q0+(1-Q0)*r)


FACTORS = tuple(map(factor,RATIOS))


@dataclass(frozen=True)
class Frame:
    before:int
    moves:tuple
    choice:int
    success:int|None


def classify(frame,mode,observing,feedback):
    check(mode in (PRE,POST) and observing and (mode!=POST or feedback))
    check((mode==PRE and frame.success is None) or (mode==POST and frame.success in (0,1)))
    check(frame.before in (0,1))
    visited = []
    queried = None
    hit = False
    items = set()
    valid = 0
    for action,value in frame.moves:
        if action==s.z.READ:
            check(len(visited)<3 and len(value)==6 and all(v in (0,1) for v in value))
            check(value[0]==0 and value[1]+value[2]==1 and value[3]==value[4])
            if value[1]==frame.before:
                valid |= 1<<len(visited)
            hit |= bool(value[4] or value[5])
            visited.append(value)
        elif action==s.z.QUERY:
            check(queried is None and value in (0,1))
            queried = value
        else:
            check(action<s.z.QUERY and value in (0,1))
            i = s.z.position(action)
            check(i<len(visited) and i not in items)
            check(not value or visited[i][4:]==(1,1))
            items.add(i)
    reads = len(visited)
    remaining = 2-valid.bit_count()
    check(0<=remaining<=4-reads and 0<=frame.choice<1<<reads)
    eligible = frame.choice.bit_count()==1 and bool(frame.choice&valid)
    check(not frame.success or eligible)
    if queried==0:
        check(not hit)
        return B
    if queried==1 or hit:
        return C
    # With no cue the target must have been unread if color was requested.
    if frame.success:
        return B
    possible = 2-int(frame.success==0 and eligible)
    ratio = F(remaining,possible*2**reads)
    check(ratio in RATIOS)
    return RATIOS.index(ratio)


class Stream:
    def __init__(self,mode):
        self.mode = mode
        self.num = self.den = 1
        self.counts = [0,0,0]
        self.events = self.first = self.peak = 0
        self.active = True

    def observe(self,index,frame,observing,feedback):
        try:
            self.update(index,classify(frame,self.mode,observing,feedback))
        except Exception:
            self.active = False
            raise

    def update(self,index,code):
        if not (self.active and self.events+1==index<=LOOKS[-1] and type(code)==int and 0<=code<len(FACTORS)):
            self.active = False
            raise ArithmeticError("missing, unsupported or repeated event")
        self.events += 1
        self.counts[0 if code==B else 2 if code==C else 1] += 1
        multiplier = FACTORS[code]
        self.num *= multiplier.numerator
        self.den *= multiplier.denominator
        self.peak = max(self.peak,(self.num.bit_length()+7)//8+(self.den.bit_length()+7)//8)
        if not self.first and self.current():
            self.first = index

    def current(self):
        check(self.active)
        return self.num>=BUDGET*self.den

    def fixed_teacher(self):
        check(self.active and self.events in LOOKS)
        # Known-source comparator only, never called to change an anonymous decision.
        threshold = one.solve(self.events,self.mode,F(0)).cutoff
        weights = one.menu(self.mode,F(0))[2]
        def rank(row):
            a,b,c = row
            return weights[0]**a*weights[1]**b*weights[2]**c
        return rank(self.counts)>rank(threshold)
