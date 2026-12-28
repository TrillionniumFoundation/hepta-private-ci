"""Confirm the historical split and form a new test slice for the prefix mixture."""
from collections import defaultdict
from hashlib import sha256
from math import fsum
from pathlib import Path
import json
import sys

from clinc_panel import OUT,TEST,TRAIN,VALID,extract
from hazard_input import extract as previous
from hazard_replay import inputs
from massive_panel import LANG,body,digest,order,read,require,tidy,views
from utf8_content import encode,train
from utf8_content_archive import check
from utf8_guard import Head,score,summary


def reserve(path):
    docs=read(path)
    meta,old=views(docs)
    prior,_=previous(path)
    known={n for pairs in meta["ids"].values() for n,k in pairs}
    groups=[[] for _ in meta["actions"]]
    for i,(part,domain,label,t) in docs[LANG[0]].items():
        k=meta["actions"].index(label)
        if part=="test":
            groups[k].append(i)
        elif part=="train":
            # The action study used another reserve in the train partition.
            # Include every train translation in this duplicate flag.
            old.extend(docs[lang][i][-1] for lang in LANG)
    rows=[]
    for k,ids in enumerate(groups):
        seq=sorted(ids,key=order)
        for i in seq[4:48]:
            known.add(int(i))
            old.extend(docs[lang][i][-1] for lang in LANG)
        rows.extend([int(i),k] for i in seq[48:64])
    rows.sort(key=lambda v:order(str(v[0])))
    require(len(rows)==len({n for n,k in rows}-known)>0 and
            {n for n,k in prior["selection"]}.issubset(known),"held out")
    history=set(map(tidy,old))
    words=[]
    for n,k in rows:
        for lang in LANG:
            part,domain,label,t=docs[lang][str(n)]
            require(part=="test" and label==meta["actions"][k]
                    and domain==meta["domains"][meta["owners"][k]],"alignment")
            words.append(t)
    return rows,words,[tidy(w) not in history for w in words]


def baseline(src):
    _,texts,c=extract(src)
    stop=TRAIN+VALID+TEST
    known=set(map(tidy,c+texts[:stop]))
    words=texts[stop:]
    require(len(words)==OUT==1000,"out of scope")
    return words,[tidy(w) not in known for w in words]


def aggregate(rows):
    require(len(rows)>0,"nonempty")
    result=summary(rows)
    return dict(strings=len(rows),octets=sum(r["n"] for r in rows),models=result,
                regret_local=max(r["loss"]["mix"]-r["loss"]["local"] for r in rows),
                regret_native=max(r["loss"]["mix"]-r["loss"]["native"] for r in rows),
                regret_untrained=max(r["loss"]["mix"]-r["loss"]["untrained"] for r in rows),
                identity=max(r["error"] for r in rows))


def profiles(head,a,b):
    out={}
    for name,(panel,clean) in zip(("A","B"),(a,b),strict=True):
        rows=[score(head,w) for w in panel]
        groups=defaultdict(list)
        for j,(r,safe) in enumerate(zip(rows,clean,strict=True)):
            keys=[LANG[j%10],"seen" if j%10<4 else "transfer"] if name=="A" else ["B"]
            for key in keys:
                groups[key].append(r)
                if safe:
                    groups["clean/"+key].append(r)
        out.update({k:aggregate(v) for k,v in groups.items()})
    return out


def criteria(t):
    problems=defaultdict(list)
    for prefix in ("","clean/"):
        for name in (*LANG,"B"):
            k=prefix+name
            m=t["178"][k]["models"]
            for ctrl in ("local","global","untrained"):
                if m["mix"]["rate"]>=m[ctrl]["rate"] or m[ctrl]["wins"]<=m[ctrl]["losses"]:
                    problems[ctrl].append(k)
        for name in ("seen","transfer","B"):
            k=prefix+name
            rates=[t[n][k]["models"]["mix"]["rate"] for n in ("22","44","89","178")]
            if any(a<=b for a,b in zip(rates,rates[1:])):
                problems["growth"].append(k)
    return {k:problems[k] for k in ("local","global","untrained","growth")}


def study(a,b):
    prior=json.loads(check())
    training,_=inputs(a)
    require(digest(training)==prior["training"],"same train")
    cells=[training[j:j+178] for j in range(0,len(training),178)]
    ids,words,keep=reserve(a)
    oos,mask=baseline(b)
    result={}
    for n in (22,44,89,178):
        table=train(encode([w for cell in cells for w in cell[:n]]))
        require(sha256(table.raw()).hexdigest()==prior["sizes"][str(n)]["table"],"native agreement")
        result[str(n)]=profiles(Head(table),(words,keep),(oos,mask))
        print("stage",n,file=sys.stderr,flush=True)
    return dict(selection=ids,a=digest(words),b=digest(oos),clean_a=digest(keep),clean_b=digest(mask),
                scales=result,failures=criteria(result))


if __name__=="__main__":
    sys.stdout.buffer.write(body(study(*map(Path,sys.argv[1:])))+b"\n")
