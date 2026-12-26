"""Compare task scope across the two named panels before making predictions."""
from collections import Counter,defaultdict
from hashlib import sha1,sha256
import json
from pathlib import Path
import sys

from grow_trial import dump
from teachers import HERE,require
from tele_data import ACTIONS,archive,combo,key,partition,project,TOPICS
from workflow_fit import TARGETS

LOCK = "0b0ddbc47fd6443ff7cea74393b16b8dbab0d3b6005aad1b8b39cd44df189963"


def workflow(folder):
    roster = json.loads((HERE/"workflow_sources.json").read_bytes())["files"]
    tasks,stats,data,stories = None,{},{},{}
    for name,entry in zip(TARGETS,roster,strict=True):
        raw = (folder/entry["name"]).read_bytes()
        require(len(raw)==entry["size"] and sha1(b"blob %d\0"%len(raw)+raw).hexdigest()==entry["sha"],
                "workflow input")
        root = json.loads(raw)
        del raw
        ids = {key(v["id"]):combo(v["id"]) for v in root["tasks"]}
        tasks = ids if tasks is None else tasks
        require(ids==tasks and len(ids)==len(root["tasks"]),"cohort")
        expected = {(t,n) for t in tasks for n in range(4)}
        events,requestors,calls = Counter(),Counter(),Counter()
        data[name],stories[name] = defaultdict(list),{}
        seen = set()
        for ep in root["simulations"]:
            task,trial = key(ep["task_id"]),ep["trial"]
            require((task,trial) in expected and type(trial) is int,"complete trials")
            expected.remove((task,trial))
            for msg in ep["messages"]:
                events[msg["role"]]+=1
                if msg["role"]=="tool":
                    requestors[msg["requestor"]]+=1
                if msg["role"]=="assistant":
                    calls[len(msg.get("tool_calls") or [])]+=1
            rows = list(project(ep,name))
            require(rows and all(r.source==task and r.teacher==name and len(r.x)==64 for r in rows),
                    "nonempty projected episode")
            for r in rows:
                require(r.sample not in seen,"duplicate")
                seen.add(r.sample)
            data[name][task].extend(rows)
            stories[name][task,trial]=rows
        require(not expected,"missing trial")
        selected = [r for seq in data[name].values() for r in seq]
        stats[name] = dict(episodes=len(stories[name]),events=dict(events),requests=dict(requestors),
                           assistant_calls=dict(calls),rows=len(selected),
                           tools=sum(r.y>0 for r in selected),outside=sum(r.y==len(ACTIONS) for r in selected))
        del root
    return tasks,data,stories,stats


def check(a,b):
    require(a[0]==b[0],"different task definitions")
    inventory = {}
    for topic in TOPICS:
        u,v = partition(a,topic),partition(b,topic)
        require(u.blocks==v.blocks and u.cluster==v.cluster,"split")
        inventory[topic] = dict(tasks=list(map(len,u.blocks)),panels={})
        for name in TARGETS:
            left,right = u.collect(name,2),v.collect(name,2)
            inventory[topic]["panels"][name] = [len(left),len(right)]
            require(set(a[2][name])==set(b[2][name]),"trial support")
    return dict(splits=inventory,workflow=b[3],ordinary={k:a[3][k] for k in TARGETS},
                matched_task_keys=len(b[0]),matched_episodes=sum(len(b[2][k]) for k in TARGETS),
                source_index=sha256(dump(sorted(b[0].items()))).hexdigest())


def run(ordinary,review,output):
    require(sha256((HERE/"workflow_lock.json").read_bytes()).hexdigest()==LOCK,"frozen training")
    other = archive(ordinary)
    incoming = workflow(review)
    record = check(other,incoming)
    with output.open("xb") as f:
        f.write(dump(record))


if __name__=="__main__":
    run(*map(Path,sys.argv[1:]))
