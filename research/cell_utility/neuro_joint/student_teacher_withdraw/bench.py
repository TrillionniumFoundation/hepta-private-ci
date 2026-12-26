"""Independent one-account deletions. The public archive verifier cannot update a device."""
from collections import Counter,defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch

from prefix import root,task_root
from ..student_teacher_shadow.replay import Projector
from . import cell as m

HERE = Path(__file__).parent
t,l,r,c,check = m.t,m.l,m.r,m.c,m.t.check
FILES = ("PLAN.md","bench.py","cell.py","test_cell.py","../student_teacher_calibrated/train.py",
         "../student_teacher_calibrated/router.py","../student_teacher_calibrated/lock.json",
         "../student_teacher_calibrated/results.json","../student_teacher_stream/ledger.py",
         "../student_teacher_stream/train.py","../student_teacher_stream/lock.json",
         "../student_teacher_shadow/session.py","../student_teacher_shadow/replay.py",
         "../student_trigger/router.py","../student_batches/selector.py","../../prefix.py","../../inputs.json")


def frames(ep):
    source = Projector()
    for j,msg in enumerate(ep["messages"]):
        yield source.frame(j,msg)
    check(not source.slots)


def new_bank(packets):
    bank = l.Ledger(packets)
    for packet in packets.values():
        check(bank.receive(packet))
    return bank


def collect(repo):
    _,_,eps,training,test = r.host.load(repo)
    old = json.loads((t.stream.HERE/"lock.json").read_bytes())
    ids = sorted(set(training.values()),key=lambda uid:root(["authorized-replay-1",uid]))
    allow = t.stream.authorize(len(ids),"partial")
    check(not set(ids).intersection(case.owner for case in test.values()))
    check(old["order"]==root(ids) and root(sorted(allow))==old["streams"]["partial"]["grant_digest"])
    devices = {}
    for slot in sorted(allow):
        device = m.Device(slot)
        devices[slot] = device,device.grant(positions=True,retain=True,aggregate=True,calibrate=True)
    counts = Counter()
    plain = defaultdict(lambda:defaultdict(list))
    local_task = {key:j for j,key in enumerate(sorted(training))}
    for teacher in t.l.SOURCES:
        trial = Counter()
        for ep in eps[teacher]:
            key = task_root("retail",ep["task_id"])
            if key not in training:
                continue
            slot = ids.index(training[key])
            if slot not in allow:
                counts["unavailable"] += 1
                continue
            device,ticket = devices[slot]
            size = device.record(ticket,teacher,local_task[key],trial[key],
                                 lambda:frames(ep),lambda:ep["reward_info"]["reward"]==1,approved=True)
            trial[key] += 1
            if ep["reward_info"]["reward"]==1:
                rows = tuple(r.prefix(ep))
                check(size==len(rows) and size>0)
                plain[slot][teacher].append(rows)
                counts["turns"] += size
                counts["learned"] += 1
            else:
                check(size==0)
                counts["excluded_failures"] += 1
        check(set(trial.values())=={4})
    packets,reference = {},{}
    for i,(device,ticket) in devices.items():
        for p in device.seal(ticket):
            packets[i,p.source] = p
            rows = [row for group in plain[i][p.source] for row in group]
            reference[i,p.source] = l.reference(rows,training)
    check({i for i,_ in packets}==allow and len(packets)==59 and counts["turns"]==4420)
    counts["packets"] = len(packets)
    counts["bytes"] = sum(len(p.wire()) for p in packets.values())
    check(counts["bytes"]==old["streams"]["partial"]["wire"]["bytes"])
    evaluation = [tuple(r.prefix(ep)) for teacher in t.l.SOURCES for ep in eps[teacher]
                  if task_root("retail",ep["task_id"]) in test]
    check(len(evaluation)==396 and sum(map(len,evaluation))==5420)
    return devices,packets,counts,Cold(plain,reference),evaluation


