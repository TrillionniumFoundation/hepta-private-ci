"""One explicit phase after complete source, environment and input admission."""
import json
import os
from pathlib import Path
import re
import sys
import time
import traceback
from continuation_identity import (admit_source,verify_phase,parent_qualification,load_originals,
    check_environment,binding,PARENT_MANIFEST)

def write(path,value):
    Path(path).write_text(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n")

def complete_manifest(root):
    from continuation_identity import identity
    root=Path(root)
    rows={str(p.relative_to(root)):identity(p) for p in sorted(root.rglob("*"))
          if p.is_file() and p!=root/"FILE_MANIFEST.json"}
    write(root/"FILE_MANIFEST.json",{"files":rows})
    return identity(root/"FILE_MANIFEST.json")

def preflight(plan):
    if plan["mode"] not in ("qualification","segment","assemble","selection","evaluation"):
        raise ValueError("Unknown explicit phase")
    admit_source(Path(__file__).resolve().parent,plan["source_manifest_sha256"])
    admit_source(plan["parent_source"],PARENT_MANIFEST)
    check_environment()
    if not re.fullmatch("[0-9a-f]{40}",plan["source_commit"]):
        raise ValueError("The complete source publication pin is required")
    if any(os.environ.get(k)!="1" for k in
           ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS","PYTHONDONTWRITEBYTECODE")):
        raise ValueError("The five original one-valued execution flags are required")
    parent=parent_qualification(plan["parent_qualification"])
    for name in ("qualification","previous","training","selection"):
        if name in plan:verify_phase(plan[name],plan[name+"_sha256"])
    for item in plan.get("segments",[]):verify_phase(item["path"],item["sha256"])
    if plan["mode"]=="segment" and (type(plan.get("segment_index")) is not int or not 1<=plan["segment_index"]<=8):
        raise ValueError("Segment index must be an integer in 1..8")
    return parent

def main(plan):
    parent=preflight(plan)
    from continuation_resources import admission
    resource=admission(plan["mode"],plan["parent_qualification"])
    reference,anchor=load_originals(plan["parent_source"],plan["reference"],plan["anchor"])
    from recording import Store
    from continuation_identity import identity
    from frozen_reference import unchanged
    bound=binding(plan["source_manifest_sha256"],plan["source_commit"],anchor)
    store=Store(plan["output"])
    started=time.perf_counter()
    receipt={"schema":"hepta.frozen-emit.continuation-phase.v1","status":"running",
             "mode":plan["mode"],"binding":bound,"resource_admission":resource}
    store.journal("before_phase",mode=plan["mode"],binding=bound)
    try:
        if plan["mode"]=="qualification":
            from continuation_qualification import run
            result=run(store,anchor,reference,bound,parent,plan["parent_qualification"])
        else:
            if "qualification" not in plan:
                raise ValueError("The new first continuation qualification is required")
            qr=Path(plan["qualification"])
            qreceipt=json.loads((qr/"PHASE_RECEIPT.json").read_bytes())
            qresult=json.loads((qr/"QUALIFICATION.json").read_bytes())
            if (qreceipt["status"]!="passed" or qreceipt["mode"]!="qualification"
                    or qreceipt["binding"]!=bound or qresult["status"]!="passed" or qresult["binding"]!=bound):
                raise ValueError("Continuation qualification belongs to another execution")
            qualified={"parent":parent,"continuation_phase_manifest_sha256":plan["qualification_sha256"],
                       "qualification":identity(qr/"QUALIFICATION.json")}
            if plan["mode"]=="segment":
                if plan["segment_index"]>1:
                    if "previous" not in plan:raise ValueError("Previous complete segment is required")
                    previous=json.loads((Path(plan["previous"])/"PHASE_RECEIPT.json").read_bytes())
                    seal=json.loads((Path(plan["previous"])/"SEGMENT_SEAL.json").read_bytes())
                    if (previous["status"]!="passed" or previous["mode"]!="segment"
                            or previous["binding"]!=bound or seal["status"]!="segment_completed"):
                        raise ValueError("A failed, fixture or completed phase cannot be resumed")
                from continuation_training import run
                result=run(store,anchor,reference,bound,qualified,plan["segment_index"],
                           plan.get("previous"),plan.get("previous_sha256"))
            elif plan["mode"]=="assemble":
                from continuation_assembly import assemble
                result=assemble(store,anchor,reference,bound,qualified,plan["segments"])
            elif plan["mode"]=="selection":
                from continuation_selection import select
                result=select(store,anchor,reference,bound,plan["training"],plan["training_sha256"])
            elif plan["mode"]=="evaluation":
                from continuation_selection import evaluate
                result=evaluate(store,anchor,reference,bound,plan["training"],plan["training_sha256"],
                                plan["selection"],plan["selection_sha256"])
            else:raise ValueError("Unknown explicit phase")
        admit_source(Path(__file__).resolve().parent,plan["source_manifest_sha256"])
        admit_source(plan["parent_source"],PARENT_MANIFEST)
        unchanged(reference);anchor.check();check_environment()
        receipt.update(status="passed",result_status=result["status"])
    except Exception as error:
        receipt.update(status="failed",error=repr(error),traceback=traceback.format_exc())
        store.failure("phase_failure",error)
    finally:
        receipt["wall_seconds"]=time.perf_counter()-started
        write(store.root/"PHASE_RECEIPT.json",receipt)
        manifest=complete_manifest(store.root)
    print(json.dumps({"status":receipt["status"],"phase_manifest":manifest,
                      "wall_seconds":receipt["wall_seconds"]}))
    if receipt["status"]!="passed":raise SystemExit(1)

if __name__=="__main__":
    if len(sys.argv)!=2:raise SystemExit("One immutable staged plan JSON is required")
    main(json.loads(Path(sys.argv[1]).read_bytes()))
