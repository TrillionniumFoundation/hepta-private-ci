"""One additional bounded physical prefix, held separate from previously read prefixes."""
from sources import *
from fetch import META,location
from empty import install
from evaluate_start import lock as previous
SPEC=dict(split="pair",shard=15,generation="1717542237746755",size=2345501105,mib=256)
CANDIDATES=("visible","extended")


def lock():
    previous()
    raw=(DIR/"FROZEN.json").read_bytes()
    for k,h in json.loads(raw).items():
        check(sha((DIR/k).read_bytes())==h,k)
    return sha(raw)


def chosen(development):
    check(development["lock"]==lock() and development["kind"]=="development","development")
    obs=development["strict"]["arms"]
    check(development["strict"]["tasks"]==138,"old rows")
    yes=[k for k in CANDIDATES if obs[k]["proposed"]>=5 and obs[k]["value"]>max(0,obs["legacy"]["value"])]
    return max(yes,key=lambda k:obs[k]["value"]) if yes else ""


def gate():
    prev=json.loads((DIR/"DEV.json").read_bytes())
    choice=chosen(prev)
    check(choice and choice==prev["selected"],"development gate")
    return choice


def enable():
    if SPEC not in META["prefixes"]:
        META["prefixes"].append(SPEC.copy())


def new_seen(root):
    a=extend_seen(root,with_dev(root,history(root)))
    for r in old(root,"new"):
        a.add(ident(canonical(r)))
    return a


def parts(root,kind):
    if kind=="development":
        for key in ("old","new"):
            for rec in old(root,key):
                yield key,rec
    elif kind=="validation":
        enable()
        gate()
        crc=json.loads((DIR/"CRC15.json").read_bytes())[0]
        for path,meta in prefixes(DIR/".scratch","pair"):
            check(meta["sha256"]==crc["sha256"],"new digest")
            for rec in records(path,meta):
                yield "pair",rec
            check(meta["complete"]==crc["complete"],"quantity")
    else:
        raise ValueError("split")
