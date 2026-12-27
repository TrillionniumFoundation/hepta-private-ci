"""Match same-task triples and independently re-evaluate parsed writes."""
import json
from collections import Counter, defaultdict
from dataclasses import dataclass, replace
from hashlib import sha256
from pathlib import Path
from prefix import PINS, TOOLS, root, split, task_root
from ..direct_repeated.study import TEACHERS,check
from ..direct_compose_parts.parts import assess,extract
from .simulator import Action, WRITES


@dataclass(frozen=True)
class PathData:
    writes: tuple
    responses: tuple
    problems: tuple
    counts: Counter


def collect(domain,task,episode=None):
    writes,responses,problems = [],[],[]
    counts = Counter()
    allowed = set(TOOLS[domain].split())
    if domain=="retail":
        allowed.add("get_item_details")

    def take(a,response=None):
        counts["calls"] += 1
        if a.get("requestor","assistant")!="assistant":
            problems.append("requestor")
            return
        name = a.get("name")
        if name not in allowed:
            problems.append("unknown")
            return
        if response and response.get("execution_status")=="rejected":
            counts["rejected"] += 1
            return
        if name not in WRITES[domain]:
            counts["nonwriting"] += 1
            return
        if not isinstance(a.get("arguments"),dict):
            problems.append("arguments")
            return
        counts["writes"] += 1
        counts["method/"+name] += 1
        writes.append(Action(name,a["arguments"]))
        if response is not None:
            responses.append(bool(response.get("error",False)))

    if episode is None:
        start = task.get("initial_state") or {}
        if any(v is not None for v in start.values()):
            problems.append("initialization")
        spec = task.get("evaluation_criteria")
        if not spec:
            problems.append("no_spec")
        else:
            if spec.get("env_assertions"):
                problems.append("assertions")
            if spec.get("actions") is None and spec.get("env_assertions") is None:
                problems.append("no_state_test")
            for a in spec.get("actions") or ():
                take(a)
    else:
        records = iter(episode["messages"])
        for message in records:
            calls = message.get("tool_calls") or ()
            if message["role"]=="tool":
                problems.append("unmatched_reply")
            if calls and message["role"]!="assistant":
                problems.append("role")
            counts["parallel_messages"] += len(calls)>1
            for a in calls:
                reply = next(records,None)
                if not (reply and reply.get("role")=="tool" and a.get("id") is not None
                        and reply.get("id")==a["id"] and reply.get("requestor","assistant")=="assistant"):
                    problems.append("response_pair")
                    continue
                take(a,reply)
    return PathData(tuple(writes),tuple(responses),tuple(problems),counts)


def histories(archive,domain,reverse):
    data = defaultdict(dict)
    specs = {}
    for name in (TEACHERS[::-1] if reverse else TEACHERS):
        f, = [s for s in PINS if s.startswith(name+"-") and f"_{domain}_" in s]
        path = Path(archive)/f
        check(path.stat().st_size<=32*1024**2,"size")
        raw = path.read_bytes()
        check(sha256(raw).hexdigest()==PINS[f],"archive")
        doc = json.loads(raw)
        check(doc["info"]["git_commit"]=="c30d59aaa71c65f9b9eb6a8f8636b48945028fcf","history")
        tasks = {t["id"]:t for t in doc["tasks"]}
        for e in doc["simulations"]:
            task = tasks[e["task_id"]]
            obs,_ = extract(task,e)
            check(not obs.reasons,"component mismatch")
            key = task_root(domain,e["task_id"])
            if key not in specs:
                specs[key] = (obs.task,collect(domain,task))
            check(obs.task==specs[key][0],"different task")
            group = data[key,e["trial"]]
            check(name not in group,"duplicate")
            group[name] = (obs,collect(domain,task,e))
    check(len(data)==4*len(specs),"episode count")
    check(all(set(data[key,i])==set(TEACHERS) for key in specs for i in range(4)),"incomplete")
    return split(sorted(specs)),specs,data


def parsed(counter,path):
    counter.update(path.counts)
    counter.update("exclude/"+x for x in path.problems)
    counter["scanned"] += 1
    counter["unsupported"] += bool(path.problems)
    counter["no_writes"] += not path.writes
    counter["max_writes"] = max(counter["max_writes"],len(path.writes))


