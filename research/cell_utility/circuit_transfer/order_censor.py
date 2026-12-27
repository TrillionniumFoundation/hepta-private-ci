"""Causal handoff with selective feedback. Never expose a censored suffix to a learner."""
from collections import Counter
from functools import lru_cache
from pathlib import Path
from statistics import median
import json
import sys

import order_timeline as q

g,t,u,v,check = q.g,q.t,q.u,q.v,q.check
RULES = ("local","shared","past")
FEEDBACK = ("shadow","stop")
KINDS = ("repeat","others","unseen")
HERE = Path(__file__).resolve().parent


def select(rule,totals):
    if rule=="past":
        return max((0,1,2),key=lambda i:totals[i])
    return 1+RULES[:2].index(rule)


def action(model,cue,stream,history):
    # A generator is advanced only on refusal. There is no length, hit or task ID argument.
    prefix = ()
    for depth in range(5):
        seq,eligible = v.propose(model,cue,prefix)
        if eligible:
            k = (depth,len(seq))
            if history[k,0]>2*(history[k,1]+1):
                return depth,seq
        if depth<4:
            token = next(stream,None)
            if token is None:
                break
            prefix += (token,)
    return None


def score(y,choice):
    if choice is None:
        return [1,len(y),0,0,0,0,0,0]
    d,z = choice
    check(0<=d<=min(4,len(y)) and z)
    hit = int(y[d:]==z)
    return [1,len(y),1,hit,1-hit,hit*len(z),hit*len(z)-2*(1-hit),int(len(y)==d)]


def feasible(models,r,old,deltas):
    # Called only on a fully delivered teacher sequence. Recompute both candidate payoffs.
    rewards = [0]
    for k,fn in enumerate(models):
        panel = v.prepare(fn,r.cues,r.target,{})
        pick, = g.decide([panel],old[k],"length",1,g.test)
        rewards.append(g.stats(len(r.target),panel,pick)[6])
        g.update(deltas[k],panel,"length")
    return rewards


def factory(rows,split):
    train = [[r for r in rows if r.group in split[0] and r.owner!=h] for h in range(4)]
    held = [r for r in rows if r.group in split[2]]
    @lru_cache(maxsize=48)
    def model(owner,ids):
        # The tuple is a canonical set of completed demonstrations, not all arrived requests.
        return t.fit(train[owner]+[held[i] for i in ids])
    def pair(owner,ids):
        full = tuple(sorted(ids))
        own = tuple(i for i in full if held[i].owner==owner)
        return model(owner,own),model(owner,full)
    return held,pair


def play(held,pair,order,rule,feedback,debug=None):
    check(feedback in FEEDBACK and rule in RULES)
    ledger = [0,0,0]
    history = [Counter(),Counter()]
    visible = []
    # These two sets are external evaluation strata only.
    arrivals,personal = set(),set()
    table = {k:[0]*8 for k in KINDS}
    trace = []
    for number in order:
        choice = select(rule,ledger)
        deltas = [Counter(),Counter()]
        rewards = [0,0,0]
        complete = []
        batch = [i for i,r in enumerate(held) if r.number==number]
        pairs = {h:pair(h,visible) for h in sorted({held[i].owner for i in batch})}
        decisions = []
        for i in batch:
            r = held[i]
            fns = pairs[r.owner]
            chosen = action(fns[choice-1],r.cues,iter(r.target),history[choice-1]) if choice else None
            decisions.append((i,chosen))
            if chosen is None or feedback=="shadow":
                complete.append(i)
                delta = feasible(fns,r,history,deltas)
                check(delta[choice]==score(r.target,chosen)[6])
                g.add(rewards,delta)
        # Offline adjudication never changes the sufficient statistics above.
        net = takes = 0
        for i,taken in decisions:
            r = held[i]
            bucket = int(r.group not in arrivals)+int((r.owner,r.group) not in personal)
            values = score(r.target,taken)
            g.add(table[KINDS[bucket]],values)
            net += values[6]
            takes += values[2]
        for i in batch:
            arrivals.add(held[i].group)
            personal.add((held[i].owner,held[i].group))
        check(len(complete)==len(batch)-(takes if feedback=="stop" else 0))
        trace.append([choice,*ledger[1:],len(batch),len(complete),takes,net])
        visible.extend(complete)
        g.add(ledger,rewards)
        for now,inc in zip(history,deltas,strict=True):
            now.update(inc)
        if debug is not None:
            debug.append((choice,decisions,visible[:],ledger[:],[dict(d) for d in history]))
    table["all"] = list(map(sum,zip(*table.values(),strict=True)))
    return table,trace


def summary(data):
    out = {}
    for f in FEEDBACK:
        block = [z[f] for z in data.values()]
        for rule in RULES:
            got = [z[rule] for z in block]
            a = [z["all"][6] for z in got]
            l = [z["local"]["all"][6] for z in block]
            b = [z["shared"]["all"][6] for z in block]
            def bounds(vals):
                return [min(vals),median(vals),max(vals)]
            out[f+"/"+rule] = dict(value=bounds(a),takes=bounds([z["all"][2] for z in got]),
                    unseen=bounds([z["unseen"][6] for z in got]),
                    beats_local=sum(x>y for x,y in zip(a,l,strict=True)),
                    beats_shared=sum(x>y for x,y in zip(a,b,strict=True)),
                    passes=sum(z["all"][6]>max(0,n) and z["unseen"][6]>=0 and
                               all(d>=0 for d in z["domains"].values()) for z,n in zip(got,l,strict=True)))
    return out


def report(archive,tele):
    ref = json.loads((HERE/"order_timeline.json").read_bytes())["orders"]
    data = {}
    for domain,rows,split in u.recordset(archive,tele):
        held,pair = factory(rows,split)
        for order in q.ORDERS:
            name = "".join(map(str,order))
            trial = data.setdefault(name,{})
            for feedback in FEEDBACK:
                group = trial.setdefault(feedback,{})
                for rule in RULES:
                    t0,trace = play(held,pair,order,rule,feedback)
                    col = group.setdefault(rule,dict(domains={},available=0))
                    col["domains"][domain] = t0["all"][6]
                    col["available"] += sum(z[4] for z in trace)
                    for key,counts in t0.items():
                        g.add(col.setdefault(key,[0]*8),counts)
                    if rule=="past":
                        col.setdefault("decisions",{})[domain] = trace
                    elif feedback=="shadow":
                        check(ref[name][rule]["domains"][domain]==t0["all"])
    for name,trial in data.items():
        for feedback,block in trial.items():
            for rule,x in block.items():
                check(x["all"][:2]==[756,5201])
                check(x["available"]==756-(x["all"][2] if feedback=="stop" else 0))
                if rule!="past" and feedback=="shadow":
                    check(all(x[k]==ref[name][rule][k] for k in ("all",*KINDS)))
    return dict(orders=data,summary=summary(data),live=False)


if __name__=="__main__":
    print(u.tc.wire(report(*map(Path,sys.argv[1:]))),end="")
