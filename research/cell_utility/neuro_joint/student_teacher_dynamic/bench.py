"""Twenty device processes over forty changes with a separate read-only consumer."""
from collections import Counter,defaultdict
from contextlib import ExitStack,closing,contextmanager
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import perf_counter

from prefix import root,task_root,encoded
from ..student_teacher_withdraw import bench as old
from . import transport as io
from .control import Hub,m,d

HERE = Path(__file__).parent
r,c,check = old.r,old.c,old.check
FILES = ("PLAN.md","rolling.py","worker.py","transport.py","control.py","test_dynamic.py",
         "test_control.py","bench.py","../student_teacher_suffix/delta.py",
         "../student_teacher_equivalence/classes.py","../student_teacher_withdraw/cell.py",
         "../student_teacher_withdraw/bench.py","../student_teacher_shadow/replay.py",
         "../student_teacher_shadow/session.py","../student_teacher_calibrated/router.py",
         "../student_teacher_calibrated/train.py","../student_teacher_stream/ledger.py","../../inputs.json")


def schedule(slots):
    check(len(slots)==20 and slots==sorted(set(slots)))
    for i in slots[:10]:
        yield "join",i
    yield "withdraw",slots[0]
    yield "join",slots[10]
    yield "withdraw",slots[1]
    for i in slots[11:]:
        yield "join",i
    live = slots[2:]
    while live:
        yield "withdraw",live.pop(0)
        yield "withdraw",live.pop()


def fixtures(repo,directory,slots):
    _,_,eps,training,test = r.host.load(repo)
    ids = sorted(set(training.values()),key=lambda uid:root(["authorized-replay-1",uid]))
    local_task = {key:j for j,key in enumerate(sorted(training))}
    files = defaultdict(list)
    evaluation,meta = [],[]
    for teacher in old.t.l.SOURCES:
        trial = Counter()
        for ep in eps[teacher]:
            key = task_root("retail",ep["task_id"])
            if key in training:
                slot = ids.index(training[key])
                if slot in slots:
                    files[slot].append([teacher,local_task[key],trial[key],ep["reward_info"]["reward"]==1,
                                       [io.pack(frame) for frame in old.frames(ep)]])
                    trial[key] += 1
            if key in test:
                evaluation.append([io.pack(frame) for frame in old.frames(ep)])
                meta.append((teacher,key,test[key].owner))
    check(sorted(files)==slots and len(evaluation)==396)
    sizes = dict(devices=sum(io.write_fixture(directory/str(i),v) for i,v in files.items()),
                 consumer=io.write_fixture(directory/"viewer",evaluation))
    return meta,sizes


class Independent:
    def __init__(self,heldout,meta):
        tasks = defaultdict(set)
        sizes = Counter()
        for trial,(source,task,owner) in zip(heldout,meta,strict=True):
            tasks[owner].add(task)
            sizes[source,task] += len(trial)
            check(all(row.task==task for row in trial))
        check(len(tasks)==23 and len(sizes)==99)
        self.rows = []
        for trial,(source,task,owner) in zip(heldout,meta,strict=True):
            weight = F(1,len(tasks)*3*len(tasks[owner])*sizes[source,task])
            self.rows.append((trial,weight))
        check(sum(len(t)*w for t,w in self.rows)==1)

    def score(self,models,fit):
        records,counts,reasons = [],Counter(),Counter()
        net = F(0)
        for trial,weight in self.rows:
            history = c.History()
            local = []
            total = 0
            for row in trial:
                choices = c.suggest(row.context,models)
                key,why = c.decide(history,choices,{c.MAIN:fit},c.MAIN)
                guess = choices[key]
                roster = row.context.observed.roster
                local.append((sorted(roster.index(k) for k in guess),why))
                reasons[why] += 1
                history = history.advance(row.target,choices)
                counts["turns"] += 1
                counts["proposed"] += len(guess)
                counts["hit"] += int(bool(row.target) and guess==row.target)
                counts["missing"] += len(row.target-guess)
                counts["extra"] += len(guess-row.target)
                total += r.errors(guess,row.target)[0]
            records.append(local)
            net += total*weight
        return dict(digest=root(records),totals=counts,reasons=reasons,episodes=len(records)),net


