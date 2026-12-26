"""Independent reference from UCI rows. No imports from the service or policy."""
import datetime as dt
from hashlib import sha256
import json
from pathlib import Path
import sys
from zipfile import ZipFile

RAW = "b70182d0d0508e9abbb79306ce5c0cec34869000f8220175ac83d11dbe845401"
FROZEN = "b37000cecce867b6d4dbcde73f82dccfe9f4f379e653b7f4df53f73748194ce7"
NAMES = "selected always never train validation majority loss threshold".split()


def check(ok):
    if not ok:
        raise ValueError("disagreement with original chronology, price or assignment")


def source(path):
    check(sha256(path.read_bytes()).hexdigest()==RAW)
    partitions = [{},{},{}]
    with ZipFile(path) as folder:
        rows = folder.read("hour.csv").decode("ascii").strip().splitlines()
    columns = rows[0].split(",")
    j,k,m = map(columns.index,["dteday","hr","cnt"])
    for row in rows[1:]:
        fields = row.split(",")
        day = dt.datetime.strptime(fields[j],"%Y-%m-%d").replace(hour=int(fields[k]))
        ix = int(day>=dt.datetime(2011,7,1))+int(day>=dt.datetime(2012,1,1))
        check(day not in partitions[ix])
        partitions[ix][day] = int(fields[m])
    sets = []
    for values in partitions:
        buckets = [[] for _ in range(8)]
        for t in sorted(values):
            old = t-dt.timedelta(hours=168)
            if old not in values:
                continue
            x,y = values[old],values[t]
            raw = f'["hepta-cache-uci275-v1","{RAW}","{t:%Y-%m-%dT%H}",{x},20]\n'
            bucket = (4 if t.isoweekday() in (6,7) else 0)+t.hour//6
            buckets[bucket].append((sha256(raw.encode("ascii")).hexdigest(),x,y))
        sets.append(buckets)
    return sets


def draw(v,k):
    return [v[int(len(v)*(q+0.5)/k)] for q in range(k)]


def baseline(first,second,plan):
    check([i for i,_,_ in first]==plan["a"])
    check([i for i,_,_ in second]==plan["b"])
    a,b = [[abs(y-x) for _,x,y in pool] for pool in (first,second)]
    train = sorted(a)[1]>20
    val = sorted(b)[2]>20
    all_data = first+second
    cuts = {x for _,x,y in all_data}|{-1}
    best = min(cuts,key=lambda c:(sum(20 if x>c else abs(y-x)
                                       for _,x,y in all_data),-c))
    selected = train and sorted(b)[1]>20
    check(int(selected)==plan["selected"] and int(train)==plan["candidate"])
    check(plan["threshold"]==best)
    return [selected,True,False,train,val,sorted(a+b)[3]>20,sum(a+b)>160],best


def run(path,gate,out,replay):
    check(sha256(gate.read_bytes()).hexdigest()==FROZEN)
    check(out.read_bytes()==replay.read_bytes())
    book = json.loads(gate.read_bytes())
    a,b,c = source(path)
    score = {k:dict(correct=0,loss=0,reads=0) for k in NAMES}
    total = n = grouped = oracle = 0
    buckets = []
    seen = set()
    with out.open("rb") as trace:
        for i,rows in enumerate(c):
            fixed,cut = baseline(draw(a[i],3),draw(b[i],5),book["cells"][i])
            errors = [abs(y-x) for _,x,y in rows]
            flat = min(20*len(rows),sum(errors))
            grouped += flat
            oracle += sum(min(d,20) for d in errors)
            chosen = 20*len(rows) if fixed[0] else sum(errors)
            buckets.append(dict(slot=i,selected=int(fixed[0]),n=len(rows),
                                should_read=sum(d>20 for d in errors),keep=sum(errors),
                                refresh=20*len(rows),selection=chosen,missed=chosen-flat))
            for ident,x,y in rows:
                key,values = json.loads(trace.readline())
                check(key==ident and key not in seen)
                seen.add(key)
                n += 1
                for name,v,flag in zip(NAMES,values,fixed+[x>cut],strict=True):
                    check((v==y and type(v) is int) if flag else v is None)
                    result = score[name]
                    result["correct"] += int(flag==(abs(y-x)>20))
                    result["reads"] += int(flag)
                    result["loss"] += 20 if flag else abs(y-x)
                    total += int(flag)
        check(not trace.read())
    check(sum(r["selection"] for r in buckets)==score["selected"]["loss"])
    lowest = min(v["loss"] for key,v in score.items() if key!="selected")
    leaders = [k for k,v in score.items() if k!="selected" and v["loss"]==lowest]
    hits = max(score[k]["correct"] for k in leaders)
    count = min(score[k]["reads"] for k in leaders)
    main = score["selected"]
    passed = main["loss"]<lowest and main["reads"]<=count and main["correct"]>=hits
    return dict(archive=RAW,gate=FROZEN,tasks=n,reads_per_run=total,bytes_per_run=total*4,
                trace=sha256(out.read_bytes()).hexdigest(),cold_equal=True,arms=score,slots=buckets,
                oracle_item=oracle,oracle_constant_by_slot=grouped,best_controls=leaders,
                excess_loss=main["loss"]-lowest,passed=passed)


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