class Cold:
    """Independent oracle for simulation. It owns the permitted raw-prefix reference."""
    def __init__(self,plain,reference):
        self.plain = plain
        self.reference = reference
        self.memo = {}

    def fit(self,slots):
        key = frozenset(slots)
        if key not in self.memo:
            active = {k for k in self.reference if k[0] in slots}
            self.memo[key] = l.model(l.cold_sum(self.reference,active))
        return self.memo[key]

    def compare(self,bank,fresh):
        slots = {i for i,_ in bank.active}
        check(slots==set(fresh))
        check(bank.tables()==l.cold_sum(self.reference,bank.active))
        policies = l.model(bank.tables())
        check(policies==self.fit(slots))
        folds = {i:self.fit(slots-{i}) for i in sorted(slots)}
        captured = {i:{} for i in slots}
        def record(key,values,strict):
            for i,item in values.items():
                captured[i][key] = tuple(item)
            return original(key,values,strict)
        original = c.qualify
        # Capture every original calibration group before the support filter.
        with patch.object(c,"qualify",record):
            exact = c.calibrate(t.traces({i:self.plain[i] for i in sorted(slots)},folds))
        check(captured=={i:entry[1] for i,entry in fresh.items()})
        check(exact==m.combine(captured))
        return policies,exact


def compare(evaluation,models,exact,controls):
    counts = {name:Counter() for name in controls}
    for name,fit in controls.items():
        counts[name]["different_fit"] = int(fit!=exact)
        counts[name]["different_keys"] = int(set(fit["accepted"])!=set(exact["accepted"]))
    for trial in evaluation:
        h = c.History()
        changed = set()
        for row in trial:
            actions = c.suggest(row.context,models)
            j,_ = c.decide(h,actions,{c.MAIN:exact},c.MAIN)
            correct = actions[j]
            for name,fit in controls.items():
                i,_ = c.decide(h,actions,{c.MAIN:fit},c.MAIN)
                v = counts[name]
                v["turns"] += 1
                v["different_expert"] += int(i!=j)
                choice = actions[i]
                if choice!=correct:
                    changed.add(name)
                    v["different_actions"] += 1
                    score = r.errors(choice,row.target)[0]-r.errors(correct,row.target)[0]
                    v["different_score"] += int(score!=0)
                    v["raw_delta"] += score
                    v["extra_delta"] += len(choice-row.target)-len(correct-row.target)
            h = h.advance(row.target,actions)
        for name in changed:
            counts[name]["different_trials"] += 1
    for v in counts.values():
        v["affects_actions"] = int(v["different_actions"]>0)
    return counts


def run(repo):
    devices,packets,counts,cold,heldout = collect(repo)
    bank = new_bank(packets)
    initial,setup = m.assemble(bank,devices,{})
    models,fit = cold.compare(bank,initial)
    old = json.loads((t.HERE/"lock.json").read_bytes())
    check(fit==old["fit"][c.MAIN] and l.summary(models)==old["policy"])
    total = Counter()
    effect = defaultdict(Counter)
    history = []
    for i in sorted(devices):
        # Independent branches from the same full baseline. No request to the withdrawn device.
        current = new_bank(packets)
        victims = [k for k in packets if k[0]==i]
        current.withdraw(victims)
        check(all(not current.receive(packets[k]) for k in victims))
        survivors = {k:v for k,v in devices.items() if k!=i}
        cache = {k:v for k,v in initial.items() if k!=i}
        subtract = m.combine({k:v[1] for k,v in cache.items()})
        fresh,traffic = m.assemble(current,survivors,cache)
        policy,exact = cold.compare(current,fresh)
        check(traffic["contacts"]+traffic["reused"]==len(survivors)==19)
        traffic["affected_models"] = int(policy!=models)
        traffic["any_contact"] = int(traffic["contacts"]>0)
        history.append(traffic["contacts"])
        total.update(traffic)
        variants = compare(heldout,policy,exact,dict(remove_slot=subtract,stale=fit))
        for name,stats in variants.items():
            effect[name].update(stats)
        print(f"verified {len(history)} independent withdrawals",file=sys.stderr,flush=True)
    for device,ticket in devices.values():
        device.revoke(ticket)
        check(not device.local and not device.seen)
    bank.withdraw(list(packets))
    check(not bank.active and not bank.values and not bank.allowed)
    fresh,traffic = m.assemble(bank,{},initial)
    check(not fresh and not traffic)
    empty,blank = cold.compare(bank,fresh)
    check(not any(empty.values()) and not blank["accepted"])
    check(not any(any(c.suggest(row.context,empty)) for trial in heldout for row in trial))
    return dict(training=counts,initial=setup,accounts=len(devices),fold_sets=len(cold.memo),
                contacts_min=min(history),contacts_max=max(history),withdrawal=total,
                controls=dict(effect),empty=True,groups_exact=True,
                files={k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES})


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2))
