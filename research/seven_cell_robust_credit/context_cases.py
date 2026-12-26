"""Create a numeric, unlabeled fixture from grouped live questions. Only A task answers enter."""
from collections import Counter,defaultdict
from hashlib import sha1,sha256
import json
from pathlib import Path
import subprocess
import sys

from repair_cases import (BASE,OBJECTS,SOURCE,W,dice,features,group_ids,load,mask,normalize,
                          partition,question)
from sense_prepare import HERE,check,digest,dump,pin,put

MODEL = "59550c112b69566118fea43a4c44086418a4d5fc2546e48ed2cfe27af572dd14"
LIVE = {
   "simple":("e8f4b8d33c07753affc77bfc4a646f94109de5af","2c4778cee08e5ce7b236861de9a927d3ea7cde1f"),
   "multiple":("b7c108f2edc86563fd3e1363e5f6fd961452d142","b2f4c71547d3a534e2e40231db14943bfa81cc74"),
   "parallel":("fb88e7e7f12cb0e557750a043833bab87c6f98b1","2b62cca73e4b6877e2026934e667d0781d9978e9"),
   "parallel_multiple":("54997d2e1fa4061d5701f6f42079c95102f8c09e","df36b6020f21ef6f38ebb4a8c6e90206915985af"),
   "irrelevance":("547f60220b546ea5c864815dbb310b2f46ec0f43",)
}


def records(root,source,answer=False):
    oid = LIVE[source][int(answer)]
    prefix = "possible_answer/" if answer else ""
    ref = f"{SOURCE}:{BASE}/{prefix}BFCL_v4_live_{source}.json"
    git = ["git","-C",str(root),"--no-lazy-fetch"]
    check(subprocess.check_output(git+["rev-parse",ref]).decode().strip()==oid,"file pin")
    blob = subprocess.check_output(git+["cat-file","blob",oid])
    check(sha1(b"blob %d\0"%len(blob)+blob).hexdigest()==oid,"file contents")
    rows = [json.loads(x) for x in blob.splitlines()]
    obj = {r["id"]:r for r in rows}
    check(len(rows)==len(obj),"id pairing")
    return obj


def old(root):
    raw,names = {},{}
    for tag in OBJECTS:
        for k,row in load(root,tag).items():
            raw[k] = question(row)
            names[k] = tag
    parts,_ = partition(group_ids(raw))
    check(len(raw)==640 and pin(dump(parts))==json.loads((HERE/"repair_input_A.json").read_bytes())["ids"],
          "reference split")
    return raw,parts["A"],names


def reference(root,raw,ids,names):
    y = {}
    for tag in OBJECTS:
        data = load(root,tag,True) if tag!="irrelevance" else None
        for k in ids:
            if names[k]==tag:
                goals = {t for group in data[k]["ground_truth"] for t in group} if data is not None else set()
                y[k] = mask(raw[k][1],goals)
    check(len(y)==len(ids)==128,"reference")
    return [(raw[k][2],y[k]) for k in ids]


def visible(row):
    utterances = [m["content"] for turn in row["question"] for m in turn if m["role"]=="user"]
    check(utterances and all(isinstance(s,str) for s in utterances),"user text")
    text = normalize(" ".join(utterances))
    w,g = features(text)
    options = {}
    for f in row["function"]:
        name = f["name"]
        body = " ".join([name,f.get("description") or "",*sorted(f["parameters"].get("properties") or {})])
        a,b = features(normalize(body))
        options[name] = max(2*dice(w,a)+dice(g,b),options.get(name,0))
    rank = sorted(options,key=lambda v:(-options[v],v))
    vector = [min(W,len(rank))*1024,min(len(w),48)*256,min(len(g),192)*64]
    vector += ([options[t] for t in rank]+[0]*W)[:W]
    return text,rank,vector


def components(raw):
    # Empty normalized text does not by itself establish equality. Names remain complete.
    separate = {k:(text or ("blank",k),rank,z) for k,(text,rank,z) in raw.items()}
    return group_ids(separate)


def assign(old_data,raw):
    texts = {s for s,_,_ in old_data.values() if s}
    sets = {tuple(sorted(r)) for _,r,_ in old_data.values()}
    groups = components(raw)
    overlap = {groups[k] for k,(s,r,_) in raw.items() if s in texts or tuple(sorted(r)) in sets}
    parts = defaultdict(list)
    for k,g in groups.items():
        number = int.from_bytes(sha256(("hepta-bf-live-x-v1|"+g).encode()).digest(),"big")%4
        parts["excluded" if g in overlap else "X" if not number else "reserve"].append(k)
    ordered = {k:sorted(parts[k]) for k in ("excluded","X","reserve")}
    check(len({groups[k] for k in ordered["X"]}&{groups[k] for k in ordered["reserve"]})==0,"shared group")
    return groups,ordered


def encode(item,refs):
    _,rank,z = item
    n = min(len(rank),W)
    dist = sorted((sum(abs(x-y) for x,y in zip(z,p,strict=True)),i) for i,(p,_) in enumerate(refs))[:7]
    weights = [(2**30//(4096+d),refs[i][1]) for d,i in dist]
    denom = sum(w for w,_ in weights)
    votes = [16*sum(w for w,g in weights if g&(1<<j))//denom if j<n else -1 for j in range(W)]
    return [votes,weights[0][1]&((1<<n)-1)]


def tasks(root):
    raw,names = {},{}
    for tag in LIVE:
        for k,row in records(root,tag).items():
            check(k not in raw,"unique example")
            raw[k],names[k] = visible(row),tag
    return raw,names


def prepare(root,output):
    check(digest(HERE/"context_fit.json")==MODEL,"prior model")
    old_data,ids,source = old(root)
    refs = reference(root,old_data,ids,source)
    raw,names = tasks(root)
    groups,parts = assign(old_data,raw)
    selected = parts["X"]
    check(selected,"group count")
    data = dump([encode(raw[k],refs) for k in selected])
    put(output,data)
    return dict(code=digest(HERE/"context_cases.py"),model=MODEL,inputs=LIVE,source=SOURCE,
        total=len(raw),split=pin(dump(parts)),lengths={p:len(v) for p,v in parts.items()},
        components=pin(dump(groups)),n_components=len(set(groups.values())),
        groups={p:len({groups[k] for k in v}) for p,v in parts.items()},
        largest=max(Counter(groups.values()).values()),packet=pin(data),
        zero_inputs=sum(not q for q,r,z in raw.values()),zero_tools=sum(not r for q,r,z in raw.values()),
        classes=Counter(names[k] for k in selected),empty=sum(not raw[k][0] for k in selected),
        sizes=Counter(len(raw[k][1]) for k in selected),references=pin(dump(refs)))


if __name__=="__main__":
    print(json.dumps(prepare(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
