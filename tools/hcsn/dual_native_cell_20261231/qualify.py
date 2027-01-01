"""One fixed main process and one cold process; exact new image calls and durable evidence."""
import argparse
import json
import os
from pathlib import Path
import shutil
import sqlite3
import time
from unittest.mock import patch
from .common import canonical, decode, fail_save, identity, save, sha, syncdir, write_bytes
from .contract import Catalog, Memory, stopping_raw
from .native import NativePair, tree_manifest
from .owner import CellOwner
from .plan import declaration


def validate_freeze(prepared):
    prepared = Path(prepared).resolve(strict=True)
    frozen = decode((prepared/"FROZEN.json").read_bytes(), 1048576)
    actual = tree_manifest(prepared)
    actual.pop("FROZEN.json")
    if actual != frozen["files"]:
        raise ValueError("complete frozen artifact set changed")
    protocol_raw = (prepared/"PROTOCOL.json").read_bytes()
    if identity(protocol_raw) != frozen["protocol"]:
        raise ValueError("frozen protocol differs")
    protocol = decode(protocol_raw, 1048576)
    runtime = protocol["runtime_manifest"]
    if (sha(canonical(runtime)) != protocol["runtime"]
            or canonical(protocol["plan"]) != canonical(declaration())
            or runtime["plan"] != protocol["plan"]):
        raise ValueError("runtime or fixed plan binding differs")
    code = Path(__file__).resolve().parents[3]
    if code != prepared/"source" or tree_manifest(code) != runtime["sources"]:
        raise ValueError("qualification is not running the complete frozen source tree")
    return prepared, protocol


def serial_view(row):
    return {k:(v.hex() if k=="state" else v) for k,v in row.items()}


def save_anchor(owner, cell, path):
    raw = owner.checkpoint(cell)
    write_bytes(path, raw)
    return raw


def service_counts(directory, runtime):
    output = {}
    for role in ("memory","stopping"):
        db=sqlite3.connect("file:"+str(Path(directory)/role/"state.sqlite3")+"?mode=ro&immutable=1",uri=True)
        db.row_factory=sqlite3.Row
        if db.execute("PRAGMA integrity_check").fetchone()[0]!="ok":
            raise ValueError("service journal integrity failed")
        owners=[dict(r) for r in db.execute("SELECT * FROM hia_owned_lease_owners_v1")]
        selected=[r for r in owners if r["owner"].startswith("dual-cell-v1/"+runtime[:16]+"/")]
        calls=[dict(r) for r in db.execute("SELECT * FROM hia_owned_lease_calls_v1")]
        fresh=[r for r in calls if r["owner"].startswith("dual-cell-v1/"+runtime[:16]+"/")]
        if any(r["state"]!="closed" for r in selected) or any(r["state"]!="complete" for r in fresh):
            raise ValueError("new numerical owner/call unresolved")
        output[role]=dict(all_owned_calls=len(calls),new_owned_calls=len(fresh),
            selected_owner_names=[r["owner"] for r in selected],new_keys=[r["request_id"] for r in fresh])
        db.close()
    return output


def rejected_before_native(owner, pair, root, catalog):
    checks=[]
    original=pair.sequence
    for name, call in [
        ("terminal-observation",lambda:owner.execute(owner.checkpoint("A"),"reject-terminal","observe",
            dict(source="fixed-reject-terminal",clock=catalog.gene.clock,tick=3,value=-1))),
        ("completed-request-replay",lambda:owner.execute(owner.checkpoint("P"),"e2-P","observe",
            dict(source="fixed-reject-replay",clock=catalog.gene.clock,tick=3,value=1))),
        ("wrong-clock",lambda:owner.execute(owner.checkpoint("P"),"reject-clock","observe",
            dict(source="fixed-reject-clock",clock="wrong-clock",tick=3,value=1))),
        ("stale-external-anchor",lambda:owner.restore((root/"main/P.final.anchor.json").read_bytes())),
    ]:
        try:
            call()
        except ValueError as error:
            checks.append(dict(name=name,rejected=True,error=str(error)))
        else:
            raise AssertionError("preinvoke rejection unexpectedly admitted: "+name)
    if pair.sequence!=original:
        raise AssertionError("preinvoke check executed a numerical kernel")
    retained=root/"main/BRIDGE_CHECKPOINT.sqlite3"
    original=retained.read_bytes()
    rollback_copy=root/"cold/ROLLBACK_CHECK_COPY.sqlite3"
    write_bytes(rollback_copy,original)
    old=CellOwner(rollback_copy,catalog,owner.runtime)
    try:
        old.view("P")
        try:
            old.restore(owner.checkpoint("P"))
        except ValueError as error:
            checks.append(dict(name="old-full-db-rejected-by-latest-external-anchor",rejected=True,error=str(error)))
        else:
            raise AssertionError("old full database accepted latest external frontier")
    finally:
        old.close()
    if retained.read_bytes()!=original:
        raise AssertionError("retained original main checkpoint changed")
    return checks


