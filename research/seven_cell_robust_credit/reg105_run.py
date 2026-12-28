"""Four balanced rotations over unmodified V6 publications."""
import json,sys
from pathlib import Path
from time import process_time_ns as now
from reg104_run import METHODS,OPERATIONS,expected,request,paths,reader
from reg102_read import load
from reg105_read import PackedRuntime,load_block,boundaries
from lineage_source import check,digest,wire

ARMS=METHODS+("block",)
HERE=Path(__file__).resolve().parent


def evaluate(folder,ref,index,turn,fn,block):
    root=folder/f"trial{index}"
    truth,pin=json.loads((root/"expected.json").read_bytes())
    check([truth["domain"],truth["seed"],pin]==ref[:3])
    raw=[]
    tasks=[]
    for name,rec in sorted(truth["entities"].items()):
        req=request(rec)
        for kind in ("semantic","procedure"):
            raw.append((name,kind,rec[kind],rec["sources"][kind]))
        for op in OPERATIONS:
            tasks.append((name,req,op,*expected(rec,op)))
    start=(turn+index)%4
    costs={}
    for arm in ARMS[start:]+ARMS[:start]:
        actor=PackedRuntime(*paths(root),fn,block) if arm=="block" else reader(arm,root,fn)
        try:
            clock=now()
            manifest,_=actor.load(pin)
            bind=now()-clock
            models={k:ref["sha256"] for k,ref in manifest["cells"].items()}
            readouts=[]
            direct=0
            if arm!="exact":
                getters={k:actor.loaded[ref].read for k,ref in models.items()}
                clock=now()
                answers=[getters[k](key) for key,k,v,s in raw]
                direct=now()-clock
                for (_,_,v,s),a in zip(raw,answers,strict=True):
                    check(a["abstain"] is None and a["value"]==v and a["support_ids"]==[s])
            clock=now()
            records=[actor.read(query,op,expected_digest=pin) for key,query,op,v,s in tasks]
            full=now()-clock
            for (key,query,op,v,s),a in zip(tasks,records,strict=True):
                check(a["status"]=="ok" and a["generation"]==1 and a["snapshot_digest"]==pin)
                check(a["value"]==v and list(a["source_ids"])==s and a["operation"]==op)
                cells=[] if arm=="exact" else (["semantic","procedure"] if op=="apply" else [op] if op in models else [])
                check(list(a["cell_digests"])==[models[t] for t in cells])
                check(a["prediction_kind"]==("mixed" if len(cells)==2 else "model_prediction"
                                               if cells else "source_evidence"))
                readouts.append([key,op,a["value"],list(a["source_ids"]),pin])
            check(len(records)==144 and digest(readouts)==ref[3])
            costs[arm]=[bind,direct,full]
        finally:
            actor.close()
    return [costs[k] for k in ARMS]


def run(plain,packed,folder):
    handles=[]
    fn=load(plain,handles)
    block=load_block(packed,handles)
    bound=boundaries(block)
    source=json.loads((HERE/"reg104_run.json").read_bytes())
    data=source["outputs"]
    check(digest(data)==source["reopened"] and len(data)==48)
    rounds=[]
    for i in range(4):
        rounds.append([evaluate(folder,ref,j,i,fn,block) for j,ref in enumerate(data)])
        with Path(f"reg105_round{i}.json").open("xb") as f:
            f.write(wire(rounds[-1]))
    return dict(boundary=bound,source=digest(data),costs=digest(rounds),arms=ARMS,orders=4,
                direct=48*48*4,full=144*48*4)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(*map(Path,sys.argv[1:]))))
