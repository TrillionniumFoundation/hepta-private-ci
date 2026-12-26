from collections import Counter
from fractions import Fraction
from ..direct_flight.simulator import check

METHODS = ("ring","rolling","learn","rotate")
LABELS = ("private","all")+tuple(f"{m}{k}" for k in (1,2,4) for m in METHODS)


def ring(owner,day):
    return sorted((i for i in range(1,8) if i!=owner),key=lambda j:(j-owner-1-day)%8)


class History:
    def __init__(self,label):
        check(label in LABELS,"known choice")
        self.rule,self.k = ((label,0 if label=="private" else 7)
                            if label in ("all","private") else (label[:-1],int(label[-1])))
        self.attempts = Counter()
        self.answers = Counter()
        self.date = 0
        self.current = {}
        self.success = set()
        self.changed = 0
        self.issued = 0
        self.traffic = []

    def score(self,owner,i):
        return Fraction(1+self.answers[owner,i],2+self.attempts[owner,i])

    def recipients(self,owner,slot):
        default = ring(owner,self.date)
        fixed = ring(owner,0)
        if self.rule=="ring":
            order = fixed
        elif self.rule in ("learn","rotate"):
            witness = dict(zip(fixed,fixed[1:]+fixed[:1],strict=True))
            def priority(i):
                return -self.score(owner,witness[i] if self.rule=="rotate" else i)
            order = sorted(default,key=priority)
        else:
            order = default
        chosen = order[:self.k]
        self.changed += len(set(chosen)-set(default[:self.k]))
        self.issued += 1
        for i in chosen:
            check((slot,i) not in self.current,"one question")
            self.current[slot,i] = owner
        return chosen

    def received(self,k,i,owner):
        check(self.current.get((k,i))==owner,"only active arcs")
        self.success.add((k,i))

    def close(self):
        trials = Counter((v,i) for (k,i),v in self.current.items())
        observations = Counter((self.current[k,i],i) for k,i in self.success)
        check(observations<=trials,"unique response")
        self.traffic.append([self.issued,len(self.current),len(self.success),len(trials),
                             len(observations),self.changed])
        self.attempts.update(trials)
        self.answers.update(observations)
        self.current.clear()
        self.success.clear()
        self.issued = self.changed = 0
        self.date += 1

    def summary(self):
        check(self.date==12 and not self.current and self.answers<=self.attempts,"all dates")
        overall = list(map(sum,zip(*self.traffic,strict=True)))
        return overall+[len(self.attempts),len(self.answers),
                        max(self.attempts.values(),default=0),
                        sum(c*c for c in self.attempts.values())]
