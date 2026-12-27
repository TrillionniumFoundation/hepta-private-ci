"""Numeric cues from the public visible prefix. No identifier is used as a feature."""

import json
import re

from batch_view import visible,TEACHERS,DOMAINS,TOOLS
from intent_fit import data
from room_data import check,digest
from site_data import HERE,read

KEYS="orders reservations items passengers flights products options payment_methods".split()
WORDS="one two three four five six seven eight nine ten eleven twelve".split()
TYPES=("L","LT","LU","LTU")
# Only direct noun matches in method names allow the direct-copy control.
SINGULAR=dict(zip(KEYS,"order reservation item passenger flight product option payment_method".split(),strict=True))


def amounts(text):
    raw=text.lower()
    words=set(re.findall(r"[a-z]+",raw))
    digits=set(re.findall(r"\b[0-9]{1,2}\b",raw))
    cues={f"n{n}" for n,w in enumerate(WORDS,1) if str(n) in digits or w in words}
    spans=re.findall("[0-9]{4,}",raw)
    return cues|{f"d{min(13,len(spans))}",f"z{min(13,len(set(spans)))}"}


def lists(m):
    content=m.get("content")
    if isinstance(content,str):
        try:
            content=json.loads(content)
        except (RecursionError,ValueError):
            return {}
    if not isinstance(content,dict):
        return {}
    return {k:min(13,len(content[k])) for k in KEYS if isinstance(content.get(k),list)}


def prefix(messages):
    prev=None
    recent=set()
    users=set()
    prior={}
    past=set()
    last={}
    since=0
    for m in messages:
        if not visible(m):
            continue
        role=m["role"]
        if role=="user":
            recent=amounts(m.get("content") or "")
            users.update(recent)
            since=0
        if role=="tool":
            since=min(13,since+1)
            last=lists(m)
            past.update(last.items())
            prior.update(last)
        if role=="assistant" and prev in ("user","tool"):
            t={f"c{since}"}
            for name,entries in (("r",prior.items()),("p",past),("l",last.items())):
                t.update(f"{name}.{key}.{n}" for key,n in entries)
            u={"r."+s for s in recent}|{"p."+s for s in users}
            yield frozenset(t),frozenset(u),dict(prior)
        prev=role


def direct(d,method,prior,otherwise):
    words=TOOLS[d][method].split("_")
    for k,w in SINGULAR.items():
        if (w in words or k in words) and 2<=prior.get(k,0)<=12:
            return prior[k]
    return otherwise


def expanded(recent,t,u,key):
    def extra(tag,x):
        if tag not in key:
            return set()
        return {f"{tag}{i}.{a}" for i in range(4) for a in x}
    return frozenset(recent|extra("T",t)|extra("U",u))


def observations(root,d,train):
    rows,views,meta=data(root,d,train)
    ids=read(HERE/"batch_inputs.json")
    domain=DOMAINS[d]
    context=[]
    for teacher in TEACHERS:
        name,=[k for k in ids if k.startswith(teacher+"-") and "_"+domain+"_" in k]
        raw=(root/name).read_bytes()
        check(digest(raw)==ids[name],"same pinned episodes")
        episodes=json.loads(raw)["simulations"]
        def task(ep):
            return digest(f"cell-v1/{domain}/{ep['task_id']}".encode())
        order=sorted({task(ep) for ep in episodes})
        cut=len(order)*2//3
        owners=set(order[:cut] if train else order[cut:])
        for ep in episodes:
            if task(ep) not in owners or (train and ep["reward_info"]["reward"]!=1):
                continue
            for t,u,prior in prefix(ep["messages"]):
                row=rows[len(context)]
                check((row.task,row.trial,row.source)==(task(ep),ep["trial"],teacher),"same step")
                context.append((t,u,prior))
    check(len(context)==len(rows),"step count")
    return rows,views["L"],context,meta


def cases():
    u=dict(role="user",content="two 3, 040432 040432 040433 2x")
    a=dict(role="assistant",content="one")
    t=dict(role="tool",requestor="assistant",content='{"items":[],"orders":[0,1]}')
    b=dict(a,tool_calls=[{}]*8)
    hidden=dict(t,requestor="user",content='{"orders":[4,5,6]}')
    c=list(prefix([u,a,t,hidden,b,dict(u,content="five"),a]))
    check(c[0]==next(prefix([u,b])) and c[1]==list(prefix([u,b,t,a]))[1],"causal")
    check(c[0][1]=={h+"."+k for h in ("p","r") for k in ("n2","n3","d3","z2")},"number")
    check(c[2][2]=={"items":0,"orders":2} and "r.n5" in c[2][1] and "p.n2" in c[2][1]
          and "r.n2" not in c[2][1] and "c0" in c[2][0],"history")
    check(direct(1,6,c[2][2],5)==2 and direct(1,7,c[2][2],5)==5,"direct")
    check(lists(dict(t,content={"orders":list(range(99))}))=={"orders":13},"clamp")
    check(lists(dict(t,content="malformed"))=={},"malformed")
