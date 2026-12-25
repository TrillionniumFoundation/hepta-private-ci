"""Hold C back, invoice acquisition, and verify every submitted forecast before free release."""
from hashlib import sha256
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

from quarter_fit import ARMS,BLOCK,HERE,Machine,N,PREFIX,RECORD,check,digest,loss,normalize,pin,put,read_history
from quarter_prepare import HORIZON,BIAS
from quarter_worker import TAIL,book,get,send

HIDDEN="8c74e470ae40cd0c6f009f9c6b6c0fb9e2b9fcf437e141c121dd5807bfd4765b"
DETAIL=struct.Struct("<iiBH")


def prepare(visible,trained,unseen,truth):
    ref=book()
    models=(trained/"heads.bin").read_bytes()
    check(pin(models)==ref["records"] and len(models)==N*RECORD.size,"models")
    paid=(unseen/"first.bin").read_bytes()
    labels=(truth/"labels.bin").read_bytes()
    check(pin(paid)==HIDDEN and len(labels)==8*HORIZON*N,"future")
    tails=bytearray()
    histories=[]
    scales=[]
    keep=[]
    seen=set()
    first=set()
    for i,(row,(x,),targets) in enumerate(zip(read_history(visible,PREFIX),struct.iter_unpack("<q",paid),
                                            struct.iter_unpack("<8q",labels),strict=True)):
        tail=row[-3:]+(x,)+targets
        check(max(map(abs,tail))<=BIAS//5,"forecast domain")
        tails+=TAIL.pack(*row[-3:])
        histories.append(tail)
        scales.append(normalize(row))
        tag=struct.pack(f"<{len(row)}q",*row)
        first.add(pin(tag))
        ident=pin(tag+struct.pack("<9q",x,*targets))
        if ident not in seen:
            keep.append(i)
            seen.add(ident)
    return models,tails,histories,scales,keep,len(first),pin(labels)


def worker(api,old,new,arm,models,tails,histories,scales):
    script=HERE/"quarter_worker.py"
    cmd=[sys.executable,"-B","-E","-s",script,arm,old,new]
    stream=sha256()
    route_trace=sha256()
    paths=[]
    with tempfile.TemporaryDirectory(prefix="price-") as folder,subprocess.Popen(cmd,cwd=folder,
            stdin=subprocess.PIPE,stdout=subprocess.PIPE) as child:
        try:
            send(child.stdin,models+tails)
            for t in range(3,3+HORIZON):
                routes=get(child.stdout,N)
                check(max(routes)<=3,"intent")
                paths.append(routes)
                delivery=b"".join(struct.pack("<q",r[t]) for r,k in zip(histories,routes,strict=True) if k==3)
                check(len(delivery)==8*routes.count(3),"volume")
                send(child.stdin,delivery)
                submits=get(child.stdout,N*8)
                for r,k,(forecast,) in zip(histories,routes,struct.iter_unpack("<q",submits),strict=True):
                    if k==3:
                        expected=r[t]
                    elif k==2:
                        expected=3*r[t-1]-2*r[t-2]
                    else:
                        expected=r[t-1-2*k]
                    check(forecast==expected,"delivery must match the promised forecast")
                publish=b"".join(struct.pack("<q",r[t]) for r in histories)
                send(child.stdin,publish)
                stream.update(routes+delivery+submits+publish)
                route_trace.update(routes)
            child.stdin.close()
            reported=json.loads(child.stdout.read())
            check(child.wait(timeout=30)==0 and reported["stream"]==stream.hexdigest(),"stream")
        finally:
            if child.poll() is None:
                child.kill()
                child.wait()
    details=[]
    for row,scale,route in zip(histories,scales,zip(*paths,strict=True),strict=True):
        score=error=bits=0
        for j,k in enumerate(route):
            t=j+3
            y=row[t+1]
            prior=loss(y-row[t-1],scale)
            value=(row[t-1],row[t-3],3*row[t-1]-2*row[t-2],row[t])[k]
            actual=loss(y-value,scale)
            error+=actual
            score+=api.receipt(prior,actual,k,8*int(k==3))
            bits|=k<<(2*j)
        details.append((score,error,route.count(3),bits))
    groups=[sum(r[0] for r in details[j:j+BLOCK]) for j in range(0,N,BLOCK)]
    check(reported["orders"]==sum(r[2] for r in details),"paid")
    return dict(**reported,groups=groups,net=sum(groups),errors=sum(r[1] for r in details),
                bytes=8*reported["orders"],routes=route_trace.hexdigest()),details


def purchases(code):
    return code&(code>>1)&0x5555


def contrast(challenger,baseline):
    diff=[v[0]-u[0] for v,u in zip(challenger,baseline,strict=True)]
    changed=[(purchases(v[3])^purchases(u[3])).bit_count() for v,u in zip(challenger,baseline,strict=True)]
    return dict(delta=sum(diff),wins=sum(w>0 for w in diff),ties=diff.count(0),losses=sum(w<0 for w in diff),
                best=max(diff),worst=min(diff),changed=sum(bool(w) for w in changed),switches=sum(changed),
                groups=[sum(diff[j:j+BLOCK]) for j in range(0,N,BLOCK)])


def score(old,new,visible,trained,unseen,truth,dest):
    models,tails,data,scales,keep,prefix,pin_c=prepare(visible,trained,unseen,truth)
    dest.mkdir()
    summaries={}
    api=Machine(old,new)
    try:
        for arm in ARMS:
            record,positions=worker(api,old,new,arm,models,tails,data,scales)
            record["unique"]=sum(positions[i][0] for i in keep)
            summaries[arm]=record
            put(dest/(arm+".bin"),b"".join(DETAIL.pack(*item) for item in positions))
            del positions
            print("scored",arm,file=sys.stderr,flush=True)
    finally:
        api.close()
    for arm,x in summaries.items():
        check(x["net"]==summaries["skip"]["errors"]-x["errors"]-64*x["orders"],"account")
    del data,scales,tails
    def report(arm):
        return list(DETAIL.iter_unpack((dest/(arm+".bin")).read_bytes()))
    inherited=report("inherited")
    combined=report("combined")
    free=report("free")
    primary={name:contrast(inherited,report(name)) for name in ARMS[:9]}
    secondary={name:contrast(combined,report(name)) for name in
               ("skip","season","linear","free","four","always","inherited")}
    fixed=primary["fixed"]
    meets={k:v["delta"]>0 for k,v in primary.items()}
    meets.update(transfer_groups=sum(q>0 for q in fixed["groups"][1:])>=5,
                 coverage=fixed["changed"]*20>=N)
    counts={k:[0,0,0] for k in ("keep","adopt")}
    for i,row in enumerate(RECORD.iter_unpack(models)):
        adoption=row[-1]
        base=free[i]
        challenger=inherited[i]
        check(combined[i]==(challenger if adoption else base),"selection")
        delta=challenger[0]-base[0]
        counts["adopt" if adoption else "keep"][1+int(delta<0)-int(delta>0)]+=1
    return dict(arms=summaries,primary=primary,secondary=secondary,decisions=counts,requirements=meets,
                passed=all(meets.values()),extended=all(v["delta"]>0 for v in secondary.values()),
                records={arm:digest(dest/(arm+".bin")) for arm in ARMS},scoring_calls=dict(api.calls),
                original=N,prefix=prefix,distinct=len(keep),per_arm=N*HORIZON,labels=pin_c,hidden=HIDDEN,
                code={n:digest(HERE/n) for n in ("quarter_worker.py","quarter_score.py","quarter_past.py")},
                simulated=True,authority=False)


if __name__=="__main__":
    print(json.dumps(score(*(Path(p).resolve() for p in sys.argv[1:])),sort_keys=True,indent=2))
