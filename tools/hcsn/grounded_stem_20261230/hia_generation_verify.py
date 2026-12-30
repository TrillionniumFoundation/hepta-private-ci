"""Offline standard-library audit of published generation summaries. No VM or DB access."""
import json
from pathlib import Path
from hashlib import sha256
from copy import deepcopy
from collections import Counter
if __package__:
    from . import hia_generation_logic as l, hia_generation_schedule as s, hia_field_verify as f
else:
    import hia_generation_logic as l, hia_generation_schedule as s, hia_field_verify as f

need=l.need
HERE=Path(__file__).resolve().parent
CORE="c24609b404719a8293298e742453ac29fe926a88182473a72ad4ee7c6171a060"


def load(path):
    return json.loads(path.read_bytes())


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def dependencies():
    for path,expected in (
        (f.ancestor.HERE/"hia_readout.sha256","1b063dc7767b0912f240ed861fc40a2b8fe47d7ad048fbb3f35901468861655c"),
        (f.ancestor.HERE/"hia_readout_ids.sha256","c183f00b0124c14560a120c60677bf0ee044ecd042678f4e2999d5504ced568d"),
        (f.HERE/"hia_field.sha256","1514c20639dda122346ea2137a6e0144d20c9533cb85a77af73eb7d77cf1d173")):
        need(digest(path)==expected,"dependency manifest")
        for line in path.read_text().splitlines():
            value,file=line.split()
            need(digest(path.parent/file)==value,"dependency")
    old=load(f.HERE/"hia_field_results.json")
    f.audit(old,load(f.HERE/"hia_field_controls.json"))
    return old


def verify(d,c,old):
    plan=load(f.BASE/"bind_plan.json")
    need(c["core"]==d["core"]==CORE and c["size"]==2624365 and
         c["source"]==d["source"]==old["origin"],"program")
    need(d["schema"]=="hia.generation.replay.v1" and c["schema"]=="hia.generation.controls.v1"
         and not any(d[k] for k in ("physical_trunk_rerun","production","device_actions")),"scope")
    for field,parts in ((d["code"],("","_logic","_controls","_schedule","_storage","_eval")),
                        (c["files"],("","_logic","_controls"))):
        names=["hia_generation"+part+".py" for part in parts]
        need(field=={k:digest(HERE/k) for k in names},"code")
    grid,_=l.grid(plan)
    need(grid==c["grid"] and grid["rows"]==234 and c["ticks_sum"]==382447 and
         c["ticks_min"]==1616 and c["ticks_max"]==1645 and c["elapsed_ns"]>0,"coverage")
    need([x["status"] for x in c["negative"]]==["veto","stale","stale"]+["mismatch"]*9+
         ["cap","cap","target","target","target","fixed","stale"] and len(c["traps"])==8,"controls")
    need(c["graph"]["advance"]==[1,88,33] and c["graph"]["restore"]==[1,16,5] and
         c["graph"]["catalog"]==[35,1,78],"calling convention")
    root=l.origin(CORE,plan)
    tests,entries=s.simulate(plan,CORE)
    head,history,seen=l.validate(CORE,plan,entries)
    need(len(entries)==11 and d["history"]==history and d["records"]==l.fp(entries)
         and head==d["tip"] and root==d["root"],"persistent sequence")
    need(len(d["workers"])==len(tests)==13 and d["elapsed_ns"]>0 and d["journal_bytes"]>0,"sessions")
    tables={tuple(row["seal"]["alpha"]):row["seal"]["table"] for row in old["replay"]["audits"].values()}
    sweeps=[]
    ticks=0
    outcomes=Counter()
    duplicates=0
    for index,(worker,test) in enumerate(zip(d["workers"],tests,strict=True)):
        phase=test["phase"]
        live=tests[index-1]["final"] if index else l.ZERO
        before=tests[index-1]["head"] if index else root
        need(worker["stage"]==index and worker["phase"]==phase and worker["core"]==CORE
             and worker["opened"]==live and worker["before"]==before,"reopen")
        need(worker["recovery"]==("exact_pending" if index==2 else "at_anchor") and
             worker["exit_code"]==dict(before=73,after=74,close=0)[phase],"process boundary")
        proposed=tests[1] if phase=="before" else test
        need(worker["proposed"]==proposed["final"] and worker["candidate_head"]==proposed["head"],
             "candidate")
        rows=worker["rows"]
        need([{k:x for k,x in row.items() if k!="ticks"} for row in rows]==test["rows"],"response")
        for row in rows:
            t=row["ticks"]
            need((t==184 if row["kind"]=="restore" else 1616<=t<=1645),"steps")
            ticks+=t
            outcomes[row["answer"]["status"]]+=1
            duplicates+=int(row["duplicate"])
        stats=worker["sweep"]["stats"]
        f.verify_usage(stats)
        need(stats["rows"]==982,"logical sweep")
        sweeps.append(stats)
        key=tuple(live[1:])
        value=worker["sweep"]["table"]
        need(f.ancestor.valid(value) and tables.setdefault(key,value)==value,"table identity")
    need(duplicates==3 and outcomes["apply"]==len(entries)+1,"deduplication")
    need(d["storage_faults"]==[["suffix","anchor"],["gap","canonical chain"],["root","identity"],
                              ["body","canonical chain"],["repeat","journal vote"]],"faults")
    return dict(grid=grid["outcomes"],workers=len(sweeps),accepted=len(seen),responses=dict(outcomes),
                duplicates=duplicates,transition_ticks=ticks,
                sweeps={k:sum(x[k] for x in sweeps) for k in ("rows","calls","ticks","padding","elapsed_ns")})


if __name__=="__main__":
    old=dependencies()
    d=load(HERE/"hia_generation_results.json")
    c=load(HERE/"hia_generation_controls.json")
    print(l.canon(verify(d,c,old)))
    routes=[("history",11,0),("root",),("tip",),("records",),("workers",2,"opened",1),
            ("workers",1,"exit_code"),("workers",2,"recovery"),("workers",6,"rows",0,"answer","state",1),
            ("workers",8,"rows",0,"duplicate"),("workers",12,"sweep","table"),("storage_faults",0,1)]
    for route in routes:
        changed=deepcopy(d)
        v=changed
        for step in route[:-1]:
            v=v[step]
        v[route[-1]]=None
        try:
            verify(changed,c,old)
        except ValueError:
            continue
        raise AssertionError("modified evidence was accepted")
    print("altered records rejected",len(routes))
