"""Lock all nonuniform forecasts. Recreate every previously frozen equal split in the same pass."""
from pathlib import Path
from hashlib import sha256
import json
import sys
import numpy as np

from .model import FAMILIES,LEVELS,COSTS,Block,totals,invoice,legacy,serialize,finalize,UNIFORM,SPLITS
from ..student_teacher_crossstream.replay import (
    MODES,RANK,PARTS,Source,live,families,archive,INTENTS,TEACHERS,clock,require,hash_file,
    HERE as OLD, BASE)
from ..student_teacher_crossdemand.replay import HERE as NEW

HERE=Path(__file__).parent


def check_bill(arm,grid,scope,history):
    for j,level in enumerate(LEVELS):
        for mask,k in enumerate(UNIFORM,1):
            student=history["students"][scope+"/"+level+"/"+str(mask)]
            if arm=="full":
                expected=[student["read"],student["body"],0,0,0,0]
            else:
                expected=[student["labels"],student["requests"]+student[arm],student["bytes"],student["scan"],
                          student.get("empty",0),student["calls"]]
            require(grid[j,k].tolist()==expected)


def old(packets,references):
    for packet,ref in zip(packets,references,strict=True):
        require(ref.read(len(packet))==packet)


def sequence(episodes,order,mode,tape,references):
    billing=[totals() for _ in PARTS]
    source=Source()
    events=0
    for signature,keys in order:
        clients=[Block(source.store,source.directory(signature,s),bill) for s,bill in zip(PARTS,billing)]
        flag=bytes([int(clients[0].open)+2*int(clients[1].open)])
        old([flag]*3,references)
        tape.write(flag)
        complete=[]
        for uid in keys:
            for t,name in enumerate(TEACHERS):
                for _,messages in sorted(episodes[name][uid].items()):
                    pending=None
                    for kind,obj in live(messages,mode):
                        if kind=="query":
                            require(pending is None)
                            pending=obj
                            events+=1
                            for client in clients:
                                a,c=finalize(client.query(obj))
                                tape.write(serialize(a))
                                old([line.tobytes() for line in legacy(a,c)],references)
                        else:
                            require(kind=="outcome" and pending is not None)
                            complete.append((t,pending,obj))
                            pending=None
                    require(pending is None)
        source.release(signature,complete)
    return billing,events


def run(repo,tape,full,demand,matched):
    previous,latest=[json.loads((root/"actions.json").read_bytes()) for root in (OLD,NEW)]
    require(hash_file(OLD/"actions.json")==latest["prior"])
    for root,record in ((OLD,previous),(NEW,latest)):
        require(hash_file(BASE/"reader.py")==record["reader"])
        for filename,stamp in record["files"].items():
            require(hash_file(root/filename)==stamp)
    require(hash_file(full)==previous["tape"] and hash_file(demand)==latest["tapes"]["demand"])
    require(hash_file(matched)==latest["tapes"]["matched"])
    overall=clock()
    inventory,episodes=archive(repo)
    groups=families(inventory)
    timings={}
    entries={}
    with tape.open("xb") as out,full.open("rb") as a,demand.open("rb") as b,matched.open("rb") as c:
        guides=(a,b,c)
        old([b"CST1"]*3,guides)
        out.write(b"CSH1")
        for mode in MODES:
            for rank in RANK:
                for intent in INTENTS:
                    label=mode+"/"+rank+"/"+intent
                    start=clock()
                    order=groups[intent] if rank=="forward" else groups[intent][::-1]
                    history,events=sequence(episodes,order,mode,out,guides)
                    timings[label]=[x-y for x,y in zip(clock(),start)]
                    entry=dict(blocks=len(order),events=events,charges={})
                    require(events==previous["results"][label]["steps"])
                    for part,sources in zip(PARTS,history,strict=True):
                        fees=invoice(sources,len(order))
                        for k,arm in enumerate(FAMILIES):
                            old_receipt=(previous if k==0 else latest)["results"][label]
                            check_bill(arm,fees[k],part,old_receipt)
                        entry["charges"][part]=sources.tolist()
                    entries[label]=entry
        require(all(f.read(1)==b"" for f in guides))
    size=tape.stat().st_size
    require(size==4+4*(93+10166*2*488))
    return dict(hashes={str(path.relative_to(HERE.parent)):hash_file(path) for path in
                [OLD/"actions.json",NEW/"actions.json",*[HERE/x for x in
                ("PLAN.md","model.py","test_model.py","replay.py","test_replay.py")]]},
                actions=hash_file(tape),size=size,costs=COSTS,arms=FAMILIES,levels=LEVELS,
                split_count=len(SPLITS),old_bytes=3*latest["bytes_each"],entries=entries),dict(
                parts=timings,total=[x-y for x,y in zip(clock(),overall)])


if __name__=="__main__":
    require(len(sys.argv)==7)
    result,times=run(*map(Path,sys.argv[2:]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(times,sort_keys=True),file=out)
    print(json.dumps(result,sort_keys=True,separators=(",",":")))
