"""One generation per interpreter. Only S and the current A prefix can provide target labels."""
from hashlib import sha256
from pathlib import Path
import json,os,resource,sys
from lineage_source import check,digest,wire
from reg123_route import measured
from reg123_weight import native as rank_native,evaluate
from reg124_freeze import ids,GEN,data,rows,COUNT
from reg124_fixed import encode,decode,source,features,controls
from reg125_update import native,ADAPT,FIXED,learn,compile_table,maskof

EXPERTS=("old_lr","archive_lr","batch_lr","archive_trees","old_vote","batch_vote","old_rank","batch_trees")
SUP=("full_lr","full_trees")
BASIC=("parent","qwen")
METHODS=ADAPT+FIXED+EXPERTS+SUP+BASIC
TARGET=[i for g in GEN for k in ("b","c") for i in ids(g,k)]
START={kind:[[0]*8,[0]*3] for kind in ADAPT}


def stored(v):
    rules=data("reg124_rules")
    stats=data("reg124_stats")
    check(rules["input"]==stats["input"]==digest(v) and rules["source"]==stats["source"]==digest(source()))
    return {k:decode(bits,COUNT) for o in (rules,stats) for k,bits in o["actions"].items()}


def raw_targets(v,g,answers):
    check(len(answers)==g)
    records=[]
    l=[]
    for t in range(1,g+1):
        r=answers[t-1]
        check(set(r)=={"g","labels","input","positions"})
        keys=ids(t,"f")+ids(t,"l")
        check(r["g"]==t and r["positions"]==digest(keys) and r["input"]==digest(v))
        check(set(r["labels"])<={"0","1"})
        segment=[(3,v[i],int(z)) for i,z in zip(keys,r["labels"],strict=True)]
        records.append(segment[:224])
        l.append(segment[224:])
    return records,l


def models(times,name,training,queries):
    part={}
    fit=measured("encode",part,features,training,queries)
    result=measured("estimators",part,controls,part,*fit)
    times[name]=part
    return result,fit


def kernel(fn,train,y,samples):
    text=[]
    n=0
    for d,p,q,a,b,_ in samples:
        score=0
        if p!=q:
            for (s,_,u,c,h,_),winner in zip(train,y,strict=True):
                tag=int(s!=d)+2*int(q!=u)
                w,_=evaluate(fn,a,b,c,h,tag)
                score+=w if winner else -w
                n+=1
        text.append(str(int(score>0)))
    return "".join(text),n


def make(v,g,fixed,answers,fn,times):
    old=source()
    f,l=raw_targets(v,g,answers)
    history=old+[r for part in f for r in part]
    all_train=old+[r for a,b in zip(f,l,strict=True) for r in a+b]
    current=f[-1]
    supported={int(r[2]==z) for _,r,z in current if r[0]!=r[2]}=={0,1}
    if not supported:
        current=old
    learn_ids=ids(g,"l")
    order=learn_ids+TARGET
    queries=[v[i] for i in order]
    past,_=models(times,"history",history,queries)
    recent,bank=models(times,"current",current,queries)
    full,_=models(times,"all_supervised",all_train,[v[i] for i in TARGET])
    mix,n=measured("kernel",times,kernel,fn,*bank)
    h=past["actions"]
    j=recent["actions"]

    def take(key):
        return "".join(fixed[key][i] for i in order)
    methods=[take("logistic"),h["logistic"],j["logistic"],h["extra_trees"],
             take("vote"),mix,take("rank"),j["extra_trees"]]
    masks=[maskof(tuple(map(int,b))) for b in zip(*methods,strict=True)]
    check(len(masks)==len(order) and all(m==0 or v[i][0]!=v[i][2]
                                          for i,m in zip(order,masks,strict=True)))
    return dict(masks=bytes(masks).hex(),positions=digest(order),kernel_calls=n,fallback=not supported,
                train_counts=[len(history),len(current),len(all_train)],
                probabilities=[r["probabilities"] for r in (past,recent,full)],
                iterations=[r["iterations"] for r in (past,recent,full)],
                supervised={k:encode(full["actions"][dest]) for k,dest in zip(
                    SUP,("logistic","extra_trees"),strict=True)})

def action_table(fn,models,bank,v):
    masks=bytes.fromhex(bank["masks"])[136:]
    check(len(masks)==len(TARGET))
    lookup=compile_table(fn,models)
    result={k:"".join(table[m] for m in masks) for k,table in lookup.items()}
    for j,key in enumerate(EXPERTS):
        result[key]="".join(str((m>>j)&1) for m in masks)
    for key in SUP:
        result[key]=decode(bank["supervised"][key],len(TARGET))
    result["parent"]="0"*len(TARGET)
    result["qwen"]="".join(str(int(v[i][0]!=v[i][2])) for i in TARGET)
    check(set(result)==set(METHODS))
    for b in result.values():
        check(len(b)==len(TARGET) and not (int(b,2)&~int(result["qwen"],2)))
    return result


def evolve(fn,v,g,answer,bank,prior):
    history=START if g==1 else {k:prior["models"][k]["counts"] for k in ADAPT}
    positions=ids(g,"l")
    check(digest(positions+TARGET)==bank["positions"])
    bits=bytes.fromhex(bank["masks"])[:136]
    feedback=answer["labels"][224:]
    stream=[(i,m,int(v[i][2]==int(y))) for i,m,y in zip(positions,bits,feedback,strict=True) if v[i][0]!=v[i][2]]
    models={k:learn(fn,history[k],k,g,stream) for k in ADAPT}
    actions=action_table(fn,models,bank,v)
    return dict(g=g,prior=digest(prior),input=digest(v),a=digest(answer),bank=bank,steps=len(stream),
                models=models,actions={k:digest(x) for k,x in actions.items()})


def validate_prefix(g):
    keys={"reg125_a"+str(k)+".json" for k in range(1,g+1)}
    allow=keys|({"reg125_g"+str(g-1)+".json"} if g>1 else set())
    provided={p.name for p in Path.cwd().glob("reg125_*.json")}
    check(not (provided-allow-{"reg125_native.json","reg125_check.json","reg125_bound.json"}))
    check(not any(Path(n).exists() for n in ("reg124_t.json","reg123_labels.json","reg121_labels.json")))
    check(keys<=provided)


def main(g,folder,second,times):
    check(g in GEN)
    validate_prefix(g)
    v=rows()
    fixed=stored(v)
    a=[data("reg125_a"+str(i)) for i in range(1,g+1)]
    prev=data("reg125_g"+str(g-1)) if g>1 else None
    if g>1:
        check(prev["g"]==g-1 and prev["input"]==digest(v) and prev["a"]==digest(a[-2]))
    ranks,fn=rank_native(folder) if folder else ([],None)
    votes,mass=native(second) if second else ([],None)
    try:
        bank=measured("fit_all",times,make,v,g,fixed,a,fn,times)
        result=measured("update",times,evolve,mass,v,g,a[-1],bank,prev)
        times["rss_kib"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return result
    finally:
        for fd in ranks+votes:
            os.close(fd)


if __name__=="__main__":
    times={}
    g=int(sys.argv[1])
    native_args=list(map(Path,sys.argv[2:])) if len(sys.argv)>2 else [None,None]
    result=measured("from_entry",times,main,g,*native_args,times)
    with Path("train_cost.json").open("xb") as f:
        f.write(wire(times))
    sys.stdout.buffer.write(wire(result))
