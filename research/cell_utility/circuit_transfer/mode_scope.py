"""Check all public simulator modes and their observable action support without evaluating any student."""
from collections import Counter,defaultdict
from hashlib import sha1,sha256
import json
from pathlib import Path
import sys

from grow_trial import dump
from roles_input import events
from teachers import HERE,require,prefix
from tele_data import ACTIONS,TOPICS,combo,key,partition,project
from workflow_fit import TARGETS

PLAN="a4826c054d0be068fac274166df6d984d963b85c197097dc1ef16da8189e4792"
INDEX="3281878c43991e1450f091c60585657591fa390efd030c7840ddb38659768b69"
LOCK="feaec6ea8a1da4961f40ec7842eebc1ce97b9d59ac3cf3a44a3abc7ca5e8b1ed"
MODES=("op","no-user","no-user-op")
DOMAINS=("ordinary","workflow")


def read(file,size,sha):
    b=file.read_bytes()
    require(len(b)==size and sha1(b"blob %d\0"%len(b)+b).hexdigest()==sha,"object")
    return json.loads(b)


def sources():
    raw=(HERE/"mode_sources.json").read_bytes()
    require(sha256(raw).hexdigest()==INDEX and sha256((HERE/"MODE_PLAN.md").read_bytes()).hexdigest()==PLAN
            and sha256((HERE/"roles_lock.json").read_bytes()).hexdigest()==LOCK,"locked files")
    catalog=json.loads(raw)["items"]
    require(len(set(p["sha"] for p in catalog))==len(catalog)==12,"objects")
    idx={(p["domain"],p["mode"],p["teacher"]):p for p in catalog}
    require(set(idx)=={(d,m,t) for d in DOMAINS for m in MODES for t in TARGETS},"complete")
    return idx


def tasks(obj):
    a={key(v["id"]):(combo(v["id"]),prefix.root(v)) for v in obj["tasks"]}
    require(len(a)==len(obj["tasks"])==114,"task inventory")
    return a


def original(tele,wf):
    refs={}
    for domain in DOMAINS:
        first=domain=="ordinary"
        idx=json.loads((HERE/("tele_sources.json" if first else "workflow_sources.json")).read_bytes())
        entries=[idx["objects"][i] for i in (1,3)] if first else idx["files"]
        for teacher,f in zip(TARGETS,entries,strict=True):
            d=read((tele if first else wf)/f["name"],f["bytes" if first else "size"],f["git_blob" if first else "sha"])
            info=d["info"]
            refs[domain,teacher]=(tasks(d),info["agent_info"]["llm"],info["git_commit"],info["environment_info"]["domain_name"])
            del d
    return refs


def scan(folder,entry,reference):
    d=read(folder/entry["name"],entry["size"],entry["sha"])
    teacher=entry["teacher"]
    baseline,name,revision,policy=reference
    here=tasks(d)
    require(set(here)==set(baseline) and
            all(v[0]==baseline[k][0] for k,v in here.items()),"task alignment")
    info=d["info"]
    agent=info["agent_info"]
    env=info["environment_info"]
    require(agent["llm"]==name and info["num_trials"]==4 and
            info["git_commit"]==revision and env["domain_name"]==policy,"configuration")
    records=defaultdict(list)
    extra={}
    expected={(task,j) for task in here for j in range(4)}
    roles,requestors,initial,calls,actual=Counter(),Counter(),Counter(),Counter(),Counter()
    no_steps=missing=0
    for ep in d["simulations"]:
        task,trial=key(ep["task_id"]),ep["trial"]
        require(type(trial) is int and (task,trial) in expected,"episode")
        expected.remove((task,trial))
        initial[ep["messages"][0]["role"]]+=1
        for m in ep["messages"]:
            role=m["role"]
            roles[role]+=1
            if role=="tool":
                requestors[m["requestor"]]+=1
            elif role=="assistant":
                for c in m.get("tool_calls") or []:
                    calls[c["name"]]+=1
        pairs=list(zip(project(ep,teacher),events(ep,teacher),strict=True))
        no_steps+=int(not pairs)
        for r,(sid,trigger,block) in pairs:
            require(sid==r.sample and sid not in extra and trigger==r.x[0] and r.source==task,"causal")
            records[task].append(r)
            extra[sid]=block
            actual[r.y]+=1
        missing+=sum(m["role"]=="assistant" for m in ep["messages"])-len(pairs)
    require(not expected and missing+len(extra)==roles["assistant"],"episode coverage")
    for task in here:
        records.setdefault(task,[])
    out=dict(tasks=len(here),episodes=len(d["simulations"]),same_body=sum(v==baseline[k] for k,v in here.items()),
             initial=initial,roles=roles,requestors=requestors,empty_episodes=no_steps,unscored=missing,
             rows=len(extra),outside=actual[14],tools=len(extra)-actual[0],
             assistant_calls=sum(calls.values()),outside_calls=sum(n for k,n in calls.items() if k not in ACTIONS),
             outside_names=len(set(calls)-set(ACTIONS)),multi=sum(r.parallel for rows in records.values() for r in rows),
             agent=agent["implementation"],user=info["user_info"]["implementation"],
             simulator=revision,has_tool_definitions=bool(env.get("tool_defs")))
    grouping={k:v[0] for k,v in here.items()}
    out["held"]={}
    for topic in TOPICS:
        targets=[k for k,v in grouping.items() if v[0]==topic]
        rows=[r for task in targets for r in records[task]]
        out["held"][topic]=dict(tasks=len(targets),supported=sum(bool(records[k]) for k in targets),
                n=len(rows),user=sum(r.x[0]==0 for r in rows),tools=sum(r.y>0 for r in rows),
                outside=sum(r.y==14 for r in rows))
    return grouping,records,extra,out


def load_mode(source,refs,folder,domain,mode):
    grouping=None
    obs,table,report={},{},{}
    for teacher in TARGETS:
        g,records,extra,out=scan(folder,source[domain,mode,teacher],refs[domain,teacher])
        if grouping is None:
            grouping=g
        require(grouping==g and obs.keys().isdisjoint(extra),"pair")
        obs.update(extra)
        table[teacher]=records
        report[teacher]=out
    corpus=(grouping,table,{},report)
    students={t:partition(corpus,t) for t in TOPICS}
    return students,obs,report


def main(tele,wf,folder,out):
    pinned=sources()
    refs=original(tele,wf)
    reports={}
    for domain in DOMAINS:
        for mode in MODES:
            studies,obs,report=load_mode(pinned,refs,folder,domain,mode)
            reports[domain+"_"+mode]=report
    record=dict(reports=reports,plan=PLAN,source=INDEX,previous=LOCK,
                implementation=sha256((HERE/"mode_scope.py").read_bytes()).hexdigest())
    with out.open("xb") as f:
        f.write(dump(record))


if __name__=="__main__":
    main(*map(Path,sys.argv[1:]))
