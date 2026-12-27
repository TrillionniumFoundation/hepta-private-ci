"""Fixed delayed-memory deck with common B calls, static baselines and untouched C."""
from collections import Counter, defaultdict
import csv
from datetime import datetime, timedelta
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from daycenter import Kernel, features, train
from delay_source import CASES, SITES, key, pin
from delayed_memory import RATE, memory
from fremont_daily import IMAGE, NAMES, budget, check, engine, fingerprint, optimize, tasks, wire

HERE = Path(__file__).resolve().parent
DECK = ("auto.28.16","auto","half.14.16","gap","shared.14.4","auto.56.4")
NAME = dict(zip(NAMES,DECK,strict=True))
STARTS = dict(zip(("M","L"),NAMES[:2],strict=True))


def parse(path,site,year,phase):
    check(path.is_file() and not path.is_symlink())
    raw = path.read_bytes()
    lines = csv.reader(raw.decode("ascii").splitlines())
    check(next(lines) == ["date", SITES[site][1]])
    times = [datetime(year,m,1) for m in (1,5,9)]+[datetime(year+1,1,1)]
    i = "ABC".index(phase)
    lo,hi = times[i:i+2]
    seen = defaultdict(list)
    mixed = Counter()
    for date, value in lines:
        hour = datetime.fromisoformat(date)
        check(lo<=hour<hi)
        start = hour.replace(minute=0,second=0,microsecond=0)
        if hour!=start:
            mixed[start] += 1
        seen[start].append(value)
    data = {}
    for t,values in seen.items():
        if t not in mixed and len(values)==1 and re.fullmatch(r"[0-9]+(?:\.0+)?",values[0]):
            y = int(Fraction(values[0]))
            if y<=10**6:
                data[t] = y
    days = defaultdict(list)
    months = set()
    groups = Counter()
    for time in sorted(data):
        lag = time - timedelta(hours=168)
        if lag not in data:
            continue
        j = time.hour + 24*int(time.weekday()>=5)
        days[time.date().isoformat()].append((time.hour,j,data[lag],data[time]))
        groups[j] += 1
        months.add(time.month)
    rows = [(day,[t[:3] for t in values],[t[3] for t in values]) for day,values in days.items()]
    n = sum(groups.values())
    complete = n>=2000 and len(groups)==48 and len(months)==4 and (phase!="B" or len(rows)>=10)
    meta = dict(bytes=len(raw), sha256=sha256(raw).hexdigest(), pairs=n, days=len(rows),
                mixed_hours=len(mixed), subhour=sum(mixed.values()),
                valid=len(data), months=sorted(months), groups=[groups[i] for i in range(48)],
                duplicates=sum(len(v) for v in seen.values() if len(v)>1),
                missing=int((hi-lo)/timedelta(hours=1))-len(seen),
                invalid=sum(len(v)==1 for v in seen.values())-len(data),
                complete=complete, tasks=fingerprint(rows))
    return rows,meta


def verify(source,parts):
    pins = json.loads((HERE/("delay_"+parts.lower()+".json")).read_bytes())
    names = {key(s,y,p) for s,y in CASES for p in parts}
    check(not source.is_symlink() and set(pins)==names)
    check({f.name for f in source.iterdir()}=={n+".csv" for n in names})
    for s,y in CASES:
        for p in parts:
            n = key(s,y,p)
            file = source/(n+".csv")
            check(not file.is_symlink() and pin(file.read_bytes(),s)==pins[n])


