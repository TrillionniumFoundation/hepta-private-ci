"""One visible pair at the fixed daily cutoff. Public development archives only."""
from base64 import b64encode
from collections import defaultdict
from datetime import datetime,timedelta
from hashlib import sha256
import json
from pathlib import Path
from statistics import median_low
from struct import Struct
import sys
import zlib

from deferred_check import HERE,wire
from fremont_reference import recorded
from grow_reserve import points
from hour_numeric import Kernel
from scale_audit import check
from settle_split_check import digest

PAIR = Struct("<6bHib")
FEATURES = ("cache","innovation","shortfall","seven","variation","near")


def value_panel(rows):
    series = {datetime.fromisoformat(s):x for s,x in rows}
    out = {}
    for stamp,x in rows:
        day = datetime.fromisoformat(stamp)
        back = [day-timedelta(days=i) for i in range(1,29)]
        previous = [t for t in back if t in series and (day.weekday()<5)==(t.weekday()<5)]
        history = [series[t] for t in previous]
        middle = median_low(history or [x])
        # Current residuals are not available. In a valid weekly cache,
        # x(t) is the observation one week after x(t-7).
        week = [abs(x-series[t]) for t in back[6::7] if t in series]
        current = [t-timedelta(days=7) for t in previous]
        known = [abs(series[s]-series[t]) for s,t in zip(previous,current,strict=True)
                 if t in series and t in back]
        nearby = [day+timedelta(hours=h) for h in (-2,-1,1,2)]
        within = [series[t] for t in nearby if t in series and t.date()==day.date()]
        mean = lambda v:sum(v)//max(len(v),1)
        out[stamp] = (x,abs(x-middle),max(middle-x,0),mean(week),mean(known),abs(x-mean(within or [x])))
    return out


def contrasts(rows,api):
    score = points(rows,api)
    x = value_panel(rows)
    byday = defaultdict(list)
    for i,(stamp,_) in enumerate(rows):
        byday[stamp[:10]].append(i)
    base,proposals = set(),[]
    for date,items in sorted(byday.items()):
        order = sorted(items,key=lambda i:(-score[rows[i][0]],i))
        n = len(order)//4
        if n:
            base.update(order[:n])
            i,j = order[n],order[n-1]
            a,b = rows[i][0],rows[j][0]
            gap = (score[b]-score[a]+511)//512
            check(0<=gap<=8000000)
            state = tuple(min(127,max(-127,u-v)) for u,v in zip(x[a],x[b],strict=True))
            proposals.append((i,j,state,gap))
    return base,proposals


def grade(base,pairs,truth):
    check(len(set(j for _,j,_,_ in pairs))==len(pairs))
    check(all(i not in base and j in base for i,j,_,_ in pairs))
    original = [sum((i in base)==(d>20) for i,d in enumerate(truth)),
                sum(20 if i in base else d for i,d in enumerate(truth)),len(base)]
    data = bytearray()
    for i,j,signal,gap in pairs:
        hit = 2*(int(truth[i]>20)-int(truth[j]>20))
        # The largest reachable dot product is 6*127*4. A strict test never
        # accepts any larger gap, so all such inputs have the same action.
        data.extend(PAIR.pack(*signal,min(gap,3048),truth[i]-truth[j],hit))
    return original,data


def blocks(root):
    for i in range(5):
        path = root/f"growTrial{i}a"
        yield 0,path/"visible.json",path/"outcomes.json",recorded(f"grow_release{i}.json")
    ny = root/"metroRuna"
    yield 1,ny/"shown",ny/"sealed",recorded("metro_scored.json")


def sample(root,api):
    packed = bytearray()
    info = []
    for city,visible,hidden,control in blocks(root):
        roster = json.loads(visible.read_bytes())
        check(digest(wire(roster))==control["roster"])
        panels = {k:contrasts(rows,api) for k,rows in sorted(roster["requests"].items())}
        revealed = json.loads(hidden.read_bytes())
        check(digest(wire(revealed))==control["answers"])
        for tag,(base,steps) in panels.items():
            ref = control["records"][tag]["scores"]["q_M8" if city else "M8"]
            old,data = grade(base,steps,revealed["answer"][tag])
            check(old==ref[:3] and (city or digest(wire(sorted(base)))==ref[3]))
            info.append([city,tag,len(steps),*old,digest(wire(steps))])
            packed.extend(data)
    check(len(info)==96 and len(packed)==PAIR.size*sum(x[2] for x in info))
    return bytes(packed),info


def pack(root,image,output):
    base = Kernel(image)
    try:
        raw,keys = sample(root,base)
        plan = [[k,(int(tag[-4:])-2016)//2,n] for k,tag,n,*rest in keys]
        data = dict(code=digest(raw),schedule=plan,payload=b64encode(zlib.compress(raw,9)).decode("ascii"))
        template = (HERE/"margin_device.py").read_bytes()
        body = template.replace(b"EXAMPLES = None",b"EXAMPLES = "+wire(data).strip())
        check(body.count(b"EXAMPLES = {")==1 and len(body)<256*1024)
        with output.open("xb") as fh:
            fh.write(body)
        return dict(examples=len(raw)//PAIR.size,rows=keys,features=FEATURES,calls=base.calls,
                    input=sha256(raw).hexdigest(),job=digest(body),size=len(body),source=digest(template))
    finally:
        base.close()


if __name__=="__main__":
    print(json.dumps(pack(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
