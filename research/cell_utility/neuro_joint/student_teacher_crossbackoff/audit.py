"""Cross-check the native action replay and task-level break-even prices independently."""
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
import json
import sys
import subprocess
from tempfile import TemporaryDirectory
from time import process_time_ns,perf_counter_ns
from resource import getrusage,RUSAGE_CHILDREN
from struct import unpack
import numpy as np

from ..student_teacher_crossdeadline.pair import split, stream, amended, ORIGINAL
from .mapping import HERE, check, digest


def child_clock():
    counters=getrusage(RUSAGE_CHILDREN)
    return round((counters.ru_utime+counters.ru_stime)*1e9),perf_counter_ns()


def native(packet,reg,reference):
    fees={}
    compiler="c++"
    with TemporaryDirectory() as folder:
        binary=Path(folder)/"check"
        local=Path(folder)/"result"
        for what,cmd in (("compile",[compiler,"-O3","-std=c++20","-Wall","-Wextra",
                                     "-Werror",HERE/"verify.cc","-o",binary]),
                         ("execute",[binary,packet,reg,local])):
            tick=child_clock()
            subprocess.run(cmd,check=True)
            fees[what]=[x-y for x,y in zip(child_clock(),tick,strict=True)]
        check(local.read_bytes()==reference.read_bytes())
    return fees


def regroup(path, ledger, repo, frozen):
    _,_,folds=split.run(repo)
    teachers=amended.src.TEACHERS
    source={s:amended.src.read(repo,s)[0] for s in teachers}
    identity=json.loads(ORIGINAL.read_bytes())["modes"]
    bundle={}
    with ledger.open("rb") as order, path.open("rb") as restored:
        check(restored.read(4)==b"HBR1" and order.read(4)==b"DLC1")
        for item in frozen["records"]:
            n,u,m=unpack("<IIH",order.read(10))
            mode,intent=item["mode"],item["intent"]
            keys=sorted(folds[intent][1])
            labels,distinct=stream(source,keys,mode,intent,identity)
            check(u==distinct and m==468 and n==len(labels))
            queue=np.frombuffer(order.read(n*2),dtype="<u2")
            check([x[-2] for x in labels]==queue.tolist())
            order.seek(63*u,1)
            raw=restored.read(u*9*29)
            check(sha256(raw).hexdigest()==item["stamp"])
            info=np.frombuffer(raw,np.uint8).reshape(u,9,29)
            amounts=np.zeros((3,len(keys),4,9,29),dtype=np.int64)
            total=np.zeros((3,len(keys),4),dtype=np.int64)
            for key,trial,t,j,x,y in labels:
                amounts[t,keys.index(key),y]+=info[x]
                total[t,keys.index(key),y]+=468
            for i,name in enumerate(teachers):
                bundle[mode,name,intent]=amounts[i],total[i]
        check(not order.read(1) and not restored.read(1))
    return bundle


def rate(x):
    return round(float(x),10) if x is not None else None


