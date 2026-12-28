"""Compare charged all-or-none groups to the original scalar path on fixed snapshots."""
from pathlib import Path
from time import process_time_ns as now
import json,sys
from lineage_source import check,digest,wire
from reg104_run import paths,request,OPERATIONS,expected
from reg102_read import load
from reg105_read import load_block
from reg106_batch import ReadBatch,PackedBatch

ARMS=("exact","parameter","block")
SIZES=(0,1,6,24,144)
HERE=Path(__file__).resolve().parent


def make(arm,root,fn,block):
    if arm=="block":
        return PackedBatch(*paths(root),fn,block)
    return ReadBatch(*paths(root),reader_kind=arm)


def taskset(truth):
    return [(request(r),op,*expected(r,op)) for _,r in sorted(truth["entities"].items()) for op in OPERATIONS]


def execute(runtime,work,size,pin):
    if not size:
        return [runtime.read(q,o,expected_digest=pin) for q,o in work]
    return [r for j in range(0,len(work),size) for r in runtime.read_batch(work[j:j+size],pin)]


def verify(arm,pin,cases,answers,models,ref):
    data=[]
    for (q,o,v,s),r in zip(cases,answers,strict=True):
        check(r["status"]=="ok" and r["operation"]==o and r["query_id"]==q.query_id)
        check(r["snapshot_digest"]==pin and r["generation"]==1)
        check(r["value"]==v and list(r["source_ids"])==s and r["hops"]==len(s))
        use=[] if arm=="exact" else (["semantic","procedure"] if o=="apply" else [o] if o in models else [])
        check(list(r["cell_digests"])==[models[t] for t in use])
        check(r["prediction_kind"]==("mixed" if len(use)==2 else "model_prediction"
                                     if use else "source_evidence"))
        data.append([q.entity,o,r["value"],s,pin])
    check(len(data)==144 and digest(data)==ref)


def run(small,large,folder):
    handles=[]
    fn=load(small,handles)
    block=load_block(large,handles)
    refs=json.loads((HERE/"reg104_run.json").read_bytes())
    check(refs["reopened"]==digest(refs["outputs"]) and len(refs["outputs"])==48)
    output=[]
    for turn in range(2):
        costs=[]
        for i,(domain,seed,pin,ref,storage) in enumerate(refs["outputs"]):
            root=folder/f"trial{i}"
            truth,published=json.loads((root/"expected.json").read_bytes())
            check(published==pin and truth["domain"]==domain and truth["seed"]==seed)
            cases=taskset(truth)
            work=[(q,o) for q,o,v,s in cases]
            order=(turn+i)%3
            durations={}
            for arm in ARMS[order:]+ARMS[:order]:
                actor=make(arm,root,fn,block)
                try:
                    manifest,_=actor.load(pin)
                    models={k:m["sha256"] for k,m in manifest["cells"].items()}
                    position=(i+turn+ARMS.index(arm))%5
                    sequence=SIZES[position:]+SIZES[:position]
                    measured={}
                    for size in (sequence if not turn else reversed(sequence)):
                        start=now()
                        results=execute(actor,work,size,pin)
                        measured[size]=now()-start
                        verify(arm,pin,cases,results,models,ref)
                        check(actor._binding is None and not actor.source.db.in_transaction)
                    durations[arm]=[measured[s] for s in SIZES]
                finally:
                    actor.close()
            costs.append([durations[k] for k in ARMS])
        output.append(costs)
        with Path(f"reg106_turn{turn}.json").open("xb") as f:
            f.write(wire(costs))
    return dict(arms=ARMS,sizes=SIZES,source=refs["reopened"],trials=output)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(*map(Path,sys.argv[1:]))))
