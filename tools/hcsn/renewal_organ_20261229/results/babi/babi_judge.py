"""bAbI en v1.2. Requires the sealed prediction digest before parsing labels."""
from pathlib import Path
from collections import Counter, defaultdict
from itertools import groupby
import re, os, sys, json, argparse

from babi_project import (sha, jsonb, check, corpus, project, ranked, DOMAIN, write_new)
from babi_stat import contrast

EXPECTED_TEST = "8ae68715f422b7dd8b3bf4cf2d9c69470199fc128ef8b00fa2e2b680c7596ddd"
KEY_COMMIT = "6321e05689dcb0f00b804e48d24b7be8f53cf0165f3b8ac3ea80957e624d539e"
NAME = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,47}")
HEX = re.compile(r"[a-f0-9]{64}")

def unique(pairs):
    out={}
    for k,v in pairs:
        check(k not in out,"duplicate key")
        out[k]=v
    return out

def lines(b):
    check(b and b[-1:]==b"\n","each line must have an LF terminator")
    rows=b[:-1].split(b"\n")
    check(len(rows)==20000,"need exactly 20000 lines")
    return rows

def verify(folder,seal_hash,program):
    check(HEX.fullmatch(seal_hash) and HEX.fullmatch(program),"digest format")
    raw=(folder/"seal.json").read_bytes()
    check(sha(raw)==seal_hash,"seal mismatch")
    s=json.loads(raw,object_pairs_hook=unique)
    check(s["program"]==program and s["input"]==EXPECTED_TEST,"program/input mismatch")
    check(isinstance(s["outputs"],dict) and bool(s["outputs"]),"no arms")
    pred={}
    for k,v in s["outputs"].items():
        check(NAME.fullmatch(k) and HEX.fullmatch(v),"arm name or digest")
        b=(folder/(k+".jsonl")).read_bytes()
        check(sha(b)==v,"arm digest mismatch")
        pred[k]=[json.loads(line.decode("utf8")) for line in lines(b)]
        check(all(isinstance(x,str) for x in pred[k]),"predictions must be strings")
    return s,pred

def validate_input(archive,private):
    seed=(private/"key.bin").read_bytes()
    check(sha(DOMAIN+seed)==KEY_COMMIT,"key mismatch")
    data=(private/"input.jsonl").read_bytes()
    check(sha(data)==EXPECTED_TEST,"blind projection mismatch")
    order=ranked(project(archive,"test"),seed)
    check(b"".join(jsonb(z[2]) for z in order)==data,"projection regeneration mismatch")
    return order

def keys(q):
    return tuple(q["story"]),q["question"]

def decode_labels(archive):
    # Entered only after validating all arms, test order and comparisons.
    lookup={}
    for t,_,b in corpus(archive,"test"):
        story=-1
        row=0
        for raw in b.splitlines():
            if not raw.strip():
                continue
            line,txt=raw.decode("utf8").split(" ",1)
            if int(line)==1:
                story+=1
                events=[]
            if "\t" in txt:
                q,a,_=txt.split("\t")
                check(a.strip()!="","empty reference")
                lookup[t,row]=((t,story),(tuple(events),q.strip()),a.strip())
                row+=1
            else:
                events.append(txt.strip())
        check(row==1000,"unexpected reference count")
    return lookup

def normalized(s):
    return " ".join(s.casefold().split())

def norm_key(k):
    events,q=k
    return tuple(map(normalized,events)),normalized(q)

