"""Projection and exact support counts, using already selected archive slots."""
from collections import Counter,defaultdict
from hashlib import sha256
from pathlib import Path
import json
import sys

from ..student_teacher_crossreplace import train as t

HERE = Path(__file__).parent
LEVELS = ("H","S1","S2","S4","S8","R")
MODES = ("seen","positive","distinct","local")
DOMAINS = ("airline","retail")
FILES = ("PLAN.md","train.py","test_train.py")
h,check = t.h,t.check


def identifiers(context):
    """Validate grouped output slots and retain whole batches."""
    seq = context.roles
    stops = [0]
    i = 0
    while i<len(seq):
        if seq[i] in (0,1):
            i += 1
            continue
        check(2<=seq[i]<=6 and i+1<len(seq))
        n = seq[i+1]
        place = seq[i+2:i+2+n]
        check(n>0 and sorted(place)==list(range(32,32+n)))
        i += n+2
        stops.append(i)
    check(len(stops)>1 and stops[-1]==len(seq))
    keys = [context.history]
    for length in (1,2,4,8):
        pos = stops[max(0,len(stops)-1-length)]
        keys.append((context.history,int(pos>0),seq[pos:]))
    keys.append(seq)
    return tuple(keys)


def features(cases):
    supports = {}
    for target,keys,owner,success in cases:
        if keys not in supports:
            supports[keys] = [set(),set()]
        if success:
            supports[keys][0].add(owner)
            supports[keys][1].add(target)
    return {key:(1,int(bool(users)),int(len(users)>=2),
                  int("airline" in sources),int("retail" in sources))
            for key,(users,sources) in supports.items()}


def signs(tables):
    raw = []
    for level,table in zip(LEVELS,tables,strict=True):
        stable = [(repr(k),list(table[k])) for k in sorted(table)]
        raw.append(dict(level=level,entries=len(stable),signature=t.compact(stable)))
    return raw


def devices(repo):
    records,panels,details,_ = t.previous.lessons(repo)
    choices = []
    for group in t.PANELS:
        d = group.split("-")[0]
        slots = panels[group]
        selected = t.p.select(records,slots,"middle")
        rows = []
        for i,entry in enumerate(selected):
            owner = (d,slots[i][2])
            rows.append(tuple((d,identifiers(event.context),owner,
                              event.truth>=2) for event in entry))
        choices.append(rows)
    return choices,details["inventory"]


def run(repo):
    tick = h.now()
    files = {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}
    old = t.previous.HERE/"models.json"
    files["window"] = sha256(old.read_bytes()).hexdigest()
    cases,inventory = devices(repo)
    local = h.elapsed(tick)
    start = h.now()
    snapshots = {}
    counts = Counter()
    for i,mask,teachers in t.ORDERS:
        if len(set(teachers))!=3:
            continue
        # Group by number of retail device shards. Relative k changes by target domain.
        k = mask.bit_count()
        if k not in snapshots:
            snapshots[k] = [defaultdict(lambda:[0]*5) for _ in LEVELS]
        counts[k] += 1
        selected = [cases[i if mask&(1<<(j%3)) else 0][j][int(teachers[j%3])]
                    for j in range(24)]
        for idx,table in enumerate(snapshots[k]):
            realized = features((d,keys[idx],user,pos) for d,keys,user,pos in selected)
            for key,entries in realized.items():
                row = table[key]
                for col,val in enumerate(entries):
                    row[col] += val
    check([counts[x] for x in range(4)]==[78,234,234,78])
    summary = {str(k):dict(count=n,index=signs(snapshots[k])) for k,n in counts.items()}
    register = dict(versions=sum(counts.values()),files=files,grouped=summary,inventory=inventory)
    return register,dict(projection=local,tables=h.elapsed(start),total=h.elapsed(tick)),snapshots,counts


if __name__=="__main__":
    check(len(sys.argv)==3)
    t.deliver(*run(Path(sys.argv[2]))[:2])
