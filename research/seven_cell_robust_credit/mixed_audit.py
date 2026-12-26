"""Post-test audit. Reparse Git text and replay every set. Do not use A/B/C extraction or scoring code."""
from collections import defaultdict,Counter
from hashlib import sha256
from pathlib import Path
import json
import subprocess
import sys

HERE=Path(__file__).resolve().parent
REV="6a4b26bef10abd626ef37f5c2bc16e18ca31762f"
BOOK="BookRestaurant"


def need(ok,why):
    if not ok:
        raise ValueError(why)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def source(path,name,part):
    obj=REV+":data/"+name+"_clean/"+part+".txt"
    body=subprocess.check_output(["git","-C",path,"--no-lazy-fetch","cat-file","blob",obj])
    info=json.loads((HERE/f"mixed_{name}_{part}.json").read_bytes())
    need(info["commit"]==REV and info["member"]==subprocess.check_output(
        ["git","-C",path,"--no-lazy-fetch","hash-object","--stdin"],input=body).decode().strip(),"upstream")
    words=[]
    examples=[]
    for line in body.decode().splitlines():
        line=line.strip()
        if not line:
            continue
        cols=line.split(maxsplit=1)
        if len(cols)==2:
            words.append(cols[0].casefold())
        else:
            need(bool(words),"empty text")
            examples.append((tuple(words),frozenset(cols[0].split("#"))))
            words=[]
    need(not words and len(examples)==info["rows"],"partition")
    return examples


def guard(previous,choice):
    return previous if len(previous)>1 or BOOK in choice-previous else choice


def sweep(x,protected):
    # Update only the rows crossing a score. Keep ties in a single transaction.
    events=defaultdict(list)
    opt=None
    emitted=hits=0
    active=[set() for _ in x]
    top=(1<<24)+1
    events[top]=[]
    for i,(target,base,probs) in enumerate(x):
        choice=guard(base,set()) if protected else set()
        emitted+=len(choice)
        hits+=int(choice==target)
        for label,score in probs.items():
            need(0<=score<top,"probability")
            events[score].append((i,label))
    for step in sorted(events,reverse=True):
        for i,label in events[step]:
            truth,base,_=x[i]
            proposed=active[i]
            old=guard(base,proposed) if protected else proposed
            hits-=int(old==truth)
            emitted-=len(old)
            proposed.add(label)
            new=guard(base,proposed) if protected else proposed
            hits+=int(new==truth)
            emitted+=len(new)
        key=(hits,-emitted,step)
        if opt is None or key>opt:
            opt=key
    return dict(correct=opt[0],emitted=-opt[1],threshold=opt[2],intervals=len(events))


def phase(root,dataset,part,table):
    name="mixed_"+dataset+"_"+part.lower()
    data=HERE/(name+".json")
    order=HERE/(name+"_orders.json")
    proposal=root/(part+".bin")
    t=json.loads(order.read_bytes())
    s=json.loads(data.read_bytes())
    need(t["proposals"]==digest(proposal) and digest(order)==s["ticket"],"receipt")
    v=t["vocabulary"]
    rows=[]
    for i,((words,truth),line) in enumerate(zip(table,proposal.open("rb"),strict=True)):
        j,scores,a,_,_=json.loads(line)
        need(i==j,"row")
        values=dict(zip(v,scores,strict=True))
        choices={k:frozenset(y) for k,y in a.items()}
        base=choices["base"]
        for label,z in values.items():
            need(z==1<<23 or (label in base)==(z>1<<23),"base sign")
        rows.append((words,truth,base,values,choices))
    return rows,s


def cause(t,b,p):
    if not t<=p.keys():
        return "vocabulary"
    rank=sorted(p,key=lambda k:(-p[k],k))
    if t!=b and (len(t)>4 or set(rank[:len(t)])!=t):
        return "ordering"
    if b!=t and len(b)>1:
        return "keep_many"
    if BOOK in t-b:
        return "keep_booking"
    return "selection"


def windows(words):
    return {words[i:i+5] for i in range(len(words)-4)}


def measure(hits,action,base,t):
    hits.update(n=1,correct=int(action==t),multi=int(action==t and len(t)>1),
                extra_booking=int(BOOK in action-t),missed_booking=int(BOOK in t-action),
                fixed=int(action==t and t!=base),lost=int(action!=t and base==t),
                changed=int(action!=base),proposed=len(action),target=len(t),hits=len(action&t))


def check_rows(obs,report,seen,seen_grams,threshold=None):
    scores=defaultdict(Counter)
    novel=defaultdict(Counter)
    effect=defaultdict(Counter)
    comparison=defaultdict(Counter)
    losses=Counter()
    unknown=Counter()
    for words,t,b,p,m in obs:
        action=m["safe"]
        if threshold is not None:
            control=frozenset(k for k,v in p.items() if v>=threshold)
            m["protected_opt"]=guard(b,control)
        for k,out in m.items():
            if k in ("safe","veto","exact_safe","transfer","threshold_safe","expanded","protected_opt"):
                need(guard(b,out)==out,"illegal action")
            measure(scores[k],out,b,t)
            if words not in seen:
                measure(novel[k],out,b,t)
            if action!=out:
                comparison[k]["changed"]+=1
            if (action==t)!=(out==t):
                comparison[k]["win" if action==t else "loss"]+=1
        if action!=t:
            losses[cause(t,b,p)]+=1
            unknown.update(t-p.keys())
        category="same" if words in seen else "shared" if windows(words)&seen_grams else "no_shared"
        measure(effect[category],action,b,t)
    for raw,ref in [(scores,report["summary"]),(novel,report["unseen"])]:
        for k,v in ref.items():
            row=raw[k]
            row["micro_f1"]=round(2*row["hits"]/(row["target"]+row["proposed"]),8)
            need(row==v,"summary mismatch "+k)
    need(sum(losses.values())+scores["safe"]["correct"]==len(obs),"accounting")
    return dict(loss=losses,unknown=unknown,comparison=comparison,overlap=effect,
                optimized=scores.get("protected_opt"))


def run(repo,folder,dataset):
    train=source(repo,dataset,"train")
    dev=source(repo,dataset,"dev")
    test=source(repo,dataset,"test")
    b,br=phase(folder,dataset,"B",dev)
    c,cr=phase(folder,dataset,"C",test)
    all_words={w for w,_ in train}
    grams=set().union(*(windows(w) for w in all_words))
    x=[(t,a,p) for _,t,a,p,_ in b]
    old=sweep(x,False)
    alternative=sweep(x,True)
    need(all(br["selection"][k]==v for k,v in old.items()),"B threshold")
    need(br["selection"]==cr["selection"],"unchanged parameters")
    bv=check_rows(b,br,all_words,grams)
    for words,_ in dev:
        all_words.add(words)
        grams.update(windows(words))
    cv=check_rows(c,cr,all_words,grams,alternative["threshold"])
    return dict(B=bv,C=cv,original=old,alternative=alternative)


if __name__=="__main__":
    repo,root=map(Path,sys.argv[1:3])
    results={k:run(repo,root/k,k) for k in ("MixATIS","MixSNIPS")}
    print(json.dumps(dict(source=digest(Path(__file__)),exploratory=True,results=results),sort_keys=True,indent=2))
