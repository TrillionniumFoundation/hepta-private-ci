"""Replay synthetic accounting against the exact per-task tables. No deployment changes."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
from time import process_time_ns,perf_counter_ns
import json
import sys

from . import ledger as l
from ..student_teacher_crosscoalition import audit as ref

HERE = Path(__file__).parent
check = ref.check


def row(v):
    # Ledger records are projections of the value table. They are synthetic, preassigned tags.
    records = {i:ref.report(l.levels(v,i)).encode() for i in range(3)}
    restored = l.consolidated((0,1,2),records,v)
    check(sum(restored)==v[-1] and v[0]==0)
    views = []
    for i in range(3):
        level = l.levels(v,i)
        charge = l.debit(level)
        check((charge==0)==l.no_growth(level) and restored[i]==l.total(level,1))
        scores = []
        for c in range(1,33):
            posted = [i]*(c-1)+[2,1,0]
            check(l.consolidated(posted,records,v)==restored)
            ordinary = l.position(v,c,i)
            check(sum(ordinary)==v[-1] and ordinary[i]==l.total(level,c))
            delta = ordinary[i]-restored[i]
            check(delta==l.increase(level,c) and delta<=(c-1)*charge)
            scores.append(ordinary[i])
        views.append(dict(original=restored[i],curve=scores,limit=level[0],debit=charge))
    return views


def statistics(tasks,who,old):
    result = dict(size=len(tasks),signature=ref.report([tasks[k] for k in sorted(tasks)]))
    for j,tag in enumerate(ref.AXES[who]):
        observations = [v[j] for v in tasks.values()]
        origin = sum(x["original"] for x in observations)/len(tasks)
        check(round(float(origin),10)==old["parts"][tag]["shapley"][6])
        summary = {}
        for field,c in (("two",1),("thirty_two",31),("limit",None)):
            levels = [v["limit"] if c is None else v["curve"][c] for v in observations]
            delta = [x-v["original"] for x,v in zip(levels,observations,strict=True)]
            summary[field] = [sum(levels)/len(tasks),sum(delta)/len(tasks),
                              sum(x>0 for x in delta),delta.count(0),sum(x<0 for x in delta)]
        second = sum(x["curve"][1] for x in observations)/len(tasks)
        first = summary["limit"][0]
        last = first-6*(second-origin)
        middle = 3*origin-first-last
        mean_level = first,middle,last
        # A repeated copy adds no coalition utility or distinct record.
        summary.update(original=origin,same_after_merge=len(tasks),
                       tasks_nonincrease=sum(not x["debit"] for x in observations),
                       mean_nonincrease=l.no_growth(mean_level),
                       mean_debit=l.debit(mean_level),
                       per_task_debit=max(x["debit"] for x in observations))
        result[tag] = summary
    return result


def run(repo):
    tick = process_time_ns(),perf_counter_ns()
    raw = (ref.HERE/"results.json").read_bytes()
    locked = json.loads(raw)
    wire = json.loads((ref.HERE/"transfer.json").read_bytes())
    registry = json.loads((ref.retail.HERE/"models.json").read_bytes())
    fixed = ref.retail.source(repo)
    pool,folds = ref.retail.split(repo)
    report = {}
    units = 0
    for mode,tapes in pool.items():
        old = locked["results"][mode]["studies"]
        table = {t:{axis:{} for axis in ref.AXES} for t in ref.retail.NAMES}
        all_tasks = {t:{axis:{} for axis in ref.AXES} for t in ref.retail.NAMES}
        for scope,(allowed,test) in folds.items():
            local = ref.retail.lessons(tapes,allowed,registry["folds"][scope]["scope"])
            cases = {**fixed,**local}
            arrangements,_ = ref.paths(cases,wire["folds"][scope][mode])
            decide = ref.formulas(cases,arrangements)
            for t,teacher in enumerate(ref.retail.NAMES):
                history = {axis:{} for axis in ref.AXES}
                for key in sorted(test):
                    seen = [Counter(),Counter()]
                    for trial in range(4):
                        for ids,y in tapes[t][key,trial]:
                            choices = decide(ids)
                            for i in range(2):
                                seen[i][choices[i],y]+=1
                    for label,counter in zip(ref.AXES,seen,strict=True):
                        history[label][key] = ref.direct(counter)
                for axis,records in history.items():
                    base = old[teacher][axis][scope]
                    check(ref.report([records[k] for k in sorted(records)])==base["proof"])
                    results = {key:row(v) for key,(v,_) in records.items()}
                    units += len(results)
                    table[teacher][axis][scope] = statistics(results,axis,base)
                    all_tasks[teacher][axis].update(results)
            del decide
        for teacher,data in all_tasks.items():
            for axis,cases in data.items():
                check(len(cases)==114)
                table[teacher][axis]["all"] = statistics(cases,axis,old[teacher][axis]["all"])
        report[mode] = table
    return dict(source=sha256(raw).hexdigest(),tables=units,comparisons=units*3*32,
                exact=ref.report(report),results=ref.retail.archive.render(report)),dict(
                total=[process_time_ns()-tick[0],perf_counter_ns()-tick[1]])


if __name__=="__main__":
    check(len(sys.argv)==3)
    results,clock = run(Path(sys.argv[2]))
    with Path(sys.argv[1]).open("x") as stream:
        print(json.dumps(clock,sort_keys=True,indent=2),file=stream)
    print(json.dumps(results,sort_keys=True,separators=(",",":")))
