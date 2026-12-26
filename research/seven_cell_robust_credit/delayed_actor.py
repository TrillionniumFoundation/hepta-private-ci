"""One visible event in, one proposal out. Settlement uses only an exact weekly lag."""
from datetime import datetime
from hashlib import sha256
import json
import os
from pathlib import Path
import sys

from cache_tasks import encoded,require
from quarter_bare import mapped
from retention_bound import LOCK as RET,reference

LOCK = "ccab5ffba7fd8b808a617e5fbb1136602daee77330b90f732ac1e9d33bcda263"
NAMES = ("threshold refresh calendar F S global freeze constant never previous majority plain H").split()


def key(stamp,x,p):
    t = datetime.fromisoformat(stamp)
    require(t.strftime("%Y-%m-%dT%H")==stamp and type(x)==int and 0<=x<=10**6,"event domain")
    slot = (t.weekday()>=5)*4+t.hour//6
    return 24*t.toordinal()+t.hour,slot*5+sum(x>v for v in [0,p,2*p,4*p])


def remember(sequence,item,n):
    sequence.append(item)
    del sequence[:-n]


def initial(book,rows):
    p = book["price"]
    require(len(rows)==64 and sha256(encoded(rows)).hexdigest()==book["training"],"initial probes")
    fine = [[] for _ in range(40)]
    coarse = [[] for _ in range(8)]
    for stamp,x,y in sorted(rows):
        _,g = key(stamp,x,p)
        fine[g].append(abs(x-y))
        coarse[g//5].append(abs(x-y))
    return dict(version=1,price=p,training=book["training"],clock=0,index=0,settled=0,expired=0,
                peak=0,queue=[],cost=[0]*5,recent=[[] for _ in range(40)],fine=fine,
                coarse=coarse,freeze=[s[:] for s in fine],
                cut=[r["cut"] for r in book["slots"]],
                constant=[r["controls"]["loss"] for r in book["slots"]])


def load(raw,pin):
    require(len(raw)<=131072 and sha256(raw).hexdigest()==pin,"snapshot identity")
    d = json.loads(raw)
    require(encoded(d)==raw and d["version"]==1 and d["price"] in (20,100),"format")
    require(all(type(d[k])==int and d[k]>=0 for k in
                ("clock","index","settled","expired","peak")),"accounting")
    check_queue(d)
    for label,n,cap in (("fine",40,32),("coarse",8,32),("freeze",40,8),("recent",40,16)):
        require(len(d[label])==n,"partition")
        for row in d[label]:
            require(len(row)<=cap,"window")
            for item in row:
                seq = item if label=="recent" else [item]
                require(len(seq)==(2 if label=="recent" else 1) and
                        all(type(k)==int and 0<=k<=10**6 for k in seq),"evidence")
    require(len(d["cost"])==5 and all(type(c)==int and 0<=c<=10**6*d["settled"]
                                       for c in d["cost"]),"expert costs")
    require(len(d["cut"])==len(d["constant"])==8 and
            all(type(k)==int and -1<=k<=10**6 for k in d["cut"]) and
            all(type(k)==int and k in (0,1) for k in d["constant"]),"frozen controls")
    start = d["clock"]-168
    for clock,x,g,acts in d["queue"]:
        t = datetime.fromordinal(clock//24).replace(hour=clock%24)
        require(start<clock<=d["clock"] and key(t.strftime("%Y-%m-%dT%H"),x,d["price"])==(clock,g),
                "pending context")
        require(len(acts)==5 and all(type(i)==int and i in (0,1) for i in acts),"pending actions")
        start = clock
    return d


def check_queue(d):
    n = len(d["queue"])
    require(n<=d["peak"]<=168 and d["index"]==d["settled"]+d["expired"]+n,"weekly accounting")
    require((d["queue"][-1][0] if n else 0)==d["clock"],"last request")


def settle(d,cutoff,x):
    q = d["queue"]
    while q and q[0][0]<cutoff:
        q.pop(0)
        d["expired"] += 1
    if not q or q[0][0]!=cutoff:
        return None
    _,previous,group,acts = q.pop(0)
    error = abs(previous-x)
    remember(d["fine"][group],error,32)
    remember(d["coarse"][group//5],error,32)
    losses = [d["price"] if a else error for a in acts]
    for i,value in enumerate(losses):
        d["cost"][i] += value
    if acts[3]!=acts[4]:
        remember(d["recent"][group],losses[3:],16)
    d["settled"] += 1
    return error


def step(d,index,stamp,x,bit,score):
    p = d["price"]
    clock,g = key(stamp,x,p)
    slot = g//5
    require(index==d["index"] and clock>d["clock"],"event order")
    prior = settle(d,clock-168,x)
    def decide(seq):
        result = bit(len(seq),sum(seq),p)
        require(result in (0,1),"native action")
        return result
    seq = d["fine"][g]
    f,s = decide(seq[-4:]),decide(seq)
    first = [int(x>d["cut"][slot]),1,decide(d["coarse"][slot]),f,s]
    leader = min(range(5),key=d["cost"].__getitem__)
    actions = first+[first[leader],decide(d["freeze"][g]),d["constant"][slot],0,
                     int(prior is not None and prior>p),int(2*sum(e>p for e in seq)>len(seq))]
    past = d["recent"][g]
    for k in (0,1):
        adopt = False
        if past:
            fast,slow = zip(*past,strict=True)
            adopt = reference(fast,slow,k,score)<0
        actions.append(f if adopt else s)
    d["queue"].append([clock,x,g,first])
    d["clock"] = clock
    d["index"] += 1
    d["peak"] = max(d["peak"],len(d["queue"]))
    check_queue(d)
    return actions


def run(native,retain,source,pin,dest,read_state=load,decide=step):
    handles = []
    try:
        d = read_state(source.read_bytes(),pin)
        bit = mapped(native,LOCK,"delayed",handles)["delayed_read"]
        score = mapped(retain,RET,"retention",handles)["retention_score"]
        for line in sys.stdin.buffer:
            i,t,x = json.loads(line)
            actions = decide(d,i,t,x,bit,score)
            print(sha256(line).hexdigest(),*actions,flush=True)
        data = encoded(d)
        with dest.open("xb") as fd:
            fd.write(data)
            fd.flush()
            os.fsync(fd.fileno())
        print(sha256(data).hexdigest(),flush=True)
    finally:
        while handles:
            os.close(handles.pop())


if __name__=="__main__":
    a,b,c,p,e = sys.argv[1:]
    run(Path(a),Path(b),Path(c),p,Path(e))
