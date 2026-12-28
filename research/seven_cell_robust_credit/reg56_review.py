"""Independent reconstruction of all three locks from 15-minute rows and the two prior calendars."""
from collections import Counter,defaultdict
from datetime import datetime,timedelta
from decimal import Decimal as D,getcontext
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

Q=1<<32
P=3*Q//4
HERE=Path(__file__).resolve().parent
SITES="300038509 300040736 300041240 300042336 300043074 300043076 300043078".split()
SUB=SITES[:4]+SITES[-1:]
getcontext().prec=80


def require(x):
    if not x:
        raise ValueError("raw count audit")


def wire(obj):
    return (json.dumps(obj,sort_keys=True,separators=(",",":"))+"\n").encode()


def hash_of(obj):
    return sha256(wire(obj)).hexdigest()


def locked(name,h):
    body=(HERE/name).read_bytes()
    require(sha256(body).hexdigest()==h)
    return json.loads(body)


def raw(folder,name,registry):
    f=folder/name
    require(f.is_file() and not f.is_symlink())
    rows=[]
    trace=[]
    for page in json.loads(f.read_bytes()):
        body=page.pop("body").encode()
        require(sha256(body).hexdigest()==page["sha256"])
        trace.append(page)
        for record in json.loads(body):
            t=datetime.fromisoformat(record["timestamp"])
            u=str(record.get("counts",""))
            v=int(D(u)) if re.fullmatch(r"[0-9]{1,12}(?:[.]0+)?",u) else -1
            rows.append((t,v))
    spec=registry[name]
    require(len(rows)==spec["records"] and len(trace)==spec["pages"] and hash_of(trace)==spec["source"])
    require(hash_of([(k.isoformat(),v) for k,v in sorted(rows)])==spec["normalized"])
    return rows


def hours(rows,origin):
    data=defaultdict(dict)
    invalid=set()
    for t,v in rows:
        micros=(t-origin)//timedelta(microseconds=1)
        i,j=divmod(micros,3600_000000)
        require(0<=i<11*168)
        if j in data[i] or j%900_000000 or v<0:
            invalid.add(i)
        data[i][j]=v
    return {i:sum(a.values()) for i,a in data.items()
            if i not in invalid and len(a)==4 and sum(a.values())<=10**6}


def predictions(a,b,c,bank):
    k=b+c
    j=k+a
    def rms(p):
        return (p-Q*b)**2+(p-Q*c)**2
    def mae(p):
        return abs(p-Q*b)+abs(p-Q*c)
    def quant(x):
        return int(D(x)*Q+D("0.5"))
    full=[P]+bank
    d=D(3).sqrt()
    return dict(panel=min(full,key=rms),mae=min(full,key=mae),parent=P,A=Q*a,
                single1=quant(D(1+2*b)/4),single2=quant(D(1+2*c)/4),
                pair=quant(D(k)/2),mean=quant(D(j)/3),Jeffreys=quant(D(j+0.5)/4),
                iid=quant((j+d/2)/(3+d)),binary=min([P,Q*a],key=rms))


def history(root,start,old):
    old_n=[]
    for i,r in enumerate(root):
        ab,c=old[i]
        for name in sorted(ab):
            if not name.endswith(f"-{start}-AB.json"):
                continue
            data=raw(r/"AB",name,ab)+raw(r/"C",name.replace("-AB.","-C."),c)
            old_n.append((name.split("-")[0],sorted(data)))
    require(len(old_n)==12)
    return old_n

