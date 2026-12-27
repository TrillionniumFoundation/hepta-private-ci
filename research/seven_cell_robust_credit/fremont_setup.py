"""Create one isolated role's hourly Seattle cache questions. Export no labels."""
from collections import Counter
import csv
from datetime import datetime,timedelta
from decimal import Decimal,InvalidOperation
import io
import json
import os
from pathlib import Path
import sys

from cache_tasks import HERE,PRICE,Task,encoded,require,sample
from fremont_download import YEARS,interval
from quarter_bare import mapped
from sensor_routes import LOCK
from settle_payer import initialise
from settle_store import install,token

K = {"A":3,"B":5,"C":1}
DELAY = timedelta(days=7)
PINS = json.loads((HERE/"fremont_source.json").read_bytes())


def identity(t):
    return token(encoded(["seattle-65db-xm6k-week-v1",t.stamp,t.x,PRICE]))


def section(folder,year,phase,bit):
    key = f"{year}{phase}"
    raw = (folder/(key+".csv")).read_bytes()
    a,b = interval(year,phase)
    require(PINS[key]==dict(bytes=len(raw),sha256=token(raw)),"source bytes")
    rows = list(csv.DictReader(io.StringIO(raw.decode("ascii"))))
    stamps = [datetime.fromisoformat(v["date"]) for v in rows]
    require(all(a<=t.date()<b and t.tzinfo is None and t.minute==t.second==t.microsecond==0
                for t in stamps) and stamps==sorted(stamps),"hour")
    frequencies = Counter(stamps)
    bank = {}
    for t,r in zip(stamps,rows,strict=True):
        if frequencies[t]!=1:
            continue
        try:
            v = Decimal(r["fremont_bridge"])
        except InvalidOperation:
            continue
        if v.is_finite() and 0<=v<=1000000 and int(v)==v:
            bank[t] = int(v)
    groups = [[] for _ in range(8)]
    for t,y in bank.items():
        if t-DELAY not in bank:
            continue
        w = int(t.weekday()>=5)
        hi = bit(t.hour,11,w)
        g = bit(t.hour%12,5,hi)
        require(hi==2*w+t.hour//12 and g==4*w+t.hour//6,"HIA clock")
        groups[g].append(Task(t.strftime("%Y-%m-%dT%H"),bank[t-DELAY],y))
    duplicate = sum(n for n in frequencies.values() if n>1)
    usable = list(map(len,groups))
    checks = dict(rows=len(rows),duplicated_rows=duplicate,
                  absent_hours=(b-a).days*24-len(frequencies),
                  invalid_singletons=len(rows)-duplicate-len(bank),valid_hours=len(bank),
                  digest=token(encoded([[t.isoformat(),x] for t,x in bank.items()])),
                  pairs=usable,hia=2*sum(usable))
    return checks,[sample(g,K[phase]) if len(g)>=K[phase] else [] for g in groups]


def index(folder,kernel,role,target):
    require(role in ("AC","B") and PRICE==20,"role")
    require(all(not (folder/f"{year}{p}.csv").exists() for p in "ABC" if p not in role
                for year in YEARS),"section separation")
    entries = {}
    fds = []
    try:
        bit = mapped(kernel,LOCK,"sensor",fds)["sensor_bit"]
        for year in YEARS:
            parts,items = {},{}
            for phase in role:
                parts[phase],items[phase] = section(folder,year,phase,bit)
            mode = f"fremont{year}"
            missing = [i for i in range(8) if any(not items[p][i] for p in role)]
            entry = dict(parts=parts,missing=missing)
            entries[mode] = entry
            if missing:
                continue
            rows = []
            for slot in range(8):
                block = []
                for p,k in K.items():
                    block.extend(items[p][slot] if p in role else [None]*k)
                rows.append(block)
            ids = [[identity(t) if t is not None else None for t in block] for block in rows]
            entry["assignment"] = token(encoded(ids))
            if role=="B":
                public = encoded([mode,[q[3:8] for q in ids]])
                entry["public"] = token(public)
            if target is None:
                continue
            root = target/mode
            install(root,mode,rows,role,identify=identity)
            info = json.loads((root/"assignment").read_bytes())
            require(info["ids"]==ids and set(info["pins"])==set(role),"record identity")
            for phase,pin in info["pins"].items():
                initialise(root/phase,pin)
            if role=="B":
                with (root/"public").open("xb") as fd:
                    fd.write(public)
    finally:
        while fds:
            os.close(fds.pop())
    return dict(role=role,entries=entries,sensor=LOCK,source=token((HERE/"fremont_source.json").read_bytes()),
                code=token(Path(__file__).read_bytes()))


if __name__=="__main__":
    os.umask(0o077)
    folder,kernel,role,*args = sys.argv[1:]
    require(len(args)<=1,"output")
    target = Path(args[0]) if args else None
    if target is not None:
        target.mkdir()
    print(json.dumps(index(Path(folder),Path(kernel),role,target),sort_keys=True,separators=(",",":")))
