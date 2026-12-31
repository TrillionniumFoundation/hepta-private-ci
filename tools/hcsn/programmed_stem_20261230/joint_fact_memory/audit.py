"""Independent post-seal token parser and finite information accounting for the English replay."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from data import tasks,sha,encode,exclusive,need,D,TEMP
from collections import Counter,defaultdict
import json

def parse_line(s):
    v=s[:-1].lower().split()
    if s.endswith("?"):
        if v[1]=="was":return ("before",v[3],v[-1])
        return ("now",v[-1],"")
    person=v[0]
    j=v.index("the")
    action={"grabbed":"take","got":"take","picked":"take","took":"take",
            "put":"drop","left":"drop","discarded":"drop","dropped":"drop"}.get(v[1],"go")
    return (action,person,v[j+1])

def norm(facts,q):
    # Rebind only the people, objects and rooms present in this observation.
    dictionaries=[{}, {}, {}]
    def key(group,text):
        values=dictionaries[group]
        return values.setdefault(text,len(values)+1)
    code=[]
    for verb,x,y in facts+[q]:
        if verb=="now":
            obj=(x in ("apple","football","milk"))
            code.extend((4,int(obj),key(int(obj),x),0))
        elif verb=="before":
            code.extend((4,1,key(1,x),key(2,y)))
        elif verb=="go":
            code.extend((1,0,key(0,x),key(2,y)))
        else:
            code.extend((2 if verb=="take" else 3,0,key(0,x),key(1,y)))
    return bytes(code),dictionaries[2]

def decode(data):
    hist=defaultdict(list)
    def move(x,y):
        if not hist[x] or hist[x][-1]!=y:hist[x].append(y)
    held={}
    for raw in data.decode().splitlines():
        number,line=raw.split(" ",1)
        if number=="1":
            history=[]
            held.clear();hist.clear()
        public=line.split("\t",1)[0].strip()
        verb,x,y=q=parse_line(public)
        if verb=="go":
            move(x,y)
            for obj,p in held.items():
                if p==x:move(obj,y)
        elif verb in ("take","drop"):
            if verb=="take":
                need(y not in held)
                held[y]=x
            else:need(held.pop(y)==x)
            if hist[x]:move(y,hist[x][-1])
        else:
            path=hist[x][::-1]
            depth=(path.index(y)+2) if y else 1
            token=path[depth-1]
            yield history[:],q,token,depth
            continue
        history.append(q)

def independently():
    seal=json.loads((D/"SEALED.json").read_bytes())
    results=json.loads((D/"RESULTS.json").read_bytes())
    seen=set()
    for task,_,raw in tasks("en","train"):
        for facts,q,_,_ in decode(raw):
            seen.add(norm(facts,q)[0])
    need(len(seen)==seal["training_signatures"])
    slices={}
    counts=Counter()
    grouping=defaultdict(Counter)
    stats=Counter()
    for task,_,raw in tasks("en","test"):
        tag=f"en_{task}"
        need(seal["sources"][tag]==seal["sources"][f"en-10k_{task}"])
        data=(TEMP/"predictions"/tag).read_bytes()
        need(sha(data)==seal["sources"][tag]["predictions"])
        saved=json.loads(data)
        depth_count=Counter()
        gold=[line.split("\t")[1].strip() for line in raw.decode().splitlines() if "\t" in line]
        for i,(facts,q,token,depth) in enumerate(decode(raw)):
            record=saved[i]
            code,_=norm(facts,q)
            need(sha(code)==record["signature"] and not record["conflict"])
            need(gold[i]==token)
            pred=record["pred"]
            for arm in ("dictionary","attention","hia","q24"):need(pred[arm]==token)
            for d in (1,2,4):
                need(pred["depth"+str(d)]==(token if depth<=d else None))
            depth_count[depth]+=1
            counts.update(total=1,unique=int(code not in seen))
            seen.add(code)
            k,rooms=norm(facts[-8:],q)
            label=rooms.get(token)
            grouping[k][label]+=1
            stats["absent"]+=int(label is None)
            stats["absent_exact"]+=int(label is None and pred["attention8"]==token)
            stats["visible_rejected"]+=int(label is not None and pred["attention8"] is None)
        need(sum(depth_count.values())==len(saved)==len(gold)==1000)
        slices[tag]=dict(sorted(depth_count.items()))
    need(counts["unique"]==results["en"]["fresh"]["n"])
    for _,_,raw in tasks("en-10k","test"):
        for facts,q,_,_ in decode(raw):
            need(norm(facts,q)[0] in seen)
    best=0
    for c in grouping.values():
        best+=max([v for k,v in c.items() if k is not None] or [0])
    return dict(prefixes=dict(counts),required_depth=slices,conditional=dict(stats),
                canonical_windows=len(grouping),visible_equivariant_oracle=best)
if __name__=="__main__":
    info=independently()
    print(info)
    if sys.argv[1:]==["--write"]:exclusive(D/"AUDIT.json",encode(info))
    else:need(encode(info)==(D/"AUDIT.json").read_bytes())