def execute(prepared, root, hepta, phase):
    prepared, protocol = validate_freeze(prepared)
    root=Path(root).absolute()
    runtime=protocol["runtime"]
    manifest=protocol["runtime_manifest"]
    plan=protocol["plan"]
    if phase=="main":
        root.mkdir(parents=True,exist_ok=False)
        syncdir(root.parent)
        (root/"services").mkdir()
        for role in ("memory","stopping"):
            shutil.copytree(prepared/"services"/role,root/"services"/role)
    elif phase=="cold":
        main=decode((root/"main/RESULT.json").read_bytes(),131072)
        if main["status"]!="passed" or main["runtime"]!=runtime or main["phase"]!="main":
            raise ValueError("complete original main qualification required")
        if main["protocol"]!=identity((prepared/"PROTOCOL.json").read_bytes()):
            raise ValueError("cold continuation belongs to another frozen protocol")
    else:
        raise ValueError("explicit single main/cold phase required")
    out=root/phase
    out.mkdir(exist_ok=False)
    syncdir(root)
    save(out/"START.json",dict(phase=phase,runtime=runtime,
        protocol=identity((prepared/"PROTOCOL.json").read_bytes()),pid=os.getpid(),
        wall_ns=time.time_ns(),owned_budget=len(plan["schedules"][phase]),
        new_build_native_budget=0,new_core_vm_budget=0,unknown_is_not_retry_permission=True))
    catalog=Catalog((prepared/"inputs/MEMORY_GENE.json").read_bytes(),
        tuple((prepared/"inputs"/n).read_bytes() for n in ("HEAD-1-64.json","HEAD-1-37.json")))
    if catalog.identity!=manifest["genome"]:
        raise ValueError("complete shared genome differs")
    pair=owner=None
    primary=None
    try:
        expected_services=(manifest["retained_services"] if phase=="main" else
                           decode((root/"main/SERVICE_CHECKPOINT.json").read_bytes(),1048576))
        pair=NativePair(hepta,out/"native",{r:root/"services"/r for r in ("memory","stopping")},
            expected_services,manifest["slots"],runtime,phase,plan["schedules"][phase])
        owner=CellOwner(root/"cells.sqlite3",catalog,runtime,pair)
        if phase=="main":
            owner.create("P")
            save_anchor(owner,"P",out/"P.genesis.anchor.json")
        else:
            for cell in ("P","A","B"):
                raw=(root/("main/"+cell+".final.anchor.json")).read_bytes()
                restored=owner.restore(raw)
                save(out/(cell+".RESTORED.json"),serial_view(restored))
                write_bytes(out/(cell+".before.anchor.json"),raw)
        events={item["id"]:item for item in plan["events"]}
        in_cold=False
        completed=[]
        for operation in plan["operations"]:
            kind=operation["kind"]
            if kind=="cold_boundary":
                in_cold=True
                continue
            if in_cold!=(phase=="cold"):
                continue
            request=operation["id"]
            if kind=="observe":
                item=events[request]
                cell=item["cell"]
                event=dict(source="declared-fixture/"+request,clock=catalog.gene.clock,
                           tick=item["tick"],value=item["value"])
                before=owner.checkpoint(cell)
                write_bytes(out/(request+".before.anchor.json"),before)
                after=owner.execute(before,request,"observe",event)
                write_bytes(out/(request+".after.anchor.json"),after)
                save(out/(request+".EVENT.json"),owner.view(cell)["last"])
            elif kind=="division":
                before=owner.checkpoint("P")
                numerical_before=owner.view("P")["state"]
                anchors=owner.divide(before,request,["A","B"])
                for cell,anchor in anchors.items():
                    write_bytes(out/(request+"."+cell+".anchor.json"),anchor)
                    if owner.view(cell)["state"]!=numerical_before:
                        raise AssertionError("division changed numerical state")
                roots={owner.view(cell)["root"] for cell in ("P","A","B")}
                if len(roots)!=3:
                    raise AssertionError("parent and children identities are not independent")
                save(out/(request+".EVENT.json"),owner.view("P")["last"])
            else:
                before=owner.checkpoint("B")
                old=owner.view("B")
                after=owner.execute(before,request,"differentiate",dict(
                    to_expression=catalog.differentiated_expression,
                    objective_parent=catalog.expression(old["expression"])[1]["objective"]))
                write_bytes(out/(request+".before.anchor.json"),before)
                write_bytes(out/(request+".after.anchor.json"),after)
                changed=owner.view("B")
                if changed["state"]!=old["state"] or changed["expression"]==old["expression"]:
                    raise AssertionError("differentiation state preservation or identity separation failed")
                save(out/(request+".EVENT.json"),changed["last"])
            completed.append(request)
        if pair.sequence!=len(plan["schedules"][phase]):
            raise AssertionError("actual new owned call count differs from frozen phase")
        checks=rejected_before_native(owner,pair,root,catalog) if phase=="cold" else []
        expected_indices=dict(P=3,A=5,B=3) if phase=="main" else plan["final_indices"]
        finals={}
        for cell in ("P","A","B"):
            row=owner.view(cell)
            if catalog.state(row["state"])[0]["stopping_state"]!=expected_indices[cell]:
                raise AssertionError("fixed finite lifecycle result differs")
            if row["expression"]!=(catalog.differentiated_expression if cell=="B" else catalog.base_expression):
                raise AssertionError("expression leaked between independent cells")
            save_anchor(owner,cell,out/(cell+".final.anchor.json"))
            finals[cell]=serial_view(row)
        save(out/"FINAL_CELLS.json",finals)
        save(out/"PREINVOKE_CHECKS.json",checks)
        backup=sqlite3.connect(out/"BRIDGE_CHECKPOINT.sqlite3")
        try:
            owner.db.backup(backup)
        finally:
            backup.close()
        owner.close();owner=None
        pair.close()
        if pair.owners or pair.services or not pair.fenced:
            raise AssertionError("numerical resources not closed")
        count=pair.sequence
        pair=None
        services={r:tree_manifest(root/"services"/r) for r in ("memory","stopping")}
        save(out/"SERVICE_CHECKPOINT.json",services)
        counts=service_counts(root/"services",runtime)
        expected_delta=dict(memory=4,stopping=5) if phase=="main" else dict(memory=7,stopping=8)
        for role,summary in counts.items():
            if (summary["new_owned_calls"]!=expected_delta[role]
                    or summary["all_owned_calls"]-manifest["slots"][role]["initial_owned_calls"]!=expected_delta[role]):
                raise AssertionError("retained service journal counts differ from the new owned delta")
        result=dict(status="passed",phase=phase,runtime=runtime,
            protocol=identity((prepared/"PROTOCOL.json").read_bytes()),
            completed_operations=completed,new_phase_owned_calls=count,
            cumulative_owned_calls=sum(x["new_owned_calls"] for x in counts.values()),service_counts=counts,
            new_build_native_calls=0,new_core_vm_calls=0,old_qualification_calls_replayed=0,
            original_Memory_ingest_calls=0,original_stopping_reference_calls=0,
            natural_samples=0,production_adoptions=0,gpu_calls=0,scope=plan["scope"],
            preinvoke_rejections=len(checks),final_states={c:dict(stopping_index=expected_indices[c],
                expression=finals[c]["expression"],own_model_fees=finals[c]["own_model_fees"]) for c in finals},
            pid=os.getpid(),ended_wall_ns=time.time_ns())
        save(out/"RESULT.json",result)
        print(json.dumps(result,sort_keys=True))
    except BaseException as error:
        primary=error
        fail_save(out/"FAILURE.json",error)
        raise
    finally:
        for obj in (owner,pair):
            if obj is not None:
                try:
                    obj.close()
                except BaseException as cleanup:
                    if primary is None:
                        raise
                    primary.add_note("final cleanup also failed: "+repr(cleanup))


def forbidden_reference(*args,**kwargs):
    raise AssertionError("old model/reference execution is outside this new native qualification")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--prepared",required=True);parser.add_argument("--run",required=True)
    parser.add_argument("--hepta",required=True);parser.add_argument("--phase",choices=("main","cold"),required=True)
    args=parser.parse_args()
    with patch.object(Memory,"ingest",forbidden_reference),patch.object(stopping_raw,"reference",forbidden_reference):
        execute(args.prepared,args.run,args.hepta,args.phase)
