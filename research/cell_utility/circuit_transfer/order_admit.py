"""Causal per-request admission. Only public simulations, never execute a proposal."""
from collections import Counter,defaultdict
from dataclasses import dataclass
from fractions import Fraction as F
import json
from pathlib import Path
import sys

import order_neighbor as n

m,f,u,check = n.m,n.f,n.u,n.check
LIMIT = F(2,3)
METHODS = ("local","pool","vote","clean","strict","double","agree","empty","exact")
GROUPS = n.GROUPS


@dataclass(frozen=True)
class Bid:
    value: F
    labels: tuple

    def frequencies(self):
        return Counter(dict(self.labels))

    @property
    def mode(self):
        return u.most(self.frequencies())


def bid(q,items):
    answer,ids,a,b = m.retrieve(q,items)
    labels = Counter(items[j][1] for j in ids)
    row = Bid(F(a,b),tuple(sorted(labels.items())))
    check(answer==row.mode)
    return row


def policies(local,own,offers):
    # No teacher target, task ID, future observation or task frequency enters this function.
    ready = [r for r in offers if r.value>=LIMIT]
    top = max((r.value for r in ready),default=F(0))
    best = [r for r in ready if r.value==top]
    counts = sum((r.frequencies() for r in best),Counter())
    votes = Counter(r.mode for r in ready)
    pool = u.most(counts)
    vote = u.most(votes)
    stronger = top>own.value
    agree = vote and votes[vote]>=2
    stronger_vote = any(r.mode==vote and r.value>own.value for r in ready)
    picks = {
        "local":local,
        "pool":pool or local,
        "vote":vote or local,
        "clean":pool if stronger and len(counts)==1 else local,
        "strict":pool if stronger else local,
        "double":vote if agree and stronger_vote else local,
        "agree":vote if agree else local,
        "empty":pool if own.value<LIMIT and pool else local,
        "exact":pool if top==1 and own.value<1 and pool else local,
    }
    # Current local and best foreign votes partition the observable cases.
    key = (int(own.value>=LIMIT),int(own.value==1),len(ready),len(votes),
           len(best),min(2,len(counts)),int(top==1),int(stronger),int(bool(agree)),
           int(pool==local),int(vote==local),int(vote==pool))
    return picks,key,{local,*(p.mode for p in ready),pool or local}


def panel():
    return {k:[0]*5 for k in METHODS}


def fold(train,held,h):
    table = {g:panel() for g in GROUPS}
    choices = {g:defaultdict(Counter) for g in GROUPS}
    without = {j:Counter() for j in range(4) if j!=h}
    classes = {g:[0]*4 for g in GROUPS}
    encoded = []
    for tick in sorted({r.number for r in held if r.owner==h}):
        past = [r for r in held if r.number<tick]
        prior = [r for r in past if r.owner==h]
        bank = {k:[(r.words,r.target) for r in past if r.owner==k] for k in range(4)}
        known = {r.group for r in prior}
        all_seen = {r.group for r in past}
        path = f.make(f.fit(train+prior))
        for r in held:
            if r.owner!=h or r.number!=tick:
                continue
            seq,done = path(r.cues)[1]
            a = bid(r.words,bank[h])
            local = a.mode if a.value>=LIMIT else (seq if done else ())
            bids = {j:bid(r.words,bank[j]) for j in without}
            picks,k,space = policies(local,a,list(bids.values()))
            dropped = {j:policies(local,a,[v for l,v in bids.items() if l!=j])[0] for j in bids}
            # Use all previous sources only now, in the evaluator.
            y = r.target
            baseline = int(y==local)
            first = r.group not in known
            novel = r.group not in all_seen
            check(not novel or first)
            groups = ("all","first" if first else "repeat",*(("unseen",) if novel else ()))
            decisions = [
                sum(int(picks[z]==y)<<i for i,z in enumerate(METHODS)),
                sum(int(picks[z]!=local)<<i for i,z in enumerate(METHODS))]
            for j in dropped:
                decisions.append(sum(int(dropped[j][z]==y)<<i for i,z in enumerate(METHODS)))
                for name,proposed in dropped[j].items():
                    without[j][name] += int(proposed==y)
            encoded.append([tick,int(first)+int(novel),list(k),int(y in space),*decisions])
            for group in groups:
                v = classes[group]
                for j,b in enumerate((1,k[2],k[3],int(y in space))):
                    v[j] += b
                for name,proposal in picks.items():
                    hit = int(y==proposal)
                    choices[group][k][name] += hit
                    for j,val in enumerate((1,hit,int(proposal!=local),hit*(1-baseline),baseline*(1-hit))):
                        table[group][name][j] += val
    for g in GROUPS:
        classes[g].extend([len(choices[g]),sum(max(c.values()) for c in choices[g].values())])
    return dict(summary=table,info=classes,without={str(j):[v[k] for k in METHODS] for j,v in without.items()},
                events=encoded)


def combine(items):
    rows = list(items)
    total,info = {},{}
    for g in GROUPS:
        score = {k:u.tc.reduce_rows(x["summary"][g][k] for x in rows) for k in METHODS}
        total[g] = score
        info[g] = u.tc.reduce_rows(x["info"][g] for x in rows)
        for k,(size,hit,changes,win,loss) in score.items():
            check(size==info[g][0] and win+loss<=changes<=size)
            check(hit==score["local"][1]+win-loss and hit<=info[g][5]<=info[g][3]<=size)
    for k in METHODS:
        check(total["all"][k]==u.tc.reduce_rows(total[g][k] for g in ("first","repeat")))
    worst = {k:sum(min([x["summary"]["all"][k][1],*[v[i] for v in x["without"].values()]])
                   for x in rows) for i,k in enumerate(METHODS)}
    return dict(summary=total,info=info,worst=worst)


def report(archive,tele):
    reference = json.loads((u.HERE/"order_neighbor.json").read_bytes())["folds"]
    folds,events = {},{}
    for domain,rows,split in u.recordset(archive,tele):
        held = [r for r in rows if r.group in split[2]]
        for h,name in enumerate(u.NAMES):
            train = [r for r in rows if r.owner!=h and r.group in split[0]]
            label = domain+"/"+name
            v = fold(train,held,h)
            for g in GROUPS:
                for k in ("local","pool","vote"):
                    old = reference[label]["summary"][g][k]
                    check(v["summary"][g][k]==old[:2]+old[3:6])
            events[label] = v.pop("events")
            folds[label] = v
    return dict(folds=folds,totals=combine(folds.values()),live=False),dict(events=events,methods=list(METHODS))


if __name__=="__main__":
    a,b = report(*map(Path,sys.argv[1:3]))
    print(u.tc.wire(b if sys.argv[3:]==["events"] else a),end="")
