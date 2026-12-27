"""Recover choices from role streams and independently check the selected and strongest rival."""
from hashlib import sha256
from base64 import b64decode
from time import perf_counter_ns,process_time_ns
from pathlib import Path
from struct import pack,iter_unpack
import json
import sys
import zlib
import numpy as np

from .routes import HERE,CASES,PERMITS,SIZES,encode,valid
from .commit import pins,elapsed,compress
from .bridge import BUS,prepare
from .native import executable,native,scored
from .orders import draws,seed_for
from ..student_teacher_crossstream.replay import archive,families,TEACHERS,live
from ..student_teacher_crossdelayedvotes.score import learns

FIELDS=("id","raw","losses","alerts","hits","net_scaled",*BUS)
RIVAL_NAMES=("best_single","best_double")


def restore(repo):
    assignment,index=archive(repo)
    tasks={}
    for name,series in families(assignment).items():
        panel=[]
        order=0
        for _,ids in series:
            entries=[]
            for uid in ids:
                for t,teacher in enumerate(TEACHERS):
                    for _,trace in sorted(index[teacher][uid].items()):
                        role=None
                        for kind,payload in live(trace,"service_lookup"):
                            if kind=="query":
                                valid(role is None)
                                role=payload[0]
                            else:
                                valid(role is not None and kind=="outcome")
                                entries.append((role,t,order,int(payload in (2,3))))
                                role=None
                        valid(role is None)
                    order+=1
            panel.append(entries)
        tasks[name]=panel
    return tasks


