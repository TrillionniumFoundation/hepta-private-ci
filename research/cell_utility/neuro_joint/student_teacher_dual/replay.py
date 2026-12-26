"""Compare the authorized online host with dense recomputation on the same structural evidence."""
from collections import Counter,defaultdict
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
from secrets import token_hex
import sys
from tempfile import TemporaryDirectory

import numpy as np

from host import Controller
from prefix import ACTIONS,Prefix,root,task_root
import stream_owner
from ..student_teacher_shadow import replay as prior
from . import session as s

HERE = Path(__file__).parent
LABELS = ACTIONS["retail"]
BOTH = dict(learning=True,shadow=True)
VIEW = dict(shadow=True)
t,r,c,check = prior.t,prior.r,prior.c,prior.check
FILES = ("PLAN.md","session.py","test_session.py","test_sdk.py","replay.py",
         "../student_teacher_shadow/replay.py","../student_teacher_shadow/results.json",
         "../student_teacher_shadow/models.json","../student_teacher_shadow/bundle.py",
         "../student_teacher_shadow/session.py","../student_teacher_shadow/sdk.py",
         "../student_teacher_stream/train.py","../student_teacher_stream/lock.json",
         "../student_teacher_calibrated/lock.json","../../host/controller.py",
         "../../host/adapter/receiver.py","../../host/adapter/live.py","../../prefix.py",
         "../../moments.py","../../stream_owner.py","../../inputs.json")


def inventory(repo):
    _,_,eps,training,test = r.host.load(repo)
    ids = sorted(set(training.values()),key=lambda uid:root(["authorized-replay-1",uid]))
    old = json.loads((t.stream.HERE/"lock.json").read_bytes())
    allowed = t.stream.authorize(len(ids),"partial")
    check(root(ids)==old["order"] and
          root(sorted(allowed))==old["streams"]["partial"]["grant_digest"])
    check(not set(ids).intersection(v.owner for v in test.values()))
    fit,read = defaultdict(list),defaultdict(list)
    no_consent = 0
    for name in t.l.SOURCES:
        for ep in eps[name]:
            key = task_root("retail",ep["task_id"])
            if key in training:
                index = ids.index(training[key])
                if index in allowed:
                    fit[index].append(ep)
                else:
                    no_consent += 1
            if key in test:
                read[test[key].owner].append(ep)
    check(set(fit)==allowed and len(fit)==20 and len(read)==23 and no_consent>0)
    return [fit[i] for i in sorted(allowed)],list(read.values()),no_consent


class Projection:
    """Host projection for LEARN. Never consult arguments, user text or result contents."""
    def __init__(self):
        self.pending = {}
        self.frames = []

    def take(self,j,msg):
        role = msg["role"]
        if role=="assistant":
            check(not self.pending)
            calls = msg.get("tool_calls") or ()
            for i,call in enumerate(calls):
                check(call["id"] not in self.pending)
                self.pending[call["id"]] = i
            first = LABELS.index(calls[0]["name"]) if calls else None
            event = s.Structure(j,role,first,len(calls))
        elif role=="tool":
            event = s.Structure(j,role,result=self.pending.pop(msg["id"]))
        else:
            check(role=="user")
            event = s.Structure(j,role)
        self.frames.append(event)
        return event


def cold(frames):
    """Dense X.T@X and X.T@Y. No Controller or stream_owner accumulation in this path."""
    prefix,previous = Prefix(),None
    rows = [[],[]]
    for j,event in enumerate(frames):
        check(j==event.seq)
        if event.kind=="user":
            prefix.observe_user("")
        elif event.kind=="assistant":
            label = event.first or 0
            if previous is not None:
                x = (*prefix.before(previous),1)
                rows[x[0]].append((x,label))
            prefix.observe_action(label,event.count>1)
        previous = event.kind
    total = np.zeros((2,65,65+len(LABELS)),dtype=np.int64)
    for table,data in zip(total,rows,strict=True):
        if data:
            x = np.asarray([features for features,_ in data],dtype=np.int64)
            y = np.eye(len(LABELS),dtype=np.int64)[[label for _,label in data]]
            table[:,:65],table[:,65:] = x.T@x,x.T@y
    return total