def compare(counter,obs,flag,mode):
    value = flag and all(obs.facts)
    counter[f"{mode}/state/{int(obs.db)}{int(flag)}"] += 1
    counter[f"{mode}/score/{int(obs.success)}{int(value)}"] += 1
    return replace(obs,db=flag,success=value)


def group_summary(totals,group,primary,restored,clean):
    aligned,raw = assess(group)
    check(raw is not None,"archived score")
    totals["all"] += 1
    totals["original_extra"] += raw["extra"]
    totals["original_single"] += raw["single"]
    if len(primary)!=len(group):
        totals["excluded"] += 1
        totals["excluded_extra"] += raw["extra"]
        return
    for tag,items in (("retain",primary),("rollback",restored),("clean",primary if clean else ())):
        if not items:
            continue
        _,score = assess(items)
        totals[tag+"/n"] += 1
        totals[tag+"/opening"] += aligned["opening"]
        for k in ("single","joint","pooled","whole_gain","fact_gain","extra"):
            totals[tag+"/"+k] += score[k]
        totals[tag+"/same_extra"] += score["extra"] and raw["extra"]
        totals[tag+"/same_opening_extra"] += score["extra"] and aligned["opening"]
        totals[tag+"/original_extra"] += raw["extra"]


def execute(engine,history,keys,reverse,witnesses):
    _,specs,data = history
    per = {name:Counter() for name in TEACHERS}
    gold,groups = Counter(),Counter()
    for key in (keys[::-1] if reverse else keys):
        plan = specs[key][1]
        parsed(gold,plan)
        target = None
        if not plan.problems:
            candidate = engine.replay(plan.writes)
            if any(candidate.errors):
                gold["failed"] += 1
                gold.update("error/"+x for x in candidate.errors if x)
            else:
                gold["valid"] += 1
                target = candidate.end
                gold["no_change"] += not target
        for trial in range(4):
            group,primary,restored = [],[],[]
            clean = True
            for name in TEACHERS:
                obs,path = data[key,trial][name]
                group.append(obs)
                stats = per[name]
                parsed(stats,path)
                if path.problems:
                    continue
                for method in {a.name for a in path.writes}:
                    order = (key,trial,name)
                    if method not in witnesses or order<witnesses[method][0]:
                        witnesses[method] = (order,path.writes)
                if target is None:
                    stats["invalid_gold"] += 1
                    continue
                first = engine.replay(path.writes)
                second = engine.replay(path.writes,rollback=True)
                match = first.end==target
                other = second.end==target
                stats["evaluated"] += 1
                stats["errored"] += any(first.errors)
                stats["partial_calls"] += first.partial
                stats["mutations"] += first.mutation_steps
                stats["rollback_diff"] += first.end!=second.end
                stats["rollback_flip"] += match!=other
                stats["rollback_diff_same_check"] += first.end!=second.end and match==other
                stats["recorded_errors"] += sum(path.responses)
                mismatch = sum(bool(e)!=b for e,b in zip(first.errors,path.responses,strict=True))
                stats["response_error_disagreement"] += mismatch
                stats.update("error/"+e for e in first.errors if e)
                primary.append(compare(stats,obs,match,"retain"))
                restored.append(compare(stats,obs,other,"rollback"))
                keep = not any(first.errors) and not any(path.responses) and match==obs.db
                clean &= keep
                stats["clean"] += keep
            group_summary(groups,group,primary,restored,clean)
    return dict(tasks=len(keys),keys=root(keys),gold=gold,teachers=per,groups=groups)


def study(archive,domain,engine,reverse):
    first = engine.initial()
    history = histories(archive,domain,reverse)
    parts = dict(zip(("train","held"),history[0],strict=True))
    witnesses = {}
    out = {name:execute(engine,history,keys,reverse,witnesses) for name,keys in parts.items()}
    exercised = set()
    for _,actions in witnesses.values():
        engine.audit(actions)
        exercised.update(a.name for a in actions)
    check(set(witnesses)==exercised,"coverage")
    check(first==engine.initial(),"base state changed")
    out.update(base=first,full_copy_methods=sorted(witnesses),unseen=sorted(engine.allow-exercised))
    return out
