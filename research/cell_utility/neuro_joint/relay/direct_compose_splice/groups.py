"""Measure additional support beyond one-source editing and within-teacher repeats."""
from collections import Counter
from dataclasses import dataclass
from itertools import combinations
from prefix import root
from ..direct_compose_parts.parts import assess
from ..direct_compose_state.replay import histories
from ..direct_repeated.study import check,TEACHERS
from .search import search,MODES


@dataclass(frozen=True)
class Source:
    obs: object
    accepted: tuple
    writes: int
    clean: bool


def prepare(engine,history,key,stats):
    _,specs,data = history
    plan = specs[key][1]
    stats["tasks"] += 1
    if plan.problems:
        stats["unsupported"] += 1
        return None,{}
    target = engine.replay(plan.writes)
    stats["target_writes"] += len(plan.writes)
    if any(target.errors):
        stats["target_failure"] += 1
        return None,{}
    sources = {}
    for name in TEACHERS:
        for trial in range(4):
            obs,trace = data[key,trial][name]
            if trace.problems:
                stats["unsupported_trace"] += 1
                continue
            replay = engine.replay(trace.writes)
            stats["replay_writes"] += len(trace.writes)
            if (replay.end==target.end)!=obs.db:
                stats["mismatch"] += 1
                continue
            accepted = tuple(a for a,actual,err in zip(trace.writes,trace.responses,replay.errors,strict=True)
                             if not actual and not err)
            clean = len(accepted)==len(trace.writes)
            stats["accepted"] += len(accepted)
            stats["eligible"] += 1
            stats["clean"] += clean
            sources[name,trial] = Source(obs,accepted,len(trace.writes),clean)
    return target.end,sources


def evaluate(engine,target,triple):
    out = Counter(n=1,charged=3)
    if target is None or None in triple:
        out["excluded"] += 1
        return out
    obs = [s.obs for s in triple]
    aligned,prior = assess(obs)
    check(prior is not None,"unsupported score")
    out["opening"] += aligned["opening"]
    out["clean"] += all(i.clean for i in triple)
    out["valid"] += 1
    out["writes"] += sum(s.writes for s in triple)
    out["accepted"] += sum(len(s.accepted) for s in triple)
    out["single"] += prior["single"]
    out["db"] += prior["any_db"]
    out["pooled"] += prior["pooled"]
    if prior["any_db"]:
        return out
    out["searched"] += 1
    streams = [s.accepted for s in triple]
    good = not prior["missing_fact"]
    maximum = max(s.writes for s in triple)
    out["budget"] += maximum
    result = search(engine,streams,target,maximum)
    out.update(candidates=result.candidates,operations=result.operations,
               invalid=result.invalid,cut=result.cut)
    if not good:
        out["missing_fact"] += 1
    hit = result.lengths
    for k in MODES:
        if k in hit:
            out[k+"/db"] += 1
            out[k+"/steps"] += hit[k]
            out[k+"/repeated"] += result.repeats[k]
            out[k+"/excess"] += result.beyond_one[k]
            out[k+"/reward"] += good
            out[k+"/empty"] += hit[k]==0
            out[k+"/length_"+str(hit[k])] += 1
        elif result.cut:
            out[k+"/unknown_db"] += 1
            out[k+"/unknown_reward"] += good
    for k in ("weave","pool"):
        for control in ("prune","reorder"):
            if control in hit:
                continue
            prefix = k+"_over_"+control
            if result.cut:
                out[prefix+"/unknown_db"] += 1
                out[prefix+"/unknown_reward"] += good
            elif k in hit:
                out[prefix+"/db"] += 1
                out[prefix+"/reward"] += good
                out[prefix+"/same_opening_reward"] += good and aligned["opening"]
                out[prefix+"/clean_reward"] += good and all(i.clean for i in triple)
    return out


def collect(engine,history,keys,reverse):
    pre = Counter()
    schedules = dict(matched=[[(n,i) for n in TEACHERS] for i in range(4)])
    for n in TEACHERS:
        schedules[n] = [[(n,i) for i in order] for order in combinations(range(4),3)]
    reports = {label:{k:Counter() for k in ("all","clean","opening")} for label in schedules}
    for key in (keys[::-1] if reverse else keys):
        target,sources = prepare(engine,history,key,pre)
        for label,orders in schedules.items():
            tasks = {k:Counter() for k in reports[label]}
            for order in orders:
                group = evaluate(engine,target,[sources.get(it) for it in order])
                tasks["all"].update(group)
                for k in ("clean","opening"):
                    if group[k]:
                        tasks[k].update(group)
            for k,row in tasks.items():
                if row["n"]:
                    totals = reports[label][k]
                    totals.update(row)
                    totals["represented_tasks"] += row["valid"]>0
                    for field in MODES+("weave_over_reorder","pool_over_reorder"):
                        if row[field+"/db"]:
                            totals[field+"/task_db"] += 1
                        if row[field+"/reward"]:
                            totals[field+"/task_reward"] += 1
    return dict(pre=pre,panels=reports,keys=root(keys))


def study(archive,domain,engine,reverse):
    start = engine.initial()
    history = histories(archive,domain,reverse)
    parts = dict(zip(("train","held"),history[0],strict=True))
    out = {label:collect(engine,history,keys,reverse) for label,keys in parts.items()}
    check(start==engine.initial(),"shared base mutated")
    return out
