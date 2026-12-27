"""Independent prequential replay and matching after the action commitment."""
from pathlib import Path
from fractions import Fraction as F
from collections import Counter
from hashlib import sha256
from struct import pack
from base64 import b64encode,b64decode
from time import perf_counter_ns,process_time_ns
import sys
import json
import zlib
import resource
import numpy as np

from ..student_teacher_crossstream.audit import source,positions,TEACHERS
from ..student_teacher_crossbudget.score import ORDER,rebuild
from ..student_teacher_crossbudget.replay import charges

HERE=Path(__file__).resolve().parent
BASE=HERE.parent/"student_teacher_crossbudget"
LEGACY=HERE.parent/"student_teacher_crossshare"
QUOTAS=[(i,j,k-i-j) for k in range(1,13) for i in range(k+1) for j in range(k-i+1)]
STUDENTS=("current","H","pooled","split","pooled_backoff","split_backoff")
RULES=("pure","price")


def check(condition):
    if not condition:
        raise ArithmeticError("replay consistency failure")


def schedule(data,groups):
    lanes=[[],[],[]]
    output=[]
    for ids,_ in groups:
        if all(len(bank)>=24 for bank in lanes):
            selections=[]
            for bank in lanes:
                catalog=[[]]
                for size in range(1,13):
                    cat=[bank[int(len(bank)*F(2*j+1,2*size))] for j in range(size)]
                    catalog.append(cat)
                selections.append(catalog)
        else:
            selections=None
        records=[]
        for uid in ids:
            for t,bank in enumerate(lanes):
                for (h,_),y in data[t]["service_lookup",uid]:
                    sid=(t<<14)|len(bank)
                    records.append((sid,h,(uid,t),y>=2))
                    bank.append((sid,h,y>=2))
        output.append((selections,records))
    return output


def learns(records):
    frames={}
    prior=set()
    h_up,h_all=Counter(),Counter()
    p_up,p_all=Counter(),Counter()
    s_up,s_all=Counter(),Counter()
    active=reads=linked=0
    for active_batch,selected,opportunities in records:
        if not active_batch:
            yield [0]*len(opportunities)
            continue
        active+=1
        reads+=len(selected)
        votes=Counter()
        for sid,h,y in selected:
            votes[h,sid>>14,y]+=1
            if sid not in prior:
                prior.add(sid)
                h_up[h]+=y
                h_all[h]+=1
                if sid in frames:
                    b,c=frames[sid]
                    check(h==b[0]==c[0])
                    p_up[b]+=y
                    p_all[b]+=1
                    s_up[c]+=y
                    s_all[c]+=1
                    linked+=1
        local={}
        for h in set(h for _,h in opportunities):
            lanes=tuple(votes[h,t,y] for t in range(3) for y in (True,False))
            a,n=sum(lanes[::2]),sum(lanes)
            b=(h,a,n)
            c=(h,lanes)
            hpair=(h_up[h],h_all[h])
            ppair=(p_up[b],p_all[b])
            spair=(s_up[c],s_all[c])
            u=ppair if ppair[1] else hpair
            v=spair if spair[1] else u
            word=0
            for i,(pos,total) in enumerate(((a,n),hpair,ppair,spair,u,v)):
                word|=int(pos==total and total>0)<<(2*i)
                word|=int(5*pos>total)<<(2*i+1)
            local[h]=(b,c,word)
        masks=[local[h][2] for _,h in opportunities]
        yield masks
        for sid,h in opportunities:
            frames[sid]=local[h][:2]
    a,b,c=map(len,(h_all,p_all,s_all))
    n=len(frames)
    plain=6144+6*a
    yield [active,reads,len(records)+1+reads*5,len(prior),linked,n,n+n,a,b,c,
           0,plain,6144+n*5+b*7,6144+n*7+c*9,plain+n*5+b*7,plain+n*7+b*7+c*9]


