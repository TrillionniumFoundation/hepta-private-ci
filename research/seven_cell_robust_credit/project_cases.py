"""Independent, stage-limited transfer of the prior encoder to pre-registered service domains."""
from hashlib import sha1,sha256
import json
from pathlib import Path
import subprocess
import sys

from gepa_cases import TAU,encode,item
from sense_prepare import HERE,check,digest,dump,pin

FROZEN = "a5cdcd09dfc67a6cf2af1d536b8a31914a4d6739b72ada6052e2cc4bf30579f9"
SOURCES = {
    "telecom":("a5b01687eaaa5c669f792bff33c0d6ec13be36fd","6f41a5e3489e187fa247d729706509d8250a31c1"),
    "intake":("1d7a6333c67c854e0cfc7c77e750bf7bebce98fa","29afbd55a924056fdb958385fd4da9940bcfb602")
}


def load(repo,name):
    git = ["git","-C",str(repo),"--no-lazy-fetch"]
    raw = []
    for k,oid in zip(("split_tasks","tasks"),SOURCES[name],strict=True):
        src = f"{TAU}:data/tau2/domains/{name}/{k}.json"
        check(subprocess.check_output(git+["rev-parse",src]).decode().strip()==oid,"version")
        data = subprocess.check_output(git+["cat-file","blob",oid])
        check(sha1(b"blob %d\0"%len(data)+data).hexdigest()==oid,"input")
        raw.append(json.loads(data))
    split,tasks = raw
    if name=="intake":
        check(isinstance(tasks,dict) and set(tasks)=={"tasks"},"intake wrapper")
        tasks = tasks["tasks"]
    check(isinstance(tasks,list),"task array")
    by = {str(record["id"]):record for record in tasks}
    check(len(by)==len(tasks),"unique tasks")
    def order(x):
        return sha256(f"hepta-tau-role-v1|{name}|{x}".encode()).digest()
    if name=="intake":
        keys = sorted(map(str,split["base"]),key=order)
        train,test = keys[:140],keys[140:]
    else:
        train = sorted(map(str,split["train"]),key=order)
        test = list(map(str,split["test"]))
    check(set(train+test)==set(map(str,split["base"])) and
          len(set(train+test))==len(train)+len(test) and set(train+test)<=by.keys(),"partition")
    return by,dict(A=[x for j,x in enumerate(train) if j%4],B=train[::4],C=test)


def prepare(repo,name,phase):
    by,parts = load(repo,name)
    base = [q for v in parts["A"] if (q:=item(by[v])) is not None]
    tools = sorted({tool for _,_,labels in base for tool in labels})
    active = [q for v in parts[phase] if (q:=item(by[v])) is not None]
    features = [(v[0],v[1]) for v in base]
    meta = dict(assigned=len(parts[phase]),labeled=len(active),width=len(tools),ids=pin(dump(parts[phase])),
        vocabulary=pin(dump(tools)),missing_actions=len(parts[phase])-len(active),
        empty_input=sum(not row[0] for row in active),empty_goal=sum(not row[2] for row in active),
        distinct_input=len({(frozenset(w),frozenset(t)) for w,t,_ in active}),
        distinct_goal=len({frozenset(r[2]) for r in active}),unknown=sum(bool(r[2]-set(tools)) for r in active),
        repeat=sum(any(r[:2]==v for j,v in enumerate(features) if phase!="A" or i!=j)
                   for i,r in enumerate(active)))
    ok = len(base)>=8 and bool(tools) and bool(active)
    rows = [encode(row,base,tools,i if phase=="A" else None) for i,row in enumerate(active)] if ok else []
    check(len(tools)<=128 and len(active)<=128,"kernel extent")
    return rows,dict(meta,assessable=ok,features=pin(dump(rows)))


def export(repo,phase,dest):
    check(phase in ("A","B","C") and digest(HERE/"JOINT_PLAN.md")==FROZEN,"design")
    data = {}
    notes = {}
    for name in SOURCES:
        data[name],notes[name] = prepare(repo,name,phase)
    raw = dump(dict(groups=data,phase=phase))
    with dest.open("xb") as f:
        f.write(raw)
    return dict(phase=phase,task=pin(raw),meta=notes,plan=FROZEN,
                sources={k:digest(HERE/k) for k in ("project_cases.py","gepa_cases.py")})


def verify(file,phase):
    note = json.loads((HERE/f"project_input_{phase}.json").read_bytes())
    task = json.loads(file.read_bytes())
    check(digest(file)==note["task"] and note["phase"]==task["phase"]==phase and
          note["plan"]==digest(HERE/"JOINT_PLAN.md")==FROZEN,"stage")
    for k,value in note["sources"].items():
        check(digest(HERE/k)==value,"pinned encoder")
    return task["groups"],note["meta"]


if __name__=="__main__":
    print(json.dumps(export(Path(sys.argv[1]),sys.argv[2],Path(sys.argv[3])),sort_keys=True,indent=2))