def choose_actions(k,model,batch):
    # Drop y before the computation, including from the history buffer.
    outer = [(d,xs,None) for d,xs,_ in batch]
    long = features(outer,model)
    windows = {h:list(memory(outer,h)) for h in (14,28,56)}
    def score(row,rate):
        return k(*row,rate) % 2**32
    moves = {}
    for name in DECK:
        kind,*setting = name.split(".")
        rate = RATE[kind]
        picks = {}
        for i,(stamp,day,_) in enumerate(long):
            ranking = []
            for index,row in enumerate(day):
                value = score(row[3:],rate)
                if setting:
                    h,w = map(int,setting)
                    short = windows[h][i][index]
                    if short:
                        m = short[0]
                        value = (w*value+m*score(short,rate))//(w+m)
                ranking.append((-value,row[0]))
            picks[stamp] = sorted(hour for _,hour in sorted(ranking)[:len(day)//4])
        moves[name] = picks
    return moves


def measure(batch,picks):
    loss = hits = n = fees = 0
    moves = []
    for stamp,xs,ys in batch:
        selected = picks[stamp]
        moves.append((stamp,selected))
        fees += 20*len(selected)
        for (h,_,x),y in zip(xs,ys,strict=True):
            error = abs(x-y)
            loss += 20 if h in selected else error
            hits += int((h in selected)==(error>20))
            n += 1
    return dict(loss=loss,hits=hits,labels=n,fees=fees,actions=fingerprint(moves))


def compare(winner,z):
    order,values = z["accepted"],z["panel"]
    check(winner==z["external"] and set(order)==set(values))
    best = min(order,key=lambda name:sum(values[name]))
    margins = {}
    for name in order:
        delta = [a-b for a,b in zip(values[winner],values[name],strict=True)]
        check(len(delta)==10)
        margins[NAME[name]] = sum(delta)-max(0,max(delta))
    safe = max(order,key=lambda t:margins[NAME[t]])
    if margins[NAME[safe]]<=0:
        safe = winner
    return dict(E=NAME[winner],R=NAME[best],H=NAME[safe],margins=margins)


def learn(k,source,module,s,y):
    (a,ma),(b,mb) = [parse(source/(key(s,y,p)+".csv"),s,y,p) for p in "AB"]
    out = dict(a=ma,b=mb,available=ma["complete"] and mb["complete"])
    if not out["available"]:
        return out
    pre,post = train(a),train(a+b)
    moves = choose_actions(k,pre,b)
    blocks = tasks(b)
    def loss(token,i):
        return measure(blocks[i],moves[NAME[token]])["loss"]
    out["fit"] = fingerprint([pre,post])
    out["b_moves"] = fingerprint(moves)
    out["search"] = {}
    for keyname,start in STARTS.items():
        win,z = optimize(module,y,start,loss,"E")
        out["search"][keyname] = dict(result=compare(win,z),trace=z,bill=budget(blocks,z["trace"]))
    return out


def choose(native,source,wheel):
    verify(source,"AB")
    k = Kernel(native)
    module = engine(wheel)
    cases = {key(s,y,""):learn(k,source,module,s,y) for s,y in CASES}
    return dict(cases=cases,gepa=IMAGE,calls=k.calls)


def locks():
    chunks = [json.loads((HERE/f"delay_lock_{i}.json").read_bytes()) for i in range(1,6)]
    cases = {n:v for piece in chunks for n,v in piece["cases"].items()}
    check(set(cases)=={key(s,y,"") for s,y in CASES})
    check(sum(len(item["cases"]) for item in chunks)==len(cases))
    head = chunks[0]
    check(all(item["gepa"]==IMAGE and item["calls"]==head["calls"] for item in chunks))
    raw = dict(cases=cases,gepa=IMAGE,calls=head["calls"])
    check(all(item["digest"]==fingerprint(raw) for item in chunks))
    return raw


def apply(native,source,target):
    verify(source,"AB")
    verify(target,"C")
    locked = locks()
    k = Kernel(native)
    cases = {}
    for s,y in CASES:
        n = key(s,y,"")
        prev = locked["cases"][n]
        a,ma = parse(source/(n+"A.csv"),s,y,"A")
        b,mb = parse(source/(n+"B.csv"),s,y,"B")
        check(ma==prev["a"] and mb==prev["b"])
        c,mc = parse(target/(n+"C.csv"),s,y,"C")
        item = dict(c=mc,available=prev["available"] and mc["complete"])
        if item["available"]:
            post = train(a+b)
            check(prev["fit"]==fingerprint([train(a),post]))
            moves = choose_actions(k,post,c)
            item["scores"] = scores = {t:measure(c,v) for t,v in moves.items()}
            check(len({(v["labels"],v["fees"]) for v in scores.values()})==1)
            for label,entry in prev["search"].items():
                for rule in "ERH":
                    scores[rule+"_"+label] = scores[entry["result"][rule]]
        cases[n] = item
    return dict(cases=cases,calls=k.calls,lock=fingerprint(locked))


if __name__=="__main__":
    native,phase,source,resource = sys.argv[1:]
    check(phase in ("ab","c"))
    run = choose if phase=="ab" else apply
    sys.stdout.buffer.write(wire(run(Path(native),Path(source),Path(resource))))
