"""Grouped BFCL transfer. Features see only question text, sorted tools and old A votes."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

from context_cases import assign,encode,old,reference,records,tasks,visible
from context_score import goals
from repair_cases import dice,features,normalize
from sense_prepare import HERE,check,digest,dump,pin,put

PLAN = "9dd5c502eb7daa707beb8342f5158f726dce5f7e9bae61091587554cefadc950"
PRIOR = "edac4f00d3eaf17c66f3ccdba6599b6560c378926ebbeaa89655180eeecf7fc9"


def split(root):
    check(digest(HERE/"SET_VALUE_PLAN.md")==PLAN,"design")
    source = json.loads((HERE/"context_inputs.json").read_bytes())
    old_rows,ids,origins = old(root)
    raw,names = tasks(root)
    group,parts = assign(old_rows,raw)
    check(pin(dump(parts))==source["split"] and pin(dump(group))==source["components"],"preregistered data")
    counts = Counter(group[k] for k in parts["reserve"])
    stress,extent = counts.most_common(1)[0]
    check(len(counts)==268 and extent==583 and sum(v==583 for v in counts.values())==1,"held component")
    partition = dict(A=parts["X"],B=[],C=[],S=[],R=[])
    for k in parts["reserve"]:
        g = group[k]
        number = int.from_bytes(sha256(("hepta-set-value-v1|"+g).encode()).digest(),"big")%3
        partition["S" if g==stress else "BCR"[number]].append(k)
    unique = {p:{group[k] for k in ks} for p,ks in partition.items()}
    check(sum(map(len,unique.values()))==len(set.union(*unique.values())),"common group")
    check(all(seq==sorted(seq) and seq for seq in partition.values()),"phase order")
    return raw,names,group,partition,reference(root,old_rows,ids,origins)


def ratio(a,b):
    return 4096*a//max(b,1)


def lexical(user,row):
    w,g = features(user)
    tools = {}
    for item in row["function"]:
        name = item["name"]
        attrs = sorted(item["parameters"].get("properties") or {})
        docs = [name,item.get("description") or ""," ".join(attrs)]
        desc = " ".join(docs)
        full = features(normalize(desc))
        order = 2*dice(w,full[0])+dice(g,full[1])
        output = [order,len(attrs)]
        for text in [desc,*docs]:
            a,b = features(normalize(text))
            shared = len(w&a)
            output.extend([dice(w,a),dice(g,b),shared,len(a),ratio(shared,len(w)),
                           ratio(shared,len(a)),int(a<=w and bool(a)),len(g&b)])
        if name not in tools or tools[name][0]<order:
            tools[name] = output
    return tools


def vector(row,item,refs):
    text,rank,z = item
    check(visible(row)==item,"features")
    by_name = lexical(text,row)
    check(rank==sorted(by_name,key=lambda x:(-by_name[x][0],x)),"similarity rank")
    votes,near = encode(item,refs)
    cols = list(z)+votes+[(near>>j)&1 for j in range(12)]
    weights = [by_name[t][0] for t in rank[:12]]+[0]*13
    for j in range(12):
        cols.extend([weights[0]-weights[j],weights[j]-weights[j+1],int(j<len(rank))])
        cols.extend(by_name[rank[j]] if j<len(rank) else [0]*34)
    check(len(cols)==483 and all(type(x) is int for x in cols),"vector schema")
    return [cols,votes]


def cases(root,phase,dest):
    check(phase in ("A","B","C","S"),"allowed phase")
    raw,names,groups,parts,refs = split(root)
    keys = parts[phase]
    docs = {}
    for name in sorted(set(names[k] for k in keys)):
        block = records(root,name,False)
        for k in keys:
            if names[k]==name:
                docs[k] = block[k]
    inputs = [vector(docs[k],raw[k],refs) for k in keys]
    payload = dict(inputs=inputs)
    if phase=="A":
        y = goals(root,keys,raw,names)
        labels = [y[k] for k in keys]
        prior = json.loads((HERE/"context_score.json").read_bytes())["transfer"]
        check(pin(dump(labels))==prior["reference"] and prior["aligned"]==PRIOR and max(labels)<4096,
              "only exposed X labels")
        payload["labels"] = labels
    output = dump(payload)
    put(dest,output)
    sizes = {p:len(v) for p,v in parts.items()}
    pcounts = {p:len({groups[k] for k in v}) for p,v in parts.items()}
    return dict(phase=phase,plan=PLAN,code=digest(HERE/"set_value_cases.py"),partition=pin(dump(parts)),
        sizes=sizes,columns=483,components=pcounts,packet=pin(output),order=pin(dump(keys)),
        empty=sum(not raw[k][1] for k in keys),truncated=sum(len(raw[k][1])>12 for k in keys),
        blank=sum(not raw[k][0] for k in keys))


if __name__=="__main__":
    print(json.dumps(cases(Path(sys.argv[1]),sys.argv[2],Path(sys.argv[3])),indent=2,sort_keys=True))
