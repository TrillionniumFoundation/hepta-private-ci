from collections import Counter,defaultdict
from ..direct_compose_state.replay import histories
from ..direct_repeated.study import check,TEACHERS
from .dedup import keep,BASES,RULES


def ceilings(engine,row,target):
    n = len(row.symbols)
    if n>12:
        return Counter(unresolved=1)
    coverage = {x for i,x in enumerate(row.symbols) if row.eligible[i]}
    result = Counter()
    for mask in range(1<<n):
        kept = tuple(i for i in range(n) if mask&(1<<i))
        run = engine.replay(keep(row,kept))
        result["subsets"] += 1
        result["cost"] += len(kept)
        if run.end!=target:
            continue
        result["any"] = 1
        if any(not row.eligible[i] and i not in kept for i in range(n)):
            continue
        if {row.symbols[i] for i in kept if row.eligible[i]}!=coverage:
            continue
        if tuple(map(bool,run.errors))!=tuple(bool(row.replay.errors[i]) for i in kept):
            continue
        result["duplicate"] = 1
    return result


def audit(archive,domain,engine,rows,record,reverse):
    (_,held),specs,data = histories(archive,domain,reverse)
    panels = {base:defaultdict(Counter) for base in BASES}
    contrasts = defaultdict(Counter)
    eligibility = Counter()
    for k in (held[::-1] if reverse else held):
        plan = specs[k][1]
        check(not plan.problems,"initial conditions")
        target = engine.replay(plan.writes)
        eligibility["tasks"] += 1
        if any(target.errors):
            eligibility["target_error"] += 1
            continue
        for t in range(4):
            index = k,t
            group = rows[index]
            observations = [data[index][name][0] for name in TEACHERS]
            if any(obs.db!=(row.replay.end==target.end) for obs,row in zip(observations,group,strict=True)):
                eligibility["mismatch"] += 1
                continue
            eligibility["valid"] += 1
            clean = all(all(row.eligible) for row in group)
            unsolved = not any(obs.db for obs in observations)
            bounds = {}
            for base in BASES:
                i,outputs = record[index,base]
                obs = observations[i]
                facts = all(obs.facts)
                if i not in bounds:
                    bounds[i] = ceilings(engine,group[i],target.end)
                    eligibility["oracle_calls"] += bounds[i]["cost"]
                    eligibility["subsets"] += bounds[i]["subsets"]
                cap = bounds[i]
                out = Counter(n=1,db=obs.db,score=obs.success,unresolved=cap["unresolved"])
                for method in ("duplicate","any"):
                    out[method+"/extra_db"] += bool(cap[method]) and not obs.db
                    out[method+"/extra"] += bool(cap[method]) and not obs.db and facts
                for rule in RULES:
                    db = outputs[rule]==target.end
                    reward = db and facts
                    if not cap["unresolved"]:
                        check(db<=bool(cap["duplicate"])<=bool(cap["any"]),"hindsight")
                    out[rule+"/db"] += int(db)
                    out[rule+"/score"] += int(reward)
                    out[rule+"/db_gain"] += db and not obs.db
                    out[rule+"/db_loss"] += obs.db and not db
                    out[rule+"/gain"] += reward and not obs.success
                    out[rule+"/loss"] += obs.success and not reward
                    contrasts[base,rule][k] += int(reward)-obs.success
                for label,take in (("all",True),("clean",clean),("unsolved",unsolved)):
                    if take:
                        panels[base][label].update(out)
    for (base,rule),by_task in contrasts.items():
        row = panels[base]["all"]
        row[rule+"/wins"] += sum(a>0 for a in by_task.values())
        row[rule+"/losses"] += sum(a<0 for a in by_task.values())
        row[rule+"/worst"] = min(by_task.values())
        row[rule+"/best"] = max(by_task.values())
    return dict(scope=eligibility,panels=panels)