def replay(folder,prior,a,b,c):
    result={(r["site"],r["g"]):r for r in c["rows"]}
    require(len(result)==len(c["rows"])==28 and a["canonical"]==b["canonical"]==SUB)
    require(a["panels"]==[[813488016,1729460137,P],[1729460137,2317573102,3481479280]])
    require(a["parent"]==P and len(b["table"])==8)
    events=[]
    overlap=[]
    paid=[0]*4
    for g in range(1,5):
        origin=datetime(2025,1,6)+timedelta(weeks=11*(g-1))
        old=history(prior[0],g,prior[1])
        for s in SITES:
            key=f"{s}.{g}"
            parts=[]
            for part,meta,first,end in zip("ABC",[a,b,c],[0,5,9],[5,9,11],strict=True):
                name=f"{s}-{g}-{part}.json"
                data=raw(folder/part,name,meta["registry"])
                def inside(t):
                    return first<=(t-origin)//timedelta(days=7)<end
                require(all(inside(t) for t,_ in data))
                parts.extend(data)
                require(len(hours(data,origin))==meta["registry"][name]["hours"])
                for old_s,old_data in old:
                    if sorted(data)==[r for r in old_data if inside(r[0])]:
                        overlap.append([s,g,part,old_s])
            x=hours(parts,origin)
            dif=sorted(abs(x[i]-x[i+168]) for i in range(336) if i in x and i+168 in x)
            t=dif[(3*len(dif)+3)//4-1]
            source=a["rows"][key]
            require([len(dif),t]==source["calibration"])
            offers=[]
            chosen=[]
            matches=[]
            counts=[0]*16
            for i in range(168):
                y=[]
                for j,week in enumerate((3,5,7,9)):
                    n=168*week+i
                    if n in x and n+168 in x:
                        y.append(int(abs(x[n+168]-x[n])>t))
                        paid[j]+=1
                    else:
                        y.append(None)
                u,v,w,z=y
                require(source["bits"][i]==("-" if u is None else str(u)))
                if u is not None:
                    bank=a["panels"][u]
                    offers.append([s,g,i,u,P,bank])
                if None in y[:3]:
                    require(b["rows"][key]["row"][i]=="-")
                    continue
                j=4*u+2*v+w
                require(str(j)==b["rows"][key]["row"][i])
                pred=predictions(u,v,w,bank)
                require(pred==b["table"][j])
                chosen.append([s,g,i,j,pred])
                if z is not None:
                    matches.append([s,g,i,j,z,pred])
                    counts[2*j+z]+=1
            require(hash_of(offers)==source["frozen"] and len(offers)==source["n"])
            require(hash_of(chosen)==b["rows"][key]["used"] and len(chosen)==b["rows"][key]["n"])
            row=result[s,g]
            require(hash_of(matches)==row["proof"] and row["pattern"]==counts and len(matches)==row["n"])
            require((len(dif)>=252 and len(matches)>=126)==row["ready"])
            require(row["loss"]==loss(matches))
            events.extend(matches)
    return events,paid,overlap


def loss(events):
    return {k:sum((m[-1][k]-Q*m[4])**2 for m in events) for k in events[0][-1]}


def summary(events):
    d=loss(events)
    delta={k:v-d["panel"] for k,v in d.items() if k!="panel"}
    flag=Counter()
    for _,_,_,j,y,v in events:
        p=v["panel"]
        flag["positive"]+=y
        flag["kept"]+=int(p==P)
        flag["split"]+=int(j%4 in (1,2))
        flag["win"]+=int(abs(p-y*Q)<abs(P-y*Q))
        flag["lose"]+=int(abs(p-y*Q)>abs(P-y*Q))
    require(flag["kept"]+flag["win"]+flag["lose"]==len(events))
    return dict(n=len(events),tally=+flag,loss=d,delta=delta,strict=all(x>0 for x in delta.values()))

def account(events,c,label,sites):
    r=c[label]
    require(sites==r["sites"])
    data=[x for x in events if x[0] in sites]
    main=summary(data)
    require(main==r["pooled"])
    drops={s:summary([x for x in data if x[0]!=s]) for s in sites}
    for i in range(1,5):
        require(summary([x for x in data if x[1]==i])==r["windows"][str(i)])
    require(r["worst"]=={k:min([v["delta"][k],s] for s,v in drops.items()) for k in main["delta"]})
    ready=len(sites)>=2 and all(row["ready"] for row in c["rows"] if row["site"] in sites)
    require(ready==r["coverage"] and r["pass_all"]==(ready and main["strict"] and all(x["strict"] for x in drops.values())))
    by_pattern={}
    for i in range(8):
        rows=[x for x in data if x[3]==i]
        v=summary(rows)
        by_pattern[i]=dict(n=len(rows),ones=sum(x[4] for x in rows),
                           delta={k:v["delta"][k] for k in ("mae","iid","Jeffreys")})
    require(sum(d["delta"]["mae"] for d in by_pattern.values())==main["delta"]["mae"])
    require(all(by_pattern[j]["delta"]["mae"]==0 for j in (0,3,4,7)))
    return dict(patterns=by_pattern,strictly_better_after_drop={
        k:sum(d["delta"][k]>0 for d in drops.values()) for k in main["delta"]},
        worst_rate={k:list(map(str,min((D(r["delta"][k])/r["n"]/Q/Q,s) for s,r in drops.items())))
                    for k in main["delta"]},checks=len(drops)+5)


def run(folder,m47,m50):
    a=locked("reg56_a.json","ba52cd41840adb9dea02bea15f6c8121ff9c48bc26c018ac46a6751167a1a0ff")
    b=locked("reg56_b.json","2f1d521bb93886211a4ed67eddadfe92c5c48f6b0b483f35ae114ab9375dde9e")
    c=locked("reg56_results.json","700c58d416480426ffb761588bb2af91c62e889055fae6b43e45ff2c4a5f6996")
    old=[]
    for n,ha,hc in [
            (47,"02dc2bb7191d335ea8964a18d656a99465627fee64825f92aa74f4aa2e5d12ff",
             "332a93bf74cb0dc60791ff748ac2ad4cf9ceaa4086b22fb624a069e567a4c18b"),
            (50,"33fcc9dc7bd9e1ed2e8838d8a36116adffa6e28de95701376d63f3f6be8b0ff5",
             "6f21426444b828b022d3f04cc788433ad1a3f323f51a886efd0abd57d0c5e73c")]:
        old.append([locked(f"reg{n}_lock.json",ha)["registry"],
                    locked(f"reg{n}_results.json",hc)["calendar"]])
    events,paid,overlap=replay(folder,([m47,m50],old),a,b,c)
    return dict(paid=paid,comparisons=3*7*12*4,overlap=overlap,events=len(events),digest=hash_of(events),
                groups={k:account(events,c,k,sites) for k,sites in
                        (("main",SITES),("unique",SUB),("diagnostic",SUB[:4]))})


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(*map(Path,sys.argv[1:]))))
