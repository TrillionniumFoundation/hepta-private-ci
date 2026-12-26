"""Exact interval scheduler for one-episode omission. Only unresolved inputs remain addressable."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json
import sys

import numpy as np

import expert_prefix as e
from teachers import require


class Pending:
    def __init__(self,prior,steps,query):
        self.prior = list(map(int,prior))
        self.k = len(prior)
        self.steps = steps
        self.query = query
        self.live = list(range(self.k))
        self.clock = 0
        self.total = [0]*self.k
        self.missing = [0]*self.k
        self.groups = {}
        self.pending = {}
        self.leader = self.prior.index(max(self.prior))
        self.ticket = None
        self.calls = self.checks = 0
        self.reduce()

    def bounds(self,drop):
        inc,free = self.groups.get(drop,([0]*self.k,[0]*self.k))
        lower = [(self.prior[j]+self.total[j]-inc[j])*self.k-j for j in range(self.k)]
        upper = [s+(self.missing[j]-free[j])*self.k for j,s in enumerate(lower)]
        return lower,upper

    def reduce(self):
        # Every known lower score is available to defeat an optimistic challenger.
        remaining = self.k*(self.steps-self.clock)
        rivals = set()
        for drop in (None,*self.groups):
            lower,upper = self.bounds(drop)
            need = max(lower[j] for j in self.live)-remaining
            rivals.update(j for j in self.live if upper[j]>=need)
        self.live = sorted(rivals)
        active = sum(1<<j for j in self.live)
        self.pending = {t:row for t,row in self.pending.items() if row[3]&active}
        require(self.leader in rivals,"losing current leader")

    def begin(self,group,descriptor):
        require(self.ticket is None and self.clock<self.steps,"bad stage")
        require(type(group) is int and group>=0,"bad episode")
        result = self.query(descriptor,self.leader)
        self.calls += 1
        self.ticket = (group,descriptor,result)
        return self.leader,result

    def observe(self,truth):
        require(self.ticket is not None and type(truth) is int,"feedback stage")
        group,descriptor,answer = self.ticket
        self.ticket = None
        self.clock += 1
        hits,missing = self.groups.setdefault(group,([0]*self.k,[0]*self.k))
        if truth==answer:
            hits[self.leader] += 1
            self.total[self.leader] += 1
        mask = 0
        for j in self.live:
            if j!=self.leader:
                missing[j] += 1
                self.missing[j] += 1
                mask |= 1<<j
        if mask:
            self.pending[self.clock] = (group,descriptor,truth,mask)
        self.leader,_ = self.resolve(None,True)
        return self.leader

    def resolve(self,drop,mutate):
        require(self.ticket is None,"prediction not settled")
        lower,upper = self.bounds(drop)
        last = [0]*self.k
        cost = 0
        while len(self.live)>1:
            lead = max(self.live,key=lower.__getitem__)
            j = max((i for i in self.live if i!=lead),key=upper.__getitem__)
            if lower[lead]>=upper[j]:
                return lead,cost
            # The challenger must have at least one unknown result in this view.
            t = next(t for t,(g,x,y,m) in self.pending.items() if
                     t>last[j] and g!=drop and m&(1<<j))
            g,x,y,m = self.pending[t]
            value = int(self.query(x,j)==y)
            lower[j] += value*self.k
            upper[j] -= (1-value)*self.k
            last[j] = t
            cost += 1
            if mutate:
                self.calls += 1
                self.total[j] += value
                self.missing[j] -= 1
                self.groups[g][0][j] += value
                self.groups[g][1][j] -= 1
                rest = m^(1<<j)
                if rest:
                    self.pending[t] = g,x,y,rest
                else:
                    del self.pending[t]
            else:
                self.checks += 1
        return self.live[0],cost

    def summary(self):
        return (self.calls,self.clock,tuple(self.live),self.leader,tuple(self.total),
                tuple(self.missing),tuple(self.pending.items()),
                tuple((g,*a,*b) for g,(a,b) in self.groups.items()))


class Lower:
    """Separate necessary revealed-hit and revealed-miss counts for each opaque head."""
    def __init__(self,prior):
        self.prior = np.asarray(prior)
        self.n = len(prior)
        self.need = np.zeros((self.n,2),int)
        self.forced = np.zeros_like(self.need)

    def add(self,hit,arm):
        self.forced[arm,int(hit)] += 1

    def certify(self,n,full):
        w = int(full.argmax())
        priorities = (np.arange(self.n)<w).astype(int)
        others = np.arange(self.n)!=w
        if others.any():
            need = (full+priorities)[others].max()-self.prior[w]
            self.need[w,1] = max(self.need[w,1],need)
        counts = n+self.prior+priorities-full[w]
        self.need[others,0] = np.maximum(self.need[others,0],counts[others])
        return w

    def value(self):
        return int(np.maximum(self.need,self.forced).sum())


def combine(a,b):
    for k,v in b.items():
        if k.startswith("max_"):
            a[k] = max(a[k],v)
        else:
            a[k] += v


def one(rows,groups,heads,prior,table):
    states = [Pending(prior,e.H,lambda x,j:e.read_head(x,heads,j)) for _ in range(2)]
    oracle = Lower(prior)
    stats = Counter()
    digest = sha256()
    selected = []
    running = prior.copy()
    seen = {}
    lengths = Counter()
    seen_groups = []
    for i,(row,group) in enumerate(zip(rows,groups)):
        base = int(running.argmax())
        selected.append(base)
        started = [s.calls for s in states]
        for s in states:
            leader,answer = s.begin(group,row.x)
            require(leader==base and answer==table[i,base],"live proposal")
        hit = (table[i]==row.y).astype(int)
        oracle.add(hit[base],base)
        running += hit
        if group not in seen:
            seen[group] = np.zeros_like(prior)
            seen_groups.append(group)
        seen[group] += hit
        lengths[group] += 1
        expected = oracle.certify(i+1,running)
        for s in states:
            require(s.observe(int(row.y))==expected,"main")
            s.reduce()
        digest.update(bytes([base,int(table[i,base]),expected]))
        first,second = states
        snapshot = second.summary()
        for g in seen_groups:
            target = oracle.certify(i+1-lengths[g],running-seen[g])
            a,bill = first.resolve(g,True)
            b,wait = second.resolve(g,False)
            require(a==b==target,"deletion error")
            stats["omissions"] += 1
            stats["max_on_request"] = max(stats["max_on_request"],wait)
            stats["immediate"] += int(wait==0)
            stats["what_if"] += wait
            stats["eager_extra"] += bill
            digest.update(bytes([target]))
        require(second.summary()==snapshot,"side effects")
        for mode,s,before in zip(("eager","delayed"),states,started):
            s.reduce()
            z = len(s.pending)
            stats[mode+"_ticks"] += z
            stats["max_"+mode+"_pending"] = max(stats["max_"+mode+"_pending"],z)
            stats["max_"+mode+"_reads"] = max(stats["max_"+mode+"_reads"],s.calls-before)
            stats[mode+"_live"] += len(s.live)
    for mode,s in zip(("eager","delayed"),states):
        stats[mode+"_reads"] = s.calls
        stats[mode+"_end"] = len(s.pending)
    stats["floor"] = oracle.value()
    stats["n"] = len(rows)
    stats["full"] = len(rows)*len(prior)
    stats["hits"] = int(sum(row.y==table[i,j] for i,(row,j) in enumerate(zip(rows,selected))))
    require(states[1].checks==stats["what_if"],"counterfactual totals")
    require(stats["floor"]<=stats["eager_reads"]<=stats["full"],"lower bound")
    require(len(rows)<=stats["delayed_reads"]<=stats["full"],"query count")
    return stats,digest.digest(),selected


def trial(folder,study,target,ref):
    names,heads = e.basis(study,target)
    priors = e.initialize(study,target,heads)
    require(names==ref["heads"] and sha256(heads.astype("<i8").tobytes()).hexdigest()==ref["weights"],
            "fixed specialists")
    require(ref["priors"]==[v.tolist() for v in priors],"priors")
    rows = study.collect(target,2)
    ids = e.episodes(folder,study,target)
    table = e.evaluate_heads(rows,heads)
    total = Counter()
    digest = sha256()
    selected = []
    for role in (0,1):
        p = [k for k,row in enumerate(rows) if row.x[0]==role]
        for start in range(0,len(p),e.H):
            ix = p[start:start+e.H]
            stream = [rows[k] for k in ix]
            groups = [ids[row.sample] for row in stream]
            stats,signature,chosen = one(stream,groups,heads,priors[role],table[ix])
            combine(total,stats)
            digest.update(signature)
            selected.extend(chosen)
    require(np.bincount(selected,minlength=e.ALL).tolist()==ref["use"],"same aggregate choices")
    require(total["hits"]==ref["results"]["online"]["hits"] and
            total["omissions"]==ref["cost"]["erasures"],"frozen targets")
    total["early_prune"] = ref["cost"]["safe_calls"]
    return dict(domain=study.domain,target=target,signature=digest.hexdigest(),cost=dict(total))


def run(folder):
    original = json.loads(Path(e.__file__).with_name("expert_prefix.json").read_bytes())["folds"]
    reports = []
    total = Counter()
    for domain in e.t.prefix.DOMAINS:
        study = e.t.prepare(folder,domain)
        for target in e.t.NAMES:
            row = trial(folder,study,target,original[len(reports)])
            reports.append(row)
            combine(total,row["cost"])
            c = row["cost"]
            print(domain,target,c["floor"],c["eager_reads"],c["delayed_reads"],
                  c["max_on_request"],file=sys.stderr,flush=True)
    return dict(folds=reports,totals=dict(total),deployed=False)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,separators=(",",":")))
