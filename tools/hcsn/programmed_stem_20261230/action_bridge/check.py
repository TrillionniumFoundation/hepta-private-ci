"""Read only summary evidence. Full replication still requires a private live Calc instance."""
from pathlib import Path
import hashlib,json,sys
from collections import Counter

def ensure(v):
    if not v:raise ValueError("receipt mismatch")

def check(p):
    root=Path(__file__).resolve().parent
    lock=(root/"LOCK.json").read_bytes()
    for path,h in json.loads(lock).items():ensure(hashlib.sha256((root/path).read_bytes()).hexdigest()==h)
    s=json.loads(p.read_bytes())
    arms=("hia","direct","reset","blind")
    ensure(s["version"]==hashlib.sha256(lock).hexdigest())
    ensure(s["count"]==384 and s["calls"]>0 and s["seals"]["hia"]==s["seals"]["direct"])
    ensure(s["totals"]["hia"]==s["totals"]["direct"])
    for arm in arms:
        total=Counter()
        for group in s["groups"].values():
            ensure(group["hia"]==group["direct"])
            r=group[arm]
            ensure(r["tasks"]==8)
            ensure(r["tasks"]==r["completed"]+r["false_claim"]+r["stopped"])
            ensure(r["value"]==r["completed"]-4*r["false_claim"])
            ensure(r["net_visible"]==r["value"]-4*r["wrong_exposure"])
            ensure(r["changed"]<=r["written"]<=r["expected_change"])
            ensure(r["wrong_exposure"]<=r["written"])
            total.update(r)
        ensure(dict(total)==s["totals"][arm])
        ensure(total["tasks"]==96 and sum(s["by_mode"][arm].values())==96)
    for scene in ("regular","opposite","reorder","alias","mixed"):
        ensure(s["groups"][scene]["hia"]["changed"]==4)
    ensure(s["groups"]["stale"]["hia"]["conflicts"]==4)
    ensure(s["groups"]["after_save"]["hia"]["reverted"]==4)
    ensure(s["groups"]["wrong_semantics"]["hia"]["false_claim"]==4)
    ensure(s["groups"]["mixed"]["reset"]["undos"]<s["groups"]["mixed"]["hia"]["undos"])
    ensure(s["groups"]["opposite"]["reset"]["undos"]>s["groups"]["opposite"]["hia"]["undos"])
    ensure(s["totals"]["blind"]["edits"]==0)
    print(hashlib.sha256(p.read_bytes()).hexdigest())

if __name__=="__main__":
    check(Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().with_name("RESULTS.json"))
