"""The evaluator owns chronology and fees. Each strategy uses a fresh process."""
from hashlib import sha256
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

from sense_fit import C,COHORT,COST,initialize
from sense_native import Engine,metric
from sense_prepare import HERE,N,check,digest,dump,load,pin,put
from sense_worker import ARMS,read_inputs,get,send

HIDDEN="3d668cf504f93eabfbb28f9d72ea9b52cde5d69d377bda9c0f24db95dcfdba56"


def future(prefix,folder):
    check(digest(prefix/"first.bin")==HIDDEN,"first paid value")
    first=load(prefix/"first.bin",1)
    truth=load(folder/"labels.bin",14)
    return [a+b for a,b in zip(first,truth,strict=True)]


def worker(args,engine,series,arm,details):
    package,fine,visible,models=args
    command=[sys.executable,"-B","-E","-s",HERE/"sense_worker.py",arm,package,fine,visible,models]
    result=[]
    ledger=sha256()
    intent=sha256()
    with tempfile.TemporaryDirectory(prefix="causal-") as d,subprocess.Popen(command,cwd=d,
             stdin=subprocess.PIPE,stdout=subprocess.PIPE) as child:
        sent=0
        try:
            for t in C:
                orders=get(child.stdout,N)
                check(all(k<=1 for k in orders),"read ordering")
                delivery=b"".join(struct.pack("<q",r[t]) for flag,r in zip(orders,series,strict=True) if flag)
                check(len(delivery)==8*sum(orders),"invoice")
                send(child.stdin,delivery)
                submitted=get(child.stdout,8*N)
                for (forecast,),r,b in zip(struct.iter_unpack("<q",submitted),series,orders,strict=True):
                    check(forecast==r[t-1+b],"prediction uses only delivery or prior")
                released=b"".join(struct.pack("<q",r[t]) for r in series)
                send(child.stdin,released)
                result.append(orders)
                sent+=len(delivery)
                ledger.update(orders+delivery+submitted+released)
                intent.update(orders)
            child.stdin.close()
            receipt=json.loads(child.stdout.read(8192))
        finally:
            child.stdin.close()
        check(child.wait()==0,"worker")
    check(receipt["transcript"]==ledger.hexdigest() and receipt["orders"]==intent.hexdigest(),"matching exchange")
    check(receipt["paid"]*8==sent and receipt["actions"]==N*14,"receipt")
    check(receipt["calls"]["action"]==N*14,"native actions")
    rows=[]
    for r,choices in zip(series,zip(*result),strict=True):
        previous=initialize(r)
        net=err=0
        for t,b in zip(C,choices,strict=True):
            y=r[t+1]
            hold=metric(y-r[t-1],previous)
            loss=metric(y-r[t-1+b],previous)
            gain=engine.verify(hold,loss,b,8*b)
            err+=loss
            net+=gain
        rows.append([net,sum(choices),err,sum(b<<j for j,b in enumerate(choices))])
    put(details/(arm+".bin"),b"".join(result))
    groups=[]
    for m,n in zip(COHORT,COHORT[1:]):
        total,orders,errors=(sum(r[j] for r in rows[m:n]) for j in range(3))
        groups.append(dict(series=n-m,net=total,orders=orders,errors=errors))
    return dict(**receipt,bytes=sent,net=sum(x[0] for x in rows),errors=sum(x[2] for x in rows),
                groups=groups),rows


def comparison(a,b):
    def compare(m,n):
        change=[x[0]-y[0] for x,y in zip(a[m:n],b[m:n],strict=True)]
        bought=sum(x[1]-y[1] for x,y in zip(a[m:n],b[m:n],strict=True))
        flips=[(x[3]^y[3]).bit_count() for x,y in zip(a[m:n],b[m:n],strict=True)]
        return dict(delta=sum(change),wins=sum(v>0 for v in change),ties=change.count(0),losses=sum(v<0 for v in change),
                    different=sum(int(v>0) for v in flips),flips=sum(flips),reads=bought,worst=min(change),best=max(change))
    return dict(**compare(0,N),later=[compare(m,n)["delta"] for m,n in zip(COHORT[1:],COHORT[2:])])


def score(args,first,truth,directory):
    package,fine,visible,models=args
    history,_,_=read_inputs(visible,models)
    data=[a+list(b) for a,b in zip(history,future(first,truth),strict=True)]
    directory.mkdir()
    e=Engine(package)
    reports={}
    details={}
    try:
        for arm in ARMS:
            reports[arm],details[arm]=worker(args,e,data,arm,directory)
            print("scored",arm,file=sys.stderr,flush=True)
    finally:
        e.close()
    for arm,r in reports.items():
        check(r["net"]==reports["skip"]["errors"]-r["errors"]-COST*r["paid"],"budget closure")
    contrast={k:comparison(details["inherited"],details[k]) for k in ARMS[:8]}
    secondary={k:comparison(details["fine"],details[k]) for k in ("inherited","pooled","fixed")}
    gates={k:x["delta"]>0 for k,x in contrast.items()}
    gates.update(transfer=sum(v>0 for v in contrast["fixed"]["later"])>=2,
                 coverage=20*contrast["fixed"]["different"]>=N)
    put(directory/"individual.json",dump(details))
    return dict(arms=reports,against=contrast,secondary=secondary,gates=gates,passed=all(gates.values()),
                evaluation_calls=dict(e.calls),revealed=digest(truth/"labels.bin"),withheld=HIDDEN,
                code={name:digest(HERE/name) for name in ("sense_score.py","sense_worker.py","sense_fine.py")},
                positions=N*14,details=digest(directory/"individual.json"),simulated=True,authority=False)


if __name__=="__main__":
    package,fine,src,models,first,truth,dest=(Path(f).resolve() for f in sys.argv[1:])
    print(json.dumps(score((package,fine,src,models),first,truth,dest),sort_keys=True,indent=2))
