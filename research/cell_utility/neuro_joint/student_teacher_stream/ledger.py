"""Local per-teacher sufficient statistics with independently simulated training consent."""
from collections import Counter, defaultdict
from dataclasses import dataclass
from fractions import Fraction as F

from prefix import encoded, root
from ..student_trigger import train as prior

r, check, SOURCES = prior.r, prior.check, prior.SOURCES
RULES = r.batch.RULES
WIDTH = len(RULES)*3


@dataclass(frozen=True)
class Update:
    slot: int
    source: str
    states: tuple

    def wire(self):
        # Presence of a state with a zero score is still relevant to fallback.
        items = [[key,[[j,str(v)] for j,v in enumerate(vals) if v]] for key,vals in self.states]
        return encoded([self.slot,self.source,items])


def local(slot,source,turns):
    """Only a single simulated device's successful episodes appear here."""
    sizes = Counter(t.task for t in turns)
    if not sizes:
        return None
    by_task = defaultdict(lambda: [0]*WIDTH)
    for t in turns:
        coarse, choices = r.batch.options(t.context.observed)
        fine = t.context.state(coarse)
        for j,name in enumerate(RULES):
            impact = r.errors(choices[name],t.target)
            for k,val in enumerate(impact):
                if val:
                    for state in (coarse,fine):
                        by_task[t.task,state][3*j+k] += val
        for state in (coarse,fine):
            by_task[t.task,state]
    data = defaultdict(lambda:[F(0)]*WIDTH)
    for (task,state),values in by_task.items():
        dest = data[state]
        divisor = sizes[task]*len(sizes)
        for j,v in enumerate(values):
            if v:
                dest[j] += F(v,divisor)
    return Update(slot,source,tuple((key,tuple(vals)) for key,vals in sorted(data.items())))


class Ledger:
    """No identity proof. Authorized slots and source assignments are simulation inputs."""
    def __init__(self,grants):
        self.allowed = set(grants)
        self.active = {}
        self.n = Counter()
        self.present = Counter()
        self.values = {}
        self.history = Counter()

    def apply(self,event,sign):
        source = event.source
        self.n[source] += sign
        check(self.n[source]>=0)
        for key,terms in event.states:
            tag = (source,key)
            self.present[tag] += sign
            check(self.present[tag]>=0)
            dest = self.values.setdefault(tag,[F(0)]*WIDTH)
            for j,term in enumerate(terms):
                if term:
                    dest[j] += sign*term
            if self.present[tag]==0:
                check(not any(dest))
                del self.present[tag],self.values[tag]

    def receive(self,event):
        key = event.slot,event.source
        if key not in self.allowed:
            self.history["rejected"] += 1
            return False
        if key in self.active:
            self.history["repeats" if self.active[key]==event else "conflict"] += 1
            return False
        check(event.source in SOURCES and event.states)
        check(len({k for k,_ in event.states})==len(event.states))
        check(all(len(v)==WIDTH and all(isinstance(x,F) for x in v) for _,v in event.states))
        self.active[key] = event
        self.apply(event,1)
        self.history["accepted"] += 1
        self.history["bytes"] += len(event.wire())
        return True

    def withdraw(self,keys):
        for key in keys:
            self.allowed.discard(key)
            if key in self.active:
                self.apply(self.active.pop(key),-1)
                self.history["withdrawn"] += 1

    def tables(self):
        result = {src:{} for src in SOURCES}
        for (src,key),values in self.values.items():
            scale = self.n[src]
            result[src][key] = {name:[v/scale for v in values[3*j:3*j+3]]
                                for j,name in enumerate(RULES)}
        return result


def reference(rows,owners):
    """A separate cold implementation using the published prior fitter."""
    if not rows:
        return {}
    return r.tally(rows,owners)


def cold_sum(per_owner,active):
    # Compose cold fits in a fresh pass, without using any running state.
    out = {}
    for name in SOURCES:
        uids = [i for i,k in sorted(active) if k==name]
        table = {}
        for uid in uids:
            for state,terms in per_owner[uid,name].items():
                bucket = table.setdefault(state,{r:[F(0)]*3 for r in RULES})
                for rule,values in terms.items():
                    for k,val in enumerate(values):
                        if val:
                            bucket[rule][k] += val
        for rows in table.values():
            for values in rows.values():
                for j in range(3):
                    values[j] /= len(uids)
        out[name] = table
    return out


def model(tables):
    return {mask:r.fit(tables,mask) for mask in range(1,8)}


def summary(models):
    return root({str(i):t for i,t in sorted(models.items())})
