"""Verify every segment and assemble the immutable original candidate class."""
import json
from pathlib import Path
import shutil
from candidates import candidate_order,load_model
from recording import write_json,identity,canonical
from settings import PROFILE,REFERENCE_MANIFEST,MAX_UPDATES
from continuation_identity import verify_phase
from continuation_state import restore_checkpoint

def assemble(store,anchor,reference,binding,qualification,segments):
    if not segments or len(segments)>8:
        raise ValueError("One to eight consecutive complete segments are required")
    previous=None
    snapshots=[]
    wall=0.
    for index,item in enumerate(segments,1):
        root=Path(item["path"]);sha=item["sha256"]
        verify_phase(root,sha)
        receipt=json.loads((root/"PHASE_RECEIPT.json").read_bytes())
        seal=json.loads((root/"SEGMENT_SEAL.json").read_bytes())
        state,_=restore_checkpoint(root,binding,anchor,reference)
        if (receipt["status"]!="passed" or receipt["mode"]!="segment" or receipt["binding"]!=binding
                or seal["binding"]!=binding or seal["segment_index"]!=index
                or state["segment_index"]!=index or state["qualification"]!=qualification
                or state["maximum_iterations"]!=MAX_UPDATES or state["iterations_per_segment"]!=4
                or state["split"]["seed"]!=20261225031 or state["split"]["count"]!=16
                or state["split"]["split"]!="fit"):
            raise ValueError("Segment role, source, environment or fit identity differs")
        prior=None if index==1 else segments[index-2]["sha256"]
        if (seal["previous_phase_manifest_sha256"]!=prior
                or state["previous_phase_manifest_sha256"]!=prior
                or seal["checkpoint"]["json"]!=identity(root/"CONTINUATION_STATE.json")
                or seal["checkpoint"]["arrays"]!=identity(root/"CONTINUATION_ARRAYS.npz")):
            raise ValueError("A checkpoint or predecessor binding changed")
        if index<len(segments) and (seal["status"]!="segment_completed" or state["optimizer_status"]!="pending"):
            raise ValueError("A completed optimizer cannot be resumed")
        if state["iterations"]>4*index or state["iterations"]<=4*(index-1):
            raise ValueError("A segment skipped or repeated iterations")
        if previous is not None:
            if (previous["iterations"]!=4*(index-1)
                    or canonical(state["history"][:previous["iterations"]])!=canonical(previous["history"])
                    or canonical(state["operations"][:previous["assessment_sequence"]])!=canonical(previous["operations"])
                    or state["base_metrics"]!=previous["base_metrics"] or state["base_paths"]!=previous["base_paths"]
                    or state["split"]!=previous["split"]):
                raise ValueError("Completed history, calls or baseline changed")
            for name,row in previous["records"].items():
                if state["records"].get(name)!=row or state["record_owners"].get(name)!=previous["record_owners"][name]:
                    raise ValueError("An earlier candidate was replaced")
        wall+=receipt["wall_seconds"]
        snapshots.append({"segment_index":index,"phase_manifest_sha256":sha,
                          "checkpoint":seal["checkpoint"],"receipt":identity(root/"PHASE_RECEIPT.json"),
                          "completed_iterations":state["iterations"],"assessment_sequence":state["assessment_sequence"]})
        previous=state
    final=previous
    if seal["status"]!="completed" or final["optimizer_status"]=="pending":
        raise ValueError("An incomplete fit cannot be sealed")
    if final["optimizer_status"]=="completed" and final["iterations"]!=MAX_UPDATES:
        raise ValueError("Completed must mean all 32 original iterations")
    for name,row in final["records"].items():
        owner=final["record_owners"][name]
        if not isinstance(owner,int) or not 1<=owner<=len(segments):
            raise ValueError("Invalid candidate owner")
        source=Path(segments[owner-1]["path"])
        load_model(source,row,anchor)
        destination=store.root/row["directory"]
        destination.mkdir(parents=True,exist_ok=False)
        for filename in ("model.npz","checkpoint.json"):
            shutil.copyfile(source/row["directory"]/filename,destination/filename)
    first=Path(segments[0]["path"])
    for name in ("fit_observed.npy","split.json"):
        shutil.copyfile(first/name,store.root/name)
    shutil.copytree(first/"emit3",store.root/"emit3")
    candidates,missing=candidate_order(final["records"])
    result={"schema":"hepta.frozen-emit.segmented-train-seal.v1","status":"sealed",
            "optimizer_status":final["optimizer_status"],"profile":PROFILE,
            "reference_manifest":REFERENCE_MANIFEST,"binding":binding,
            "anchor_parameter_id":anchor.parameter_id,"qualification":qualification,
            "split":final["split"],"accepted_updates":final["updates"],
            "completed_iterations":final["iterations"],"history":final["history"],
            "candidates":candidates,"missing_candidates":missing,
            "fit_emit3":json.loads((first/"emit3/metrics.json").read_bytes()),
            "fit_anchor":final["base_metrics"],"fit_final":final["current_metrics"],
            "selection_contexts_generated":False,"evaluation_contexts_generated":False,
            "full_tree_work_is_not_online_path_charge":True,
            "actual_distinct_full_tree_assessments":final["assessment_sequence"],
            "operation_record_scope":"original global call order; no constructor/anchor replay on resume",
            "segment_originals":snapshots,"sum_segment_phase_wall_seconds":wall,
            "all_original_segment_files_verified":True}
    write_json(store.root/"OPERATION_RECORDS.json",final["operations"])
    write_json(store.root/"SEGMENT_INPUTS.json",snapshots)
    write_json(store.root/"TRAINING_SEAL.json",result)
    return result