def audit(label,j,role,prefix,total,heads,version,counts):
    x = np.asarray((*prefix.before(role),1),dtype=np.int64)
    expected = None
    if total[x[0],64,64]:
        scores = np.asarray(heads["after_"+role],dtype=np.int64) @ x
        winners = np.flatnonzero(scores==scores.max())
        if len(winners)==1:
            expected = LABELS[int(winners[0])]
        else:
            counts["tied"] += 1
    else:
        counts["empty"] += 1
    check((label.label if label else None)==expected)
    if label:
        check(label.version==version and label.after_seq==j)
        counts["displayed"] += 1
    counts["compared"] += 1


def repeat(owner,permit,learn,group,frames,success):
    run = owner.start(permit.source,group,0,learn=learn,permit=permit)
    def denied():
        raise AssertionError("duplicate requested a position")
    try:
        check(run.begin(**BOTH) is None)
        for frame in frames:
            check(run.push(lambda:frame,make_frame=denied,**BOTH) is None)
        check(run.finish(success=success,**BOTH)=="duplicate")
    finally:
        run.abort()


def evaluate(owner,permit,learn,ep,model,version,counts,stats,reasons):
    purpose = BOTH if learn else VIEW
    group = token_hex(32)
    run = owner.start(permit.source,group,0,learn=learn,permit=permit)
    raw,pos = Projection(),prior.Projector()
    prefix = Prefix()
    archive = iter(r.prefix(ep))
    history = c.History()
    heads = stream_owner.heads(model)
    try:
        hint = run.begin(**purpose)
        check(hint is not None and hint.structural is None)
        messages = ep["messages"]
        check(messages and messages[0]["role"]=="assistant")
        for j,msg in enumerate(messages):
            before = hint
            hint = run.push(lambda:raw.take(j,msg),make_frame=lambda:pos.frame(j,msg),**purpose)
            counts["callbacks"] += 1
            event = raw.frames[-1]
            check(not (event.kind=="tool" and bool(raw.pending)!=bool(pos.slots)))
            if event.kind=="assistant":
                check(hint is None and before is not None)
                label = event.first or 0
                if j:
                    counts["scorable"] += 1
                    counts["reply_baseline"] += int(label==0)
                    if before.structural:
                        counts["scored_suggestions"] += 1
                        counts["matched"] += int(before.structural.label==LABELS[label])
                    else:
                        counts["abstained"] += 1
                prefix.observe_action(label,event.count>1)
                row = next(archive)
                history = prior.compare(row,history,before.positions,owner.slots.models,
                                        owner.slots.fit,stats,reasons)
            else:
                if event.kind=="user":
                    prefix.observe_user("")
                if raw.pending:
                    check(hint is None)
                    counts["suppressed"] += 1
                else:
                    check(hint is not None)
                    audit(hint.structural,j,event.kind,prefix,model,heads,version,counts)
        check(next(archive,None) is None and not raw.pending and not pos.slots)
        counts["unscored"] += int(hint is not None)
        success = ep["reward_info"]["reward"]==1
        status = run.finish(success=success,**purpose)
        check(status==(("learned" if success else "failed") if learn else "observed"))
        counts[status] += 1
        counts["episodes"] += 1
        return group,raw.frames,success
    finally:
        run.abort()


def snapshot(store,expected,updates,units):
    _,revision,actual,version = store._read()
    check(revision==updates and np.array_equal(expected,actual))
    check(store.db.execute("SELECT count(*) FROM seen").fetchone()==(units,))
    return version


