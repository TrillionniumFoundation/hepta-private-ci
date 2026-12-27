"""No target label enters any fitted head or live decision."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys
from types import SimpleNamespace

from prefix import encoded,root
from . import train

check,h,HERE = train.check,train.h,train.HERE
RULES = ("pure","base","H","rate")


def coarse(heads,key):
    smooth,rate = 0,0
    for j,(total,family,broad,fine) in enumerate(heads):
        p,d = total[0]+1,total[1]+3
        for table,k in ((family,key//288),(broad,key//48),(fine,key)):
            pair = table.get(k)
            if pair:
                y,n = pair
                p,d = p*3+d*y,(3+n)*d
        if 5*p>=d:
            smooth |= 1<<j
        if key in fine and 5*fine[key][0]>=fine[key][1]:
            rate |= 1<<j
    return smooth,rate


def policies(keys,layers,scores):
    smooth,rate = scores
    active = 0
    first = None
    for key,(present,refuse) in zip(keys,layers,strict=True):
        active |= present.get(key,0)
        active &= ~refuse.get(key,0)
        if first is None:
            first = active
    return (active,smooth,first,rate,keys[0]//288==2)


class Device:
    def __init__(self,frozen):
        self.layers,self.heads,_ = frozen
        self.count = 0
        self.stream = sha256()
        self.states = {}
        self.decisions = {}
        self.lookup = [0,0]

    def __call__(self,history,prefix):
        tick = h.now()
        if prefix not in self.decisions:
            if history not in self.states:
                self.states[history] = coarse(self.heads,history)
            keys = train.fit.old.identifiers(SimpleNamespace(roles=prefix,history=history))
            bits = policies(keys,self.layers,self.states[history])
            self.decisions[prefix] = (history,bits,root(bits))
        recorded,bits,digest = self.decisions[prefix]
        check(recorded==history)
        elapsed = h.elapsed(tick)
        self.lookup = [a+b for a,b in zip(self.lookup,elapsed,strict=True)]
        self.stream.update(encoded([self.count,history,prefix.hex(),digest]))
        self.count += 1
        return bits


def run(repo):
    start = h.now()
    lock = (HERE/"models.json").read_bytes()
    model,timing,folds,ready = train.run(repo)
    check(model==json.loads(lock))
    samples = {}
    summary = {}
    times = dict(training=timing)
    for i,name in enumerate(train.task.src.TEACHERS):
        tic = h.now()
        all_rows,meta = train.task.src.read(repo,name)
        times[name] = dict(read=h.elapsed(tic))
        summary[name],samples[name] = {},{}
        for mode in train.MODES:
            rows,labels = {},{}
            timers = {}
            for intent,(_,valid) in folds.items():
                tick = h.now()
                policy = Device(ready[intent][mode])
                counters = Counter()
                data = {}
                for key in sorted(valid):
                    scores = []
                    for trial,messages in sorted(all_rows[key].items()):
                        shadow = train.task.adapt(messages,mode=="service_lookup",counters)
                        scores.extend(train.task.src.stream(shadow,"lookup",policy,counters))
                    check(bool(scores))
                    data[key] = scores
                check(policy.count==sum(map(len,data.values())))
                rows[intent] = dict(steps=policy.count,signature=policy.stream.hexdigest(),
                                    fine=len(policy.decisions),coarse=len(policy.states),
                                    counters=dict(counters),tasks=len(valid))
                labels[intent] = data
                timers[intent] = dict(total=h.elapsed(tick),lookup=policy.lookup)
            check(sum(row["tasks"] for row in rows.values())==len(all_rows))
            check(set().union(*(set(t) for t in labels.values()))==set(all_rows))
            samples[name][mode] = labels
            summary[name][mode] = rows
            times[name][mode] = timers
        del all_rows
    groups = next(iter(ready.values()))[train.MODES[0]][2]
    check(all(v[2]==groups for fold in ready.values() for v in fold.values()))
    files = {k:sha256((HERE/k).read_bytes()).hexdigest()
             for k in ("actions.py","score.py","test_actions.py")}
    result = dict(train=sha256(lock).hexdigest(),files=files,tapes=summary,
                  policies=RULES,cohorts={k:m.bit_count() for k,m in groups.items()})
    return result,dict(times,total=h.elapsed(start)),samples,groups


if __name__=="__main__":
    check(len(sys.argv)==3)
    train.fit.t.deliver(*run(Path(sys.argv[2]))[:2])
