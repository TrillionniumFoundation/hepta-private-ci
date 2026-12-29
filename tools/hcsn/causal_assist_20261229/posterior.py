"""Read-only V1 counts, V2 initialization and an ephemeral direct posterior per file."""
from hashlib import sha256
import json
from pathlib import Path

OPS = ('eq','ne','lt','ge','gt','le')
MODEL_ID = '6c704ab8cb9019466bad5332f7b8b5db4bca68e88650a19fc53c2de5a192ca09'
payload = Path(__file__).with_name('posterior.json').read_bytes()
if sha256(payload).hexdigest()!=MODEL_ID:
    raise ValueError('model identity mismatch')
MODEL = json.loads(payload)
Q = 1<<24
ZERO = (0,)*6


def norm(row):
    total = sum(row)
    return [value/total for value in row]


def keys(j,tail,short=False):
    items = tuple(y for _,y in tail) if short else tuple(tail)
    return [(j,items[-k:]) for k in range(1,min(3 if short else 4,len(items))+1)]


def update(d,indices,y):
    for k in indices:
        d.setdefault(k,[0]*6)[y] += 1


def source():
    freq = [[0]*6 for _ in range(32)]
    full,short = {},{}
    for file in MODEL['train']:
        tail = []
        for j,y in file:
            freq[j][y] += 1
            update(full,keys(j,tail),y)
            update(short,keys(j,tail,True),y)
            tail = (tail+[(j,y)])[-4:]
    smooth = [norm([n+12*p for n,p in zip(row,prior)]) for row,prior in zip(freq,MODEL['prior'])]
    return smooth,full,short


BASE, HISTORY, SHORT = source()


def extend(base,indices,table,donors=None):
    p = base
    for depth,key in enumerate(indices,1):
        local = table.get(key)
        donor = donors.get(key) if donors is not None else None
        if local is None and donor is None:
            continue
        counts = local or ZERO
        bonus = [4*c/(8+sum(donor)) for c in donor] if donor else ZERO
        escape = 1+.5*depth+sum(n!=0 for n in counts)
        p = norm([n+b+escape*v for n,b,v in zip(counts,bonus,p)])
    return p


class Posterior:
    """Only the Q24 ready component enters the two slow forecasts."""
    def __init__(self):
        self.state = [MODEL['selected'][:] for _ in range(32)]
        self.ready = [[22*Q//64]*6 for _ in range(32)]
        self.seen = [[0]*6 for _ in range(32)]
        self.history,self.short,self.local = {},{},{}
        self.tail = []
        self.recent = [[] for _ in range(32)]

    def experts(self,j):
        key = keys(j,self.tail)
        prior = MODEL['prior'][j]
        baseline = norm([n+2*p for n,p in zip(self.seen[j],prior)])
        fitted = norm([n+2*p for n,p in zip(self.seen[j],BASE[j])])
        slow = [max(0.,(64*(v/Q)-22)/6) for v in self.ready[j]]
        return (baseline,extend(baseline,key,self.history),
                norm([v+.05*p for v,p in zip(slow,prior)]),fitted,
                extend(fitted,key,self.history),extend(fitted,key,self.history,HISTORY),
                extend(fitted,keys(j,self.recent[j],True),self.local),
                extend(fitted,keys(j,self.tail,True),self.short,SHORT),
                norm([v/.08+2*p for v,p in zip(slow,BASE[j])]))

    def predict(self,j):
        experts = self.experts(j)
        return [sum(w*row[i] for w,row in zip(self.state[j],experts)) for i in range(6)]

    def observe(self,j,y):
        posterior = norm([w*row[y] for w,row in zip(self.state[j],self.experts(j))])
        share = MODEL['share']
        self.state[j] = [(1-share)*p+share*q for p,q in zip(posterior,MODEL['selected'])]
        self.ready[j] = [(a*da+Q//2)//Q+ra for a,da,ra in
                         zip(self.ready[j],MODEL['da'][y],MODEL['ra'][y])]
        self.seen[j][y] += 1
        update(self.history,keys(j,self.tail),y)
        update(self.short,keys(j,self.tail,True),y)
        update(self.local,keys(j,self.recent[j],True),y)
        self.tail = (self.tail+[(j,y)])[-4:]
        self.recent[j] = (self.recent[j]+[(j,y)])[-3:]
