"""Make a label-limited task table. The optimizer only receives the resulting A file."""
from hashlib import sha1,sha256
import json
from pathlib import Path
import re
import subprocess
import sys

from gepa_native import PLAN
from sense_prepare import HERE,check,digest,dump,pin

TAU = "9daa383b5fe51615248e320759c86a9e100ba5fa"
PAIRS = {
    "retail":("8b20704a17aa1940b1e58668f89dcef2ddaeeea3","e95a9f898b2d1f6568ea8faec78edc3767ce747d"),
    "airline":("c83cce155671e66a6bf07450fd2845fe0eb1f229","ea4ff5e3f5e3d97ca391846a6e8dd9eb3437dc80")
}


def load(root,domain):
    git = ["git","-C",str(root),"--no-lazy-fetch"]
    out = []
    for name,oid in zip(("split_tasks","tasks"),PAIRS[domain],strict=True):
        ref = f"{TAU}:data/tau2/domains/{domain}/{name}.json"
        check(subprocess.check_output(git+["rev-parse",ref]).decode().strip()==oid,"snapshot")
        data = subprocess.check_output(git+["cat-file","blob",oid])
        check(sha1(b"blob %d\0"%len(data)+data).hexdigest()==oid,"task object")
        out.append(json.loads(data))
    split,raw = out
    tasks = {str(x["id"]):x for x in raw}
    check(len(tasks)==len(raw),"task identifiers")
    train = sorted(map(str,split["train"]),key=lambda x:sha256(
        f"hepta-tau-role-v1|{domain}|{x}".encode()).digest())
    parts = dict(A=[x for j,x in enumerate(train) if j%4],B=train[::4],C=list(map(str,split["test"])))
    keys = sum(parts.values(),[])
    check(set(keys)==set(map(str,split["base"])) and len(set(keys))==len(keys)
          and set(keys)<=tasks.keys(),"split")
    return tasks,parts


def item(task):
    instruction = (task.get("user_scenario") or {}).get("instructions") or {}
    reason = instruction if isinstance(instruction,str) else instruction.get("reason_for_call") or ""
    actions = (task.get("evaluation_criteria") or {}).get("actions")
    if actions is None:
        return None
    check(isinstance(reason,str) and isinstance(actions,list),"official task schema")
    names = {a["name"] for a in actions if a.get("requestor","assistant")=="assistant"}
    words = re.findall("[a-z0-9]+",reason.lower())
    text = " ".join(words)
    return set(words),{text[i:i+3] for i in range(len(text)-2)},names


def dice(left,right):
    return (8192*len(left&right))//max(1,len(left)+len(right))


def encode(row,refs,tools,excluded):
    x,y,target = row
    dist = []
    for j,(a,b,gold) in enumerate(refs):
        if j!=excluded:
            weight = (1+dice(x,a)+dice(y,b))**2
            dist.append((weight,j,gold))
    top = sorted(dist,key=lambda v:(-v[0],v[1]))[:7]
    check(len(top)==7,"neighbors")
    mass = sum(w for w,_,_ in top)
    votes = [(16*sum(w for w,_,gold in top if tool in gold))//mass for tool in tools]

    def bits(names):
        known = sum((tool in names)<<j for j,tool in enumerate(tools))
        extra = len(names-set(tools))
        return known+(((1<<extra)-1)<<len(tools))

    return [votes,bits(target),bits(top[0][2])]


def make(root,domain,phase):
    tasks,parts = load(root,domain)
    refs = [row for key in parts["A"] if (row:=item(tasks[key])) is not None]
    tools = sorted({t for row in refs for t in row[2]})
    members = [row for key in parts[phase] if (row:=item(tasks[key])) is not None]
    output = []
    same = 0
    missing = 0
    for j,row in enumerate(members):
        omit = j if phase=="A" else None
        output.append(encode(row,refs,tools,omit))
        same += any(row[:2]==ref[:2] for i,ref in enumerate(refs) if i!=omit)
        missing += bool(row[2]-set(tools))
    check(0<len(output)<=128 and 1<=len(tools)<=128,"task extent")
    meta = dict(phase=phase,assigned=len(parts[phase]),labeled=len(output),
          missing_actions=len(parts[phase])-len(output),missing_reason=sum(not row[0] for row in members),
          unknown_tools=missing,repeat_input=same,labels=len(tools),vocabulary=pin(dump(tools)),
          ids=pin(dump(parts[phase])),rows=pin(dump(output)),truth_empty=sum(not row[2] for row in members))
    return output,meta


def export(root,phase,dest):
    check(phase in ("A","B","C") and digest(HERE/"GEPA_PLAN.md")==PLAN,"frozen")
    packet = {}
    meta = {}
    for name in PAIRS:
        packet[name],meta[name] = make(root,name,phase)
    data = dump(dict(phase=phase,groups=packet,meta=meta))
    with dest.open("xb") as out:
        out.write(data)
    return dict(phase=phase,meta=meta,packet=pin(data),source=digest(HERE/"gepa_cases.py"),upstream=TAU)


if __name__=="__main__":
    print(json.dumps(export(Path(sys.argv[1]),sys.argv[2],Path(sys.argv[3])),sort_keys=True,indent=2))
