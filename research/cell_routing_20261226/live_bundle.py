"""Compact only the public fixture, never a user trajectory. Preserve batch commitments."""
from pathlib import Path
import json
import sys

from live_rounds import KEYS,ROOT,SCHEMA,Student,commit,fixed,name,read,require,resume
from massive_panel import body


def pack(log,source):
    require(source in tuple(KEYS),"source")
    state=resume(log)
    n=len(state.groups)
    first=KEYS.index(source)*n
    require(first+n<=state.pos,"incomplete source")
    records=[read(name(log,j)) for j in range(first,first+n)]
    from massive_panel import digest
    return dict(version=SCHEMA,source=source,parent=records[0]["parent"],head=digest(records[-1]),
                records=[[r["observation_ns"],r["predictions"],r["events"],r["calls"]] for r in records])


def recover(state,packet,out=None):
    count=len(state.groups)
    j,i=divmod(state.pos,count)
    require(i==0 and j<len(KEYS) and isinstance(packet,dict) and
            set(packet)=={"version","source","parent","head","records"} and
            packet["version"]==SCHEMA and packet["source"]==KEYS[j] and packet["parent"]==state.head and
            type(packet["records"]) is list and len(packet["records"])==count,"handoff")
    for rows,entry in zip(state.groups,packet["records"],strict=True):
        require(type(entry) is list and len(entry)==4,"fields")
        ns,guess,events,calls=entry
        pos=state.pos
        r=dict(schema=SCHEMA,source=KEYS[j],position=pos,parent=state.head,
               rows=list(rows),predictions=guess,events=events,peak=4,observation_ns=ns,calls=calls)
        state.apply(r)
        if out is not None:
            commit(name(out,pos),r)
    require(state.head==packet["head"],"terminal digest")


def replay(files,out=None):
    # Each call starts from a clean state. Only a completely verified instance is returned.
    require(1<=len(files)<=3,"number of packets")
    state=Student(*fixed(ROOT,True))
    if out is not None:
        out.mkdir()
    for path in files:
        recover(state,read(path),out)
    return state


def summarize(state):
    rows=[]
    for item in state.summary:
        summary={key:item[key] for key in ("key","forwards","edits","status","observation_ns","events","hits")}
        rows.append(summary)
    return dict(head=state.head,batches=state.pos,models=rows)


if __name__=="__main__":
    args=sys.argv[1:]
    if len(args)==4 and args[0]=="pack":
        packet=pack(Path(args[1]),args[2])
        dest=Path(args[3])
        commit(dest,packet)
        require(read(dest)==packet,"readback")
        print(dest.name,dest.stat().st_size,packet["head"])
    elif len(args)>=2 and args[0]=="replay":
        print(body(summarize(replay(list(map(Path,args[1:]))))).decode())
    elif len(args)==5 and args[0]=="expand":
        from live_round_check import check
        out=Path(args[1])
        replay(list(map(Path,args[2:])))
        state=replay(list(map(Path,args[2:])),out)
        commit(out/"complete.json",state.finish())
        print(json.dumps(check(out),sort_keys=True))
    else:
        raise SystemExit("pack log key packet | replay s [q [m]] | expand new_directory s q m")
