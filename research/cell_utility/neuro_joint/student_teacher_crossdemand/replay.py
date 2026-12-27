"""Interleave observations, charged replies, immutable decisions and later family release."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json
import sys

from .client import clock, stop, create, query, ARMS, LEVELS, MASKS
from ..student_teacher_crossstream.replay import (
    TEACHERS, require, archive, live, INTENTS, MODES, RANK, PARTS, families,
    hash_file, BASE, HERE as LEGACY, Source)

HERE=Path(__file__).parent


def account(scope,students,ids,receipt,group,costs):
    for (level,mask),unit in group.items():
        tag=f"{scope}/{level}/{mask}"
        receipt.update(unit.hash.digest())
        ledger=students.setdefault(tag,Counter())
        data=unit.settle()
        ledger.update(data)
        partial=Counter()
        for t in unit.plan:
            partial.update(costs[level,t])
        ledger.update(partial)
        for dim in ("bytes","keys","scan","identifiers"):
            field="peak_"+dim
            ledger[field]=max(ledger[field],partial[dim])
        for kind,serials in unit.audited.items():
            known=ids.setdefault((tag,kind),set())
            known.update(serials)
            ledger["unique_"+kind]=len(known)
        require(ledger["labels"]+ledger["unused"]==ledger["cap"])


def sequence(episodes,order,mode,streams):
    source=Source()
    timing=Counter()
    receipt=sha256()
    index_receipt=sha256()
    students={}
    ids={}
    blocks={part:Counter() for part in PARTS}
    steps=tasks=0
    for family,keys in order:
        batches={}
        active={}
        for part in PARTS:
            start=clock()
            lanes=source.directory(family,part)
            stop(timing,"directory",start)
            active[part],g,b,c=create(source.store,lanes,timing)
            for lvl in LEVELS:
                for buf in b.get(lvl,{}).values():
                    index_receipt.update(buf)
            blocks[part].update(blocks=1,delivered=int(active[part]),
                                eligible_tasks=len(keys)*int(active[part]),directory_ids=sum(map(len,lanes)))
            batches[part]=(g,b,c)
        status=sum(int(active[k])<<i for i,k in enumerate(PARTS))
        require(status in (0,1,3))
        for out in streams:
            out.write(bytes([status]))
        complete=[]
        for uid in keys:
            tasks+=1
            for t,teacher in enumerate(TEACHERS):
                for _,messages in sorted(episodes[teacher][uid].items()):
                    waiting=None
                    for kind,obj in live(messages,mode):
                        if kind=="query":
                            require(waiting is None)
                            waiting=obj
                            steps+=1
                            for part in PARTS:
                                group,tables,costs=batches[part]
                                start=clock()
                                answers=query(waiting,group,source.store,tables,timing)
                                stop(timing,"all_clients",start)
                                for out,answer in zip(streams,answers,strict=True):
                                    require(active[part] or answer==bytes(6))
                                    out.write(answer)
                                blocks[part]["eligible_steps"]+=active[part]
                        else:
                            require(kind=="outcome" and waiting is not None)
                            complete.append((t,waiting,obj))
                            waiting=None
                    require(waiting is None)
        for part in PARTS:
            group,tables,costs=batches.pop(part)
            account(part,students,ids,receipt,group,costs)
        del group,tables,costs,g,b,c
        source.release(family,complete)
    require(steps==len(source.store))
    return dict(tasks=tasks,steps=steps,completed=source.clock,access=blocks,students=students,
                messages=receipt.hexdigest(),indices=index_receipt.hexdigest()),timing


def run(repo,demand,matched):
    start=clock()
    inventory,episodes=archive(repo)
    index=families(inventory)
    legacy=json.loads((LEGACY/"actions.json").read_bytes())
    for filename,digest in legacy["files"].items():
        require(hash_file(LEGACY/filename)==digest)
    require(legacy["reader"]==hash_file(BASE/"reader.py"))
    results={}
    timings={}
    with demand.open("xb") as a,matched.open("xb") as b:
        a.write(b"CST1")
        b.write(b"CST1")
        for mode in MODES:
            for rank in RANK:
                for intent in INTENTS:
                    tag=f"{mode}/{rank}/{intent}"
                    ordered=index[intent] if rank=="forward" else index[intent][::-1]
                    entry,prices=sequence(episodes,ordered,mode,(a,b))
                    for check in ("access","steps","tasks","completed"):
                        require(entry[check]==legacy["results"][tag][check])
                    results[tag]=entry
                    timings[tag]=prices
    require(demand.stat().st_size==matched.stat().st_size==legacy["bytes"])
    paths=("PLAN.md","client.py","test_client.py","replay.py","test_replay.py")
    return dict(files={f:hash_file(HERE/f) for f in paths},reader=legacy["reader"],
                tapes={arm:hash_file(path) for arm,path in zip(ARMS,(demand,matched),strict=True)},
                bytes_each=legacy["bytes"],prior=hash_file(LEGACY/"actions.json"),results=results),dict(
                pieces=timings,total=[x-y for x,y in zip(clock(),start)])


if __name__=="__main__":
    require(len(sys.argv)==5)
    data,cost=run(*map(Path,sys.argv[2:]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(cost,sort_keys=True,indent=2),file=out)
    print(json.dumps(data,sort_keys=True,separators=(",",":")))