def condition(schedule_rows,entry,legacy,invoice,index):
    check(entry["families"]==[len(rows) for _,rows in schedule_rows])
    check(entry["events"]==sum(entry["families"]))
    raw=zlib.decompress(b64decode(entry["meters"],validate=True))
    check(entry["invoice_hash"]==sha256(raw).hexdigest())
    expected=np.frombuffer(raw,dtype="<u4").reshape(len(QUOTAS),16)
    previous=rebuild(legacy)
    spent=charges(invoice,"prior")
    digest=sha256()
    task=[]
    reward=[]
    counter=Counter()
    for _,rows in schedule_rows:
        digest.update(sha256(b"".join(pack("<HH",i,h) for i,h,*_ in rows)).digest())
        for _,_,unit,yes in rows:
            if unit not in counter:
                counter[unit]=len(counter)
            task.append(counter[unit])
            reward.append(int(yes))
    task=np.asarray(task)
    yes=np.asarray(reward,dtype=np.int64)
    outcome=[]
    for j,q in enumerate(QUOTAS):
        # The client interface receives selected labels and current unlabeled bindings only.
        batches=[]
        for options,rows in schedule_rows:
            old=[] if options is None else [item for t in range(3) for item in options[t][q[t]]]
            batches.append((options is not None,old,[(sid,h) for sid,h,*_ in rows]))
        client=learns(batches)
        predictions=[]
        for _,old,_ in batches:
            decisions=next(client)
            payload=bytes([*q,len(old)])+b"".join(pack("<HBH",sid,y,h) for sid,h,y in old)
            digest.update(payload+pack("<%dH"%len(decisions),*decisions))
            predictions.extend(decisions)
        check(next(client)==expected[j].tolist())
        actions=(np.asarray(predictions,dtype=np.int64)[:,None]>>np.arange(12))&1
        scores=np.zeros((len(counter),12),dtype=np.int64)
        np.add.at(scores,task,(yes*5-1)[:,None]*actions)
        rewards=scores.sum(axis=0)
        losses=(scores<0).sum(axis=0)
        row=np.column_stack((rewards,losses,actions.sum(axis=0),yes@actions))
        for z,rule in enumerate(RULES):
            k=index["full","H",q,rule]
            check(row[z,:2].tolist()==previous[:,k].tolist())
            check(spent[k,:4].tolist()==[*expected[j,1:3].tolist(),0,0])
        outcome.append(row)
    check(entry["actions"]==digest.hexdigest())
    return np.asarray(outcome,dtype="<i4").tobytes()


def verify(repo,out):
    wall,cpu=perf_counter_ns(),process_time_ns()
    packed=(HERE/"actions.json").read_bytes()
    source_doc=json.loads(packed)
    for name,want in source_doc["source"].items():
        check(sha256((HERE/name).read_bytes()).hexdigest()==want)
    check(source_doc["quotas"]==len(QUOTAS)==454)
    check(tuple(source_doc["students"])==STUDENTS and tuple(source_doc["rules"])==RULES)
    archive,groups=source(repo)
    seen=[positions(archive[t]) for t in TEACHERS]
    prices=json.loads((LEGACY/"actions.json").read_bytes())["entries"]
    ledger=json.loads((BASE/"ledger.json").read_bytes())["groups"]
    table={}
    index={key:i for i,key in enumerate(ORDER)}
    for intent,blocks in sorted(groups.items()):
        for order,sequence in (("forward",blocks),("reverse",blocks[::-1])):
            name=intent+"/"+order
            record=source_doc["conditions"][name]
            raw=condition(schedule(seen,sequence),record,
                          ledger[f"service_lookup/{order}/prior/{intent}"],
                          prices[f"service_lookup/{order}/{intent}"],index)
            table[name]=[sha256(raw).hexdigest(),b64encode(zlib.compress(raw,9)).decode()]
            print(name,table[name][0],flush=True)
    check(set(table)==set(source_doc["conditions"]) and len(table)==6)
    result=dict(source=sha256(packed).hexdigest(),conditions=table,
                fields=["net","negative_units","alerts","correct"])
    with (out/"scores.json").open("x") as f:
        print(json.dumps(result,sort_keys=True,separators=(",",":")),file=f)
    with (out/"score_runtime.json").open("x") as f:
        print(json.dumps(dict(wall_ns=perf_counter_ns()-wall,cpu_ns=process_time_ns()-cpu,
                    peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss),sort_keys=True),file=f)


if __name__=="__main__":
    verify(Path(sys.argv[1]),Path(sys.argv[2]))
