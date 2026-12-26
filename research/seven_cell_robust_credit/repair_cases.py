"""Read only one BFCL stage worth of labels into the optimizer-facing representation."""
from collections import Counter,defaultdict
from hashlib import sha1,sha256
import json
from pathlib import Path
import re
import subprocess
import sys

from gepa_cases import dice
from repair_native import PLAN
from sense_prepare import HERE,check,digest,dump,pin,put

SOURCE = "6ea57973c7a6097fd7c5915698c54c17c5b1b6c8"
BASE = "berkeley-function-call-leaderboard/bfcl_eval/data"
NOTE = "339a079666a35136af9aa0cb076e691c04cf77d209a6b7e72073c09b8a0c8e45"
OBJECTS = {"irrelevance":("0077629949f2d52734cef2f110b0d040d8c47554",),
           "multiple":("83643fa853e7a29a50e7303b0279284c37dd63c8","1f2f1fbfd9b7c8859ef5a92d6c18b0a6b2bc2663"),
           "parallel_multiple":("832039d6758e2569d65342b3fc9524924a03832a","52b010cb01334c98456cc3ec0886dd85d51ec284")}
W = 12


def load(root,name,answer=False):
    cmd = ["git","-C",str(root),"--no-lazy-fetch"]
    extra = "possible_answer/" if answer else ""
    ref = f"{SOURCE}:{BASE}/{extra}BFCL_v4_{name}.json"
    oid = OBJECTS[name][int(answer)]
    check(subprocess.check_output(cmd+["rev-parse",ref]).decode().strip()==oid,"BFCL snapshot")
    data = subprocess.check_output(cmd+["cat-file","blob",oid])
    check(sha1(b"blob %d\0"%len(data)+data).hexdigest()==oid,"object bytes")
    rows = [json.loads(x) for x in data.splitlines()]
    by_id = {row["id"]:row for row in rows}
    check(len(rows)==len(by_id),"repeated id")
    return by_id


def normalize(text):
    return " ".join(re.findall("[a-z0-9]+",re.sub("([a-z0-9])([A-Z])",r"\1 \2",text).lower()))


def features(text):
    return set(text.split()),{text[j:j+3] for j in range(len(text)-2)}


def question(row):
    raw = [m["content"] for turn in row["question"] for m in turn if m["role"]=="user"]
    check(len(raw)==1,"single user request")
    words = normalize(raw[0])
    w,g = features(words)
    tools = {}
    for f in row["function"]:
        body = " ".join([f["name"],f["description"],*sorted(f["parameters"]["properties"])])
        x,y = features(normalize(body))
        tools[f["name"]] = 2*dice(w,x)+dice(g,y)
    check(len(tools)==len(row["function"])>0,"tool names")
    rank = sorted(tools,key=lambda t:(-tools[t],t))
    values = [min(len(rank),12)*1024,min(len(w),48)*256,min(len(g),192)*64]
    values.extend(([tools[t] for t in rank]+[0]*W)[:W])
    return words,rank,values


def group_ids(raw):
    link = {k:k for k in raw}
    seen = {}
    def find(v):
        while link[v]!=v:
            link[v] = link[link[v]]
            v = link[v]
        return v
    for k,(text,rank,_) in raw.items():
        for z in (("q",text),("t",tuple(sorted(rank)))):
            first = seen.setdefault(z,k)
            a,b = sorted((find(first),find(k)))
            link[b] = a
    return {k:find(k) for k in raw}


def partition(groups):
    seq = {k:[] for k in "ABC"}
    for k,v in groups.items():
        h = sha256(("hepta-bf-component-v1|"+v).encode()).digest()
        seq["ABCCC"[int.from_bytes(h,"big")%5]].append(k)
    def key(k):
        return sha256(("hepta-bf-limit-v1|"+k).encode()).digest(),k
    selected = {p:sorted(v,key=key)[:128 if p!="C" else len(v)] for p,v in seq.items()}
    check(len(seq["A"])>7 and seq["B"] and seq["C"],"empty set")
    return selected,{p:len(v)-len(selected[p]) for p,v in seq.items()}


