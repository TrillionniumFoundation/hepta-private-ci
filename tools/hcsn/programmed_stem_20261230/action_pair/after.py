"""Post-hoc localisation of missing second clicks. Reverify both seals. Never selects a policy."""
from evaluate_pair import *
from selector import span
from model import GEN


def analyze(root,kind):
    reference=json.loads((DIR/("DEV.json" if kind=="development" else "VALIDATION.json")).read_bytes())
    check(reference["lock"]==lock(),"lock")
    selected=gate()
    seq,seal,post,calls=predict(root,kind)
    check(seal==reference["first"] and post==reference["second"],"replay")
    if kind=="development":
        ref={"old":with_dev(root,history(root)),"new":extend_seen(root,with_dev(root,history(root)))}
    else:
        ref={"pair":new_seen(root)}
    answer={a:{k:Counter() for k in CANDIDATES} for a in ("all","strict")}
    for (key,rec),(row,k2,read) in zip(parts(root,kind),seq,strict=True):
        ep=canonical(rec,True)
        if len(ep[b"actions"])<2:
            continue
        a,b=(json.loads(bytes(v)) for v in ep[b"actions"][:2])
        if a["action_type"]!="open_app":
            continue
        goal,s=stream(rec)
        next(s)
        after=next(s)
        check(k2==sha(after),"successor")
        _,boxes=window(after)
        strict=not any(ref[key].reasons(ident(ep)))
        for arm in CANDIDATES:
            title=row[3][ARMS.index(arm)]
            if title!=a["app_name"] or not title:
                continue
            ready,frame,rects,guard,direct=read[title]
            for group in (("all","strict") if strict else ("all",)):
                c=answer[group][arm]
                c.update(first_agreed=1,confirmed=int(ready))
                if b["action_type"]!="click":
                    continue
                pt=b["x"],b["y"]
                gold=[box for box in boxes if inside(box.rect,pt)]
                aliases={s for box in gold for s in box.names}
                q=set(tokens(goal))-set(tokens(title))-GEN
                overlap=any(bool(q&set(tokens(s))) for s in aliases)
                exact=any(bool(tokens(s)) and span(tokens(goal),tokens(s)) for s in aliases)
                c.update(clicks=1,ready_click=int(ready),reachable=int(bool(gold)),
                         confirmed_and_reachable=int(ready and bool(gold)),named=int(bool(aliases)),
                         contiguous=int(exact),content_overlap=int(overlap),
                         center5=int(any(near(box.rect,pt,frame) for box in gold)))
    for group in answer:
        for arm,v in answer[group].items():
            c=Counter(reference[group]["second"][arm]["guard"])
            check(v["first_agreed"]==c["matched_prefix"] and v["clicks"]==c["next_click"],"denominators")
    return dict(posthoc=True,first=seal,second=post,kind=kind,selected=selected,analysis=answer)


if __name__=="__main__":
    print(json.dumps(analyze(Path(sys.argv[1]),sys.argv[2]),indent=2))
