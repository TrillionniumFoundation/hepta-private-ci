"""Pure offline intent comparison. Seal all actions before reading any reference action."""
from collections import Counter
import argparse,json,hashlib
from pathlib import Path
from fetch import HERE,check,sha
from decode import observation,window,inside,near,episode,records,label,prefixes
from mask import history,with_dev,current,phrase
from selector import ARMS,Model

def pack(o):
    return json.dumps(o,separators=(",",":"),ensure_ascii=True).encode()


def identity(goal,cmd,tree):
    s=hashlib.sha256(pack([goal,cmd]))
    s.update(tree)
    return s.hexdigest()


class Stats:
    def __init__(self):
        self.c=Counter()
        self.a={name:Counter() for name in ARMS}

    def add(self,rows):
        if not rows:
            return
        self.c["tasks"]+=1
        clicked=any(target is not None for (_,boxes,frame,choices),target in rows)
        self.c["click_tasks"]+=int(clicked)
        possible=True
        per={k:Counter() for k in ARMS}
        for (_,boxes,frame,choices),p in rows:
            yes=p is not None
            self.c.update(rows=1,clicks=int(yes),nonclick=int(not yes),empty=int(not boxes),boxes=len(boxes))
            if yes:
                hit=sum(inside(b,p) for b in boxes)
                self.c.update(cover=int(hit>0),unique_cover=int(hit==1),
                              center5=int(any(near(b,p,frame) for b in boxes)),hit_boxes=hit)
                possible&=bool(hit)
            for arm,j in zip(ARMS,choices,strict=True):
                a=per[arm]
                if j<0:
                    a["miss" if yes else "stay"]+=1
                elif not yes:
                    a["false_click"]+=1
                elif not inside(boxes[j],p):
                    a["wrong"]+=1
                else:
                    a["hit"]+=1
                    a["near"]+=int(near(boxes[j],p,frame))
        self.c["all_reachable_tasks"]+=int(clicked and possible)
        for k,r in per.items():
            bad=r["wrong"]+r["false_click"]
            abstain=r["miss"]+r["stay"]
            selected=r["hit"]+bad
            check(selected+abstain==len(rows),"denominator")
            r.update(error=bad,refusal=abstain,selected=selected,utility4=r["hit"]-4*bad,
                     tasks_acted=int(selected>0),tasks_error=int(bad>0),
                     tasks_click_exact=int(clicked and not bad and not r["miss"]),
                     tasks_clean_hit=int(r["hit"]>0 and not bad))
            self.a[k].update(r)

    def summary(self):
        keys=("hit","near","wrong","false_click","miss","stay","error","refusal","selected","utility4",
              "tasks_acted","tasks_error","tasks_click_exact","tasks_clean_hit")
        values={k:{j:r[j] for j in keys} for k,r in self.a.items()}
        check(values["integer"]==values["main"],"same formula")
        beats=values["main"]["utility4"]>max(values[k]["utility4"] for k in
                                             ("stop","direct_exact","direct_span","direct_object"))
        return dict(counts=dict(self.c),arms=values,beats=beats)


def locked():
    lock=(HERE/"FROZEN.json").read_bytes()
    for name,digest in json.loads(lock).items():
        check(sha((HERE/name).read_bytes())==digest,"lock "+name)
    return sha(lock)


def predict(root,split):
    seal=hashlib.sha256()
    model=Model()
    files=[]
    identities=set()
    allrows={}
    info=Counter()
    for path,meta in prefixes(root,split):
        files.append(meta)
        for raw in records(path,meta):
            ep=episode(raw)
            ident=current(ep)
            check(ident[0] not in identities,"episode")
            identities.add(ident[0])
            rows=[]
            prev=None
            for i in range(len(ep[b"step_instructions"])):
                goal,cmd,tree=observation(ep,i)
                frame,items=window(tree)
                info.update(steps=1,goal=int(bool(goal)),low=int(bool(cmd)),
                            repeated=int(cmd==prev),full_boxes=len(items),
                            named_boxes=sum(bool(x.names) for x in items),with_frame=int(bool(frame[2] and frame[3])))
                prev=cmd
                # Disambiguate across all visible candidates, not just first occurrences.
                choices=model.predict(goal,cmd,frame,items)
                row=(identity(goal,cmd,tree),tuple(i.rect for i in items),frame,choices)
                seal.update(pack(row)+b"\n")
                rows.append(row)
            allrows[ident]=tuple(rows)
    return files,info,allrows,model.calls,seal.hexdigest()


def run(root,split,development=False):
    lock="development" if development else locked()
    check(not development or split=="dev","scope")
    files,info,allrows,calls,seal=predict(root,split)
    seen=history(root)
    old=seen.counts()
    if split=="hold":
        with_dev(root,seen)
    compare=seen.counts()
    groups={k:Stats() for k in ("all","strict","new_low")}
    paired=Counter()
    exclusion=Counter()
    back=hashlib.sha256()
    for path,meta in prefixes(root,split):
        for raw in records(path,meta):
            ep=episode(raw,answers=True)
            ident=current(ep)
            seq=allrows.pop(ident)
            overlap=seen.reasons(ident)
            exclusion.update(tasks=1,id=int(overlap[0]),exact=int(overlap[1]),normalized=int(overlap[2]),
                             any=int(any(overlap)),empty=int(not seq))
            total=[]
            novel=[]
            for i,row in enumerate(seq):
                goal,cmd,tree=observation(ep,i)
                check(identity(goal,cmd,tree)==row[0],"order")
                back.update(pack(row)+b"\n")
                p=label(ep,i)
                total.append((row,p))
                if phrase(cmd) not in seen.low:
                    novel.append((row,p))
                if not any(overlap):
                    def utility(k):
                        j=row[3][ARMS.index(k)]
                        return 0 if j<0 else 1 if p is not None and inside(row[1][j],p) else -4
                    for k in ("high","direct_exact","direct_object","direct_span","no_type","no_target","no_role"):
                        delta=utility("main")-utility(k)
                        paired[k+("_gain" if delta>0 else "_loss" if delta<0 else "_tie")]+=1
            groups["all"].add(total)
            if not any(overlap):
                groups["strict"].add(total)
                if split=="hold":
                    groups["new_low"].add(novel)
        check(meta in files,"source changed")
    check(not allrows and back.hexdigest()==seal,"predictions changed")
    if split=="dev":
        del groups["new_low"]
    return dict(split=split,lock=lock,files=files,info=dict(info),old=old,reference=compare,
                exclusion=dict(exclusion),paired=dict(paired),seal=seal,hia_calls=calls,
                groups={k:v.summary() for k,v in groups.items()})


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("root",type=Path)
    p.add_argument("split",choices=("dev","hold"))
    a=p.parse_args()
    print(json.dumps(run(a.root,a.split),indent=2))
