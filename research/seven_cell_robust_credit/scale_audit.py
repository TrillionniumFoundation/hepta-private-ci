"""Audit the two cities from source bytes, rebuilding histories, gains and all replies."""
import datetime as dt
from hashlib import sha256
from itertools import groupby
import json
from pathlib import Path
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ARCHIVES = {"washington":"b70182d0d0508e9abbb79306ce5c0cec34869000f8220175ac83d11dbe845401",
            "seoul":"139e9908f0a3544bb222386855c9ce107e96467306bb8e4ce936aab59e7baac4"}
FIT = "9b991ef584ac719bce9e2c24a8d6701cfe8847410de3d7e095f97c63c15ed307"
ORDER = ("scale local shared_guard shared shared_threshold threshold "
         "selected loss majority train validation always never").split()


def check(value):
    if not value:
        raise ValueError("chronology, calibration or execution disagrees")


def source(path,city):
    check(sha256(path.read_bytes()).hexdigest()==ARCHIVES[city])
    dc = city=="washington"
    cuts = [dt.datetime(2011,7,1),dt.datetime(2012,1,1)] if dc else [
        dt.datetime(2018,3,2),dt.datetime(2018,6,1)]
    segments = [{},{},{}]
    with ZipFile(path) as z:
        rows = z.read("hour.csv" if dc else "SeoulBikeData.csv").decode("latin1").splitlines()
    for line in rows[1:]:
        r = line.split(",")
        if dc:
            stamp = dt.datetime.fromisoformat(r[1]).replace(hour=int(r[5]))
            y = int(r[-1])
        else:
            d,m,year = map(int,r[0].split("/"))
            stamp = dt.datetime(year,m,d,int(r[2]))
            y = int(r[1])
        bank = segments[sum(stamp>=t for t in cuts)]
        check(stamp not in bank and 0<=y<=10**6)
        bank[stamp] = y
    result = []
    for bank in segments:
        groups = [[] for _ in range(8)]
        for u in sorted(bank):
            key = u-dt.timedelta(hours=168)
            if key in bank:
                slot = (4 if u.isoweekday()>5 else 0)+u.hour//6
                groups[slot].append((u.strftime("%Y-%m-%dT%H"),bank[key],bank[u]))
        result.append(groups)
    return result,list(map(len,segments))


def choose(items,k):
    return [items[int(len(items)*(i+0.5)/k)] for i in range(k)]


def best_cut(rows,p):
    current = p*len(rows)
    best = (current,1)
    for x,block in groupby(sorted(rows,key=lambda r:r[1]),key=lambda r:r[1]):
        current += sum(abs(y-x)-p for _,_,y in block)
        best = min(best,(current,-x))
    return best[0],-best[1]


def model(rows,p,book):
    errors = sorted(abs(y-x) for _,x,y in rows)
    t = sum(v[1] for v in rows)+len(rows)*p
    cut = best_cut(rows,p)[1]
    check(book["state"]==[sum(errors),t,errors[-1]] and cut==book["cut"])
    # Integer cut where (cache+p)*signal first exceeds price*t.
    def frontier(signal):
        return (p*t)//signal-p if signal else 10**6
    return frontier(sum(errors[:-1])),frontier(sum(errors)),cut


def ballots(rows,p,entry):
    errors = [abs(y-x) for _,x,y in rows]
    a = sorted(errors[:3])
    b = sorted(errors[3:])
    result = dict(train=int(a[1]>p),validation=int(b[2]>p),majority=int(sorted(errors)[3]>p),
                  selected=int(a[1]>p and b[1]>p),loss=int(sum(errors)>len(rows)*p),
                  always=1,never=0)
    check(result==entry["controls"])
    return result


