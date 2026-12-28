"""Only timestamps. Check the B and C calendars before requesting any counts."""
from collections import defaultdict
from datetime import datetime,timedelta
from hashlib import sha256
import json
from pathlib import Path
import sys
from urllib.parse import urlencode
from urllib.request import Request,urlopen

from lineage_source import check,wire

POOL=[["100009426","101009426"],["100009428","101009428"],["100047029","101047029"],["100057316","101057316"],["100057319","101057319"],["100057320","101057320"],["100062893","101062893"],["300020241","353286383"],["300020904","353290723"],["300024007","353311336"],["300027723","353336102"],["300038506","353418002"],["300038509","353418027"],["300040736","353438192"],["300041240","353442111"],["300042336","353449977"],["300043074","353456322"],["300043076","353456328"],["300043078","353456334"]]
START=datetime(2025,1,6)
WEEK=timedelta(days=7)
ROOT="https://data.cityofnewyork.us/resource/ct66-47at.json"


def page(site,flow,a,b):
    clause=(f"sensor_id='{site}' AND flowid='{flow}' AND travelmode='bike' AND granularity='PT15M' "
            f"AND status='raw' AND timestamp >= '{a.isoformat()}' AND timestamp < '{b.isoformat()}'")
    u=ROOT+"?"+urlencode({"$select":"timestamp","$where":clause,"$limit":"34000","$order":"timestamp"})
    try:
        with urlopen(Request(u,headers={"User-Agent":"HeptaResearch/1.0"}),timeout=72) as r:
            raw=r.read(2000001)
    except (OSError,TimeoutError):
        check((b-a).days>=28)
        mid=a+timedelta(days=(b-a).days//2)
        return page(site,flow,a,mid)+page(site,flow,mid,b)
    check(len(raw)<=2000000)
    rows=json.loads(raw)
    check(len(rows)<34000 and all(set(r)=={"timestamp"} for r in rows))
    stamps=[datetime.fromisoformat(k["timestamp"]) for k in rows]
    check(all(a<=k<b for k in stamps))
    return [(stamps,sha256(raw).hexdigest())]


def assess(site,flow):
    pages=page(site,flow,START,START+44*WEEK)
    parts=defaultdict(list)
    for records,_ in pages:
        for t in records:
            parts[t.replace(minute=0,second=0,microsecond=0)].append(t)
    keep={h for h,r in parts.items() if sorted(r)==[h+timedelta(minutes=i) for i in (0,15,30,45)]}
    requirements=[]
    for g in range(4):
        start=START+11*g*WEEK
        row=[]
        for i in range(21,77):
            day=start+timedelta(days=i)
            available=sum(all(day+timedelta(hours=h)-j*WEEK in keep for j in range(4)) for h in range(24))
            row.append(available)
        requirements.append([sum(row[:14]),sum(row[14:35]),sum(row[35:]),min(row)])
    ok=all(a>=252 and b>=378 and c>=378 and m>0 for a,b,c,m in requirements)
    return dict(sensor=site,flow=flow,sources=[p for _,p in pages],hours=len(keep),calendar=requirements,ok=ok)


def choose(folder):
    folder.mkdir(mode=0o700,exist_ok=True)
    trials=[]
    sites=[]
    for s,f in POOL:
        p=folder/(s+".json")
        if not p.exists():
            ans=assess(s,f)
            with p.open("xb") as h:
                h.write(wire(ans))
        item=json.loads(p.read_bytes())
        check(item["sensor"]==s and item["flow"]==f)
        trials.append(item)
        if item["ok"]:
            sites.append([s,f])
        if len(sites)==6:
            break
    return dict(trials=trials,chosen=sites)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(choose(Path(sys.argv[1]))))
