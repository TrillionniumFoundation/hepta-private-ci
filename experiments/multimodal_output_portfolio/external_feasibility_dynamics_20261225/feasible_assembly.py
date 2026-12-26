"""Verify all paid segments before exposing the fixed candidate union."""
import json
from pathlib import Path
import shutil
from recording import write_json,identity,canonical
from continuation_identity import verify_phase
from feasible_state import restore
from feasible_candidates import candidate_order,load_model
from feasible_config import PROFILE,MAX_SEGMENTS,ITERATIONS_PER_SEGMENT,FIT_WORDS_SHA256

def assemble(store,anchor,reference,binding,qualification,segments):
    if not segments or len(segments)>MAX_SEGMENTS:
        raise ValueError("One to sixteen consecutive complete segments are required")
    previous=None;snapshots=[];wall=0.
    for index,item in enumerate(segments,1):
        root=Path(item["path"]);sha=item["sha256"]
        verify_phase(root,sha)
        receipt=json.loads((root/"PHASE_RECEIPT.json").read_bytes())
        seal=json.loads((root/"SEGMENT_SEAL.json").read_bytes())
        state,_=restore(root,binding,anchor,reference)
        if (receipt["status"]!="passed" or receipt["mode"]!="segment" or receipt["binding"]!=binding
                or seal["binding"]!=binding or seal["segment_index"]!=index
                or state["segment_index"]!=index or state["qualification"]!=qualification
                or state["iterations_per_segment"]!=ITERATIONS_PER_SEGMENT
                or state["split"]["seed"]!=20261225031 or state["split"]["count"]!=16
                or state["split"]["split"]!="fit" or state["split"]["input_f64_sha256"]!=FIT_WORDS_SHA256):
            raise ValueError("Segment role, source, environment or exact fit words differ")
        prior=None if index==1 else segments[index-2]["sha256"]
        if (seal["previous_phase_manifest_sha256"]!=prior
                or state["previous_phase_manifest_sha256"]!=prior
                or seal["checkpoint"]["json"]!=identity(root/"CONTINUATION_STATE.json")
                or seal["checkpoint"]["arrays"]!=identity(root/"CONTINUATION_ARRAYS.npz")):
            raise ValueError("A checkpoint or predecessor binding changed")
        for key in ("optimizer_status","learning_phase","restoration_iterations",
                    "ndu_iterations","termination_reason","feasibility_entry"):
            if seal[key]!=state[key]:
                raise ValueError("The segment seal and full method state disagree")
        if index<len(segments) and (seal["status"]!="segment_completed" or state["optimizer_status"]!="pending"):
            raise ValueError("A terminal optimizer cannot be resumed")
        if not 4*(index-1)<state["iterations"]<=4*index:
            raise ValueError("A segment repeated or skipped completed iterations")
        if previous is not None:
            if (previous["iterations"]!=4*(index-1)
                    or canonical(state["history"][:previous["iterations"]])!=canonical(previous["history"])
                    or canonical(state["operations"][:previous["assessment_sequence"]])!=canonical(previous["operations"])
                    or state["base_metrics"]!=previous["base_metrics"]
                    or state["base_paths"]!=previous["base_paths"] or state["split"]!=previous["split"]
                    or state["baseline_ce"]!=previous["baseline_ce"] or state["threshold"]!=previous["threshold"]
                    or (previous["feasibility_entry"] is not None
                        and state["feasibility_entry"]!=previous["feasibility_entry"])):
                raise ValueError("A paid prefix, anchor or feasible entry changed")
            for name,row in previous["records"].items():
                if state["records"].get(name)!=row or state["record_owners"].get(name)!=previous["record_owners"][name]:
                    raise ValueError("An earlier candidate was replaced")
        wall+=receipt["wall_seconds"]
        snapshots.append({"segment_index":index,"phase_manifest_sha256":sha,"checkpoint":seal["checkpoint"],
            "receipt":identity(root/"PHASE_RECEIPT.json"),"completed_iterations":state["iterations"],
            "assessment_sequence":state["assessment_sequence"]})
        previous=state
    final=previous
    if seal["status"]!="completed" or final["optimizer_status"]=="pending":
        raise ValueError("An incomplete fit cannot expose later split generation")
    copied=set()
    for name,row in final["records"].items():
        owner=final["record_owners"][name]
        if type(owner) is not int or not 1<=owner<=len(segments):
            raise ValueError("Invalid candidate owner")
        source=Path(segments[owner-1]["path"])
        load_model(source,row,anchor)
        if row["directory"] in copied:
            continue
        copied.add(row["directory"])
        destination=store.root/row["directory"];destination.mkdir(parents=True,exist_ok=False)
        files=["model.npz","checkpoint.json"]
        if "learning_method" in row:
            files.append("learning_checkpoint.json")
            if json.loads((source/row["directory"]/files[-1]).read_bytes())!=row["learning_method"]:
                raise ValueError("A learning-checkpoint identity changed")
        for filename in files:
            shutil.copyfile(source/row["directory"]/filename,destination/filename)
    first=Path(segments[0]["path"])
    for name in ("fit_observed.npy","split.json"):
        shutil.copyfile(first/name,store.root/name)
    shutil.copytree(first/"emit3",store.root/"emit3")
    candidates,missing,aliases=candidate_order(final["records"])
    result={"schema":"hepta.external-feasibility.train-seal.v1","status":"sealed","profile":PROFILE,
        "binding":binding,"anchor_parameter_id":anchor.parameter_id,"qualification":qualification,
        "optimizer_status":final["optimizer_status"],"termination_reason":final["termination_reason"],
        "split":final["split"],"accepted_updates":final["updates"],"completed_iterations":final["iterations"],
        "restoration_iterations":final["restoration_iterations"],"ndu_iterations":final["ndu_iterations"],
        "feasibility_entry":final["feasibility_entry"],"fit_absolute_threshold":final["threshold"],
        "history":final["history"],"candidates":candidates,"missing_candidates":missing,"aliases":aliases,
        "fit_emit3":json.loads((first/"emit3/metrics.json").read_bytes()),
        "fit_anchor":final["base_metrics"],"fit_final":final["current_metrics"],
        "selection_contexts_generated":False,"evaluation_contexts_generated":False,
        "full_tree_work_is_not_online_path_charge":True,
        "actual_distinct_full_tree_assessments":final["assessment_sequence"],
        "segment_originals":snapshots,"sum_segment_phase_wall_seconds":wall,
        "all_original_segment_files_verified":True,"infeasible_search_is_not_proof_of_no_solution":True}
    write_json(store.root/"OPERATION_RECORDS.json",final["operations"])
    write_json(store.root/"SEGMENT_INPUTS.json",snapshots)
    write_json(store.root/"TRAINING_SEAL.json",result)
    return result

