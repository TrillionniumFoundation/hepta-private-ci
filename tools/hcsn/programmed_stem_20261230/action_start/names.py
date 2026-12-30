"""Post-hoc error counts on the already evaluated nominal application names."""
from evaluate_start import *


def reasons(root):
    known=json.loads((HERE/"VALIDATION.json").read_bytes())
    check(lock()==known["stamp"],"lock")
    lib,seen=build(root,False)
    extend_seen(root,seen)
    rows,_,plain,calls=predict(root,lib,"new")
    check(plain==known["unlabeled_seal"],"same unlabelled predictions")
    bins={k:Counter() for k in ("all","strict","proposed_strict","wrong_strict","missed_strict")}
    for rec,row in zip(load(root,"new"),rows,strict=True):
        ep=canonical(rec,True)
        if not ep[b"actions"]:
            continue
        a=json.loads(bytes(ep[b"actions"][0]))
        if a["action_type"]!="open_app":
            continue
        goal,tree=frame0(rec)
        f,items=window(tree)
        _,_,_,out,x=row
        tag,v=out[ARMS.index("primary")]
        gold=a["app_name"]
        proposed=tag=="open_app"
        source=raw_name(goal)[0]
        hit=proposed and agree(v,gold)
        direct=agree(source,gold)
        strict=not any(seen.reasons(task(ep)))
        groups=["all"]
        if strict:
            groups.append("strict")
            if proposed:
                groups.append("proposed_strict")
                if not hit:
                    groups.append("wrong_strict")
            else:
                groups.append("missed_strict")
        visible=any(agree(s,gold) for b in items for s in b.names)
        for k in groups:
            bins[k].update(required=1,extracted=bool(source),phrase_correct=direct,
                           in_goal=span(tokens(goal),tokens(gold)),title_present=visible,
                           raw_in_goal=gold in goal,proposed=proposed,hit=hit,exact=proposed and gold==v,
                           just_case=hit and gold!=v and gold.casefold()==v.casefold(),
                           normalized_other=hit and gold.casefold()!=v.casefold())
    for k in ("all","strict"):
        c=known[k]["counts"]
        check(c["open_app"]==bins[k]["required"] and known[k]["arms"]["primary"]["hit"]==bins[k]["hit"],"counts")
    return dict(posthoc=True,seal=plain,groups={k:{n:int(v) for n,v in c.items()} for k,c in bins.items()})


if __name__=="__main__":
    print(json.dumps(reasons(Path(sys.argv[1])),indent=2))
