"""Prospective replay inside the prescribed task order. No current-block feedback to a learner."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
from struct import pack
import json
import sys

from .student import clock, stop, State, encode, schedule, predict, LEVELS, MASKS
from ..student_teacher_crossfields.reader import TEACHERS, require, archive, live
from ..student_teacher_crossfew.split import shape,INTENTS

HERE=Path(__file__).parent
BASE=HERE.parent/"student_teacher_crossfields"
MODES=("service_lookup","lookup")
RANK=("forward","reverse")
PARTS=("prior","disjoint")


def hash_file(path):
    return sha256(path.read_bytes()).hexdigest()


def families(assignments):
    groups={d:{} for d in INTENTS}
    for uid,task in sorted(assignments.items()):
        intent,_,atoms=shape(task)
        groups[intent].setdefault(atoms,[]).append(uid)
    return {domain:sorted(index.items(),key=lambda pair:pair[1][0]) for domain,index in groups.items()}


class Source:
    """Archive-side label vault. Completion and selection precede access on the learner side."""
    def __init__(self):
        self.store={}
        self.clock=[0]*3
        self.completed=[]

    def release(self,block,entries):
        ids=[[],[],[]]
        for t,query,label in entries:
            require(self.clock[t]<16384 and label in range(4))
            serial=t*16384+self.clock[t]
            self.clock[t]+=1
            ids[t].append(serial)
            require(serial not in self.store)
            self.store[serial]=(query,int(label>=2))
        self.completed.append((block,ids))

    def directory(self,target,scope):
        lanes=[[],[],[]]
        for signature,ids in self.completed:
            require(signature!=target)
            if scope=="disjoint" and signature & target:
                continue
            for output,group in zip(lanes,ids,strict=True):
                output.extend(group)
        return lanes

    def packet(self,level,selected):
        j=LEVELS.index(level)
        return encode(level,{i:(self.store[i][0][j],self.store[i][1]) for i in selected})


def instantiate():
    return {(f,m):State() for f in LEVELS for m in MASKS}


def allocate(vault,signature,part,peers,seal,access,timing):
    start=clock()
    lanes=vault.directory(signature,part)
    require(all(not lane or max(lane)<(t+1)*16384 for t,lane in enumerate(lanes)))
    has=min(map(len,lanes))>=24
    access.update(blocks=1,delivered=int(has),directory_ids=sum(map(len,lanes)))
    cold={}
    for mask in MASKS:
        chosen=schedule(lanes,mask)
        require(len(chosen)==24*int(has))
        seal.update(pack("<BB",mask,len(chosen)))
        for name in LEVELS:
            payload=vault.packet(name,chosen)
            seal.update(payload)
            cold[name,mask]=peers[name,mask].update(name,payload)
    stop(timing,"update_all",start)
    return has,cold


def sequence(episodes,ordered,mode,stream):
    selected=sha256()
    timings=Counter()
    source=Source()
    versions={k:instantiate() for k in PARTS}
    calls={k:Counter() for k in PARTS}
    tasks=steps=0
    for signature,keys in ordered:
        active={}
        baseline={}
        current={}
        for part in PARTS:
            active[part],baseline[part]=allocate(source,signature,part,versions[part],selected,calls[part],timings)
            current[part]={key:student.table for key,student in versions[part].items()}
            calls[part]["eligible_tasks"]+=len(keys)*active[part]
        bits=sum(int(active[k])<<i for i,k in enumerate(PARTS))
        require(bits in (0,1,3))
        stream.write(bytes([bits]))
        completed=[]
        for uid in keys:
            tasks+=1
            for t,agent in enumerate(TEACHERS):
                for _,messages in sorted(episodes[agent][uid].items()):
                    pending=None
                    for kind,obj in live(messages,mode):
                        if kind=="query":
                            require(pending is None)
                            pending=obj
                            # Freeze both scopes before asking for the next message.
                            start=clock()
                            answers=[predict(current[s],pending) for s in PARTS]
                            stop(timings,"predict",start)
                            for result,part in zip(answers,PARTS):
                                require(result==predict(baseline[part],pending))
                                require(active[part] or result==bytes(6))
                                calls[part]["eligible_steps"]+=active[part]
                                stream.write(result)
                            steps+=1
                        else:
                            require(pending is not None)
                            completed.append((t,pending,obj))
                            pending=None
                    require(pending is None)
        source.release(signature,completed)
    require(steps==len(source.store))
    totals={}
    for part in PARTS:
        for (level,m),unit in versions[part].items():
            size=len(unit.data)
            unit.update(level,b"\x00")
            check=unit.cost
            require(not unit.table and not unit.data and check["added"]==check["removed"])
            require(check["active"]==calls[part]["delivered"] and check["read"]==24*check["active"])
            require(check["snapshots"]==len(ordered)+1)
            require(0<=check["unique"]<=steps)
            totals[f"{part}/{level}/{m}"]=dict(check,final_release=size)
            timings.update(unit.timing)
    return dict(tasks=tasks,steps=steps,completed=[*source.clock],access=calls,students=totals,
                selected=selected.hexdigest()),timings


def run(repo,target):
    start=clock()
    assignments,tapes=archive(repo)
    ordered=families(assignments)
    stats={}
    costs={}
    with target.open("xb") as out:
        out.write(b"CST1")
        for mode in MODES:
            for rank in RANK:
                seen=0
                for intent in INTENTS:
                    schedule_here=ordered[intent]
                    key=f"{mode}/{rank}/{intent}"
                    if rank=="reverse":
                        schedule_here=schedule_here[::-1]
                    data,timing=sequence(tapes,schedule_here,mode,out)
                    stats[key]=data
                    costs[key]=timing
                    seen+=data["steps"]
                require(seen==10166)
    require(target.stat().st_size==4+4*(sum(map(len,ordered.values()))+10166*12))
    return dict(files={k:hash_file(HERE/k) for k in ("PLAN.md","student.py","test_student.py",
                "replay.py","test_replay.py")},reader=hash_file(BASE/"reader.py"),
                groups={k:len(v) for k,v in ordered.items()},tape=hash_file(target),
                bytes=target.stat().st_size,results=stats),dict(parts=costs,total=[x-y for x,y in zip(clock(),start)])


if __name__=="__main__":
    require(len(sys.argv)==4)
    data,fees=run(Path(sys.argv[2]),Path(sys.argv[3]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(fees,sort_keys=True,indent=2),file=out)
    print(json.dumps(data,sort_keys=True,separators=(",",":")))
