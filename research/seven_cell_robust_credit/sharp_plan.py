"""Choose verification questions and exhibit feasible gate outcomes, without the original targets."""
from pathlib import Path
import json
import sys

from sense_prepare import HERE,check,digest,dump,pin,put
from sharp import FREE,feasible,score
from sharp_audit import events,outcome,read


def retrieve(source,bands,p,mode):
    arms,rows = events(source,p)
    receipt = read("sharp_audit.json")
    f = bands/(p+"."+mode)
    info = receipt["phases"][p][mode]
    check(digest(f)==info["intervals"] and receipt["inputs"]["sharp_audit.py"]==digest(HERE/"sharp_audit.py"),
          "intervals")
    table = json.loads(f.read_bytes())
    check(len(table)==len(rows),"row count")
    return arms,rows,info,table


def favorable(n,acts,r,open_world):
    # An explicit shared target per row. No independent treatment of different arms.
    a = acts[0]
    if r==10000:
        return [a]
    if not r and open_world:
        return [1<<n]
    if not r:
        return [m for m in range(1<<n) if score(a,m)==0]
    possible = []
    for mask in range(1<<n):
        h = (mask&a).bit_count()
        allowed = feasible(FREE if open_world else n,a.bit_count(),h,r)
        if not allowed:
            continue
        low,high = allowed
        if open_world and high>=mask.bit_count():
            check(high<=240000,"outside cap")
            y = mask|(((1<<(high-mask.bit_count()))-1)<<n)
            if score(a,y)==r:
                possible.append(y)
        elif not open_world and low<=mask.bit_count()<=high:
            possible.append(mask)
    return possible


def certificate(p,mode,arms,rows,active):
    targets = []
    max_width = 0
    for _,n,acts,r in rows:
        allowed = favorable(n,acts,r,mode=="open")
        check(allowed,"compatible")
        order = [arms.index(key) for key in active]
        y = min(allowed,key=lambda m:(tuple(score(acts[j],m) for j in order),m))
        check(score(acts[0],y)==r and y.bit_length()<=(FREE if mode=="open" else n),"common target")
        max_width = max(max_width,y.bit_length())
        targets.append(y)
    decisions = {}
    for name in active:
        j = arms.index(name)
        decisions[name] = outcome(p,rows,[score(data[2][j],y) for data,y in zip(rows,targets,strict=True)])
    return dict(all_pass=all(k["accept"] for k in decisions.values()),counts=decisions,
                width=max_width,example=pin(dump([hex(z) for z in targets])))


def plan(p,mode,source,bands):
    arms,rows,info,table = retrieve(source,bands,p,mode)
    # First audit the smallest optimistic full-match surplus among unproved controls.
    other = arms[1:] if p=="C" else ["majority"]
    reports = info["arms"]
    active = sorted(other,key=lambda a:(reports[a]["best"]["hits"],reports[a]["best"]["gap"],a))
    j = arms.index(active[0])
    chosen = reports[active[0]]
    available = [i for i,x in enumerate(table) if x[j][0]!=x[j][1]]
    def priority(i):
        lo,hi = table[i][j]
        weight,n,acts,r = rows[i]
        # A nonzero partial score with a possible exact comparator directly challenges a tie.
        return (int(hi==10000),int(r>0),hi-lo,weight,-i)
    orders = dict(input=available,
                  group=sorted(available,key=lambda i:-rows[i][0]),
                  leverage=sorted(available,key=priority,reverse=True))
    check(all(sorted(r)==available for r in orders.values()),"queue")
    # A failure against a single optimistic control is sufficient. Otherwise construct a
    # positive witness shared by all active controls. A negative witness needs only one arm.
    positive = None if info["forced"] else certificate(p,mode,arms,rows,active)
    if positive is not None:
        check(positive["all_pass"],"joint witness failed")
    can_fail = any(not reports[a]["worst"]["accept"] for a in active)
    check(can_fail,"negative witness")
    status = "reject" if info["forced"] else "ambiguous"
    return dict(phase=p,mode=mode,control=active[0],decisive=info["forced"],status=status,
                k=len(available),orders=orders,positive=positive,pre=chosen["state"])


def run(source,bands,out):
    out.mkdir(mode=0o700)
    results = {}
    for p in "BCS":
        for mode in ("open","closed"):
            record = plan(p,mode,source,bands)
            key = p+"."+mode
            put(out/key,dump(record["orders"]))
            results[key] = {**record,"orders":pin(dump(record["orders"]))}
    return dict(results=results,inputs={k:digest(HERE/k) for k in
                ("sharp_audit.json","sharp_observe.json","sharp_audit.py","sharp.py","sharp_plan.py")})


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
