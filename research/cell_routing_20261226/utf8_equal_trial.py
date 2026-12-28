"""Exact equal-byte controls, new panels, and causal suffix expert ablations."""
from collections import defaultdict
from hashlib import sha256
from math import fsum
import multiprocessing as mp
from pathlib import Path
import sys

from massive_panel import LANG,body,digest,require
from utf8_equal import prepare
from utf8_equal_samples import samples
from utf8_parallel import panel,train_one
from utf8_suffix import Cell,calculate,table,fingerprint,lengths

EPS=1.e-8
EQ="d0b7babb53dff7170dff415f3d77e868852508b213e70c41589280b4299fd916"


def initializer(tasks):
    global models
    models=[Cell(native,table(seq)) for native,seq in tasks]


def score(task):
    text,j=task
    return calculate(models,text,j)


def analyze(rows,extended):
    n=sum(a for a,r,c in rows)
    require(n>0,"coverage")
    rates={k:fsum(z[1][k] for z in rows)/n for k in rows[0][1]}
    use=sum(lengths(z[0])[0] for z in rows)
    require(use<=n*10,"touches")
    checks={}
    failure=[]
    def compare(a,b,key,strict):
        diff=[r[b]-r[a] for _,r,_ in rows]
        w=sum(d>EPS for d in diff)
        l=sum(d< -EPS for d in diff)
        checks[a+"-"+b]=[w,l]
        if rates[a]>rates[b] or w<l or (strict and (rates[a]==rates[b] or w==l)):
            failure.append(key+"/"+a+"-"+b)
    for m in ("g","h"):
        for c in (m+"4",m+"same"):
            compare(m+"new",c,"add" if extended else "old",extended)
        if extended:
            compare(m+"new","f","add",True)
    compare("hnew","gnew","suffix",True)
    if extended:
        for c in ("h4","f"):
            compare("omit",c,"omit",True)
    if use*2>n*10:
        failure.append("budget")
    if rates["sparse"]-rates["hnew"]>.02:
        failure.append("sparse")
    return dict(n=len(rows),octets=n,touches=use,rate=rates,pairs=checks,fail=failure,
                max_extra=max(r["sparse"]-r["f"] for _,r,c in rows))


def summarize(part,test,pool,root):
    ids,words,keep,classes=test
    tasks=[(w,i%10 if part!="b" else -1) for i,w in enumerate(words)]
    rows=pool.map(score,tasks,chunksize=25)
    groups=defaultdict(list)
    for (_,j),row,clean in zip(tasks,rows,keep,strict=True):
        tags=[LANG[j],"old" if j<4 else "new"] if j>=0 else ["b"]
        for t in tags:
            groups[t].append(row)
            if clean:
                groups["clean/"+t].append(row)
    require(len(groups)==(2 if part=="b" else 24),"all groups")
    report={}
    for k,g in groups.items():
        tag=k.split("/")[-1]
        report[k]=analyze(g,tag=="new" or tag in LANG[4:])
    raw=body([keep,rows])
    if root:
        with (root/(part+".scores")).open("xb") as f:
            f.write(raw)
    return dict(n=len(words),eligible=sum(keep),classes=classes,ids=digest(ids),
                phrases=digest(words),rows=sha256(raw).hexdigest(),profiles=report)


def trial(lib,archive,clinc,prior,ref,save=None):
    seq,data=prepare(lib,archive,prior)
    require(sha256(ref.read_bytes()).hexdigest()==EQ and body(data)+b"\n"==ref.read_bytes(),"inputs")
    raw,_,_=panel(archive)
    all_text=seq+raw[1:]
    tasks=[]
    marks=[]
    for w in all_text:
        model,native=train_one((lib,w))
        tasks.append((model,w))
        marks.append(dict(raw=native,suffix=fingerprint(table(w))))
    tests=samples(archive,clinc,sum(all_text,[]))
    results={}
    with mp.get_context("spawn").Pool(4,initializer,(tasks,)) as pool:
        for k,t in tests.items():
            results[k]=summarize(k,t,pool,save)
            print(k,results[k]["n"],results[k]["eligible"],file=sys.stderr,flush=True)
    return dict(models=marks,panels=results)


if __name__=="__main__":
    sys.stdout.buffer.write(body(trial(*map(Path,sys.argv[1:])))+b"\n")
