"""Independent chronological scoring of the retained B or C replies against the public source."""
from collections import Counter
import csv
from datetime import date,timedelta
from fractions import Fraction
from hashlib import sha256
import io
import json
from math import isqrt
from pathlib import Path
import struct
import sys

from receipt_views import streams
from share_core import W, HERE, digest, require, encode

TRAIN = "4947b24a5e20399bdf82ad41ca8e3b87c3c3720465c913704250ad42cbb6da76"
MEMBERS = ("Chengdu","Guangzhou","Shanghai","Shenyang")
NAMES = ("latest","level","motion","direct","boost","extra","coarse")


def expected(raw,year):
    data=csv.reader(io.TextIOWrapper(io.BytesIO(raw),encoding="ascii",newline=""))
    idx=next(data).index("PM_US Post")
    times={}
    for row in data:
        now=int(row[1])
        if now<year:
            continue
        if now>year:
            break
        if 8<=int(row[4])<=18:
            key=((year*100+int(row[2]))*100+int(row[3]))*100+int(row[4])
            v=row[idx].strip()
            num=1000*Fraction(v) if v not in ("","NA") else None
            require(key not in times and (num is None or num.denominator==1),"raw record")
            times[key]=None if num is None else int(num)
    require(len(times)==365*11,"clock")
    for day in range(365):
        t=date(year,1,1)+timedelta(days=day)
        key=(t.year*10000+t.month*100+t.day)*100
        yield key,[times[key+8+j] for j in range(11)]


def bound(b,raw,reads,loss):
    low=W-isqrt((W-b)**2+loss)
    high=isqrt(b*b+loss)
    if reads==0:
        if 2*b<W:
            high=min(high,W//2-1)
        else:
            low=max(low,W//2)
    return min(max(raw,low),high)


def count(city,panel,arm,log,trace,config,table):
    total=Counter()
    projected=arm not in ("latest","direct")
    for day,values in panel:
        credit=1
        budget=W*W//8
        attempts=0
        for i in range(10):
            stamp=day+9+i
            x,y=values[i],values[i+1]
            k=6 if x is None else sum(x>=n*1000 for n in (25,50,75,100,150))
            b=config["rates"][k]
            slot=-1
            if i==0 or arm=="latest":
                raw=b
            else:
                require(x is not None,"past stop")
                level=min(160,x//1000)
                delta=0 if i<2 else level-min(160,values[i-1]//1000)
                if arm=="coarse":
                    level=min(160,config["median"][k])
                    delta=0
                slot=level*49+24+max(-24,min(24,delta))
                raw=int.from_bytes(table[4*slot:4*slot+4],"little")
            p=bound(b,raw,credit,budget) if projected else raw
            high=int(2*p>=W)
            truth=None if y is None else int(y>=75000)
            q=[city,stamp,k,slot,raw,p]
            replies=[]
            for a in (high,1-high):
                tag=[b"PMR0",b"PMR1"][a]
                v=y if a==truth else (1<<32)-1
                replies.append(struct.pack(">4sQI",tag,stamp,v))
                if a==truth:
                    break
            require(next(log)==q+[[r.hex() for r in replies]], "ordered access")
            trace.update(encode([city,stamp,slot,raw,p]))
            trace.update(b"".join(replies))
            n=len(replies)
            attempts+=1
            total.update(reads=n,bytes=16*n,hits=2-n,changed=int(high!=int(b*2>=W)),
                         projected=int(raw!=p),values_used=int(slot>=0 and arm!="coarse"),
                         verified=int(y is not None),pending=int(y is None),queries=1,
                         raw_switch=int(int(2*raw>=W)!=int(2*b>=W)))
            if y is None:
                break
            miss=(p-W*truth)**2
            total["squared"]+=miss
            credit+=2-int(int(2*b>=W)==truth)-n
            budget+=(b-W*truth)**2-miss
            if projected:
                require(min(credit,budget)>=0, "prefix limits")
            total["max_extra"]=max(total["max_extra"],1-credit)
            total["max_excess_loss"]=max(total["max_excess_loss"],W*W//8-budget)
        total["not_started"]+=10-attempts
    require(total["verified"]>0 and total["reads"]+total["hits"]==2*total["queries"], "complete")
    return dict(total,brier=total["squared"]/(W*W*total["verified"]))


def review(source,training,paid,stage):
    label=stage.lower()
    calls=json.loads((HERE/f"receipt_runs_{label}.json").read_bytes())
    require(stage in ("B","C","cold") and calls["trained"]==TRAIN,"mode")
    year=2014 if stage=="B" else 2015
    require(year==calls["year"] and digest(HERE/"receipt_train.json")==TRAIN,"receipt")
    fixed=json.loads((HERE/"receipt_train.json").read_bytes())
    require(digest(training/"config.json")==fixed["config"],"base")
    config=json.loads((training/"config.json").read_bytes())
    panels={name:list(expected(raw,year)) for name,raw in streams(source)}
    arms=NAMES if stage!="cold" else (calls["chosen"],)
    require(set(arms)==set(calls["arms"]) and set(panels)==set(MEMBERS),"coverage")
    if stage!="B":
        pin=HERE/"receipt_selection.json"
        require(digest(pin)==calls["selection"] and json.loads(pin.read_bytes())["selected"]==calls["chosen"],
                "B commitment")
    results={}
    for arm in arms:
        table=None
        if arm!="latest":
            model={"coarse":"level","direct":"motion"}.get(arm,arm)
            file=training/(model+".bin")
            require(digest(file)==fixed["models"][model]["sha256"],"route")
            table=file.read_bytes()
        receipt=paid/(arm+".jsonl")
        log=map(json.loads,receipt.read_bytes().splitlines())
        trace=sha256()
        rows={name:count(name,panels[name],arm,log,trace,config,table) for name in MEMBERS}
        require(next(log,None) is None,"trailing record")
        total=sum(r["reads"] for r in rows.values())
        n=sum(r["queries"] for r in rows.values())
        require(calls["arms"][arm]==dict(file=digest(receipt),trace=trace.hexdigest(),paid=total,bytes=16*total,
                questions=n,kernels=0 if arm in ("direct","latest") else n),"dispatch")
        results[arm]=rows
    return dict(year=year,trained=TRAIN,selection=calls["selection"],chosen=calls["chosen"],
                runs=digest(HERE/f"receipt_runs_{label}.json"),methods=results)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(review(*map(Path,sys.argv[1:4]),sys.argv[4])))
