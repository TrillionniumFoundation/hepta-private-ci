"""Offline simulation of account-ordered teaching with explicit, reversible update keys."""
from collections import defaultdict
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys

from prefix import root
from . import ledger as l,measure as v

r, check, SOURCES = l.r, l.check, l.SOURCES
HERE = Path(__file__).parent
FILES = ("PLAN.md","ledger.py","measure.py","train.py","../student_trigger/lock.json",
         "../student_trigger/train.py","../student_trigger/router.py","../student_trigger/results.json",
         "../student_batches/selector.py","../../student/search/host.py","../../prefix.py","../../inputs.json")
MODES = ("partial","all","none","first","duplicates","delayed","reverse")


def authorize(n,mode):
    check(n==26 and mode in MODES)
    selected = {i for i in range(n) if i%4!=3}
    return {"all":set(range(n)), "none":set(), "first":{0}}.get(mode,selected)


def on_devices(episodes,owners):
    data = defaultdict(list)
    for name in SOURCES:
        for t in r.cases(episodes[name],owners,True):
            data[owners[t.task],name].append(t)
    return data


class Checks:
    """An isolated verifier caches only batch fits of already authorized account-source pairs."""
    def __init__(self,owners):
        self.owners = owners
        self.cold = {}
        self.snapshots = {}

    def verify(self,ledger):
        keys = frozenset(ledger.active)
        table = ledger.tables()
        if keys not in self.snapshots:
            expected = l.cold_sum(self.cold,keys)
            self.snapshots[keys] = expected,l.model(table)
        ref,models = self.snapshots[keys]
        check(table==ref)
        return models

    def stage(self,slot,src,turns):
        event = l.local(slot,src,turns)
        if event is not None and (slot,src) not in self.cold:
            self.cold[slot,src] = l.reference(turns,self.owners)
        return event


def replay(mode,ids,data,verify):
    n = len(ids)
    consent = authorize(n,mode)
    notes = l.Ledger(product(consent,SOURCES))
    order = list(range(n))
    if mode=="reverse":
        order.reverse()
    lag = 3 if mode=="delayed" else 0
    history = [verify.verify(notes)]
    active, pending, exposure = [0],defaultdict(list),[]
    for tick in range(n+lag):
        if tick<n:
            i = order[tick]
            # The same immutable pre-release model is used by all teachers of this account.
            exposure.append(history[-1])
            if i in consent:
                for src in SOURCES:
                    event = verify.stage(i,src,data[ids[i],src])
                    if event is not None:
                        pending[tick+lag].append(event)
        for event in pending.pop(tick,[]):
            check(notes.receive(event))
            if mode=="duplicates":
                check(not notes.receive(event))
        check(all(i in consent for i,_ in notes.active))
        history.append(verify.verify(notes))
        active.append(len(notes.active))
    check(not pending and len(exposure)==n)
    sizes = sorted(len(e.wire()) for e in notes.active.values())
    summary = dict(permitted=len(consent), active=active, wire=dict(notes.history),
                   grant_digest=root(sorted(consent)), models=[l.summary(t) for t in history],
                   source_owners={s:notes.n[s] for s in SOURCES},
                   min_bytes=min(sizes,default=0),max_bytes=max(sizes,default=0))
    return history,exposure,[ids[i] for i in order],notes,summary


def removals(notes,verify):
    full = list(notes.active.values())
    original = verify.verify(notes)
    result = {}
    for group,keys in (("account",sorted({e.slot for e in full})),("source",SOURCES)):
        changes = []
        for item in keys:
            targets = {k for k in notes.active if k[0 if group=="account" else 1]==item}
            copy = l.Ledger(notes.allowed)
            for event in reversed(full):
                check(copy.receive(event))
            check(verify.verify(copy)==original)
            copy.withdraw(targets)
            for key in targets:
                check(not copy.receive(notes.active[key]))
            after = verify.verify(copy)
            changes.append(sum(original[mask]!=after[mask] for mask in range(1,8)))
        result[group] = dict(trials=len(keys),changes=sum(changes),affected=sum(x>0 for x in changes))
    notes.withdraw(list(notes.active))
    check(not notes.active and not notes.values and verify.verify(notes)==l.model({k:{} for k in SOURCES}))
    return dict(result,empty_restored=True)


def build(repo):
    _,_,episodes,training,test = r.host.load(repo)
    ids = sorted(set(training.values()),key=lambda uid:root(["authorized-replay-1",uid]))
    check(len(ids)==26 and not set(ids).intersection(t.owner for t in test.values()))
    data = on_devices(episodes,training)
    verify = Checks(training)
    streams, log = {},{}
    # The local evaluation tables never enter the learner or verifier.
    local_scores = v.response(episodes,training)
    for mode in MODES:
        history,predictions,order,notes,report = replay(mode,ids,data,verify)
        streams[mode] = history
        report["prequential"] = {arm:v.collect(local_scores,order,predictions,arm)[0] for arm in v.ROUTES}
        if mode=="partial":
            report["withdrawal"] = removals(notes,verify)
        log[mode] = report
    check(streams["partial"]==streams["duplicates"])
    check(streams["partial"][-1]==streams["reverse"][-1])
    check(streams["partial"]==streams["delayed"][3:])
    check(all(not any(t.values()) for t in streams["none"]))
    old = l.prior.fit(episodes,training)
    check(old==json.loads((l.prior.HERE/"lock.json").read_bytes()))
    check(all(streams["all"][-1][i]==old["models"][str(i)]["primary"] for i in range(1,8)))
    report = dict(streams=log,checks=dict(unique_states=len(verify.snapshots),stale_blocked=True,
                all_restored=True,denied_no_update=True,duplicates=True,reverse_restored=True,
                delayed_restored=True,disjoint=True),order=root(ids),accounts=len(ids),tasks=len(training),
                sources={k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES})
    return report,(streams,episodes,test)


if __name__ == "__main__":
    print(json.dumps(build(Path(sys.argv[1]))[0],sort_keys=True,indent=2))