def compare(hub,before,after,devices,packets,cold):
    active = set(hub.links)
    bank = old.new_bank({k:p for k,p in packets.items() if k[0] in active})
    check(bank.active==hub.bank.active and bank.tables()==hub.bank.tables())
    reference,_ = m.assemble(bank,{i:devices[i] for i in active},{})
    models,fit = cold.compare(bank,reference)
    check((models,fit)==after)
    for i,(_,answer,_) in reference.items():
        check(encoded(d.pack(answer))==encoded(d.pack(hub.records[i].reply)))
    hub.compare_traffic(before)
    return models,fit


@contextmanager
def watch(timer,key):
    start = perf_counter()
    yield
    timer[key] += perf_counter()-start


def run(repo):
    timer,traffic = Counter(),defaultdict(Counter)
    with TemporaryDirectory() as tmp,ExitStack() as stack:
        directory = Path(tmp)
        with watch(timer,"preparation"):
            devices,packets,_,cold,heldout = old.collect(repo)
            slots = sorted(devices)
            meta,sizes = fixtures(repo,directory,slots)
            evaluator = Independent(heldout,meta)
        with watch(timer,"consumer_setup"):
            path = directory/"viewer"
            consumer = stack.enter_context(closing(io.Pipe(traffic,"consumer",path)))
            check(consumer.exchange("control",["approve",True])==["approved"])
            path.unlink()
            hub = Hub(consumer)
        history = []
        prior = F(0)
        changes = Counter()
        for op,i in schedule(slots):
            with watch(timer,"registry"):
                before = dict(hub.records)
                hub.pause()
                if op=="join":
                    path = directory/str(i)
                    child = stack.enter_context(closing(io.Pipe(traffic,"device",path,i)))
                    hub.enroll(i,child)
                    path.unlink()
                else:
                    hub.withdraw(i)
            with watch(timer,"recalibrate"):
                contacts,offline = hub.refresh(op)
            with watch(timer,"publication"):
                after = hub.publish()
            with watch(timer,"consumer_score"):
                state,epoch,result = consumer.exchange("predictions",["predict",hub.epoch])
                check(state=="scored" and epoch==hub.epoch)
            with watch(timer,"checks"):
                hub.audit()
                models,fit = compare(hub,before,after,devices,packets,cold)
                expected,net = evaluator.score(models,fit)
                check(result==expected and result["totals"]["turns"]==5420)
                if op=="withdraw":
                    dev,ticket = devices.pop(i)
                    dev.revoke(ticket)
            direction = "improved" if net>prior else "decreased" if net<prior else "same"
            changes[op+"_"+direction] += 1
            prior = net
            counts = result["totals"]
            history.append(dict(epoch=epoch,operation=op,active=len(hub.links),requests=contacts,offline=offline,
                                net=float(net),switched=result["reasons"].get("switch",0),**counts))
            print(f"verified epoch {epoch} with {len(hub.links)} active devices",file=sys.stderr,flush=True)
        check(not devices and not hub.links and not hub.records and not hub.bank.active and not hub.bank.values)
        check(not list(directory.iterdir()) and len(history)==hub.epoch==40 and not prior and counts["proposed"]==0)
        check(hub.waited and hub.cost["accepted"]==299 and hub.cost["turns"]==4420)
        check(consumer.exchange("control",["revoke"])==["closed"])
        check(consumer.exchange("check",["predict",hub.epoch])==["denied"])
        consumer.close()
        wire = traffic["calibration"]
        check(wire["sent"]+wire["received"]==hub.traffic["incremental"])
    report = dict(versions=history,score_changes=changes,calibration_bytes=hub.traffic,activities=hub.cost,
                  cache_peak_encoded=hub.storage,offline_cases=sorted(hub.waited),fold_sets=len(cold.memo),
                  trial_checks=396*40,turn_checks=5420*40,fixtures=sizes,pipe=traffic,
                  cleared=True,disagreement=0,files={k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES})
    return report,dict(wall_seconds={k:round(v,6) for k,v in timer.items()})


if __name__=="__main__":
    report,costs = run(Path(sys.argv[1]))
    if len(sys.argv)>2:
        with open(sys.argv[2],"x") as out:
            print(json.dumps(costs,sort_keys=True,indent=2),file=out)
    print(json.dumps(report,sort_keys=True,indent=2))
