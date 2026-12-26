"""Retain behavior of the fixed ten actions, without retaining their position sets."""
from collections import Counter,defaultdict
from dataclasses import dataclass
from fractions import Fraction as F
from itertools import combinations

from stream_owner import require
from ..student_teacher_publish import codec
from ..student_teacher_withdraw import cell as m

r,c,l,s = m.r,m.c,m.l,m.s
N = len(m.RULES)
PAIRS = tuple(combinations(range(N),2))
PAIR_INDEX = {p:i for i,p in enumerate(PAIRS)}


@dataclass(frozen=True,slots=True)
class Fact:
    task:int
    state:int
    target_class:int
    net:tuple
    size:tuple
    exact:int
    relation:int

    def contains(self,left,right):
        if left==right:
            return True
        pair = (left,right) if left<right else (right,left)
        shift = 2*PAIR_INDEX[pair]+int(left>right)
        return bool(self.relation & (1<<shift))

    def hit(self,i):
        return int(self.target_class!=0 and bool(self.exact & (1<<i)))


def encode(row):
    coarse,choices = r.batch.options(row.context.observed)
    key = codec.INDEX[row.context.state(coarse)]
    sets = tuple(choices[name] for name in m.RULES)
    scores = tuple(r.errors(choice,row.target) for choice in sets)
    exact = sum(v[1]<<i for i,v in enumerate(scores))
    order = 0
    for j,(a,b) in enumerate(PAIRS):
        order |= (int(sets[a]>=sets[b])+2*int(sets[b]>=sets[a]))<<(2*j)
    return Fact(row.task,key,min(2,len(row.target)),tuple(v[0] for v in scores),
                tuple(-v[2] for v in scores),exact,order)


def packet(slot,name,trials):
    counts = Counter(row.task for trial in trials for row in trial)
    data = defaultdict(lambda:[F(0)]*l.WIDTH)
    for trial in trials:
        for row in trial:
            key = codec.KEYS[row.state]
            weight = F(1,len(counts)*counts[row.task])
            for state in (key,key.split(".")[0]):
                values = data[state]
                for j in range(N):
                    for k,v in enumerate((row.net[j],(row.exact>>j)&1,-row.size[j])):
                        if v:
                            values[3*j+k] += weight*v
    return l.Update(slot,name,tuple((k,tuple(v)) for k,v in sorted(data.items())))


def summarize(local,request):
    programs = {codec.INDEX[k]:v+(0,) for k,v in request}
    groups = defaultdict(lambda:[F(0)]*4)
    for trials in local.values():
        sizes = Counter(row.task for trial in trials for row in trial)
        for trial in trials:
            different = parallel = False
            advantage = [0]*5
            for j,row in enumerate(trial):
                rules = programs[row.state]
                scores = [row.net[a] for a in rules]
                pool = rules[c.POOL]
                if j>=2:
                    for i in c.ALTS:
                        candidate = rules[i]
                        larger = row.contains(candidate,pool)
                        smaller = row.contains(pool,candidate)
                        if larger and smaller:
                            continue
                        kind = "less" if smaller else "more" if larger else "different"
                        sign = int(advantage[i]>0)-int(advantage[i]<0)
                        key = f"{i},{kind},{int(different)},{int(parallel)},{sign}"
                        gain = scores[i]-scores[c.POOL]
                        hits = row.hit(candidate)-row.hit(pool)
                        den = 3*len(sizes)*sizes[row.task]
                        for k,v in enumerate((1,gain,hits-gain,hits)):
                            groups[key][k] += F(v,den)
                different |= min(scores[:4])!=max(scores[:4])
                parallel |= row.target_class==2
                for i,value in enumerate(scores):
                    advantage[i] += value-scores[c.POOL]
    return {k:tuple(v) for k,v in sorted(groups.items())}


class Device(m.Device):
    """Retain only a Fact per successful turn under its own host-simulated grant."""
    def grant(self,*,statistics=False,positions=False,aggregate=False,calibrate=False):
        require(statistics is True,"behavioral retention approval")
        return super().grant(positions=positions,retain=statistics,aggregate=aggregate,calibrate=calibrate)

    def record(self,ticket,source,task,trial,make_frames,terminal,*,approved=False):
        count = super().record(ticket,source,task,trial,make_frames,terminal,approved=approved)
        if count:
            original = self.local[source].pop()
            try:
                self.local[source].append(tuple(encode(row) for row in original))
            except BaseException:
                self.revoke(ticket)
                raise
        return count

    def seal(self,ticket):
        self.valid(ticket,"collect")
        require(not self.busy and self.local,"empty or active")
        result = tuple(packet(self.slot,name,trials) for name,trials in sorted(self.local.items()))
        self.state = "sealed"
        return result

    def answer(self,ticket,request):
        self.valid(ticket,"sealed")
        require(type(request) is tuple and all(type(k) is str and k in codec.INDEX and
                type(v) is tuple and len(v)==len(m.MASKS) and all(s.number(i,N) for i in v)
                for k,v in request),"projection")
        return summarize(self.local,request)
