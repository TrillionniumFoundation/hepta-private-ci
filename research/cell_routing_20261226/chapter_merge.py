"""Exact contribution accounting for the suffix bank only, with fixed windows."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from chapter_counts import Bank
from chapter_replication import SEEDS,HERE,check,digest,pin,save,windows,window_id,BOOK

SCORES = "285d091606f46dbc62d3c1be349b2061a8ec577e5f4974ddbb6785af861f201f"


def measure(bank):
    # One layer index is implicit in key length. Each row is encoded as
    # length u8, suffix, entry count u16, then (symbol u8, quantity u64).
    return sum((3+e["order"])*e["contexts"]+9*e["edges"] for e in bank["layers"])


def compare(chapters,seed,report):
    check(report["seed"]==seed and report["stream"]==window_id(chapters,seed),"stream")
    all_windows = list(windows(chapters,seed))
    parts = []
    sizes = []
    for i in range(4):
        b = Bank()
        b.train(all_windows[i::4])
        v = b.inventory()
        check(v["total"]==51200,"shard")
        parts.append(b)
        sizes.append(dict(id=i,bytes=measure(v),sha=v["sha"]))
    results = []
    for missing in (None,0,1,2,3):
        a = Bank()
        # Read only contributions that remain. No subtraction.
        for i in (3,1,0,2):
            if i!=missing:
                a.merge(parts[i])
        x = a.inventory()
        if missing is None:
            check(x==report["bank"],"full")
        else:
            fresh = Bank()
            fresh.train(v for j,v in enumerate(all_windows) if j%4!=missing)
            check(a.data==fresh.data and x==fresh.inventory(),"rebuild")
            del fresh
        results.append(dict(removed=missing,bytes=measure(x),sha=x["sha"],
                       targets=x["total"],nonzero=sum(r["edges"] for r in x["layers"])))
        del a
    print(seed,"passed",flush=True)
    return dict(seed=seed,shards=sizes,results=results)


def run(repo,book,results,out):
    pin(repo,book)
    from corpus import load_book
    chapters,_ = load_book(book,BOOK)
    check(digest(results)==SCORES,"result identity")
    r = json.loads(results.read_bytes())
    check(r["scripts"]["chapter_counts.py"]==digest(HERE/"chapter_counts.py"),"counter")
    findings = [compare(chapters,s,y) for s,y in zip(SEEDS,r["rows"],strict=True)]
    save(out,dict(scores=SCORES,source=digest(Path(__file__)),rows=findings,
                  online_users=False,settlement=False,erasure_attested=False))


if __name__=="__main__":
    run(*(Path(x).resolve() for x in sys.argv[1:]))
