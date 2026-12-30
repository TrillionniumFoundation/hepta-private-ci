"""Known material only. No raw commands, device identities or screen text are exported."""
from sources import *
from collections import Counter
from selector import span


def audit(root):
    result={}
    frozen=Reader(Library())
    for tag in ("train","old","new"):
        c=Counter()
        for rec in old(root,tag):
            q,seq=stream(rec)
            first=next(seq)
            package,title,home=current(first)
            f,boxes=window(first)
            ui=names(boxes)
            s=raw_name(q)[0]
            p=frozen.predict(q,first)[2][0]
            second=next(seq,None)
            ep=canonical(rec,True)
            if not ep[b"actions"]:
                continue
            a=json.loads(bytes(ep[b"actions"][0]))
            c.update(n=1,home=int(home),first_launch=int(a["action_type"]=="open_app"))
            if not home:
                continue
            c.update(proposed=int(p[0]=="open_app"),named=int(bool(s)))
            if a["action_type"]!="open_app":
                c["other"]+=1
                continue
            target=a["app_name"]
            v=any(agree(x,target) for x in ui)
            c.update(app=1,phrased=int(agree(s,target)),verbatim=int(s==target),
                     substring=int(target in q),title=int(v),title_exact=int(target in ui),
                     goal_title=int(v and span(tokens(q),tokens(target))))
            if len(ep[b"actions"])<2:
                c["no_next"]+=1
                continue
            b=json.loads(bytes(ep[b"actions"][1]))
            c["next_"+b["action_type"]]+=1
            nxt,label,again=current(second)
            c["matched_state"]+=int(match(target,nxt,label) and not again)
            if b["action_type"]=="click":
                p=b["x"],b["y"]
                candidates=[box for box in window(second)[1] if inside(box.rect,p)]
                z=names(candidates)
                c.update(second_reachable=int(bool(candidates)),second_named=int(bool(z)),
                         second_in_goal=int(any(span(tokens(q),tokens(u)) for u in z)))
        result[tag]=c
    return result

if __name__=="__main__":
    print(json.dumps(audit(Path(sys.argv[1])),indent=2))
