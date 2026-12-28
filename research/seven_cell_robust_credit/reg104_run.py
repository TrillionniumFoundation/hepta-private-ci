"""Paired V6 reads on one immutable publication, then a separate cold reader process."""
from collections import Counter
from pathlib import Path
import json,subprocess,sys
from time import process_time_ns as now
from reg104_core import NativeRuntime,MemoryRuntime,ArtifactOwner,publish
from reg102_read import load
from lineage_source import check,digest,wire
from v6.contracts import MemoryRequest,OPERATIONS
from v6.study_data import SINCE,AT,create_sources,expected

DOMAINS=("engineering","laboratory","logistics")
METHODS=("exact","parameter","hia")


def paths(root):
    return root/"source.sqlite",root/"objects"


def request(rec,tag="v6"):
    return MemoryRequest(tag,rec["scope"],rec["entity"],"typed operation",AT,SINCE)


def reader(key,root,fn):
    if key=="hia":
        return NativeRuntime(*paths(root),fn)
    return MemoryRuntime(*paths(root),reader_kind=key)


def trial(root,fn,cold,index,timer):
    source,artifacts=paths(root)
    if not cold:
        domain=DOMAINS[index//16]
        seed=20515+index%16
        truth=create_sources(source,seed=seed,domain=domain,count=24)
        t=now()
        identity=publish(source,artifacts,truth["scope"],seed,0,fn)
        timer["train_publish"]+=now()-t
        with (root/"expected.json").open("xb") as f:
            f.write(wire([truth,identity]))
    else:
        truth,identity=json.loads((root/"expected.json").read_bytes())
        seed,domain=truth["seed"],truth["domain"]
    owner=ArtifactOwner(artifacts)
    try:
        manifest,pin=owner.manifest(identity)
        check(pin==identity and owner.active()==(1,pin))
        check(manifest["source_cut"]==truth["source_cut"]==120)
        check(manifest["source_frontier"]==truth["source_frontier"])
        models={k:v["sha256"] for k,v in manifest["cells"].items()}
    finally:
        owner.close()
    report={}
    for name in METHODS[index%3:]+METHODS[:index%3]:
        results=[]
        runtime=reader(name,root,fn)
        try:
            if not cold:
                runtime.load(identity)
            for k,rec in sorted(truth["entities"].items()):
                req=request(rec)
                for op in OPERATIONS:
                    start=now()
                    out=runtime.read(req,op,expected_digest=identity)
                    timer[name]+=now()-start
                    value,sources=expected(rec,op)
                    check(k==req.entity and out["operation"]==op and out["query_id"]==req.query_id)
                    check(out["status"]=="ok" and out["value"]==value and list(out["source_ids"])==sources)
                    check(out["snapshot_digest"]==pin and out["generation"]==1)
                    use=[] if name=="exact" else (["semantic","procedure"] if op=="apply" else
                                                  [op] if op in models else [])
                    check(list(out["cell_digests"])==[models[u] for u in use])
                    role=("mixed" if op=="apply" else "model_prediction") if use else "source_evidence"
                    check(out["prediction_kind"]==role and out["hops"]==len(sources))
                    results.append([k,op,value,sources,pin])
            check(len(runtime.loaded)==(0 if name=="exact" else 2))
        finally:
            runtime.close()
        check(len(results)==144)
        report[name]=digest(results)
    check(len(set(report.values()))==1)
    return [domain,seed,identity,report["hia"],sum(v["bytes"] for v in manifest["cells"].values())]


def run(folder):
    handles=[]
    fn=load(folder,handles)
    cold=len(sys.argv)>2
    root=Path("records")
    if not cold:
        root.mkdir()
    timer=Counter()
    outputs=[trial(root/f"trial{j}",fn,cold,j,timer) for j in range(48)]
    if cold:
        return dict(outputs=outputs,timing=dict(timer))
    check(len(set(x[2] for x in outputs))==48)
    replay=subprocess.run([sys.executable,"-B",str(Path(__file__).resolve()),str(folder),"cold"],
                          check=True,stdout=subprocess.PIPE,timeout=420)
    other=json.loads(replay.stdout)
    check(outputs==other["outputs"])
    with Path("reg104_clock.json").open("xb") as f:
        f.write(wire(dict(warm=dict(timer),cold=other["timing"])))
    return dict(outputs=outputs,reopened=digest(other["outputs"]),methods=METHODS,operations=OPERATIONS,
                each=len(outputs)*24*len(OPERATIONS))


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(Path(sys.argv[1]).resolve())))