def mask(rank,wanted):
    extra = len(wanted-set(rank[:W]))
    return sum(1<<i for i,t in enumerate(rank[:W]) if t in wanted)+(((1<<extra)-1)<<W)


def extract(root,phase,dest):
    check(phase in ("A","B","C") and digest(HERE/"REPAIR_PLAN.md")==PLAN and
          digest(HERE/"REPAIR_STRUCTURE.md")==NOTE,"plan")
    raw,domain,keys = {},{},{}
    for name in OBJECTS:
        block = load(root,name)
        keys[name] = set(block)
        for k,row in block.items():
            check(k not in raw,"global id")
            raw[k] = question(row)
            domain[k] = name
    group = group_ids(raw)
    parts,trimmed = partition(group)
    index = {k:p for p,seq in parts.items() for k in seq}
    components = {p:{group[k] for k in v} for p,v in parts.items()}
    tools = {p:{t for k in v for t in raw[k][1]} for p,v in parts.items()}
    common = {}
    for a,b in ("AB","AC","BC"):
        check(not components[a]&components[b],"shared component")
        common[a+b] = len(tools[a]&tools[b])
    needed = set(parts["A"]+parts[phase])
    y = {}
    for name in OBJECTS:
        answers = load(root,name,True) if name!="irrelevance" else None
        if answers is not None:
            check(answers.keys()==keys[name],"response pairing")
        for k in keys[name]&needed:
            goal = set()
            if answers is not None:
                truth = answers[k]["ground_truth"]
                check(truth and all(isinstance(m,dict) and len(m)==1 for m in truth),"function sets")
                goal = {t for m in truth for t in m}
            y[k] = mask(raw[k][1],goal)
    check(set(y)==needed,"scope")
    rows,groups,support = [],[],[]
    for k in parts[phase]:
        _,rank,z = raw[k]
        choices = []
        for j,ref in enumerate(parts["A"]):
            if group[k]!=group[ref]:
                distance = sum(abs(a-b) for a,b in zip(z,raw[ref][2],strict=True))
                choices.append((distance,j,ref))
        nearest = sorted(choices)[:7]
        check(len(nearest)==7 and all(index[r]=="A" for _,_,r in nearest),"reference count")
        values = [(2**30//(4096+d),y[r]) for d,_,r in nearest]
        denom = sum(w for w,_ in values)
        votes = [16*sum(w for w,a in values if (a>>j)&1)//denom if j<len(rank) else -1
                 for j in range(W)]
        rows.append([votes,y[k],values[0][1]&((1<<min(W,len(rank)))-1)])
        groups.append(domain[k])
        support.append([j for _,j,_ in nearest])
    # Class is supplied for reporting only. A optimization gets no class or identity keys.
    payload = dict(phase=phase,groups=dict(bfcl=rows))
    if phase=="C":
        payload["classes"] = groups
    data = dump(payload)
    put(dest,data)
    return dict(source=SOURCE,objects=OBJECTS,plan=PLAN,note=NOTE,code=digest(HERE/"repair_cases.py"),
        phase=phase,n=len(rows),packet=pin(data),components=pin(dump(group)),total_components=len(set(group.values())),
        largest=max(Counter(group.values()).values()),used_components={p:len(v) for p,v in components.items()},
        counts={p:len(v) for p,v in parts.items()},trimmed=trimmed,shared_tools=common,
        ids=pin(dump(parts)),neighbors=pin(dump(support)),classes=Counter(groups),
        missing=sum(z>>W!=0 for _,z,_ in rows),candidates=Counter(sum(u>=0 for u in v) for v,_,_ in rows))


if __name__=="__main__":
    print(json.dumps(extract(Path(sys.argv[1]),sys.argv[2],Path(sys.argv[3])),sort_keys=True,indent=2))
