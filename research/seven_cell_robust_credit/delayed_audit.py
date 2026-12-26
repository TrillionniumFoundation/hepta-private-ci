"""Independent dated join, Python decisions and exhaustive payment checks from UCI bytes."""
from bisect import bisect_left
from collections import Counter,defaultdict
from datetime import datetime,timedelta
from hashlib import sha256
import json
from pathlib import Path
import sys

from scale_audit import HERE,FIT,source,best_cut,choose,check

ARMS = "threshold refresh calendar F S global freeze constant never previous majority plain H".split()
WEEK = timedelta(days=7)


def pack(value):
    return (json.dumps(value,separators=(",",":"),sort_keys=True)+"\n").encode()


def digest(raw):
    return sha256(raw).hexdigest()


def state(root,name,receipt):
    raw = (root/name).read_bytes()
    check(digest(raw)==receipt)
    return json.loads(raw)


def group(t,x,p):
    slot = t.hour//6 + (4 if t.isoweekday() in (6,7) else 0)
    return 5*slot+bisect_left([0,p,2*p,4*p],x)


def review(path,city,root,log,book):
    (a,b,c),sizes = source(path,city)
    p = 20 if city=="washington" else 100
    train = [choose(u,3)+choose(v,5) for u,v in zip(a,b,strict=True)]
    examples = [r for s in train for r in s]
    check(book["training"]==digest(pack(examples)) and book["price"]==p)
    cuts = [best_cut(row,p)[1] for row in train]
    constants = [sum(abs(x-y) for _,x,y in s)>8*p for s in train]
    fine = defaultdict(list)
    coarse = defaultdict(list)
    def record(t,x,y):
        g = group(t,x,p)
        fine[g].append(abs(x-y))
        coarse[g//5].append(abs(x-y))
    for stamp,x,y in sorted(examples):
        record(datetime.fromisoformat(stamp),x,y)
    def vote(values,n=32):
        return sum(e-p for e in values[-n:])>=0
    frozen = {i:vote(fine[i]) for i in range(40)}
    seed = [fine[i][:] for i in range(40)]
    tasks = sorted(t for row in c for t in row)
    n = len(tasks)
    check(log["requests"]==n and log["hours"]==sizes[-1])
    original = (root/"continuous").read_bytes()
    check((root/"resumed").read_bytes()==original and digest(original)==log["trace"])
    faults = (root/"altered").read_bytes()
    check(digest(faults)==log["altered"] and len(faults.splitlines())==n)
    visible = b"".join(pack([i,t,x]) for i,(t,x,_) in enumerate(tasks))
    check(visible==(root/"visible").read_bytes() and digest(visible)==log["visible"])
    check(state(root,"start",log["initial"])["fine"]==seed)
    metrics = {name:dict(hits=0,reads=0,loss=0,peak=0,miss=0) for name in ARMS}
    changes = {s:dict(actions=0,save=0,harm=0,tie=0,benefit=0,cost=0) for s in ["F","S","plain"]}
    seen = {}
    settled = set()
    queue_peak = 0
    pair = defaultdict(list)
    cumulative = dict.fromkeys(ARMS[:5],0)
    leaders = Counter()
    bins = [[0,0,0,0] for _ in range(40)]
    calls = different = achievable = item = 0
    points = iter(log["checkpoints"])
    for i,((stamp,x,y),good,altered) in enumerate(zip(tasks,original.splitlines(),faults.splitlines(),strict=True)):
        now = datetime.fromisoformat(stamp)
        then = now-WEEK
        check(now not in seen)
        last = 0
        if then in seen:
            prev,truth,old = seen[then]
            check(x==truth and then not in settled)
            settled.add(then)
            last = abs(prev-x)
            record(then,prev,x)
            for name in cumulative:
                cumulative[name] += p if old[name] else last
            if old["F"]!=old["S"]:
                pair[group(then,prev,p)].append([p if old[k] else last for k in ["F","S"]])
        g = group(now,x,p)
        j = g//5
        errors = fine[g][-32:]
        gains = [b-a for a,b in pair[g][-16:]]
        calls += 2*bool(gains)
        fast,slow = vote(errors,4),vote(errors)
        winner = min(cumulative,key=cumulative.get)
        leaders[winner] += 1
        votes = [x>cuts[j],True,vote(coarse[j]),fast,slow]
        votes.extend([votes[ARMS.index(winner)],frozen[g],constants[j],False,last>p,
                      sum(1 if v>p else -1 for v in errors)>0,
                      fast if sum(gains)>0 else slow,fast if sum(gains)>max([0]+gains) else slow])
        actions = dict(zip(ARMS,votes,strict=True))
        seen[now] = (x,y,actions)
        check([stamp,x,[y if v else None for v in votes]]==json.loads(good))
        check(pack([stamp,x,[y if v else None for v in votes]])==good+b"\n")
        changed = (y+int(i>=n//2))%1000001
        check(pack([stamp,x,[changed if v else None for v in votes]])==altered+b"\n")
        error = abs(x-y)
        losses = {}
        for name,act in actions.items():
            loss = losses[name] = p if act else error
            row = metrics[name]
            row["reads"] += act
            row["loss"] += loss
            row["peak"] = max(row["peak"],loss)
            row["hits"] += act==(error>p)
            row["miss"] = max(row["miss"],0 if act else error)
        for name,row in changes.items():
            if actions["H"]==actions[name]:
                continue
            gain = losses[name]-losses["H"]
            row["actions"] += 1
            row["save"] += gain>0
            row["harm"] += gain<0
            row["tie"] += gain==0
            row["benefit"] += max(0,gain)
            row["cost"] += max(0,-gain)
        different += fast!=slow
        item += min(p,error)
        achievable += min(losses["F"],losses["S"])
        for k,v in enumerate([losses["F"],losses["S"],losses["H"],int(fast!=slow)]):
            bins[g][k] += v
        # Count all visible requests strictly less than a week old without using the actor queue.
        aged = bisect_left(tasks,((then+timedelta(hours=1)).strftime("%Y-%m-%dT%H"),),0,i+1)
        queue_peak = max(queue_peak,i+1-aged)
        if i+1 in (n//2,n):
            point = next(points)
            check(point["index"]==i+1)
            name = f"resumed.{i+1}"
            d = state(root,name,point["state"])
            check(point["size"]==(root/name).stat().st_size)
            live = []
            for t,(prev,_,acts) in seen.items():
                if t>then:
                    live.append([24*t.toordinal()+t.hour,prev,group(t,prev,p),[int(acts[k]) for k in ARMS[:5]]])
            check(0<len(live)==point["pending"]==i+1-aged and live==d["queue"])
            check(d["settled"]==len(settled)==point["settled"] and d["peak"]==queue_peak==point["peak"])
            check(d["expired"]==point["expired"]==aged-len(settled))
            check(d["cost"]==list(cumulative.values()) and d["cut"]==cuts and d["constant"]==constants)
            check(d["freeze"]==seed and d["fine"]==[fine[k][-32:] for k in range(40)])
            check(d["coarse"]==[coarse[k][-32:] for k in range(8)])
            check(d["recent"]==[pair[k][-16:] for k in range(40)])
    check(next(points,None) is None)
    check(log["reads"]=={k:v["reads"] for k,v in metrics.items()})
    for name,row in changes.items():
        check(row["benefit"]-row["cost"]==metrics[name]["loss"]-metrics["H"]["loss"])
    floor = min(metrics[k]["loss"] for k in ARMS[:-1])
    best = [k for k in ARMS[:-1] if metrics[k]["loss"]==floor]
    candidate = metrics["H"]
    conditions = dict(loss=candidate["loss"]<floor,
                      hits=candidate["hits"]>=max(metrics[k]["hits"] for k in best),
                      reads=candidate["reads"]<=min(metrics[k]["reads"] for k in best))
    constant = sum(min(r[0],r[1]) for r in bins)
    check(item<=achievable<=constant<=min(metrics[k]["loss"] for k in ("F","S")))
    return dict(metrics=metrics,changes=changes,different=different,leaders=leaders,loss_gap=candidate["loss"]-floor,
                best=best,checks=conditions,passed=all(conditions.values()),decisions=n*4,selection_calls=calls,
                by_context_F_S_H_disagreements=bins,oracle=dict(any=item,choose=achievable,context=constant))


def run(dc,seoul,folder):
    book = (HERE/"scale_fit.json").read_bytes()
    logs = json.loads((HERE/"delayed_receipts.json").read_bytes())
    check(digest(book)==FIT==logs["fit"])
    for kernel in ("delayed","retention"):
        check(digest((HERE/f"{kernel}_kernel.json").read_bytes())==logs[kernel])
    result = {c:review(p,c,folder/c,logs[c],json.loads(book)[c])
              for c,p in [("washington",dc),("seoul",seoul)]}
    result["passed"] = all(d["passed"] for d in result.values())
    return result


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
