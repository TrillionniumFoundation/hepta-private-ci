"""Independent replay by enumerating labels on the union and varying the outside count."""
from collections import Counter
from fractions import Fraction
from functools import lru_cache
import json
from pathlib import Path
import sys

from agentd_hia import PIN
from priced_audit import solve
from priced_supervise import expected
from sharp_live import FEED,HERE,LOCK,check,digest,dump,pin,put


def utility(a,y):
    if a==y:
        return 10000
    return (20000*(a&y).bit_count())//(a.bit_count()+y.bit_count())


@lru_cache(maxsize=65536)
def independent(a,b,r):
    # Enumerate every subset of the two masks' union. At most 4096 possible masks.
    # Additional names never affect intersections. For any one subset the alternative
    # score decreases with extra names, so the endpoints of its admissible range suffice.
    candidates = []
    union = a|b
    m = union
    while True:
        if not a and not m and r==10000:
            candidates.append(utility(b,0))
        start = a.bit_count()+m.bit_count()
        credit = (a&m).bit_count()*20000
        low = max(0,credit//(r+1)+1-start)
        high = 524288-union.bit_count()
        if r:
            high = min(high,credit//r-start)
        if low<=high:
            for extra in (low,high):
                n = b.bit_count()+m.bit_count()+extra
                candidates.append((20000*(m&b).bit_count())//n if n else 10000)
        if not m:
            break
        m = (m-1)&union
    check(candidates,"preimage")
    return min(candidates),max(candidates)


def price(dx,n):
    x = Fraction(dx,16*n)
    rounded = round(x)
    if abs(rounded-x)==Fraction(1,2) and abs(rounded)<abs(x):
        rounded += 1 if dx>0 else -1
    check(abs(rounded-x)<=Fraction(1,2),"scale")
    return rounded


def verified(note,actions,targets,w,j,record):
    pair = note["pairs"][j]
    returns,matrices = [],[]
    for bucket,truth in zip(actions[w],targets[w],strict=True):
        matrix = [[utility(row[q],goal) for row,goal in zip(bucket,truth,strict=True)] for q in range(4)]
        matrices.append(matrix)
        returns.append([sum(col) for col in matrix])
    points = [price(row[pair[1]]-row[pair[0]],len(actions[w][i])) for i,row in enumerate(returns[:6])]
    host = solve(points)
    trace,alt = expected(points)
    check(dict(alt,counts=host["counts"])==host==record["host"] and pin(dump(trace))==record["trace"],
          "signed sequence")
    asks = Counter(requests=7)
    checks = Counter()
    paid = []
    for i,first in enumerate([0,2,4,5,7,9]):
        role = host["actions"][first]
        actor,opposite = pair[role],pair[1-role]
        n = len(actions[w][i])
        results = matrices[i]
        size = Counter()
        for pos,row in enumerate(actions[w][i]):
            a,b = row[actor],row[opposite]
            f,g = results[actor][pos],results[opposite][pos]
            lo,hi = independent(a,b,f)
            check(lo<=g<=hi and (a!=b or lo==hi==g),"observed return")
            kind = "equal" if a==b else ("inferred" if lo==hi else "reviewed")
            size[kind] += 1
            checks[kind] += 1
            if kind=="reviewed":
                checks["use_review" if i in (2,5) else "learn_review"] += 1
        asks["primary"] += n
        if size["reviewed"]:
            asks["requests"] += 1
            asks["supplement"] += size["reviewed"]
        dx = returns[i][pair[1]]-returns[i][pair[0]]
        checks["scale_ties"] += int(dx!=0 and points[i]==0)
        checks["price_nonzero"] += int(dx!=0)
        checks["rounded"] += int(points[i]*16*n!=dx)
        paid.append(dict(n=n,first=role,totals=[returns[i][q] for q in pair],gain=points[i],counts=size,
                         readback=pin(dump([results[q] for q in pair]))))
    use,after = host["recovered"]
    cold = matrices[-1][pair[after]]
    asks["cold"] = len(cold)
    check(dict(asks)==record["asks"] and paid==record["prices"] and
          record["cold"]==[after,len(cold),sum(cold),pin(dump(cold))],"all interactions")
    # All three decisions actually used and the best possible tied decision for the pair.
    slots = [returns[i] for i in (2,5,6)]
    values = [v[pair[a]] for v,a in zip(slots,(use,after,after),strict=True)]
    base = [v[pair[0]] for v in slots]
    static = [sum(v[t] for v in slots) for t in range(4)]
    best = max(slots[0][a]+slots[1][b]+slots[2][b] for a in pair for b in pair)
    best4 = max(slots[0][a]+slots[1][b]+slots[2][b] for a in range(4) for b in range(4))
    deploy = sum(len(actions[w][i]) for i in (2,5,6))
    overhead = asks["primary"]+asks["cold"]+asks["supplement"]-deploy
    check(overhead==sum(len(actions[w][i]) for i in (0,1,3,4))+checks["reviewed"],"charges")
    return dict(w=w,j=j,host=host["counts"],adopted="".join(map(str,host["adopted"])),used=[use,after],
                asks=asks,checks=checks,fixed=static,initial=sum(base),deploy=deploy,score=sum(values),
                gains=[x-y for x,y in zip(values,base,strict=True)],upper=best,upper4=best4,extra=overhead)


def summary(rows):
    def total(name):
        return sum(x[name] for x in rows)
    def merged(name):
        bag = Counter()
        for x in rows:
            bag.update(x[name])
        return dict(bag)
    def add(name):
        return list(map(sum,zip(*(x[name] for x in rows),strict=True)))
    fixed = add("fixed")
    score = total("score")
    extra = total("extra")
    gain = score-total("initial")
    stage = add("gains")
    check(sum(stage)==gain,"deployment")
    floor = max(fixed)
    return dict(n=len(rows),score=score,initial=total("initial"),deploy=total("deploy"),extra=extra,
                gain=gain,relative=[score-v for v in fixed],fixed=fixed,stages=stage,
                counts=merged("host"),asks=merged("asks"),checks=merged("checks"),
                decisions=Counter(x["adopted"] for x in rows),
                best_pair=total("upper"),best_four=total("upper4"),headroom=total("upper")-floor,
                after64=score-floor-64*extra)


def report(folder,evidence,out):
    record = json.loads(evidence.read_bytes())
    feed = HERE/"sharp_feed.json"
    note = json.loads(feed.read_bytes())
    check(digest(feed)==record["feed"]==FEED and digest(folder/"arms")==note["proposals"] and
          digest(folder/"gold")==note["evaluation"] and record["package"]==PIN and record["review"]==LOCK,
          "artifacts")
    check(all(digest(HERE/k)==v for k,v in record["sources"].items()),"observer versions")
    actions = json.loads((folder/"arms").read_bytes())
    targets = json.loads((folder/"gold").read_bytes())
    cases = record["records"]
    check(len(cases)==48,"48 cases required")
    verified_rows = [verified(note,actions,targets,*divmod(i,6),data) for i,data in enumerate(cases)]
    # Publish compact, non-identifying counters and hashes. Raw logs and labels stay local.
    groups = [summary(verified_rows[i::6]) for i in range(6)]
    windows = [summary(verified_rows[i:i+6]) for i in range(0,len(verified_rows),6)]
    pooled = summary(verified_rows)
    check(pooled["deploy"]==436*6 and all(x["deploy"]==436 for x in groups),"same exposure")
    check(all(x["fixed"]==groups[0]["fixed"] for x in groups),"fixed")
    check(pooled["fixed"]==[read_score(k)*6 for k in note["arms"]],"official totals")
    check(pooled["counts"]["acknowledged"]==480 and pooled["counts"]["evaluate"]==96 and
          pooled["counts"]["reopened"]==48,"service path")
    compact = [[v["w"],v["j"],v["adopted"],*v["used"],*v["gains"],v["extra"],v["score"]] for v in verified_rows]
    put(out,dump(dict(feed=FEED,host=digest(evidence),rows=compact)))
    return dict(code=digest(Path(__file__)),evidence=digest(evidence),sources=record["sources"],
                compact=digest(out),pooled=pooled,pairs=groups,windows=windows,
                checks=record["checks"],distinct=independent.cache_info().currsize)


def read_score(k):
    return json.loads((HERE/"set_value_C.json").read_bytes())["totals"][k]["total"]


if __name__=="__main__":
    print(json.dumps(report(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