def route(profiles,stream,mode,limit):
    first=next(j for j,x in enumerate(stream) if x[0])
    total=sum(len(keys)//2 for _,keys,_ in stream[:first])
    take=first<=limit if mode=="short" else first>limit if mode=="long" else total>limit
    return profiles[0 if take or len(profiles)==1 else 1],first


def meter(v,k,size,first,n):
    active,r,packets,u,l,current,extra,*_=map(int,v)
    head=k//2
    change=(0,u,l,l,u+l,u+2*l)[head]
    written=(u if head else 0)+(current if head>1 else 0)
    stored=int(v[10+head])
    return [r,packets,extra if head>1 else 0,change,written,stored,size,first+1,2,n*2,n,(packets-5*r-1)*2,15]


class Independently:
    def __init__(self,groups,stream,tab,all_scores):
        self.tab=tab
        self.stream=stream
        self.scores=all_scores
        self.ready=next(i for i,v in enumerate(stream) if v[0])
        self.records=[(who,y) for block in groups for h,t,who,y in block]
        self.cache={}

    def rebuild(self,q):
        if q in self.cache:
            return self.cache[q]
        partial=[]
        payloads=[]
        selections=SIZES[q]
        for options,keys,ids in self.stream:
            chosen=b"" if not options else b"".join(options[t][k] for t,k in enumerate(selections))
            payloads.append(bytes([len(chosen)//5])+chosen)
            sample=[(i,h,p) for i,p,h in iter_unpack("<HBH",chosen)]
            queries=[(item[0],tag[0]) for item,tag in zip(iter_unpack("<H",ids),iter_unpack("<H",keys))]
            partial.append((bool(options),sample,queries))
        student=learns(partial)
        records=[next(student) for _ in partial]
        fees=next(student)
        valid(fees==self.tab["fees"][q].tolist())
        flat=np.asarray([z for vector in records for z in vector],dtype="<u2")
        valid(np.array_equal(flat,self.tab["mask"][q]))
        self.cache[q]=(records,payloads)
        return records,payloads

    def validate(self,code,acc=None):
        q,k=divmod(code,12)
        records,payloads=self.rebuild(q)
        output=bytearray()
        seal=sha256()
        for i,((options,keys,ids),values,packet) in enumerate(zip(self.stream,records,payloads,strict=True)):
            if i<=self.ready:
                seal.update(bytes([int(bool(options))]))
                if options:
                    seal.update(pack("<H",q+(32768 if k>=4 else 0)))
            seal.update(packet)
            seal.update(keys)
            seal.update(b"\xff\xff")
            answers=bytes((x>>k)&1 for x in values)
            output.extend(answers)
            seal.update(answers)
            if options and k>=4:
                seal.update(ids)
        seal.update(b"\xff")
        if acc is not None:
            acc.update(seal.digest())
            acc.update(output)
        units={}
        hits=0
        for action,(unit,yes) in zip(output,self.records,strict=True):
            units[unit]=units.get(unit,0)+action*(5*yes-1)
            hits+=yes*action
        expected=[sum(units.values()),sum(s<0 for s in units.values()),sum(output),hits]
        valid(expected==self.scores[q,k].tolist())
        return expected


def pressure_cost(fees,col):
    # Packet meter column 0 is active families, column 1 is billed rows.
    valid(col in (2,7))
    return fees[:,1:2] if col==2 else np.repeat(fees[:,10:],2,axis=1)


def assess(case,entry,verification,registry):
    domain,exact,col,num,den,mode,limit,*_=CASES[case]
    wire,seal,body=entry
    data=zlib.decompress(b64decode(body,validate=True))
    valid(sha256(data).hexdigest()==seal)
    bills=np.frombuffer(data,dtype="<u4").reshape(-1,len(BUS)+1)
    n=len(verification.records)
    table=[]
    digest=sha256()
    for arm,bill in zip(PERMITS[:-1],bills,strict=True):
        profiles=registry[arm]
        code,first=route(profiles,verification.stream,mode,limit)
        valid(code==bill[0] and (not arm.startswith("basic_") or code%12<4))
        q,k=divmod(code,12)
        expected=meter(verification.tab["fees"][q],k,7 if len(profiles)==2 else 2,first,n)
        valid(expected==bill[1:].tolist())
        item=verification.validate(code,digest)
        cost=expected[0] if col==2 else expected[5]+expected[6]
        table.append([code,*item,item[0]*den-cost*num,*expected])
    valid(digest.hexdigest()==wire)
    table.append([-1]+[0]*(len(FIELDS)-1))
    # Strong stress comparison. No selector cost for a per-order oracle.
    fees=verification.tab["fees"].astype(np.int64)
    costs=pressure_cost(fees,col)
    values=verification.scores[:,:,0].astype(np.int64)*den-costs*num
    for sources in (1,2):
        use=[sum(x>0 for x in q)==sources and (not exact or sum(q)==12) for q in SIZES]
        allowed=np.flatnonzero(use)
        j,k=divmod(int(np.argmax(values[allowed])),12)
        q=int(allowed[j])
        best=q*12+k
        expected=meter(verification.tab["fees"][q],k,0,verification.ready,n)
        item=verification.validate(best)
        valid(values[q,k]==item[0]*den-num*(expected[0] if col==2 else expected[5]))
        table.append([best,*item,int(values[q,k]),*expected])
    return table


def evaluate(repo,out,mode):
    start,cpu=perf_counter_ns(),process_time_ns()
    source=(HERE/(mode+"_actions.json")).read_bytes()
    record=json.loads(source)
    valid(record["programs"]==pins() and record["mode"]==mode)
    seed=seed_for(mode)
    valid(record["seed"]==(sha256(seed).hexdigest() if seed else None))
    binary=out/"coldverify"
    executable(binary)
    registry=json.loads((HERE/"choices.json").read_bytes())["routes"]
    pages={k:[] for k in CASES}
    for topic,groups in sorted(restore(repo).items()):
        n,batches=record["cases"][topic]
        valid(n==len(groups))
        for j,((order,retry),entry) in enumerate(zip(draws(n,topic,mode,seed),batches,strict=True)):
            valid(entry[:2]==[sha256(bytes(order)).hexdigest(),retry])
            items=[groups[i] for i in order]
            digest,cases=native(binary,items)
            valid(digest==entry[2])
            truth=scored(items,cases)
            verifier=Independently(items,prepare(items),cases,truth)
            for case,(domain,*_) in CASES.items():
                if topic==domain:
                    pages[case].append(assess(case,entry[3][case],verifier,registry[case]))
            if mode=="old" or j%8==7:
                print(topic,j+1,flush=True)
    by_case={k:compress(np.asarray(v,dtype="<i4").tobytes()) for k,v in pages.items()}
    result=dict(actions=sha256(source).hexdigest(),arms=PERMITS+RIVAL_NAMES,fields=FIELDS,pages=by_case)
    with (out/(mode+"_scores.json")).open("xb") as f:
        f.write(encode(result))
    with (out/(mode+"_judge_runtime.json")).open("xb") as f:
        f.write(encode(elapsed(start,cpu)))


if __name__=="__main__":
    evaluate(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3])