def reconstruct(archive,order):
    labels=decode_labels(archive)
    train={keys(row) for _,_,row in project(archive,"train")}
    train_norm={norm_key(k) for k in train}
    contexts=defaultdict(Counter)
    targets=[]; tasks=[]; clusters=[]
    groups=defaultdict(list)
    seen=set()
    for i,(t,j,row) in enumerate(order):
        story,k,y=labels[t,j]
        check(keys(row)==k,"event identity mismatch")
        groups["all"].append(i)
        groups["qa%02d"%t].append(i)
        groups["train_exact" if k in train else "train_unseen"].append(i)
        groups["norm_seen" if norm_key(k) in train_norm else "norm_unseen"].append(i)
        if k not in seen:
            groups["unique_first"].append(i)
            if k not in train:
                groups["unique_unseen"].append(i)
            seen.add(k)
        contexts[k][y]+=1
        targets.append(y); tasks.append(t); clusters.append(story)
    collision={"contexts":len(contexts),"nonunique_labels":sum(len(c)>1 for c in contexts.values()),
               "deterministic_exact_upper":sum(max(c.values()) for c in contexts.values()),
               "duplicate_rows":len(targets)-len(contexts),
               "possible_exact_upper_unseen":sum(max(c.values()) for k,c in contexts.items() if k not in train)}
    return targets,tasks,clusters,dict(groups),collision

def typed(t,s):
    # qa8 expresses an unordered list. No normalization and no removal
    # of duplicate elements. qa19 always retains compass-step order.
    return sorted(s.split(",")) if t==8 else s

def arm_eval(pred,targets,tasks,groups):
    ok=[int(a==b) for a,b in zip(pred,targets,strict=True)]
    alt=[int(typed(t,a)==typed(t,b)) for t,a,b in zip(tasks,pred,targets,strict=True)]
    out={}
    for group,ix in groups.items():
        c=sum(ok[j] for j in ix)
        abstain=sum(pred[j]=="" for j in ix)
        out[group]={"n":len(ix),"correct":c,"acc":c/len(ix),"abstain":abstain,
                    "wrong_nonempty":len(ix)-c-abstain,
                    "qa8_unordered_only_correct":sum(alt[j] for j in ix)}
    q=[out["qa%02d"%k]["correct"] for k in range(1,21)]
    out["summary"]={"macro_acc":sum(q)/20_000,
                    "tasks_ge_95pct":sum(v>=950 for v in q),
                    "tasks_ge_100pct":sum(v==1000 for v in q)}
    return ok,out

def compare(a,b,pa,pb,clusters,groups):
    out={}
    for group,ix in groups.items():
        d=Counter()
        for j in ix:
            d[clusters[j]]+=a[j]-b[j]
        gain=sum(a[j]>b[j] for j in ix)
        loss=sum(a[j]<b[j] for j in ix)
        out[group]={"n":len(ix),"gain":gain,"loss":loss,"delta":gain-loss,
                    "both_correct":sum(a[j] and b[j] for j in ix),
                    "changed_strings":sum(pa[j]!=pb[j] for j in ix),
                    "cluster":contrast(d)}
    return out

def score(archive,private,folder,seal_hash,program,pairs):
    seal,pred=verify(folder,seal_hash,program)
    contrasts=[tuple(p.split("/")) for p in pairs]
    check(all(len(p)==2 and p[0] in pred and p[1] in pred and p[0]!=p[1] for p in contrasts),"bad pair")
    check(len(set(contrasts))==len(contrasts),"duplicate pair")
    order=validate_input(archive,private)
    truth,task,cluster,groups,collision=reconstruct(archive,order)
    ok={}; arms={}
    for name,rows in pred.items():
        ok[name],arms[name]=arm_eval(rows,truth,task,groups)
    pairs={a+"/"+b:compare(ok[a],ok[b],pred[a],pred[b],cluster,groups) for a,b in contrasts}
    return {"seal":seal_hash,"program":program,"input":EXPECTED_TEST,
            "prediction_sha256":seal["outputs"],"stories":len(set(cluster)),
            "collisions":collision,"arms":arms,"contrasts":pairs,
            "order_key_after_seal":(private/"key.bin").read_bytes().hex()}

def main():
    os.umask(0o077)
    p=argparse.ArgumentParser()
    p.add_argument("archive",type=Path)
    p.add_argument("private",type=Path)
    p.add_argument("predictions",type=Path)
    p.add_argument("seal_hash")
    p.add_argument("program")
    p.add_argument("result",type=Path)
    p.add_argument("comparisons",nargs="*")
    a=p.parse_args()
    x=score(a.archive,a.private,a.predictions,a.seal_hash,a.program,a.comparisons)
    print(write_new(a.result,jsonb(x)))

if __name__=="__main__":
    main()
