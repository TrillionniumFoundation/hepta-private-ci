"""Seal once on the named selection cohort; evaluate without reselection."""
import json
from pathlib import Path
import numpy as np
from assessment import Evaluator
from candidates import load_model
from diagnostics import decomposition
from recording import verify_manifest,write_json,identity
from settings import PROFILE,SELECTION_MARGIN
from synthetic_contexts import generate


def admitted_training(directory,expected_sha,source_sha,anchor):
    directory=Path(directory)
    verify_manifest(directory,expected_sha)
    receipt=json.loads((directory/"PHASE_RECEIPT.json").read_bytes())
    result=json.loads((directory/"TRAINING_SEAL.json").read_bytes())
    if (receipt["status"]!="passed" or receipt["mode"]!="train" or receipt["source_manifest_sha256"]!=source_sha
            or result["status"]!="sealed" or result["profile"]!=PROFILE
            or result["anchor_parameter_id"]!=anchor.parameter_id):
        raise ValueError("A complete matching training seal is required before later contexts")
    return result


def candidates_on_split(store,anchor,reference,training_root,training,name):
    observed,split=generate(name,reference.core.VISIBLE,reference.core.MISSING)
    np.save(store.root/(name+"_observed.npy"),observed,allow_pickle=False)
    write_json(store.root/"split.json",split)
    store.journal("before_fixed_emit3",split=split)
    evaluator=Evaluator(anchor,reference,observed)
    store.emit(evaluator.emit,observed)
    values=[]
    anchor_paths=None
    for candidate in training["candidates"]:
        row={k:v for k,v in candidate.items() if k!="checkpoint"}
        if candidate["kind"]=="static_emit_bypass":
            row["metrics"]=evaluator.emit.metrics
        else:
            parameters=load_model(training_root,candidate["checkpoint"],anchor)
            store.journal("before_candidate",candidate_id=candidate["candidate_id"],name=candidate["name"])
            try:
                value=evaluator.assess(parameters)
            except Exception as error:
                store.failure("candidate"+str(candidate["candidate_id"])+"_failure",error,parameters)
                raise
            store.assessment("candidate"+str(candidate["candidate_id"]),value,anchor,reference,full=True)
            if candidate["name"]=="anchor":
                anchor_paths=value.paths
            if anchor_paths is None:
                raise ValueError("The fixed anchor candidate must precede every update")
            row["metrics"]=value.metrics
            row["moment_decomposition"]=decomposition(anchor_paths,value.paths)
            row["checkpoint"]=candidate["checkpoint"]
        values.append(row)
    write_json(store.root/"OPERATION_RECORDS.json",evaluator.operation_records)
    return split,values


def select(store,anchor,reference,training_root,training_sha,source_sha):
    training=admitted_training(training_root,training_sha,source_sha,anchor)
    split,values=candidates_on_split(store,anchor,reference,training_root,training,"selection")
    threshold=values[0]["metrics"]["external_root_ce"]+SELECTION_MARGIN
    for row in values:
        row["eligible"]=row["candidate_id"]==0 or row["metrics"]["external_root_ce"]>=threshold
        row["external_constraint_margin_vs_emit3"]=row["metrics"]["external_root_ce"]-values[0]["metrics"]["external_root_ce"]
    chosen=min((row for row in values if row["eligible"]),
               key=lambda row:(-row["metrics"]["root_recursive_utility"],row["candidate_id"]))
    result={"schema":"hepta.frozen-emit.selection-seal.v1","status":"sealed","profile":PROFILE,
            "anchor_parameter_id":anchor.parameter_id,"source_manifest_sha256":source_sha,
            "training_phase_manifest_sha256":training_sha,"split":split,"candidates":values,
            "missing_candidates":training["missing_candidates"],"selected_candidate_id":chosen["candidate_id"],
            "selection_rule":"external CE >= Emit3 + 1e-10; then highest recursive NDU, lower fixed index",
            "emit3_always_available":True,"margin_is_statistical_or_interval_guarantee":False,
            "evaluation_contexts_generated":False}
    write_json(store.root/"SELECTION_SEAL.json",result)
    return result


def evaluate(store,anchor,reference,training_root,training_sha,selection_root,selection_sha,source_sha):
    training=admitted_training(training_root,training_sha,source_sha,anchor)
    verify_manifest(selection_root,selection_sha)
    receipt=json.loads((Path(selection_root)/"PHASE_RECEIPT.json").read_bytes())
    selection=json.loads((Path(selection_root)/"SELECTION_SEAL.json").read_bytes())
    if (receipt["status"]!="passed" or receipt["mode"]!="selection"
            or receipt["source_manifest_sha256"]!=source_sha
            or selection["source_manifest_sha256"]!=source_sha or selection["status"]!="sealed"
            or selection["anchor_parameter_id"]!=anchor.parameter_id
            or selection["training_phase_manifest_sha256"]!=training_sha):
        raise ValueError("A complete fixed selection must precede evaluation generation")
    selected=selection["selected_candidate_id"]
    if selected not in [c["candidate_id"] for c in training["candidates"]]:
        raise ValueError("Selected candidate is outside the frozen training set")
    split,values=candidates_on_split(store,anchor,reference,training_root,training,"evaluation")
    result={"schema":"hepta.frozen-emit.evaluation.v1","status":"completed","profile":PROFILE,
            "training_phase_manifest_sha256":training_sha,"selection_phase_manifest_sha256":selection_sha,
            "split":split,"selected_candidate_id":selected,"candidates":values,
            "selected_candidate":next(row for row in values if row["candidate_id"]==selected),
            "reselection_performed":False,"optimizer_updates":0,"scope":"one finite declared synthetic cohort"}
    write_json(store.root/"EVALUATION.json",result)
    return result
