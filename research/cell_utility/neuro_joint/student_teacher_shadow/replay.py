"""Trusted archival projection stays separate from the streaming, position-only actor."""
from collections import Counter
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
from secrets import token_hex
import sys
from tempfile import TemporaryDirectory

from host import Controller
from prefix import task_root
from ..student_teacher_calibrated import train as t
from . import session as local,bundle

HERE = Path(__file__).parent
check,r,c = t.check,t.r,t.c
FILES = ("bundle.py","models.json","export.py","test_bundle.py","PLAN.md","session.py","sdk.py","test_session.py","test_sdk.py","replay.py",
         "../../host/controller.py","../../host/adapter/receiver.py","../../host/adapter/live.py",
         "../student_teacher_calibrated/lock.json","../student_teacher_calibrated/results.json")
WIDTH = 12


class Projector:
    """Archive-specific and host-local. Only approved typed frames reach the observer."""
    def __init__(self):
        self.h = r.batch.History()
        self.slots = {}

    def view(self):
        obs = self.h.snapshot()
        handles = obs.roster
        return local.View(len(handles),tuple(sorted(handles.index(i) for i in obs.past)),
                          tuple(handles.index(i) for i in obs.references),obs.scope)

    def frame(self,seq,msg):
        role = msg["role"]
        if role=="user":
            self.h.text.append((msg.get("content") or "").lower())
            return local.Frame(seq,role,self.view())
        if role=="tool":
            self.h.returned(msg)
            return local.Frame(seq,role,self.view(),slot=self.slots.pop(msg["id"]))
        check(role=="assistant" and not self.slots)
        calls = msg.get("tool_calls") or []
        roster = self.h.snapshot().roster
        observed = {a["arguments"]["order_id"] for a in calls if a["name"]==r.batch.READ}
        positions = tuple(j for j,i in enumerate(roster) if i in observed)
        feedback = local.Outcome(positions,len(observed)-len(positions))
        for i,call in enumerate(calls):
            key = call["id"]
            check(key not in self.slots)
            self.slots[key] = i
            self.h.actions[key] = call["name"]
        labels = tuple(local.ACTIONS_R.index(a["name"]) for a in calls)
        return local.Frame(seq,role,calls=labels,observed=feedback)


def compare(row,history,hint,models,fit,counts,reasons):
    choices = c.suggest(row.context,models)
    idx,reason = c.decide(history,choices,fit,c.MAIN)
    roster = row.context.observed.roster
    guess = frozenset(roster[j] for j in hint.indices)
    check(guess==choices[idx] and reason==hint.reason)
    reasons[reason] += 1
    counts["predictions"] += 1
    counts["proposed"] += len(guess)
    counts["hit"] += int(bool(row.target) and guess==row.target)
    counts["missing"] += len(row.target-guess)
    counts["extra"] += len(guess-row.target)
    return history.advance(row.target,choices)


def one(owner,permit,ep,models,fit,counts,reasons):
    session = owner.start(permit,token_hex(32),0)
    bridge = Projector()
    reference,history = iter(r.prefix(ep)),c.History()
    try:
        messages = ep["messages"]
        check(messages and messages[0]["role"]=="assistant")
        hint = session.initial(accepted=True)
        for j,msg in enumerate(messages):
            if msg["role"]=="assistant":
                # The previous event has already frozen the prediction.
                check(hint is not None)
                history = compare(next(reference),history,hint,models,fit,counts,reasons)
            captured = []
            def approved():
                frame = bridge.frame(j,msg)
                captured.append(frame)
                return frame
            hint = session.push(approved,accepted=True)
            frame, = captured
            if j%5==0:
                check(session.push(lambda:frame,accepted=True)==hint)
                counts["retries"] += 1
            if msg["role"]=="tool" and bridge.slots:
                check(hint is None)
                counts["suppressed"] += 1
            counts["callbacks"] += 1
            counts[msg["role"]] += 1
            if hint is not None:
                counts["after_event"] += 1
            yield
        check(next(reference,None) is None and not bridge.slots)
        if hint is not None:
            counts["terminal_unscored"] += 1
        status = session.finish(success=ep["reward_info"]["reward"]==1,accepted=True)
        check(status=="observed" and session.actor is None)
        counts["episodes"] += 1
    finally:
        session.abort()


def replay(local_host,models,fit,episodes,test):
    catalog = {a:a for a in local.ACTIONS_R[1:]}
    owner = local.Local(local_host,catalog,models,fit)
    permits = {uid:owner.grant(token_hex(32),until=60,approved=True,approve_slots=True)
               for uid in sorted({case.owner for case in test.values()})}
    check(len(permits)==23)
    def versions():
        return [local_host.version(p.source,p.shadow) for p in permits.values()]
    initial = versions()
    counts,reasons = Counter(),Counter()
    records = []
    for src in t.l.SOURCES:
        for ep in episodes[src]:
            task = task_root("retail",ep["task_id"])
            if task in test:
                records.append((permits[test[task].owner],ep))
    # Interleave one event per active session. This is not a CPU parallelism benchmark.
    for start in range(0,len(records),WIDTH):
        active = [one(owner,p,ep,models,fit,counts,reasons) for p,ep in records[start:start+WIDTH]]
        while active:
            following = []
            for run in active:
                try:
                    next(run)
                    following.append(run)
                except StopIteration:
                    pass
            active = following
    check(versions()==initial and counts["episodes"]==396 and counts["predictions"]==5420)
    check(counts["after_event"]+counts["episodes"]==counts["predictions"]+counts["terminal_unscored"])
    for permit in permits.values():
        check(owner.revoke(permit)==1)
    check(not owner.permits and not any(row[-1] for row in owner.endpoint.ledger()))
    check(not local_host._store._read()[2].any())
    db = local_host._store.db
    check(db.execute("SELECT count(*) FROM seen").fetchone()[0]==0)
    check(db.execute("SELECT count(*) FROM leases").fetchone()[0]==0)
    return dict(counts=dict(counts),reasons=dict(reasons),withdrawn=len(permits),width=WIDTH,
                unchanged=True,active_leases=0,stored_episodes=0)


def run(repo):
    lock,(models,episodes,test) = t.build(repo)
    check(lock==json.loads((t.HERE/"lock.json").read_bytes()))
    local_models,fit = bundle.policy()
    check(local_models==models and fit[c.MAIN]==lock["fit"][c.MAIN])
    with TemporaryDirectory() as d:
        with closing(Controller(Path(d)/"demo.sqlite","retail",create=True,clock=lambda:10)) as host:
            report = replay(host,local_models,fit,episodes,test)
    old = json.loads((t.HERE/"results.json").read_bytes())
    check(report["reasons"]==old["reasons"][c.MAIN])
    for k in ("proposed","extra","missing","hit"):
        check(report["counts"][k]==old["results"][c.MAIN]["all"][k])
    return dict(report,archive_match=True,
                files={k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES})


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2))