def price(data,total,step,expected):
    active=data[:,:,:3] if step==3 else data[:,:,3:]
    n=total.sum(axis=1)
    denom=[F(1,len(total)*int(i)) for i in n]
    def avg(xs):
        return sum(t*int(x) for t,x in zip(denom,xs,strict=True))
    def strategy(rows, given):
        tp=rows[:,2]+rows[:,3]
        fp=rows[:,0]+rows[:,1]
        ok,bad=avg(tp),avg(fp)
        gains=[F(int(v),int(k)) for v,k in zip(4*tp-fp,n)]
        matched=[int(k) for k in rows.sum(axis=0)]
        recall=[rate(F(matched[j],int(total[:,j].sum()))) if total[:,j].any() else None for j in (2,3)]
        summary=[rate(4*ok-bad),rate(ok+bad),matched[2],matched[3],matched[0]+matched[1],*recall,
                 sum(z>0 for z in gains),sum(z<0 for z in gains),rate(min(gains)),rate(max(gains))]
        check(given[:11]==summary)
        return (4*ok-bad,ok+bad),gains
    overall=active.sum(axis=2)
    alternatives={}
    for i,label in enumerate(("current","backoff","role_pure","role_cost","nearest_pure","nearest_cost")):
        for column,prefix in ((i,""),(i+6,"cold_")):
            method=prefix+label
            pair,_=strategy(overall[:,:,column],expected["methods"][method])
            gain,volume=pair
            hit=(gain+volume)/5
            alternatives[method] = str((volume-hit)/hit) if hit else None
        check(expected["mismatches"][label]==int(overall[:,:,i+12].sum()))
    for j,key in enumerate(("exact","coarse_candidate","cold_exact","cold_coarse_candidate")):
        check(rate(avg(overall[:,:,25+j].sum(axis=1)))==expected["coverage"][key])
    values=None
    for k,choice in enumerate(expected["grants"]):
        picks=[i for i in range(active.shape[2]) if not k>>i&1]
        missing=[i for i in range(active.shape[2]) if i not in picks]
        def add(column,other=None):
            kept=active[:,:,:,column][:,:,picks].sum(axis=2)
            if other is not None:
                kept+=active[:,:,:,other][:,:,missing].sum(axis=2)
            return kept
        new=add(18,22)
        (g,v),gains=strategy(new,choice)
        old=add(20)
        increment=new-old
        check(np.all(increment>=0))
        yes=increment[:,2:].sum(axis=1)
        no=increment[:,:2].sum(axis=1)
        delta=avg(4*yes-no)
        volume=avg(yes+no)
        counts=increment.sum(axis=0)
        d=avg(add(19,23).sum(axis=1))
        d0=avg(add(21,24).sum(axis=1))
        rise=4*yes-no
        can=g>max(0,g-delta,avg(overall[:,2:,1].sum(axis=1)*4-overall[:,:2,1].sum(axis=1)))
        check(choice[11:]==[rate(d),rate(g-delta),rate(d0),rate(delta),int(counts[2]),int(counts[3]),
                            int(counts[0]+counts[1]),int((rise>0).sum()),int((rise<0).sum()),
                            bool(can and min(gains)>=0)])
        if k==0:
            values=dict(hard=str(g),volume=str(v),prior=str(g-delta),prior_volume=str(v-volume),
                        delta=str(delta),extra_volume=str(volume),extra_wait=str(d-d0),
                        role_break_even=alternatives,
                        positive_alert_fee=str(g/v) if g>0 else None,
                        incremental_alert_fee=str(delta/volume) if delta>0 else None)
    return values


def run(repo,packet,reg,ledger,choices):
    frozen=json.loads((HERE/"actions.json").read_bytes())
    base=json.loads((HERE/"results.json").read_bytes())
    for f,v in base["files"].items():
        check(digest(HERE/f)==v)
    check(digest(choices)==frozen["archive"] and digest(ledger)==frozen["receipts"]["ledger"])
    check(digest(packet)==frozen["receipts"]["packet"])
    check(digest(reg)==json.loads((HERE/"mapping.json").read_bytes())["archive"])
    times=native(packet,reg,choices)
    rows=regroup(choices,ledger,repo,frozen)
    answer={}
    for mode,result in base["modes"].items():
        answer[mode]={}
        for key,wanted in result["cells"].items():
            teacher,intent,step=key.split("/")
            picked=[v for (m,t,k),v in rows.items() if m==mode and t==teacher and intent in (k,"all")]
            charge=price(*[np.concatenate(z) for z in zip(*picked)],int(step),wanted)
            answer[mode][key]=charge
    return dict(files={k:digest(HERE/k) for k in ("audit.py","verify.cc","results.json")},
                native=digest(choices),rates=answer),times


if __name__=="__main__":
    check(len(sys.argv)==7)
    cpu,wall=process_time_ns(),perf_counter_ns()
    results,runtime=run(*map(Path,sys.argv[2:]))
    runtime["parent"]=[process_time_ns()-cpu,perf_counter_ns()-wall]
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(runtime,sort_keys=True,indent=2),file=out)
    print(json.dumps(results,sort_keys=True,indent=2))
