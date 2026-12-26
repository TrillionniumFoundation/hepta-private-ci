"""Two banks of ten producer processes, fixed per-run identity on local pipes."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import subprocess as sp
import sys
from time import perf_counter_ns as now

from .twenty import gate,PILOT,OWNERS,B,check,HERE
from ..protocol import OBS,WAIT,tag,GROUPS
from ..worker import signal,profile
from ..collect import metrics
from ...trial.train import read,dump,seed_at

FILES=("PLAN.md","twenty.py","twenty.json","service.py","panel.py","test_service.py",
       "../worker.py","../protocol.py","../collect.py","../../trial/score.py",
       "../../support.py","../../trial/simulator.py","../../trial/account.py")


def pins():
    return {name:sha256((HERE/name).read_bytes()).hexdigest() for name in FILES}


def stored(group):
    return tag(group)+100


def worker(source,model,folder,group,j):
    check(0<=j<OWNERS)
    seed=seed_at(HERE/"history.txt")
    # Preserve parity for the alternating comparator in the original worker.
    bank,local=divmod(j,10)
    private=sha256(bytes.fromhex(seed)+bytes([bank])).hexdigest()
    def send(frame):
        key,ident,a,b=OBS.unpack(frame)
        check(key==tag(group) and ident==local)
        return signal(OBS.pack(stored(group),j,a,b))
    result=profile(source,model,group,local,send,private)
    check(result["j"]==local)
    result["j"]=j
    dump(folder/(group+"-"+str(j)+".json"),result)


def proceed(pilots):
    check(len(pilots)==OWNERS and all(type(i) is int and 0<=i<=PILOT for i in pilots))
    return any(sum(x)-min(x)>=112 for x in (pilots,[PILOT-a for a in pilots]))


def erase(rows,i):
    check(type(i) is int and 0<=i<=OWNERS and len(rows)==OWNERS)
    return rows[:i]+rows[i+1:]


def choose(rows):
    check(len(rows) in (OWNERS,OWNERS-1))
    if all(b==WAIT for a,b in rows):
        check(all(type(a) is int and 0<=a<=PILOT for a,b in rows))
        limit=120 if len(rows)==OWNERS else 112
        check(max(sum(a for a,b in rows),sum(PILOT-a for a,b in rows))<limit,
              "would need full feedback")
        return 0
    return 4*gate(rows)


def sensitivity(rows):
    # Extremal reports bracket every valid value for either direction.
    complete=rows[0][1]!=WAIT
    hist=Counter()
    for j in range(OWNERS):
        for high in (False,True):
            raw=(PILOT,B) if high else (0,0)
            changed=list(rows)
            changed[j]=raw if complete else (raw[0],WAIT)
            if not proceed([a for a,b in changed]):
                hist["0"]+=OWNERS+1
            elif complete:
                for i in range(OWNERS+1):
                    hist[str(choose(erase(changed,i)))]+=1
            else:
                hist["unknown"]+=OWNERS+1
    check(sum(hist.values())==2*OWNERS*(OWNERS+1))
    return dict(hist)


def parse(group,frames):
    check(len(frames)==OWNERS and all(len(f) in (1,2) for f in frames))
    def read_frame(j,phase):
        msg=bytes.fromhex(frames[j][phase])
        check(len(msg)==OBS.size)
        key,index,a,b=OBS.unpack(msg)
        check(key==stored(group) and index==j and (phase or b==WAIT))
        return a,b
    rows=[read_frame(j,0) for j in range(OWNERS)]
    more=proceed([a for a,b in rows])
    check(all(len(f)==1+more for f in frames))
    if more:
        final=[read_frame(j,1) for j in range(OWNERS)]
        check(all(a==c and a<=d<=B-PILOT+a for (a,b),(c,d) in zip(rows,final,strict=True)))
        rows=final
    return rows,more


def reports(rows):
    d={"primary":choose(rows),"stop":0,"same":4,"inverse":-4}
    d.update({"without_"+str(i):choose(erase(rows,i)) for i in range(OWNERS)})
    return d


def transport(children,group):
    data=[[] for _ in children]
    def receive():
        items=[]
        for j,p in enumerate(children):
            msg=p.stdout.read(OBS.size)
            check(len(msg)==OBS.size)
            key,ident,a,b=OBS.unpack(msg)
            check(key==stored(group) and j==ident and (data[j] or b==WAIT))
            data[j].append(msg.hex())
            items.append(a)
        return items
    def command(flag):
        for p in children:
            check(p.stdin.write(flag)==1)
            p.stdin.flush()
    if proceed(receive()):
        command(b"1")
        receive()
    rows,more=parse(group,data)
    arms=reports(rows)
    command(b"0")
    for p in children:
        check(p.stdout.read(1)==b"" and p.wait()==0)
    return dict(frames=data,arms=arms,advance=more,sensitivity=sensitivity(rows),
                pipe_bytes=OWNERS*(OBS.size+1)*(1+more))


def execute(src,model,dest,group):
    workers=[]
    try:
        for j in range(OWNERS):
            workers.append(sp.Popen([sys.executable,"-B","-m",__spec__.name,
                                     str(src),str(model),str(dest),group,str(j)],
                                     stdin=sp.PIPE,stdout=sp.PIPE))
        return transport(workers,group)
    finally:
        for child in workers:
            if child.poll() is None:
                child.kill()
            child.wait()
            child.stdin.close()
            child.stdout.close()


def run(src,model,dest):
    seed=seed_at(HERE/"history.txt")
    frozen=pins()
    data=dict(seed=seed,pins=frozen,production=False,payment=False,simulated=True)
    timing={}
    hashes=set()
    for group in GROUPS:
        start=now()
        obj=execute(src,model,dest,group)
        rows,more=parse(group,obj["frames"])
        docs=[]
        for j,(a,b) in enumerate(rows):
            d=read(dest,group+"-"+str(j)+".json")
            check(d["group"]==group and d["tasks"] not in hashes)
            check(d["n"]==(B if more else PILOT) and d["pilot"]==a)
            check(d["hits"]==(b if more else a))
            hashes.add(d["tasks"])
            docs.append(d)
        obj.update(metrics(docs))
        obj["digests"]=[[d["tasks"],d["actions"]] for d in docs]
        data[group]=obj
        timing[group]=now()-start
        print(group,obj["arms"]["primary"],obj["sensitivity"],flush=True)
    check(pins()==frozen)
    dump(dest/"history.json",data)
    dump(dest/"time.json",timing)


if __name__=="__main__":
    if len(sys.argv)==4:
        run(*map(Path,sys.argv[1:]))
    else:
        worker(*map(Path,sys.argv[1:4]),sys.argv[4],int(sys.argv[5]))
