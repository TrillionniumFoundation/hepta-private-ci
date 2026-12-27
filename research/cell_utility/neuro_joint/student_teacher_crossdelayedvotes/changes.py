"""Independent structural check via the packet client, then compare realization and fees."""
from pathlib import Path
from base64 import b64decode,b64encode
from fractions import Fraction as F
from hashlib import sha256
from collections import Counter
from time import perf_counter_ns,process_time_ns
import json
import numpy as np
import resource
import sys
import zlib

from .actions import Archive,Client,LANE,archive,families,HERE,QUOTAS,require


def threshold(rates):
    widest=up=down=0
    endpoints=sorted({x for pair in rates for x in pair})
    for endpoint in endpoints:
        opened=closed=0
        for (narrow,broad),weight in rates.items():
            if narrow>=endpoint>broad:
                opened+=weight
            if broad>=endpoint>narrow:
                closed+=weight
        widest=max(widest,opened+closed)
        up=max(up,4*opened+closed)
        down=max(down,opened+4*closed)
    return [widest,up,down]


def regenerate(options,answers,q,record,digest):
    # Only the external matcher sees answers, first accessed after producing changes.
    cell=Client(q,True)
    changes=[]
    categories=[0]*8
    rates=Counter()
    digest.update(bytes(q))
    for ledger,queries in options:
        packet=b"\0" if ledger is None else bytes([sum(q)])+b"".join(
            ledger[j][k] for j,k in enumerate(q))
        cell.receipt(packet)
        signs={}
        for h,count in Counter(h for _,h in queries).items():
            word=cell.decide(h)
            pure=((word>>10)&1)-((word>>8)&1)
            price=((word>>11)&1)-((word>>9)&1)
            signs[h]=4+pure+price*3
            if not cell.active:
                pos=0
            else:
                _,pooled,detail=cell.memo[h]
                a=cell.merged.get(pooled)
                b=cell.tagged.get(detail)
                if a is None:
                    require(b is None)
                    pos=1
                elif b is None:
                    pos=2
                elif a==b:
                    pos=3
                else:
                    require(a[0]>=b[0] and a[1]>=b[1])
                    pos=4
                    left,right=F(b[0],sum(b)),F(a[0],sum(a))
                    rates[left,right]+=count
                    categories[5 if left==right else 6 if left>right else 7]+=count
            categories[pos]+=count
            require(pure>=0 and (pos==4 or not (pure or price)))
        changes.extend(signs[h] for _,h in queries)
        cell.close(queries)
    digest.update(bytes(changes))
    invoice=cell.invoice()
    summary=categories+threshold(rates)
    require(summary==record[:11] and invoice[-1]-invoice[-2]==record[15])
    result=[]
    vector=np.asarray(changes,dtype=np.int32)
    for j,diff in enumerate((vector%3-1,vector//3-1)):
        opened,closed=(diff==1),(diff==-1)
        a,b=int(opened.sum()),int(closed.sum())
        require([a,b]==record[11+2*j:13+2*j] and a+b<=record[8])
        hit=int(answers@opened)
        lost=int(answers@closed)
        gain=5*(hit-lost)-a+b
        require(-(a+4*b)<=gain<=4*a+b)
        require(-record[10]<=gain<=record[9])
        result.append([a,b,hit,lost,gain])
    return result


def decompress(item,n):
    data=zlib.decompress(b64decode(item[-1],validate=True))
    require(sha256(data).hexdigest()==item[-2])
    return np.frombuffer(data,dtype="<i4").reshape(len(QUOTAS),n)


def batch(repo):
    assignment,traces=archive(repo)
    projections=json.loads((HERE/"opportunities.json").read_bytes())
    prior=json.loads((HERE/"scores.json").read_bytes())
    require(projections["source"]==prior["source"]==sha256((HERE/"actions.json").read_bytes()).hexdigest())
    for topic,ordered in sorted(families(assignment).items()):
        for name,groups in (("forward",ordered),("reverse",ordered[::-1])):
            sender=Archive(traces)
            options=[]
            for _,ids in groups:
                options.append((sender.feedback(),sender.stage(ids)))
            answers=np.asarray([sender.closed[sid//LANE][sid%LANE][1]
                                for _,queries in options for sid,h in queries],dtype=np.int64)
            key=topic+"/"+name
            verification=projections["controls"][key]
            records=decompress(verification,16)
            scores=decompress(prior["conditions"][key],48).reshape(-1,12,4)
            digest=sha256()
            rows=np.asarray([regenerate(options,answers,q,row.tolist(),digest)
                             for q,row in zip(QUOTAS,records,strict=True)],dtype="<i4")
            require(digest.hexdigest()==verification[0])
            require(np.array_equal(rows[:,:,4],scores[:,10:,0]-scores[:,8:10,0]))
            require(np.array_equal(rows[:,:,0]-rows[:,:,1],scores[:,10:,2]-scores[:,8:10,2]))
            require(np.array_equal(rows[:,:,2]-rows[:,:,3],scores[:,10:,3]-scores[:,8:10,3]))
            print(key,digest.hexdigest(),flush=True)
            yield key,records,rows


def analyze(data):
    forward,reverse=data
    groups=[]
    for n in range(1,4):
        keys=[i for i,q in enumerate(QUOTAS) if sum(x>0 for x in q)==n]
        for j in range(2):
            fees=[]
            strictly=[]
            outcomes=Counter()
            for i in keys:
                terms=[(int(a[i,j,-1]),int(b[i,15])) for b,a in (forward,reverse)]
                if all(g>0 for g,_ in terms):
                    require(all(bytes_>0 for _,bytes_ in terms))
                    cap=min(F(g,bytes_) for g,bytes_ in terms)
                    fees.append((cap,i))
                    strictly.append((min(g for g,_ in terms),i))
                outcomes[tuple((g>0)-(g<0) for g,_ in terms)]+=1
            winner=None
            if fees:
                cap,selected=max(fees)
                winner=dict(cap=str(cap),quota=QUOTAS[selected],class_max_min_advantage=max(strictly)[0],
                            pairing=[[int(a[selected,j,-1]),int(b[selected,15])] for b,a in (forward,reverse)])
            groups.append(dict(active=n,rule=("pure","price")[j],
                               signs=[[*key,m] for key,m in sorted(outcomes.items())],winner=winner))
    return groups


def main(repo,out):
    start,cpu=perf_counter_ns(),process_time_ns()
    results={}
    pages={}
    summaries={}
    for key,records,rows in batch(repo):
        s=rows.tobytes()
        results[key]=[sha256(s).hexdigest(),b64encode(zlib.compress(s,9)).decode()]
        topic=key.split("/")[0]
        pages.setdefault(topic,[]).append((records,rows))
    for topic,sides in pages.items():
        summaries[topic]=analyze(sides)
    payload=dict(columns=["added","stopped","added_hits","stopped_hits","delta"],
                 measured=results,comparison=summaries)
    with (out/"changes.json").open("x") as f:
        print(json.dumps(payload,sort_keys=True,separators=(",",":")),file=f)
    with (out/"changes_runtime.json").open("x") as f:
        print(json.dumps(dict(wall_ns=perf_counter_ns()-start,cpu_ns=process_time_ns()-cpu,
                              peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss),sort_keys=True),file=f)


if __name__=="__main__":
    main(Path(sys.argv[1]),Path(sys.argv[2]))