def section(groups,owner,training,total,parts,updates,units):
    store = owner.slots.endpoint.host._store
    counts,stats,reasons = Counter(),Counter(),Counter()
    version = snapshot(store,total,updates,units)
    for episodes in groups:
        source = token_hex(32)
        learn = owner.learn(source,until=60,approved=True) if training else None
        permit = owner.slots.grant(source,until=60,approved=True,approve_slots=True)
        if training:
            parts[learn] = np.zeros_like(total)
        for ep in episodes:
            group,frames,success = evaluate(owner,permit,learn,ep,total,version,counts,stats,reasons)
            if training:
                units += 1
                if success:
                    delta = cold(frames)
                    check(int(delta[:,64,64].sum())>0)
                    parts[learn] += delta
                    total += delta
                    updates += 1
            after = snapshot(store,total,updates,units)
            check((version!=after)==(training and success))
            if training:
                repeat(owner,permit,learn,group,frames,success)
                check(after==snapshot(store,total,updates,units))
                counts["duplicates"] += 1
                counts["duplicate_callbacks"] += len(frames)
            version = after
        check(owner.slots.revoke(permit))
        check(version==snapshot(store,total,updates,units))
        counts["shadow_revoked"] += 1
    check(not owner.slots.permits and counts["scorable"]+counts["episodes"]==stats["predictions"] and
          counts["scorable"]+counts["unscored"]==counts["compared"] and
          counts["scorable"]==counts["abstained"]+counts["scored_suggestions"] and
          counts["compared"]==counts["displayed"]+counts["tied"]+counts["empty"])
    return dict(structure=dict(counts),positions=dict(stats),reasons=dict(reasons)),updates,units


def replay(host,fit,read):
    owner = s.Local(host,{k:k for k in LABELS[1:]})
    store = host._store
    model = np.zeros(store.shape,dtype=np.int64)
    parts = {}
    train,updates,units = section(fit,owner,True,model,parts,0,0)
    trained = model.copy()
    frozen = snapshot(store,trained,updates,units)
    evaluation,updates,units = section(read,owner,False,model,parts,updates,units)
    check(frozen==snapshot(store,trained,updates,units))
    old = json.loads((prior.HERE/"results.json").read_bytes())
    check(evaluation["reasons"]==old["reasons"])
    check(all(v==old["counts"][k] for k,v in evaluation["positions"].items()))
    check(all(evaluation["structure"][k]==old["counts"][k] for k in ("episodes","callbacks","suppressed")))
    check(updates==train["structure"]["learned"] and units==train["structure"]["episodes"])
    check(owner.slots.policy==root([owner.slots.models,owner.slots.fit,owner.slots.endpoint.policy]))
    for key,delta in parts.items():
        check(host.revoke(key))
        model -= delta
        updates += 1
        snapshot(store,model,updates,units)
    check(not model.any() and not any(v[-1] for v in owner.slots.endpoint.ledger()))
    db = store.db
    check(db.execute("SELECT count(*) FROM seen WHERE owner IS NULL AND fingerprint IS NULL").fetchone()==(units,))
    check(db.execute("SELECT count(*) FROM leases").fetchone()==(0,))
    check(db.execute("SELECT count(*) FROM grants").fetchone()==(0,))
    return dict(train=train,evaluation=evaluation,rows=trained[:,64,64].tolist(),
                model=root(trained.tolist()),elements=int(trained.size),fit_revoked=len(parts),
                approvals=len(owner.slots.endpoint.ledger()),tombstones=units,
                active=0,restored=True,heldout_immutable=True,position_model_unchanged=True)


def run(repo):
    fit,read,skipped = inventory(repo)
    with TemporaryDirectory() as d:
        with closing(Controller(Path(d)/"demo.sqlite","retail",create=True,clock=lambda:10)) as host:
            report = replay(host,fit,read)
    return dict(report,excluded_training_episodes=skipped,
                files={k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES})


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2))
