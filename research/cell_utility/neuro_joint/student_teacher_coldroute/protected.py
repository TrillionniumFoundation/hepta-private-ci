"""One complete policy per order. Compare only under the published role and billing rules."""
from base64 import b64decode
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
from time import perf_counter_ns,process_time_ns
import json
import resource
import sys
import zlib

import numpy as np

from .bridge import prepare
from .commit import pins
from .judge import Independently,restore
from .native import native,executable,scored
from .orders import draws,seed_for,FRESH
from .report import tail
from .routes import HERE,CASES,SIZES,BENCHMARK,encode,valid


FIELDS=("code","net_ticks","raw","damaged","alerts","hits","reads","persistent")
QUOTA=np.asarray([sum(q) for q in SIZES])
SOURCES=np.asarray([sum(j>0 for j in q) for q in SIZES])
INDEX=np.arange(len(SIZES)*12).reshape(len(SIZES),12)


def winners(ids,net,damage):
    """Tie break on the first eligible flattened index. An empty safe set is explicit."""
    valid(ids.size>0 and np.all(np.diff(ids)>0))
    safe=ids[damage[ids]==0]
    return (int(ids[np.argmax(net[ids])]),int(safe[np.argmax(net[safe])]) if len(safe) else None,
            int(ids[np.argmin(damage[ids])]),int(len(safe)))


def panel(fees,scores,cfg,verify):
    _,full,col,num,den,*_=cfg
    valid(col in (2,7))
    charges=fees[:,1,None] if col==2 else np.repeat(fees[:,10:16],2,axis=1)
    net=(scores[:,:,0].astype(np.int64)*den-num*charges).ravel()
    damage=scores[:,:,1].ravel()
    data={}
    def select(i):
        if i is None:
            return None
        if i not in data:
            q,k=divmod(i,12)
            raw,harmed,alerts,hits=verify(i)
            reads,stored=map(int,(fees[q,1],fees[q,10+k//2]))
            valid(reads==int(QUOTA[q])*int(fees[q,0]))
            valid(raw*den-num*(reads if col==2 else stored)==net[i] and harmed==damage[i])
            data[i]=[i,int(net[i]),raw,harmed,alerts,hits,reads,stored]
        return data[i]
    result={}
    for profile,width in (("bound",12),("basic",4)):
        by_size=[]
        for lanes in (1,2,3):
            allowed=(SOURCES==lanes) & ((QUOTA==12) if full else True)
            ids=INDEX[allowed,:width].ravel()
            best,safe,minimum,count=winners(ids,net,damage)
            by_size.append([len(ids),count,select(best),select(safe),select(minimum)])
        result[profile]=by_size
    return result


def summarize(entries,scale,n,primary):
    groups={}
    for profile in ("bound","basic"):
        protected=[]
        less=[]
        unlimited=[]
        damage=[]
        n_alerting=[]
        for bench,prices in entries:
            a,b,c=prices[profile]
            def ceiling(row):
                return 0 if row[3] is None else max(0,row[3][1])
            protected.append(ceiling(c))
            less.append(max(ceiling(a),ceiling(b)))
            unlimited.append(max(0,c[2][1]))
            damage.append(c[4][3])
            n_alerting.append(int(c[3] is not None and c[3][1]>0 and c[3][4]>0))
            valid(protected[-1]<=unlimited[-1])
        def compare(values):
            gap=[a-b for a,b in zip(protected,values,strict=True)]
            return dict(wins=sum(x>0 for x in gap),losses=sum(x<0 for x in gap),
                        ties=sum(x==0 for x in gap),mean=str(F(sum(gap),scale*len(gap))))
        result=dict(against_protected=compare(less),against_frozen=compare([x for x,_ in entries]),
                    mean=str(F(sum(protected),scale*len(entries))),
                    unlimited=str(F(sum(unlimited),scale*len(entries))),
                    forced_min_harm=sum(damage),positive_orders=sum(n_alerting))
        if primary:
            valid(len(entries)==FRESH)
            versus=result["against_frozen"]
            required=next(k for k in range(FRESH+1) if F(tail(FRESH,k,n)[-1])<=F(1,20))
            result.update(required=required,
                          upper_clears=versus["wins"]>=required and F(versus["mean"])>0)
        groups[profile]=result
    return groups


def compute(repo,folder,mode):
    valid(mode in ("old","fresh"))
    root=HERE/(mode+"_actions.json")
    src=root.read_bytes()
    report=(HERE/(mode+"_scores.json")).read_bytes()
    archive=json.loads(src)
    evaluation=json.loads(report)
    valid(archive["programs"]==pins() and evaluation["actions"]==sha256(src).hexdigest())
    valid(archive["mode"]==mode)
    seed=seed_for(mode)
    valid(archive["seed"]==(sha256(seed).hexdigest() if seed else None))
    rows={name:[] for name in CASES}
    frozen={}
    for case,(digest,packet) in evaluation["pages"].items():
        raw=zlib.decompress(b64decode(packet,validate=True))
        valid(sha256(raw).hexdigest()==digest)
        m=len(evaluation["arms"])
        data=np.frombuffer(raw,dtype="<i4").reshape(-1,m,len(evaluation["fields"]))
        idx=evaluation["fields"].index("net_scaled")
        choices=[evaluation["arms"].index(j) for j in BENCHMARK]
        frozen[case]=data[:,choices,idx].max(axis=1).tolist()
        valid(len(frozen[case])==(2 if mode=="old" else FRESH))
    binary=folder/"protected"
    executable(binary)
    checks=0
    for topic,groups in sorted(restore(repo).items()):
        n,reviews=archive["cases"][topic]
        valid(n==len(groups))
        for j,((key,retry),record) in enumerate(zip(draws(n,topic,mode,seed),reviews,strict=True)):
            valid(record[:2]==[sha256(bytes(key)).hexdigest(),retry])
            series=[groups[i] for i in key]
            digest,table=native(binary,series)
            valid(digest==record[2])
            score=scored(series,table)
            audited=Independently(series,prepare(series),table,score)
            cache={}
            def verify(i):
                if i not in cache:
                    cache[i]=audited.validate(i)
                return cache[i]
            for case,meta in CASES.items():
                if meta[0]==topic:
                    result=panel(table["fees"].astype(np.int64),score,meta,verify)
                    rows[case].append([frozen[case][j],result])
            checks+=len(cache)
            if mode=="old" or j%8==7:
                print(topic,j+1,checks,flush=True)
    summary={}
    for case,(topic,_,_,_,den,*_) in CASES.items():
        valid(len(rows[case])==len(frozen[case]))
        summary[case]=summarize(rows[case],den,archive["cases"][topic][0],
                                case=="mms" and mode=="fresh")
    return dict(scores=sha256(report).hexdigest(),fields=FIELDS,details=rows,summary=summary,
                independently_checked=checks)


if __name__=="__main__":
    start,cpu=perf_counter_ns(),process_time_ns()
    repo,out,mode=Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3]
    result=compute(repo,out,mode)
    with (out/(mode+"_protected.json")).open("xb") as f:
        f.write(encode(result))
    prior=resource.getrusage(resource.RUSAGE_CHILDREN)
    runtime=dict(cpu_ns=process_time_ns()-cpu,wall_ns=perf_counter_ns()-start,
                 child_cpu_s=prior.ru_utime+prior.ru_stime,
                 parent_peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                 child_peak_kib=prior.ru_maxrss)
    with (out/(mode+"_protected_runtime.json")).open("xb") as f:
        f.write(encode(runtime))
