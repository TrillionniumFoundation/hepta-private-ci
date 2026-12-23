"""Saved provenance and full byte closure, before any saved array decoding."""
import json
from pathlib import Path
from eval_evidence import actual_job,closed_tree,identity,need,read_pinned
from local_io import COMPONENT_SHA

OLD_PUBLICATION="1bd6cd40ac4b806d381322673e2866a484a55ec1"
QUAL_PUBLICATION="bbdfc9f7ef086c02c5c8c3ac2a090397e0539082"
SEEDS=(7103,8207,9301)
EDITS={7103:-10,8207:-8,9301:-8}


def qualified(bindings,source_files):
    pins=bindings["qualification"]
    qf=read_pinned(pins["freeze"]);qr=read_pinned(pins["result"])
    receipt=read_pinned(pins["actual"])
    component=source_files["references/positive_midpoint.py"]
    need(component["sha256"]==COMPONENT_SHA
         and component==qf["files"]["references/positive_midpoint.py"],"qualified_component")
    need(qr["passed"] is True and qr["failures"]==[]
         and (qr["cases"],qr["checks"],qr["records"])==(315,4548,4863)
         and qr["plan"]==qf["plan"] and qr["actual_work"]==qr["plan"]["work"]
         and qr["identity_before"]==qr["identity_after"]
         and qr["identity_before"]["files"]["references/positive_midpoint.py"]==component,
         "saved_component_qualification")
    need(receipt["source_publication"]==QUAL_PUBLICATION
         and receipt["schema"]=="hepta.positive-support-midpoint.actual-exit.v1"
         and receipt["state"]=="succeeded" and receipt["exit_code"]==0
         and receipt["timed_out"] is False and receipt["job_id"]=="1a2a2b3d9ae-d253-12aca"
         and all(receipt[k] is True for k in ("output_complete","output_durable","terminal_publication_confirmed"))
         and receipt["stdout"]["eof"] is True and receipt["stdout"]["bytes"]==64
         and receipt["stderr"]=={"bytes":0,"eof":True},"component_actual_exit")
    need(json.loads(receipt["stdout"]["text"])=={"passed":True,"cases":315,"checks":4548,"records":4863},
         "component_actual_complete_stdout")
    return {"freeze":pins["freeze"],"result":pins["result"],"actual":pins["actual"]}


