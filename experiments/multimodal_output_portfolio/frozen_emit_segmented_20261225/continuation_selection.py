"""Original candidate forward/evaluation after exact new phase admission."""
import json
from pathlib import Path
from recording import write_json
from settings import PROFILE,SELECTION_MARGIN
from selection import candidates_on_split
from continuation_identity import verify_phase

def training_admission(root,sha,binding,anchor):
    verify_phase(root,sha)
    root=Path(root)
    receipt=json.loads((root/"PHASE_RECEIPT.json").read_bytes())
    training=json.loads((root/"TRAINING_SEAL.json").read_bytes())
    if (receipt["status"]!="passed" or receipt["mode"]!="assemble"
            or receipt["binding"]!=binding or training["binding"]!=binding
            or training["status"]!="sealed" or training["profile"]!=PROFILE
            or training["anchor_parameter_id"]!=anchor.parameter_id
            or not training["all_original_segment_files_verified"]):
        raise ValueError("A complete matching assembled fit must precede new contexts")
    return training

def select(store,anchor,reference,binding,training_root,training_sha):
    training=training_admission(training_root,training_sha,binding,anchor)
    split,values=candidates_on_split(store,anchor,reference,training_root,training,"selection")
    threshold=values[0]["metrics"]["external_root_ce"]+SELECTION_MARGIN
    for row in values:
        row["eligible"]=row["candidate_id"]==0 or row["metrics"]["external_root_ce"]>=threshold
        row["external_constraint_margin_vs_emit3"]=row["metrics"]["external_root_ce"]-values[0]["metrics"]["external_root_ce"]
    chosen=min((row for row in values if row["eligible"]),
               key=lambda row:(-row["metrics"]["root_recursive_utility"],row["candidate_id"]))
    result={"schema":"hepta.frozen-emit.segmented-selection-seal.v1","status":"sealed",
            "profile":PROFILE,"binding":binding,"anchor_parameter_id":anchor.parameter_id,
            "training_phase_manifest_sha256":training_sha,"split":split,"candidates":values,
            "missing_candidates":training["missing_candidates"],"selected_candidate_id":chosen["candidate_id"],
            "selection_rule":"external CE >= Emit3 + 1e-10; then highest recursive NDU, lower fixed index",
            "emit3_always_available":True,"margin_is_statistical_or_interval_guarantee":False,
            "evaluation_contexts_generated":False}
    write_json(store.root/"SELECTION_SEAL.json",result)
    return result

def evaluate(store,anchor,reference,binding,training_root,training_sha,selection_root,selection_sha):
    training=training_admission(training_root,training_sha,binding,anchor)
    verify_phase(selection_root,selection_sha)
    selection_root=Path(selection_root)
    receipt=json.loads((selection_root/"PHASE_RECEIPT.json").read_bytes())
    selection=json.loads((selection_root/"SELECTION_SEAL.json").read_bytes())
    if (receipt["status"]!="passed" or receipt["mode"]!="selection"
            or receipt["binding"]!=binding or selection["binding"]!=binding
            or selection["status"]!="sealed" or selection["training_phase_manifest_sha256"]!=training_sha):
        raise ValueError("The complete fixed selection must precede evaluation")
    selected=selection["selected_candidate_id"]
    if selected not in [c["candidate_id"] for c in training["candidates"]]:
        raise ValueError("Selected candidate is outside the original class")
    split,values=candidates_on_split(store,anchor,reference,training_root,training,"evaluation")
    result={"schema":"hepta.frozen-emit.segmented-evaluation.v1","status":"completed",
            "profile":PROFILE,"binding":binding,"training_phase_manifest_sha256":training_sha,
            "selection_phase_manifest_sha256":selection_sha,"split":split,
            "selected_candidate_id":selected,"candidates":values,
            "selected_candidate":next(row for row in values if row["candidate_id"]==selected),
            "reselection_performed":False,"optimizer_updates":0,
            "scope":"one finite declared synthetic cohort; same original scientific protocol"}
    write_json(store.root/"EVALUATION.json",result)
    return result
