"""Preserve every prior update while changing the acquisition path and final selection."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path

from . import identify as i,optimal as o

check,p,c,z,t = i.check,i.p,i.c,i.z,i.t
HERE = Path(__file__).parent
FILES = ("PLAN.md","identify.py","optimal.py","live.py","test_probe.py",
         "../student_teacher_feedback/selection.json","../student_teacher_feedback/results.json",
         "../student_teacher_feedback/lock.json","../student_teacher_feedback/seed.txt")


def verified():
    lock = json.loads((t.HERE/"lock.json").read_bytes())
    for name,digest in lock["files"].items():
        check(sha256((t.HERE/name).read_bytes()).hexdigest()==digest)
    results = json.loads((t.HERE/"results.json").read_bytes())
    selected = (t.HERE/"selection.json").read_bytes()
    check(results["training"]==sha256(selected).hexdigest())
    checkpoints = json.loads(selected)
    raw = (t.HERE/"seed.txt").read_bytes()
    check(checkpoints["seed"]==sha256(raw).hexdigest())
    return t.parse(raw),results["results"],checkpoints["trials"]


def compare(rows,common=None):
    support = i.build(rows)
    trained,policy = {},{}
    for mode in i.MODES:
        stats,policy[mode] = o.solve(support,mode)
        upper,audit = o.verify(support,mode,policy[mode])
        check(stats==o.evaluate(rows,support,mode,policy[mode]) and stats.value(c.FEE)==upper)
        trained[mode] = dict(stats.report(c.FEE),**audit)
    if common is None:
        common = support,policy
    borrowed = {mode:o.evaluate(rows,common[0],mode,common[1][mode]) for mode in i.MODES}
    totals = [[0]*4 for _ in range(2)]
    for world,w in rows.items():
        vector,*trials = i.baseline(world)
        check(vector==support.dictionary[support.vectors[world]])
        for counter,trial in zip(totals,trials,strict=True):
            for j,x in enumerate(trial):
                counter[j] += x*w
    previous,strong = [z.Result(*counter) for counter in totals]
    free,unconstrained = z.solve(support.dag,c.CAP,"both",c.FEE)
    check(z.verify(support.dag,c.CAP,"both",c.FEE,unconstrained)[0]==free.value(c.FEE))
    check(z.replay(rows,c.CAP,"both",c.FEE,unconstrained.__getitem__)[0]==free)
    upper = free.value(c.FEE)
    binary,label = [F(trained[key]["net"]) for key in i.MODES]
    check(max(previous.value(c.FEE),strong.value(c.FEE))<=binary<=label<=upper)
    check(all(borrowed[key].value(c.FEE)<=F(trained[key]["net"]) for key in i.MODES))
    report = dict(inventory=i.disclosure(support),optimum=trained,original=previous.report(c.FEE),
                  strong=strong.report(c.FEE),unconstrained=free.report(c.FEE),
                  frozen={k:v.report(c.FEE) for k,v in borrowed.items()},
                  label_gain=str(label-binary),training_cost=str(upper-binary),
                  strict=bool(binary>max(previous.value(c.FEE),strong.value(c.FEE))))
    return report,common


def account(stats,ref):
    totals = Counter()
    for key,counts in stats.items():
        for field,value in counts.items():
            totals[field] += value
    n = t.STREAMS
    shortfall = F(ref["reference_points"]-totals["points"],100*n)
    gain = F(ref["future_gain"])
    payback = 0 if shortfall<0 else None if gain<=0 else int(shortfall//gain)+1
    return dict(totals=totals,loss=str(shortfall),gain=str(gain),payback=payback,
                mean_savings=str(F(ref["probe_loss"])-shortfall),
                cumulative={str(h):str(h*gain-shortfall) for h in i.old.HORIZONS})


def replay(seed,name,previous,lock,common):
    support,policy = common
    rates = {k:{} for k in ("previous","strong",*i.MODES)}
    checked = 0
    for stream in range(t.STREAMS):
        stats = {k:Counter() for k in rates}
        prior = lock[stream]
        learner = c.Learner()
        for j,world in enumerate(t.s.stream(seed,name,stream,max(t.STEPS)),1):
            exercise = c.probe(t.s.Device(world,False),False)
            vec = learner.feedback(exercise)
            expected = support.dictionary[support.vectors[world]]
            check(vec==expected)
            actual = {}
            for mode in i.MODES:
                vector,outcome = o.interact(t.s.Device(world,mode=="label"),support,mode,policy[mode])
                check(vector==expected)
                actual[mode] = outcome
            strong_vector,actual["strong"] = i.alternative(t.s.Device(world,False))
            check(strong_vector==expected)
            for k,(correct,reads,query,items) in actual.items():
                stats[k].update(n=1,correct=correct,reads=reads,bits=query+items,points=100*correct-2*reads-query-items)
            if j in t.STEPS:
                record = prior[str(j)]
                check(p.g.root(learner.scores)==record["digest"])
                check(learner.leaders()==(record["empirical"],record["control"]))
                check(learner.stats==record["probe"])
                check(learner.scores[-len(c.CONTROL):]==[record["paired_controls"][k] for k in c.CONTROL])
                checked += 1
        stats["previous"] = learner.stats
        for k,counts in stats.items():
            rates[k][str(stream)] = dict(counts)
    bill = previous["billing"]["probe"]
    accounting = {k:account(v,bill) for k,v in rates.items()}
    check(dict(accounting["previous"]["totals"])==bill["totals"])
    check(accounting["previous"]["loss"]==bill["probe_loss"])
    check(checked==t.STREAMS*len(t.STEPS))
    return dict(checkpoints=checked,same_updates=True,totals=accounting,streams=rates)


def run():
    seed,previous,lock = verified()
    base = p.build()
    original,common = compare(i.branch(base,"original"))
    results = {}
    for name in t.s.CASES:
        law = original if name=="original" else compare(i.branch(base,name),common)[0]
        check(law["unconstrained"]["net"]==previous[name]["oracle"]["unclear"])
        check(all(
                  F(law["frozen"][k]["net"])<=F(law["optimum"][k]["net"]) for k in i.MODES))
        course = replay(seed,name,previous[name],lock[name],common)
        results[name] = dict(law=law,training=course)
    return dict(results=results,passed=original["strict"] and all(v["training"]["same_updates"] for v in results.values()),
                files={k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES})


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,indent=2,allow_nan=False))
