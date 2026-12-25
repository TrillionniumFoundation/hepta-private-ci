"""One explicit admitted phase; no autonomous retries or split reselection."""
import json
import os
from pathlib import Path
import sys
import time
import traceback
from feasible_identity import preflight,load,admit_source,identity
from feasible_config import PARENT_MANIFEST,CONTINUATION_MANIFEST

def write(path,value):
    Path(path).write_text(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n")

def complete_manifest(root):
    root=Path(root)
    rows={str(p.relative_to(root)):identity(p) for p in sorted(root.rglob("*"))
          if p.is_file() and p!=root/"FILE_MANIFEST.json"}
    write(root/"FILE_MANIFEST.json",{"files":rows})
    return identity(root/"FILE_MANIFEST.json")

def main(plan):
    old,parent,reuse=preflight(plan)
    if any(os.environ.get(k)!="1" for k in
           ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS","PYTHONDONTWRITEBYTECODE")):
        raise ValueError("Exact one-thread/no-bytecode flags are required")
    from feasible_resources import admission
    resource=admission(plan["mode"],plan.get("qualification"))
    if not resource.get("admitted",True):
        root=Path(plan["output"]);root.mkdir(parents=True,exist_ok=False)
        write(root/"RESOURCE_ADMISSION.json",resource)
        write(root/"PHASE_RECEIPT.json",{"status":"resource_admission_failed","mode":plan["mode"],
            "source_commit":plan["source_commit"],"scientific_model_calls":0,"resource":resource})
        complete_manifest(root)
        raise SystemExit(1)
    reference,anchor,bound=load(plan,old)
    from feasible_recording import FeasibleStore
    from frozen_reference import unchanged
    store=FeasibleStore(plan["output"]);started=time.perf_counter()
    receipt={"schema":"hepta.external-feasibility.phase.v1","status":"running",
             "mode":plan["mode"],"binding":bound,"resource_admission":resource}
    store.journal("before_phase",mode=plan["mode"],binding=bound)
    try:
        if plan["mode"]=="qualification_continuation":
            from qualification_continuation import run
            result=run(store,anchor,reference,bound,parent,plan["qualification_input"],
                       plan["first_failed_phase"],reuse)
        else:
            if "qualification" not in plan:raise ValueError("The exact new first qualification is required")
            qr=Path(plan["qualification"])
            qreceipt=json.loads((qr/"PHASE_RECEIPT.json").read_bytes())
            qresult=json.loads((qr/"QUALIFICATION.json").read_bytes())
            if (qreceipt["status"]!="passed" or qreceipt["mode"]!="qualification_continuation"
                    or qreceipt["binding"]!=bound or qresult["status"]!="passed" or qresult["binding"]!=bound):
                raise ValueError("The new first qualification belongs to another source or environment")
            qualified={"parent":parent,"external_phase_manifest_sha256":plan["qualification_sha256"],
                       "qualification":identity(qr/"QUALIFICATION.json")}
            if plan["mode"]=="segment":
                if plan["segment_index"]>1:
                    if "previous" not in plan:raise ValueError("Complete previous segment is required")
                    prior=json.loads((Path(plan["previous"])/"PHASE_RECEIPT.json").read_bytes())
                    seal=json.loads((Path(plan["previous"])/"SEGMENT_SEAL.json").read_bytes())
                    if (prior["status"]!="passed" or prior["mode"]!="segment"
                            or prior["binding"]!=bound or seal["status"]!="segment_completed"):
                        raise ValueError("A failed or terminal predecessor cannot resume")
                from feasible_training import run
                result=run(store,anchor,reference,bound,qualified,plan["segment_index"],plan["fit_file"],
                           plan.get("previous"),plan.get("previous_sha256"))
            elif plan["mode"]=="assemble":
                from feasible_assembly import assemble
                result=assemble(store,anchor,reference,bound,qualified,plan["segments"])
            elif plan["mode"]=="selection":
                from feasible_selection import select
                result=select(store,anchor,reference,bound,plan["training"],plan["training_sha256"])
            elif plan["mode"]=="evaluation":
                from feasible_selection import evaluate
                result=evaluate(store,anchor,reference,bound,plan["training"],plan["training_sha256"],
                                plan["selection"],plan["selection_sha256"])
            else:raise ValueError("Unknown explicit phase")
        admit_source(Path(__file__).resolve().parent,plan["source_manifest_sha256"])
        admit_source(plan["parent_source"],PARENT_MANIFEST)
        admit_source(plan["continuation_source"],CONTINUATION_MANIFEST)
        unchanged(reference);anchor.check();old.check_environment()
        if reuse is not None:
            from qualification_reuse import admit
            checked=admit(plan["first_failed_phase"],plan["first_failed_source"],
                          Path(__file__).resolve().parent,plan["source_manifest_sha256"],old)
            if checked!=reuse:raise ValueError("Original qualification evidence changed during execution")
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

