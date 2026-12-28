"""Paired one-sweep calls to two native trainers. Outputs contain no raw prompts."""
from collections import Counter,defaultdict
from dataclasses import dataclass
from hashlib import sha256
from math import fsum
from pathlib import Path
from random import Random
from struct import pack
from time import perf_counter_ns as clock
import json
import sys

from block_sources import SIZES,TEXT_LANGS,examples,letters,prefix,synthetic,trajectory
from context_checks import Full
from context_edit import Edit,Editor
from context_reference import Context,scores
from massive_panel import body,digest,require

EPOCHS=dict(edit=(1,2,4,8),bp=(1,4,8,16,32))


@dataclass(frozen=True)
class Task:
    v: int
    d: int
    w: tuple
    lessons: tuple
    tests: dict


def table_task(index,label):
    weights,pairs,laws=synthetic(index)
    law=laws[label]
    train=tuple((*x,law[x]) for x in pairs[:48])
    test=tuple((*x,law[x]) for x in pairs[48:])
    runs=tuple((x,trajectory(law,x,16)) for x in pairs[48:])
    return Task(8,4,weights,train,{label:(test,runs)})


def language_task(index,n,text):
    rng=Random(52828000+index)
    weights=tuple(rng.uniform(-.25,.25) for _ in range(28*8*3))
    train=tuple(p for s in prefix(text["train"],n) for p in examples(s))
    tests={}
    for lang in TEXT_LANGS:
        group=text["groups"][lang]
        rows=tuple(r for s in group for r in examples(s))
        runs=tuple((letters(s[:2]),letters(s[2:7])) for s in group if len(s)>=7)
        tests[lang]=rows,runs
    require(len(train)==text["details"]["train"][str(n)]["events"] and
            len(train)<=8192,"text size")
    return Task(28,8,weights,train,tests)


def backoff(task):
    bins=defaultdict(Counter)
    for a,b,y in task.lessons:
        for key in ((a,b),(b,),()):
            bins[key][y]+=1
    def predict(a,b):
        g=bins.get((a,b)) or bins.get((b,)) or bins[()]
        return [g[k]/g.total() for k in range(task.v)]
    return predict


def evaluate(task,w,machine):
    if w is None:
        predict=backoff(task)
    else:
        def predict(a,b):
            return scores(w,task.v,task.d,a,b)
    vectors={(a,b):predict(a,b) for a in range(task.v) for b in range(task.v)}
    best={x:max(range(task.v),key=z.__getitem__) for x,z in vectors.items()}
    def assess(rows):
        require(len(rows)>0,"empty loss")
        total=0
        sums=[]
        for (a,b,y),count in Counter(rows).items():
            total+=count*int(best[a,b]==y)
            sums.append(count*fsum((v-(k==y))**2 for k,v in enumerate(vectors[a,b])))
        return dict(rows=len(rows),loss=fsum(sums)/(2*len(rows)),hits=total)
    sequences={}
    def sequence(x,length):
        if (x,length) not in sequences:
            gold=trajectory(best,x,length)
            if w is not None:
                f=Context(task.v,task.d,w,(),length,x)
                code,raw=machine(f)
                require(code==0 and f.parse(raw)==(w,gold),"cold decoder")
            sequences[x,length]=gold
        return sequences[x,length]
    test={}
    for key,(rows,runs) in task.tests.items():
        same=[]
        for x,y in runs:
            result=sequence(x,len(y))
            same.append(sum(a==b for a,b in zip(result,y,strict=True)))
        require(same and len({len(y) for _,y in runs})==1,"rollout")
        test[key]=dict(**assess(rows),starts=len(same),symbols=sum(same),
                       exact=same.count(len(runs[0][1])),steps=len(runs[0][1]))
    return dict(train=assess(task.lessons),test=test)


def pair(task,seed,edit,bp):
    reference=evaluate(task,None,None)
    initial=evaluate(task,task.w,bp)
    result=dict(backoff=reference,initial=initial)
    times={}
    for method in (("bp","edit") if seed%2 else ("edit","bp")):
        machine,frame=(edit,Edit) if method=="edit" else (bp,Context)
        w=task.w
        elapsed=0
        for epoch in range(1,max(EPOCHS[method])+1):
            start=clock()
            request=frame(task.v,task.d,w,task.lessons)
            code,data=machine(request)
            if not code:
                w,_=request.parse(data)
            elapsed+=clock()-start
            if code:
                require(code==3 and method=="bp","unexpected native failure")
                result[method+"_failure"]=dict(epoch=epoch,status=code)
                break
            if epoch in EPOCHS[method]:
                key=method+str(epoch)
                times[key]=elapsed
                result[key]=dict(**evaluate(task,w,bp),state=sha256(data).hexdigest(),
                    active=[sum(a!=b for a,b in zip(task.w[i:i+task.v*task.d],
                                                    w[i:i+task.v*task.d],strict=True))
                            for i in range(0,len(w),task.v*task.d)])
    return dict(seed=seed,init=sha256(pack(f"<{len(task.w)}d",*task.w)).hexdigest(),
                lessons=digest(task.lessons),values=result,ns=times)


def run(name,path,edit,bp,folder):
    folder.mkdir()
    if name in ("cp","random"):
        work=((i,table_task(i,name)) for i in range(24))
    else:
        n=int(name)
        require(n in SIZES,"size")
        source=Path(path).read_bytes()
        require(sha256(source).hexdigest()==CORPUS,"data")
        data=json.loads(source)
        work=((i,language_task(i,n,data)) for i in range(4))
    for i,task in work:
        item=pair(task,i,edit,bp)
        with (folder/f"{i:02}.json").open("xb") as f:
            f.write(body(item)+b"\n")
        print(name,i,item["ns"].get("edit8"),item["ns"].get("bp32"),flush=True)


CORPUS="85d2d7487b69509ef8b16482d8363aecc07358587a924f1013483d788070039f"
if __name__=="__main__":
    run(sys.argv[1],sys.argv[2],Editor(sys.argv[3]),Full(sys.argv[4]),Path(sys.argv[5]))
