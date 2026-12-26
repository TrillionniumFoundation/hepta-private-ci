"""Summaries after scoring. Local comparisons never reach the learner."""
from collections import Counter
from datetime import datetime
from itertools import combinations
from pathlib import Path
import json
from prefix import PINS,root,task_root
from .study import bit,check,IDS,TEACHERS


def describe(ep):
    users,tools,calls,text,visible = [],[],[],[],[]
    for msg in ep["messages"]:
        who = msg["role"]
        items = tuple((row["name"],row.get("arguments")) for row in msg.get("tool_calls") or ())
        if who=="user":
            if items:
                continue
            users.append(msg.get("content"))
        elif who=="tool":
            check(msg.get("requestor") in ("assistant","user"),"visibility")
            if msg["requestor"]=="user":
                continue
        elif who=="assistant":
            tools.append(tuple(x[0] for x in items))
            calls.append(items)
            text.append((msg.get("content"),items))
        else:
            raise ValueError("message role")
        visible.append((who,msg.get("content"),items))
    return dict(first=root(users[0]) if users else None,users=root(users),tool_names=root(tools),
                calls=root(calls),assistant=root(text),visible=root(visible),
                seed=ep.get("seed"),success=bit(ep),
                start=datetime.fromisoformat(ep["start_time"]),end=datetime.fromisoformat(ep["end_time"]))


def paired(pairs):
    result = Counter()
    for a,b in pairs:
        for scope in ("all",)+( ("successful",) if a["success"] and b["success"] else () ):
            result[scope] += 1
            for name in ("first","users","tool_names","calls","assistant","visible","seed"):
                if a[name] is None or b[name] is None:
                    result[scope+"_missing_"+name] += 1
                elif a[name]==b[name]:
                    result[scope+"_same_"+name] += 1
        result["first_ends_before_second"] += a["end"]<=b["start"]
        result["first_starts_before_second"] += a["start"]<b["start"]
    return dict(result)


def metadata(archive,domain,keys):
    panels,env = [],[]
    for teacher in TEACHERS:
        [name] = [n for n in PINS if n.startswith(teacher+"-") and "_"+domain+"_" in n]
        obj = json.loads((Path(archive)/name).read_bytes())
        details = obj["info"]
        env.append({k:root(details[k]) if k in details else None for k in
                    ("environment_info","user_info","git_commit","seed","max_steps","max_errors")})
        selected = {task_root(domain,t["id"]):t for t in obj["tasks"]}
        check(all(k in selected for k in keys),"task declarations")
        panels.append(selected)
    result = {name:dict(present=sum(x[name] is not None for x in env),
                        distinct=len({x[name] for x in env if x[name] is not None})) for name in env[0]}
    for field in ("initial_state","user_scenario","evaluation_criteria","task"):
        match = missing = 0
        for k in keys:
            values = [entry[k] if field=="task" else entry[k].get(field) for entry in panels]
            if None in values:
                missing += 1
            else:
                match += len({root(v) for v in values})==1
        result[field] = dict(matched=match,missing=missing,total=len(keys))
    return result


def audit(archive,domain,tasks,runs):
    describe_all = {k:[[describe(v) for v in choices] for choices in rows] for k,rows in tasks.items()}
    stats = dict(keys=len(tasks),metadata=metadata(archive,domain,tasks),within={},cross={},primary={})
    for i,t in enumerate(TEACHERS):
        stats["within"][t] = paired((v[i][a],v[i][b]) for v in describe_all.values()
                                    for a,b in combinations(range(4),2))
    for a,b in combinations(IDS,2):
        stats["cross"][TEACHERS[a]+"-"+TEACHERS[b]] = paired(
            (v[a][j],v[b][j]) for v in describe_all.values() for j in range(4))
    aligned = distinct = 0
    earlier = []
    by_teacher = []
    for k,panel in describe_all.items():
        path = runs[k]["primary"][0][0]
        old = [panel[i][t] for t,i in enumerate(path[:3])]
        final = panel[path[-1]][3]
        aligned += max(a["end"] for a in old)<=final["start"]
        distinct += len({v["seed"] for v in old+[final] if v["seed"] is not None})==4
        earlier.extend((v,final) for v in old)
        by_teacher.append((panel[path[-1]][path.index(path[-1])],final))
    stats["primary"] = dict(previous_vs_final=paired(earlier),same_teacher=paired(by_teacher),
                            completed_before_final=aligned,distinct_four_seeds=distinct)
    return stats
