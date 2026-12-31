"""Only score after the model, projection and all arms have independent receipts."""
from pathlib import Path
from collections import Counter
from fractions import Fraction
import json,sys
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from protocol import lock,paths,sha,need,read_blob,pack,display,sources,ARMS,PRIMARY,BITS,verified
from rules import scalar,numbers
from assembly import rows,question


def load_all(work,task,projected,sealed):
    folder,area=paths(work,task)
    meta=json.loads(verified(folder/"receipt.json",projected))
    first=area/"first"
    record=json.loads(verified(first/"SEALED.json",sealed))
    need(meta["task"]==record["task"]==task)
    need(meta["plan"]==record["plan"]==lock(work,task))
    need(record["field"]==BITS and record["primary"]==meta["primary"]==PRIMARY)
    need(set(record["runs"])==set(meta["arms"])==set(ARMS))
    need(meta["n"]==record["items"] and meta["questions"]==record["questions"])
    out={}
    for a in ARMS:
        item=record["runs"][a]
        raw=verified(first/(a+".json"),item["digest"])
        values=json.loads(raw)
        need(type(values) is list and len(values)==meta["n"] and pack(values)==raw)
        need(all(s is None or (type(s) is str and len(s)<=512 and str(Fraction(s))==s) for s in values))
        need(sum(x is not None for x in values)==item["issued"])
        out[a]=values
    for i,x in enumerate(out["prior"]):
        if x is not None:need(x==out[PRIMARY][i]==out["baseline_formula"][i]==out["baseline_zero"][i])
    return out,meta


def reference(task,r):
    if task=="primary":
        label=r["answer"].strip()
        need(label in tuple("ABCD"),"unrecognized gold field")
        choices=numbers({k:r[k] for k in "ABCD"})
        need(choices is not None,"conversion")
        return choices[ord(label)-65]
    # Evaluation only. Never use n-best or find a number inside a derivation.
    if r.get("is_multiple_answer") not in (False,None,0):return None
    if r.get("error") not in (None,"",0,False,"0"):return None
    result=r["final_answer"]
    if type(result) is list and len(result)==1:result=result[0]
    if type(result) is int:result=str(result)
    v=scalar(result)
    return None if v is None else v[0]


def counts(values,goal,ids):
    n=len(ids)
    attempted=sum(values[i] is not None for i in ids)
    hit=sum(values[i] is not None and values[i]==goal[i] for i in ids)
    need(hit==sum(goal[i] is not None and values[i] is not None and Fraction(values[i])==Fraction(goal[i]) for i in ids))
    wrong=attempted-hit
    score=hit-4*wrong
    return dict(n=n,issued=attempted,correct=hit,wrong=wrong,empty=n-attempted,
                net=score,positive=score>0,coverage=n>0 and 20*attempted>=3*n,
                issued_fraction=str(Fraction(attempted,n)) if n else None)


def changed(v,old,goal,indices):
    def event(x,y):
        return "null" if x is None else "hit" if x==y else "miss"
    return Counter(event(old[i],goal[i])+"_to_"+event(v[i],goal[i]) for i in indices if old[i]!=v[i])


def grade(work,task,projected,sealed):
    out,meta=load_all(work,task,projected,sealed)
    folder,area=paths(work,task)
    texts=json.loads(verified(area/"heldout.json",meta["questions"]))
    links=json.loads(verified(folder/"map.json",meta["mapping"]))
    # Every accepted answer stream has verified by this point. Only now read the key.
    bank={}
    for spec in sources(task):
        name=spec["config"]
        blob=read_blob(folder,spec)
        need(sha(blob)==meta["corpus"][name])
        bank[name]=rows(work,spec,blob,with_labels=True)
    truth=[]
    for q,r in zip(texts,links,strict=True):
        original=bank[r["source"]][r["index"]]
        need(question(original)==q)
        truth.append(reference(task,original))
    need(len(truth)==meta["n"])
    allids=list(range(len(truth)))
    eligible=[i for i in allids if truth[i] is not None]
    parts={"all":allids,"numeric":eligible}
    for group in ["source","family"]:
        for key in sorted(set(r[group] for r in links)):
            parts[group+"_"+key]=[i for i in allids if links[i][group]==key]
    groups={name:{a:counts(out[a],truth,idx) for a in ARMS} for name,idx in parts.items()}
    for block in groups.values():
        for item in block.values():item["gain_from_previous"]=item["net"]-block["prior"]["net"]
    first=groups["all"][PRIMARY]
    changes={key:{arm:changed(out[arm],out["prior"],truth,idx) for arm in ARMS if arm!="prior"}
             for key,idx in parts.items() if key=="all" or key.startswith("source_")}
    n=first["n"]
    passed=(n>=30 and first["positive"] and first["coverage"])
    return dict(task=task,predictions=sealed,projection=projected,primary=PRIMARY,
                minimum_issued=(3*n+19)//20,numeric_references=len(eligible),
                decision=(passed if task=="primary" else None),score=groups,
                baseline_changes=changes,differences_to_primary={a:sum(x!=y for x,y in zip(v,out[PRIMARY],strict=True)) for a,v in out.items()},
                all_wrong_if_unparseable_and_nonempty=True)


if __name__=="__main__":
    _,w,task,projected,sealed=sys.argv
    print(display(grade(Path(w).resolve(),task,projected,sealed)).decode(),end="")
