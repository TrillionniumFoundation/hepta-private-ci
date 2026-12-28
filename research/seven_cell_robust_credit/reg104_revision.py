"""Read an existing V6 bundle across revisions, failed publication, revocation and restart."""
from dataclasses import replace
from pathlib import Path
import json,os,subprocess,sys
from reg104_core import EventStore,StaleSource,NativeRuntime,publish,Cell
from reg104_run import DOMAINS,paths,request
from reg102_read import load
from lineage_source import check,wire
from v6.study_data import create_sources,expected
from v6.contracts import OPERATIONS

SEED=20531


def rejected(row,reason="stale"):
    check(row["status"]==reason and row["value"] is None and row["prediction_kind"]=="none")
    check(not row["source_ids"] and not row["cell_digests"])


def interrupted(root,fn):
    source,artifacts=paths(root)
    scope=json.loads((root/"scope.json").read_bytes())
    try:
        publish(source,artifacts,scope,SEED,1,fn,fail=True)
    except RuntimeError as exc:
        check(str(exc)=="injected exit boundary before publication")
        os._exit(73)
    raise ValueError("failed interruption")


def verify_generation(runtime,truth,generation,identity,key,revoked):
    count=0
    abstain=0
    for name,rec in sorted(truth["entities"].items()):
        for op in OPERATIONS:
            response=runtime.read(request(rec),op,expected_digest=identity)
            if revoked and name==key and op in ("semantic","apply"):
                rejected(response)
                abstain+=1
            else:
                answer,sources=expected(rec,op)
                check(response["status"]=="ok" and response["value"]==answer)
                check(response["snapshot_digest"]==identity and response["generation"]==generation)
                check(list(response["source_ids"])==sources)
                count+=1
    check(len(runtime.loaded)==2 and count+abstain==144)
    return [count,abstain]


def reopen(root,fn):
    truth,key,old,corrected,live,source_ids=json.loads((root/"expected.json").read_bytes())
    reader=NativeRuntime(*paths(root),fn)
    try:
        manifest,pin=reader.load(live)
        check(pin==live and manifest["predecessor"]==corrected and manifest["generation"]==3)
        check(len(manifest["supports"]["semantic"])==23 and key not in manifest["supports"]["semantic"])
        for ref in manifest["cells"].values():
            c=Cell.from_bytes(reader.artifacts.get(ref))
            check(set(c.lineage_sources).isdisjoint(source_ids))
            check(c.training_receipt["parent_parameters"] is None)
        for stale in (old,corrected):
            rejected(reader.read(request(truth["entities"][key]),"semantic",expected_digest=stale))
            check(not reader.loaded)
        return verify_generation(reader,truth,3,live,key,True)
    finally:
        reader.close()


def exercise(root,folder,domain,fn):
    source,artifacts=paths(root)
    truth=create_sources(source,seed=SEED,domain=domain,count=24)
    key=sorted(truth["entities"])[0]
    rec=truth["entities"][key]
    req=request(rec)
    scope=truth["scope"]
    with (root/"scope.json").open("xb") as f:
        f.write(wire(scope))
    old=publish(source,artifacts,scope,SEED,0,fn)
    runtime=NativeRuntime(source,artifacts,fn)
    try:
        stages=[verify_generation(runtime,truth,1,old,key,False)]
        rejected(runtime.read(replace(req,scope="other"),"semantic"))
        rejected(runtime.read(replace(req,entity="unwritten"),"semantic"))
        rejected(runtime.read(replace(req,max_hops=2),"apply"),"budget_exceeded")
        rejected(runtime.read(replace(req,max_cells=2),"apply"),"budget_exceeded")
        prior=rec["sources"]["semantic"]
        replacement=dict(factor=101,label="corrected")
        writer=EventStore(source)
        try:
            change=writer.append(scope=scope,entity=key,kind="semantic",effective_at=20240101,
                                 value=replacement,origin_id="correction",predecessor=prior)
            check(writer.cut==121)
        finally:
            writer.close()
        rejected(runtime.read(req,"semantic",expected_digest=old))
        check(not runtime.loaded)
        command=[sys.executable,"-B",str(Path(__file__).resolve()),str(folder)]
        injected=subprocess.run([*command,"interrupt",str(root)],timeout=75)
        check(injected.returncode==73 and runtime.artifacts.active()==(1,old))
        rejected(runtime.read(req,"semantic"))
        corrected=publish(source,artifacts,scope,SEED,1,fn)
        check(runtime.artifacts.active()==(2,corrected))
        rejected(runtime.read(req,"semantic",expected_digest=old))
        rec["semantic"]=replacement
        rec["sources"]["semantic"]=change
        stages.append(verify_generation(runtime,truth,2,corrected,key,False))
        manifest,_=runtime.artifacts.manifest(corrected)
        try:
            runtime.artifacts.publish(manifest,expected_generation=1)
        except StaleSource:
            check(runtime.artifacts.active()==(2,corrected))
        else:
            raise ValueError("outdated writer accepted")
        writer=EventStore(source)
        try:
            check(writer.revoke(change,"withdraw revision")==122)
            check(writer.revoke(change,"repeat withdrawal")==122)
            check(key not in [r["entity"] for r in writer.rows(scope,"semantic")])
        finally:
            writer.close()
        rejected(runtime.read(req,"apply",expected_digest=corrected))
        check(not runtime.loaded)
        live=publish(source,artifacts,scope,SEED,2,fn)
        check(runtime.artifacts.active()==(3,live))
        check(len(set([old,corrected,live]))==3)
        stages.append(verify_generation(runtime,truth,3,live,key,True))
        data=[truth,key,old,corrected,live,[prior,change]]
        with (root/"expected.json").open("xb") as f:
            f.write(wire(data))
    finally:
        runtime.close()
    result=subprocess.run([*command,"cold",str(root)],timeout=75,check=True,stdout=subprocess.PIPE)
    check(json.loads(result.stdout)==stages[-1])
    return dict(domain=domain,versions=[old,corrected,live],stages=stages,cold=stages[-1],
                source_ids=[prior,change],interrupted=injected.returncode,final_cut=122)


def main(folder):
    handles=[]
    fn=load(folder,handles)
    if len(sys.argv)==4:
        if sys.argv[2]=="interrupt":
            interrupted(Path(sys.argv[3]),fn)
        check(sys.argv[2]=="cold")
        return reopen(Path(sys.argv[3]),fn)
    return [exercise(Path(domain),folder,domain,fn) for domain in DOMAINS]


if __name__=="__main__":
    sys.stdout.buffer.write(wire(main(Path(sys.argv[1]).resolve())))
