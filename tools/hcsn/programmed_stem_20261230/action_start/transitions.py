"""Post-hoc transition audit only on the four old raw prefixes.
Observation i+1 is allowed solely for retrospective diagnosis of a completed demonstration.
No transition proposals enter the first-frame model.
"""
from view import *
from start import raw_name,match
from empty import canonical
from evaluate import pack
from evaluate_start import lock
from mask import history,with_dev,current as task
import hashlib


def candidates(record):
    # No action array or low instructions deserialized.
    obs=()
    for entry in many(one(memoryview(record),1),1):
        if bytes(one(entry,1))==b"accessibility_trees":
            obs=tuple(current(t) for t in many(one(one(entry,2),1),1))
    goal,_=frame0(record)
    name=raw_name(goal)[0]
    out=[]
    for before,after in zip(obs,obs[1:]):
        pkg,w,home=before
        tag,title,h=after
        transition=bool(pkg and tag and tag!=pkg and not h)
        lexical=transition and bool(name) and match(name,tag,title)
        grounded=lexical and not match(name,pkg,w)
        out.append((transition,home,grounded))
    return name,tuple(out)


def inspect(root):
    stamp=lock()
    old=with_dev(root,history(root))
    data={}
    for split in ("dev","hold"):
        sealed=[]
        seal=hashlib.sha256()
        for p,m in prefixes(root,split):
            for r in records(p,m):
                item=candidates(r)
                sealed.append(item)
                seal.update(pack(item)+b"\n")
        groups={k:Counter() for k in ("all","first","strict","strict_first")}
        reverse=hashlib.sha256()
        it=iter(sealed)
        for p,m in prefixes(root,split):
            for r in records(p,m):
                item=next(it)
                check(item==candidates(r),"replay")
                reverse.update(pack(item)+b"\n")
                name,seq=item
                ep=canonical(r,True)
                strict=not any(old.reasons(task(ep)))
                for i,((delta,home,lex),action) in enumerate(zip(seq,ep[b"actions"],strict=True)):
                    a=json.loads(bytes(action))
                    opened=a.get("action_type")=="open_app"
                    clicked=a.get("action_type")=="click"
                    ok=opened and agree(name,a["app_name"])
                    for k,c in groups.items():
                        if (k.startswith("strict") and not strict) or (k.endswith("first") and i!=0):
                            continue
                        c.update(rows=1,open=int(opened),changed=int(delta),changed_open=int(delta and opened),
                                 changed_click=int(delta and clicked),changed_other=int(delta and not (opened or clicked)),
                                 from_home_change=int(delta and home),from_home_open=int(delta and home and opened),
                                 named_change=int(lex),named_open=int(lex and opened),named_exact=int(lex and ok),
                                 named_click=int(lex and clicked),home_named=int(lex and home),
                                 home_named_exact=int(lex and home and ok))
        check(next(it,None) is None and seal.digest()==reverse.digest(),"seal")
        if split=="dev":
            del groups["strict"]
            del groups["strict_first"]
        data[split]=dict(seal=seal.hexdigest(),groups=groups)
    return dict(lock=stamp,old_only=True,retrospective=True,bounds=data)


if __name__=="__main__":
    print(json.dumps(inspect(Path(sys.argv[1])),indent=2))
