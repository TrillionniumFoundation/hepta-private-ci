"""Cold, independent verification using the older assistant tape projector."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from hashlib import sha256
from math import lcm
import json
from pathlib import Path
from struct import pack
from time import process_time_ns,perf_counter_ns
import sys
import numpy as np

from ..student_teacher_crossdeadline.pair import amended, split, require, digest
from ..student_teacher_crossdeadline.audit import events

ROOT=Path(__file__).parent
TEACHERS=("gpt","claude","o4")


def source(repo):
    code=json.loads((amended.HERE/"actions.json").read_bytes())["targets"]["gpt"]
    assignments=defaultdict(lambda:defaultdict(set))
    for ep in json.loads((repo/code["path"]).read_bytes())["simulations"]:
        raw=ep["task_id"]
        intent,_,signature=split.shape(raw)
        assignments[intent][signature].add(split.task_root("telecom",raw))
    blocks={k:sorted((sorted(v),s) for s,v in table.items()) for k,table in assignments.items()}
    teacher={s:amended.src.read(repo,s)[0] for s in TEACHERS}
    return teacher,blocks


def positions(index):
    result={}
    for uid,runs in index.items():
        for trial,history in sorted(runs.items()):
            for mode in ("service_lookup","lookup"):
                stream=amended.adapt(history,mode=="service_lookup",Counter())
                items=amended.src.stream(stream,"lookup",lambda h,r:(h,r),Counter())
                result.setdefault((mode,uid),[]).extend(items)
    return result


def packet(rows,level):
    result=bytes([len(rows)])
    for serial,(pair,y) in rows:
        token=pair[level]
        if level:
            result+=pack("<HBH",serial,int(y>=2),len(token))+token
        else:
            result+=pack("<HBH",serial,int(y>=2),token)
    return result


def load_previous(records,signature,scope,checksum,stats):
    choices={}
    lanes=[[],[],[]]
    for prior,group in records:
        require(prior!=signature)
        if scope=="prior" or prior.isdisjoint(signature):
            for j in range(3):
                lanes[j]+=group[j]
    eligible=all(len(items)>=24 for items in lanes)
    stats["directory_ids"]+=sum(map(len,lanes))
    stats["delivered"]+=int(eligible)
    stats["blocks"]+=1
    for mask in range(1,8):
        count=24//mask.bit_count()
        selected=[]
        if eligible:
            for j,bank in enumerate(lanes):
                if mask & (1<<j):
                    for pos in range(count):
                        chosen=int(F(2*pos+1,2*count)*len(bank))
                        selected.append(bank[chosen])
        require(len(selected)==24*eligible)
        checksum.update(bytes([mask,len(selected)]))
        for key in (0,1):
            checksum.update(packet(selected,key))
            table=defaultdict(list)
            for sid,(pair,y) in selected:
                table[pair[key]].append(int(y>=2))
            choices[key,mask]={k:(sum(v),len(v)) for k,v in table.items()}
    return eligible,choices


def evaluate(votes,proposal):
    alert=[]
    hit=[]
    for j in (0,1):
        for mask in range(1,8):
            positive,count=votes[j,mask].get(proposal[j],(0,0))
            alert.extend([count>0 and positive==count,5*positive>count])
            hit.append(count>0)
    return sum(1<<i for i,x in enumerate(alert) if x),sum(1<<i for i,x in enumerate(hit) if x)


def replay(repo,lock):
    people,groups=source(repo)
    parsed=[positions(people[k]) for k in TEACHERS]
    independent=events(repo)
    checksum=sha256(b"CST1")
    by_task=defaultdict(list)
    for mode in ("service_lookup","lookup"):
        for order in ("forward","reverse"):
            for intent in split.INTENTS:
                seen=[]
                serial=[0,0,0]
                key=f"{mode}/{order}/{intent}"
                approved=lock["results"][key]
                seal=sha256()
                count={"prior":Counter(),"disjoint":Counter()}
                patches=groups[intent][::1 if order=="forward" else -1]
                for uids,signature in patches:
                    versions=[load_previous(seen,signature,p,seal,count[p]) for p in ("prior","disjoint")]
                    flags=int(versions[0][0])+2*int(versions[1][0])
                    require(flags!=2)
                    checksum.update(bytes([flags]))
                    history=[[],[],[]]
                    for uid in uids:
                        for t,teacher in enumerate(TEACHERS):
                            rows=parsed[t][mode,uid]
                            n=len(rows)
                            labels=[item[4 if mode=="service_lookup" else 5] for item in independent[intent]
                                    if item[0]==uid and item[2]==t]
                            require(labels==[y for pair,y in rows])
                            marks=np.zeros((2,4,28),dtype=np.int64)
                            cover=np.zeros((2,14),dtype=np.int64)
                            for point,y in rows:
                                index=t*16384+serial[t]
                                serial[t]+=1
                                history[t].append((index,(point,y)))
                                for lane,(active,lookup) in enumerate(versions):
                                    action,match=evaluate(lookup,point)
                                    checksum.update(pack("<IH",action,match))
                                    marks[lane,y]+=[(action>>j)&1 for j in range(28)]
                                    cover[lane]+=[(match>>j)&1 for j in range(14)]
                            by_task[mode,order,intent,teacher].append(
                                (flags,n,np.bincount(labels,minlength=4),marks,cover))
                    seen.append((signature,history))
                require(seal.hexdigest()==approved["selected"] and approved["completed"]==serial)
                for p,c in count.items():
                    for field,item in c.items():
                        require(approved["access"][p][field]==item)
    require(checksum.hexdigest()==lock["tape"])
    return by_task


def dec(x):
    return round(float(x),10)


def verify_metrics(panel,mode,fees,record):
    ready=np.array([int(t[0]>>mode&1) for t in panel])
    n=np.array([v[1] for v in panel])
    counts=np.sum([v[2] for v in panel],axis=0)
    require([len(n),n.sum(),ready.sum(),n@ready,fees]==
            [record[k] for k in ("tasks","opportunities","active","eligible","access")])
    require(record["target"]==counts.tolist())
    eligible=int(ready.sum())
    alerts=np.stack([v[3][mode] for v in panel])
    coverage=np.stack([v[4][mode] for v in panel])
    l=lcm(*map(int,n))
    weights=np.array([l//int(v) for v in n],dtype=object)
    utility=4*alerts[:,2:].sum(axis=1)-alerts[:,:2].sum(axis=1)
    operation=alerts.sum(axis=0)
    volume=weights@alerts.sum(axis=1).astype(object)
    values=weights@utility.astype(object)
    activity=weights@coverage.astype(object)
    d=l*len(n)
    for i,reference in enumerate(record["metrics"]):
        x=F(values[i],d)
        gross=int(utility[:,i].sum())
        ratios=[F(int(pay),int(v)) for pay,v in zip(utility[:,i],n)]
        matched=operation[:,i]
        expected=[dec(x),dec(F(values[i],eligible*l)) if eligible else None,
                  dec(F(activity[i//2],d)),dec(F(volume[i],d)),*matched[2:],sum(matched[:2]),
                  *[dec(F(int(matched[k]),int(counts[k]))) if counts[k] else None for k in (2,3)],
                  int((utility[:,i]>0).sum()),int((utility[:,i]<0).sum()),dec(min(ratios)),dec(max(ratios)),
                  dec(F(values[i],volume[i])) if x>0 else None,
                  dec(x*int(n.sum())/fees) if x>0 else None,dec(F(gross,fees)) if gross>0 else None]
        require(expected==reference)
    return utility,values


def attribution(rows):
    report={}
    for flags in (0,1,3):
        panel=[x for x in rows if x[0]==flags]
        if not panel:
            continue
        opportunities=sum(x[1] for x in panel)
        items={}
        for p,scope in enumerate(("prior","disjoint")):
            net=F(0)
            totals=np.zeros(4,dtype=np.int64)
            for _,steps,target,counts,cover in panel:
                v=counts[p,:,26]
                totals+=v
                net+=F(int(v[2:].sum()*4-v[:2].sum()),steps)
            items[scope]=dict(raw=totals.tolist(),value=str(net/len(panel)),
                              contribution=str(net/len(rows)))
        report[flags]=dict(tasks=len(panel),steps=opportunities,**items)
    return report


def verify(repo):
    lock=json.loads((ROOT/"actions.json").read_bytes())
    scored=json.loads((ROOT/"results.json").read_bytes())
    for f,stamp in scored["files"].items():
        require(digest(ROOT/f)==stamp)
    evidence=replay(repo,lock)
    certified=0
    notes={}
    for name,sample in scored["results"].items():
        mode,order,scope=name.split("/")
        confirmations=Counter()
        p=int(scope=="disjoint")
        for descriptor,cell in sample["cells"].items():
            teacher,domain=descriptor.split("/")
            t=TEACHERS.index(teacher)
            actual=[d for d in split.INTENTS if domain in ("all",d)]
            panel=[entry for intent in actual for entry in evidence[mode,order,intent,teacher]]
            fees=24*sum(lock["results"][f"{mode}/{order}/{intent}"]["access"][scope]["delivered"]
                        for intent in actual)
            gain,sum_units=verify_metrics(panel,p,fees,cell)
            total=sum_units[26]
            proposals=[0,1,3]
            single=max(sum_units[14+2*i] for i in proposals)
            combo=max(sum_units[14+2*i] for i in (2,4,5))
            nonnegative=bool(np.all(gain[:,26]>=0))
            checks=[total>0,total>sum_units[12+2*(1<<t)],total>sum_units[12+2*(7^(1<<t))],
                    total>single,total>combo,total>max(v for j,v in enumerate(sum_units) if j!=26),
                    nonnegative,nonnegative and total>max(0,single,combo)]
            require(cell["tests"]==checks)
            if domain!="all":
                confirmations.update({k:int(v) for k,v in zip(scored["tests"],checks,strict=True)})
            if not p:
                notes[f"{mode}/{order}/{descriptor}"]=attribution(panel)
            certified+=28
        require(dict(confirmations)==sample["passed"])
    return dict(files={name:digest(ROOT/name) for name in ("audit.py","results.json")},
                rows=certified,tape=lock["tape"],paired=notes)


if __name__=="__main__":
    require(len(sys.argv)==3)
    cpu,wall=process_time_ns(),perf_counter_ns()
    result=verify(Path(sys.argv[2]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(dict(total=[process_time_ns()-cpu,perf_counter_ns()-wall])),file=out)
    print(json.dumps(result,sort_keys=True,indent=2))
