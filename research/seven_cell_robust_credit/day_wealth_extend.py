"""What-if Jan 1-7 visibility. The next A archive controls availability only."""
from collections import Counter, defaultdict
import csv
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
import re
import sys

from day_wealth import Evidence, NAMES, evolution, probabilities
from day_wealth_review import factors, join
from delay_cycle import choose_actions, locks, parse
from delay_review import read
from delay_stream import Kernel, check, fingerprint, inputs, wire


def endpoints(source,s,y):
    return mask(source,s,y,read("delay_ab.json"))


def mask(source,s,y,pins):
    name=f"{s}-{y+1}A"
    path=source/(name+".csv")
    if name not in pins:
        check(not path.exists())
        return None
    raw=path.read_bytes()
    check(not path.is_symlink() and sha256(raw).hexdigest()==pins[name]["sha256"])
    # A later value can affect the mask, never a prediction or a previous label.
    table=defaultdict(list)
    for stamp,n in list(csv.reader(raw.decode("ascii").splitlines()))[1:]:
        dt=datetime.fromisoformat(stamp)
        if dt.month!=1 or dt.day>7:
            continue
        t=dt.replace(minute=0,second=0,microsecond=0)
        ok=bool(re.fullmatch(r"[0-9]+(?:\.0+)?",n)) and Fraction(n)<=10**6
        table[t].append(t==dt and ok)
    available={(d.date(),d.hour) for d,code in table.items() if code==[True]}
    # Independent hour bins and numeric conversion.
    cells=[[] for _ in range(168)]
    for line in raw.decode("ascii").splitlines()[1:]:
        t,n=line.replace('"','').split(",")
        dt=datetime.strptime(t,"%Y-%m-%dT%H:%M:%S.%f")
        pos=(dt-datetime(y+1,1,1)).days*24+dt.hour
        if not 0<=pos<168:
            continue
        try:
            v=Decimal(n)
            valid=0<=v<=10**6 and int(v)==v
        except InvalidOperation:
            valid=False
        cells[pos].append(valid and dt==datetime(y+1,1,1)+timedelta(hours=pos))
    check(available=={(date(y+1,1,i//24+1),i%24) for i,vs in enumerate(cells) if vs==[True]})
    return available


def path(native,visible,data,available,parent,alt,forecasts,old):
    later={(date.fromisoformat(stamp),h):x for stamp,xs,_ in visible for h,_,x in xs}
    tape=[]
    reasons=Counter()
    for stamp,slots,results in data:
        today=date.fromisoformat(stamp)
        delivery=today+timedelta(days=7)
        total=0
        gains=[0]*4
        for (h,g,x),y in zip(slots,results,strict=True):
            opened=h in parent[stamp]
            if alt is None:
                p,q=forecasts[stamp][h]
                d=[(p-q)*(p+q-z) for z in (0,131072)]
            else:
                d=[int(opened)-int(h in alt[stamp]),int(h in alt[stamp])-int(opened)]
            if not any(d):
                continue
            total+=max(map(abs,d))
            outcome=d[int(abs(x-y)>20)]
            original=opened or (delivery,h) in later
            rollover=not original and bool(available and (delivery,h) in available)
            future=delivery.year!=today.year and not original
            if rollover:
                check(future)
            if not original:
                reasons["next_A" if rollover else "no_file" if future and available is None
                        else "no_hour" if future else "interior"]+=1
            for i,include in enumerate([original,original or rollover,original or future,True]):
                gains[i]+=outcome if include else min(d)
        check(gains==sorted(gains))
        tape.append((stamp,total,gains))
    check(sum(reasons.values())==old["missing"])
    out=dict(missing=dict(reasons))
    for j,desc in enumerate(["lag7","extension","all_end","full"]):
        stats,trace=evolution(native,tape,j)
        check(stats==factors(tape,j))
        if j in (0,3):
            check(stats==old[desc])
        out[desc]=[stats["first"],stats["peak"],sum(row[2][j] for row in tape)]
        if j:
            check(all(min(v-u for u,v in zip(a[1:],b[1:],strict=True))>=0
                      for a,b in zip(previous,trace,strict=True)))
        previous=trace
    return out


def run(center,wealth,ab,c):
    original=join()
    prior=locks()
    kernel=Kernel(center)
    native=Evidence(wealth)
    tables={}
    for n,fit,visible,data,scores in inputs(ab,c):
        site,y=n.rsplit("-",1)
        archive=endpoints(ab,site,int(y))
        admin=prior["cases"][n]["search"]["M"]["result"]
        a,b=[parse(ab/(n+t+".csv"),site,int(y),t)[0] for t in "AB"]
        predictions=probabilities(a+b,visible)
        choice=choose_actions(kernel,fit,visible)
        routes=[("auto","auto.28.16"),(admin["E"],"auto.28.16"),
                (admin["E"],admin["H"]),("auto",None)]
        item=dict(mask=len(archive) if archive is not None else None,tests={})
        for test,(base,target) in zip(NAMES,routes,strict=True):
            report=original["cases"][n]["panel"][test]
            item["tests"][test]=path(native,visible,data,archive,choice[base],choice.get(target),
                                     predictions,report)
        tables[n]=item
    check(len(tables)==32 and kernel.calls==original["daycenter"])
    return dict(cases=tables,daywealth=native.calls,daycenter=kernel.calls,prior=fingerprint(original))


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(*map(Path,sys.argv[1:]))))