def upstream(bindings,source_files,ledger):
    with ledger.phase("upstream_receipts_and_full_hash_before"):
        index=read_pinned(bindings["original_score_request"])
        need(index["schema"]=="hepta.stateflag.mnist-request.v1" and index["mode"]=="score"
             and index["publication"]==OLD_PUBLICATION,"original_score_index")
        eroot,droot=Path(bindings["export_root"]),Path(bindings["data_root"])
        need(index["export"]["root"]==str(eroot) and index["data"]["root"]==str(droot)
             and index["export"]["manifest"]==bindings["export_manifest"]
             and index["data"]["manifest"]==bindings["data_manifest"],"fixed_roots_manifests")
        actual=actual_job(index["export"]["actual"])
        data_actual=actual_job(index["data"]["actual"])
        files=closed_tree(eroot,bindings["export_manifest"])
        data_files=closed_tree(droot,bindings["data_manifest"])
        need(set(data_files)=={"MANIFEST.json","RESULT.json","inputs.npz","targets.npz"},"same_prepared_data")
        req=json.loads((eroot/"REQUEST.json").read_bytes())
        result=json.loads((eroot/"RUN_RESULT.json").read_bytes())
        before=json.loads((eroot/"BEFORE.json").read_bytes());after=json.loads((eroot/"AFTER.json").read_bytes())
        need(req["publication"]==OLD_PUBLICATION and req["mode"]=="export" and req["output"]==str(eroot)
             and req["data"]==index["data"],"same_original_export_request")
        need(result["complete"] is True and result["mode"]=="export" and result["before_after_equal"] is True
             and result["io_errors"]==result["errors"]==[] and before==after==result["before"]==result["after"],
             "actual_export_closed")
        hrequest=read_pinned(index["export"]["actual"]["request"]);argv=hrequest["args"]
        need(argv.count("--request-sha256")==1 and argv[argv.index("--request-sha256")+1]==result["request_sha256"]
             and result["request_identity"]["sha256"]==result["request_sha256"],"original_actual_request_binding")
        need(result["science"]["complete"] is True and result["science"]["target_arrays_read"] is False
             and result["science"]["count"]==10000 and result["science"]["seeds"]==list(SEEDS),"full_export_scope")
        need(before["source"]["publication"]==OLD_PUBLICATION
             and source_files["references/score_math.py"]==before["source"]["files"]["score_math.py"]
             and source_files["references/eval_evidence.py"]==before["source"]["files"]["eval_evidence.py"],
             "exact_original_readout_reference")
        need(before["data"]["files"]==data_files and before["data"]["actual"]==data_actual,"original_same_targets")
        expected={"MANIFEST.json","REQUEST.json","BEFORE.json","AFTER.json","EVENTS.jsonl","RUN_RESULT.json"}
        seeds,evidence={},{}
        for seed in SEEDS:
            s=str(seed);saved=json.loads((eroot/s/"RESULT.json").read_bytes())
            rows=json.loads((eroot/s/"BATCH_EVIDENCE.json").read_bytes())
            need(saved["seed"]==seed and saved["complete"] is True and saved["before_after_equal"] is True
                 and saved["identity_before"]==saved["identity_after"] and saved["optimizer_updates"]==0
                 and saved["completed_batches"]==len(saved["batch_files"])==len(rows)==313,
                 "seed_export_complete")
            need(saved["source_checkpoint"]["seed"]==seed and saved["source_checkpoint"]["step"]==600
                 and [(a["arm"],a["c"]) for a in saved["actors"]]==[("baseline",0),("edited",EDITS[seed])],
                 "fixed_checkpoint_and_edit")
            need(saved["actors"][0]["permitted_actor_elements"]==[]
                 and saved["actors"][1]["permitted_actor_elements"]==["alpha[90,2]","beta[2]"],"two_element_edit")
            expected|={s+"/"+n for n in ("RESULT.json","BATCH_EVIDENCE.json","WORK.json","baseline_actor.npz","edited_actor.npz")}
            for start,batch,row in zip(range(0,10000,32),saved["batch_files"],rows):
                name=s+"/BATCH_"+str(start).zfill(5)+".npz"
                need(batch["start"]==row["start"]==start and batch["stop"]==row["stop"]==min(start+32,10000)
                     and name==s+"/"+batch["path"] and files[name]=={k:batch[k] for k in ("bytes","sha256")},
                     "all_939_batch_members")
                need([r["arm"] for r in row["evidence"]]==["baseline","edited"]
                     and [r["c"] for r in row["evidence"]]==[0,EDITS[seed]]
                     and all(type(r["q_valid"]) is bool and bool(r["q_failures"])==(not r["q_valid"])
                             for r in row["evidence"]),"old_q_missing_preserved")
                expected.add(name)
            seeds[s],evidence[s]=saved,rows
        need(set(files)==expected and len(files)==960,"complete_original_960_file_export")
        q=qualified(bindings,source_files)
        ledger.count("before_export_inventory_files",len(files))
        ledger.count("before_export_hash_payload_bytes",sum(p["bytes"] for p in files.values()))
    return dict(export_files=files,data_files=data_files,seeds=seeds,evidence=evidence,
                export_actual=actual,data_actual=data_actual,qualification=q,index=index)


def after(bindings,closure,source_files,ledger):
    with ledger.phase("upstream_full_hash_after"):
        need(closed_tree(Path(bindings["export_root"]),bindings["export_manifest"])==closure["export_files"],
             "all_export_bytes_unchanged")
        need(closed_tree(Path(bindings["data_root"]),bindings["data_manifest"])==closure["data_files"],
             "all_target_bytes_unchanged")
        need(read_pinned(bindings["original_score_request"])==closure["index"],"original_request_unchanged")
        need(actual_job(closure["index"]["export"]["actual"])==closure["export_actual"]
             and actual_job(closure["index"]["data"]["actual"])==closure["data_actual"],"saved_actuals_unchanged")
        need(qualified(bindings,source_files)==closure["qualification"],"qualified_source_evidence_unchanged")
        ledger.count("after_export_inventory_files",len(closure["export_files"]))
        ledger.count("after_export_hash_payload_bytes",sum(p["bytes"] for p in closure["export_files"].values()))
    return True
