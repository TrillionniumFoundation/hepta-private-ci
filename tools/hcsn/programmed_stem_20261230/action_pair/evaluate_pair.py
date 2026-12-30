"""Blind proposal passes. References are opened only after all first and second proposals."""
from records15 import *
from model import Head,ARMS,next_action
from collections import Counter
from evaluate import pack,identity
import hashlib,argparse


def predict(root,kind):
    first=hashlib.sha256()
    second=hashlib.sha256()
    rows=[]
    head=Head()
    for key,rec in parts(root,kind):
        goal,seq=stream(rec)
        tree=next(seq)
        out=head.start(goal,tree)
        state=current(tree)
        row=(key,identity(goal,"",tree),state[2],out)
        first.update(pack(row)+b"\n")
        # Do not inspect the next observation until the first proposal has been made.
        after=next(seq,None)
        key2=sha(after) if after is not None else ""
        read={t:next_action(goal,t,after) for t in sorted(set(out)) if t and after is not None}
        step=(row,key2,read)
        second.update(pack(step)+b"\n")
        rows.append(step)
    return rows,first.hexdigest(),second.hexdigest(),head.calls


def reward(proposal,boxes,frame,truth):
    op,j=proposal
    if op=="stay":
        return 0,0,0
    if truth["action_type"]!=op:
        return -4,0,0
    if op=="wait":
        return 1,0,0
    p=truth["x"],truth["y"]
    return (1 if inside(boxes[j],p) else -4),int(near(boxes[j],p,frame)),int(center(boxes[j])==p)


class Count:
    def __init__(self):
        self.n=0
        self.info=Counter()
        self.by={arm:Counter() for arm in ARMS}
        self.second={arm:{k:Counter() for k in ("guard","direct")} for arm in CANDIDATES}

    def add(self,row,read,first,second):
        key,frame_id,home,out=row
        self.n+=1
        launch=first["action_type"]=="open_app"
        self.info.update(launcher=int(home),open=int(launch),has_second=int(second is not None),
                         open_then_click=int(launch and second is not None and second["action_type"]=="click"))
        for arm,t in zip(ARMS,out,strict=True):
            chosen=bool(t)
            hit=bool(chosen and launch and t==first["app_name"])
            relaxed=bool(chosen and launch and agree(t,first["app_name"]))
            error=int(chosen and not hit)
            self.by[arm].update(proposed=int(chosen),hit=int(hit),error=error,rejected=int(not chosen),
                        wrong_type=int(chosen and not launch),wrong_name=int(chosen and launch and not hit),
                        value=int(hit)-4*error,relaxed=int(relaxed),relaxed_value=5*int(relaxed)-4*int(chosen))
            if arm not in CANDIDATES:
                continue
            for method,u in self.second[arm].items():
                u["first_error"]+=error
                u["two_value"]-=4*error
                if not chosen or second is None:
                    continue
                ready,f,boxes,g,d=read[t]
                pred=g if method=="guard" else d
                value,near5,point=reward(pred,boxes,f,second)
                # These rows include counterfactual continuations. Keep them visibly separate.
                u.update(naive_hit=int(value>0),naive_error=int(value<0))
                if not hit:
                    u.update(unmatched=int(True),unmatched_hit=int(value>0),unmatched_error=int(value<0))
                    continue
                tap=pred[0]=="click"
                u.update(matched_prefix=1,confirmed=int(ready),next_click=int(second["action_type"]=="click"),
                         next_wait=int(second["action_type"]=="wait"),
                         proposed_click=int(tap),click_hit=int(value>0 and tap),
                         click_near5=near5,click_same_point=point,proposed_wait=int(pred[0]=="wait"),
                         wait_hit=int(value>0 and not tap),second_error=int(value<0),
                         second_refusal=int(value==0),second_value=value,two_value=value)

    def summary(self):
        for k,z in self.by.items():
            check(z["proposed"]+z["rejected"]==self.n,"denominator")
            check(z["hit"]+z["error"]==z["proposed"],"labels")
        return dict(tasks=self.n,truth=self.info,arms=self.by,second=self.second)


def evaluate(root,kind):
    freeze=lock()
    choose=gate() if kind=="validation" else ""
    rows,first,second,calls=predict(root,kind)
    if kind=="development":
        ref={"old":with_dev(root,history(root)),"new":extend_seen(root,with_dev(root,history(root)))}
    else:
        ref={"pair":new_seen(root)}
    groups={k:Count() for k in ("all","strict","launcher","other",*ref.keys())}
    meta=Counter()
    back=hashlib.sha256()
    joint=hashlib.sha256()
    for (key,rec),(row,k2,read) in zip(parts(root,kind),rows,strict=True):
        ep=canonical(rec,True)
        goal,seq=stream(rec)
        check(key==row[0] and identity(goal,"",next(seq))==row[1],"first")
        after=next(seq,None)
        check((sha(after) if after is not None else "")==k2,"second")
        back.update(pack(row)+b"\n")
        joint.update(pack((row,k2,read))+b"\n")
        overlap=ref[key].reasons(ident(ep))
        refacts=ep[b"actions"]
        meta.update(records=1,id=int(overlap[0]),exact=int(overlap[1]),norm=int(overlap[2]),
                    excluded=int(any(overlap)),empty=int(not refacts))
        if not refacts:
            continue
        a=json.loads(bytes(refacts[0]))
        b=json.loads(bytes(refacts[1])) if len(refacts)>1 else None
        groups["all"].add(row,read,a,b)
        if not any(overlap):
            for target in ("strict",key,"launcher" if row[2] else "other"):
                groups[target].add(row,read,a,b)
    check(first==back.hexdigest() and second==joint.hexdigest(),"seal")
    report=dict(kind=kind,lock=freeze,first=first,second=second,metadata=meta,calls=calls,
                **{k:g.summary() for k,g in groups.items()})
    if kind=="development":
        choose=chosen(report)
    report["selected"]=choose
    return report


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("root",type=Path)
    p.add_argument("kind",choices=("development","validation"))
    a=p.parse_args()
    print(json.dumps(evaluate(a.root,a.kind),indent=2))