def review(archive,root,city,book,logs):
    p = 20 if city=="washington" else 100
    check(p==book["price"])
    (a,b,c),sizes = source(archive,city)
    rows = [choose(k,3)+choose(l,5) for k,l in zip(a,b,strict=True)]
    training = [r for slot in rows for r in slot]
    commitment = (json.dumps(training,separators=(",",":"))+"\n").encode()
    check(sha256(commitment).hexdigest()==book["training"])
    check(sizes[:2]==book["hours"] and book["eligible"]==[list(map(len,g)) for g in (a,b)])
    sg,sr,sh = model(training,p,book["shared"])
    data = (root/"sc_trace").read_bytes()
    check(data==(root/"sc_again").read_bytes() and sha256(data).hexdigest()==logs["trace"])
    responses = iter(data.splitlines())
    metrics = {name:dict(reads=0,hits=0,loss=0) for name in ORDER}
    n = perfect = constant = mono = 0
    split = []
    for i,tests in enumerate(c):
        slot = book["slots"][i]
        g,r,h = model(rows[i],p,slot)
        static = ballots(rows[i],p,slot)
        optimal,cut = best_cut(tests,p)
        errors = [abs(y-x) for _,x,y in tests]
        perfect += sum(min(p,v) for v in errors)
        mono += optimal
        constant += min(sum(errors),p*len(errors))
        begin = {arm:value["loss"] for arm,value in metrics.items()}
        for stamp,x,y in tests:
            j,t,v,outputs = json.loads(next(responses))
            check(i==j and stamp==t and x==v)
            intended = [x>g,x>r,x>sg,x>sr,x>sh,x>h]+[bool(static[s]) for s in ORDER[6:]]
            for arm,value,act in zip(ORDER,outputs,intended,strict=True):
                check((type(value) is int and value==y) if act else value is None)
                m = metrics[arm]
                m["reads"] += int(act)
                m["loss"] += p if act else abs(x-y)
                m["hits"] += int(act==(abs(x-y)>p))
            n += 1
        local = {arm:value["loss"]-begin[arm] for arm,value in metrics.items()}
        check(all(loss>=optimal for loss in local.values()))
        split.append(dict(group=i,n=len(tests),loss=local,oracle=optimal,oracle_cut=cut,
                          guarded_cut=g,raw_cut=r))
    check(next(responses,None) is None)
    check({k:v["reads"] for k,v in metrics.items()}==logs["paid"])
    check(logs["records"]==n and logs["calls"]==2*n and logs["fit"]==FIT)
    check(logs["missing_cache"]==sizes[2]-n and logs["city"]==city and logs["width"]==4)
    loss = {k:v["loss"] for k,v in metrics.items()}
    best = min(loss[k] for k in ORDER[1:])
    leaders = [k for k in ORDER[1:] if loss[k]==best]
    candidate = metrics["scale"]
    checks = dict(loss=candidate["loss"]<best,
                  reads=candidate["reads"]<=min(metrics[k]["reads"] for k in leaders),
                  hits=candidate["hits"]>=max(metrics[k]["hits"] for k in leaders))
    group = loss["local"]-loss["shared"]
    group_guarded = loss["scale"]-loss["shared_guard"]
    return dict(total=n,hours=sizes,reads=sum(logs["paid"].values()),checks=checks,
                gap=loss["scale"]-best,best=leaders,passed=all(checks.values()),
                item_oracle=perfect,slot_oracle=constant,threshold_oracle=mono,
                group=group,group_guarded=group_guarded,interaction=group_guarded-group,
                guard=loss["shared_guard"]-loss["shared"],guard_local=loss["scale"]-loss["local"],
                metrics=metrics,slots=split)


def run(dc,dcroot,seoul,seoulroot):
    payload = (HERE/"scale_fit.json").read_bytes()
    check(sha256(payload).hexdigest()==FIT)
    fit = json.loads(payload)
    logs = json.loads((HERE/"scale_receipts.json").read_bytes())
    result = {}
    for city,archive,root in [("washington",dc,dcroot),("seoul",seoul,seoulroot)]:
        result[city] = review(archive,root,city,fit[city],logs[city])
    result["passed"] = all(r["passed"] for r in result.values())
    return result


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
