"""Fixed candidate union, one new selection, then untouched new evaluation."""
import json
from pathlib import Path
import numpy as np
from recording import write_json,canonical
from continuation_identity import verify_phase
from feasible_config import PROFILE,MARGIN
from feasible_contexts import generate
from feasible_candidates import load_model
from feasible_assessment import FeasibleEvaluator
from diagnostics import decomposition

def training_admission(root,sha,binding,anchor):
    verify_phase(root,sha);root=Path(root)
    receipt=json.loads((root/"PHASE_RECEIPT.json").read_bytes())
    training=json.loads((root/"TRAINING_SEAL.json").read_bytes())
    if (receipt["status"]!="passed" or receipt["mode"]!="assemble" or receipt["binding"]!=binding
            or training["binding"]!=binding or training["status"]!="sealed" or training["profile"]!=PROFILE
            or training["anchor_parameter_id"]!=anchor.parameter_id
            or not training["all_original_segment_files_verified"]):
        raise ValueError("A complete same-method fit seal must precede new contexts")
    return training

def candidates_on_split(store,anchor,reference,training_root,training,name):
    observed,split=generate(name,reference)
    np.save(store.root/(name+"_observed.npy"),observed,allow_pickle=False)
    write_json(store.root/"split.json",split)
    store.journal("before_fixed_emit3",split=split)
    evaluator=FeasibleEvaluator(anchor,reference,observed);store.emit(evaluator.emit,observed)
    values=[];anchor_paths=None
    for candidate in training["candidates"]:
        row={k:v for k,v in candidate.items() if k!="checkpoint"}
        if candidate["kind"]=="static_emit_bypass":
            row["metrics"]=evaluator.emit.metrics
        else:
            parameters=load_model(training_root,candidate["checkpoint"],anchor)
            store.journal("before_candidate",candidate_id=candidate["candidate_id"],name=candidate["name"])
            try:value=evaluator.assess(parameters)
            except Exception as error:
                store.failure("candidate"+str(candidate["candidate_id"])+"_failure",error,parameters);raise
            store.assessment("candidate"+str(candidate["candidate_id"]),value,anchor,reference,full=True)
            if candidate["name"]=="anchor":anchor_paths=value.paths
            if anchor_paths is None:raise ValueError("The fixed anchor must precede all candidate updates")
            row.update(metrics=value.metrics,moment_decomposition=decomposition(anchor_paths,value.paths),
                       checkpoint=candidate["checkpoint"])
        values.append(row)
    write_json(store.root/"OPERATION_RECORDS.json",evaluator.operation_records)
    return split,values

def choose(values):
    if not values or values[0]["candidate_id"]!=0:
        raise ValueError("The independently charged Emit3 bypass is required")
    baseline=values[0]["metrics"]["external_root_ce"];threshold=baseline+MARGIN
    for row in values:
        row["eligible"]=row["candidate_id"]==0 or row["metrics"]["external_root_ce"]>=threshold
        row["external_constraint_margin_vs_emit3"]=row["metrics"]["external_root_ce"]-baseline
    return min((r for r in values if r["eligible"]),
               key=lambda r:(-r["metrics"]["root_recursive_utility"],r["candidate_id"]))["candidate_id"]

def select(store,anchor,reference,binding,training_root,training_sha):
    training=training_admission(training_root,training_sha,binding,anchor)
    split,values=candidates_on_split(store,anchor,reference,training_root,training,"selection")
    selected=choose(values)
    result={"schema":"hepta.external-feasibility.selection.v1","status":"sealed","profile":PROFILE,
        "binding":binding,"training_phase_manifest_sha256":training_sha,"split":split,"candidates":values,
        "missing_candidates":training["missing_candidates"],"aliases":training["aliases"],
        "selected_candidate_id":selected,"emit3_always_available":True,
        "selection_rule":"CE >= same-cohort Emit3 + 1e-10; highest NDU, lower fixed index",
        "evaluation_contexts_generated":False,"margin_is_statistical_or_interval_guarantee":False}
    write_json(store.root/"SELECTION_SEAL.json",result)
    return result

def evaluate(store,anchor,reference,binding,training_root,training_sha,selection_root,selection_sha):
    training=training_admission(training_root,training_sha,binding,anchor)
    verify_phase(selection_root,selection_sha);selection_root=Path(selection_root)
    receipt=json.loads((selection_root/"PHASE_RECEIPT.json").read_bytes())
    selection=json.loads((selection_root/"SELECTION_SEAL.json").read_bytes())
    if (receipt["status"]!="passed" or receipt["mode"]!="selection" or receipt["binding"]!=binding
            or selection["binding"]!=binding or selection["status"]!="sealed"
            or selection["profile"]!=PROFILE or selection["training_phase_manifest_sha256"]!=training_sha):
        raise ValueError("The exact complete selected cohort must precede evaluation")
    expected=[(c["candidate_id"],c["name"],c["kind"]) for c in training["candidates"]]
    if [(c["candidate_id"],c["name"],c["kind"]) for c in selection["candidates"]]!=expected:
        raise ValueError("Selection changed the complete fixed candidate class")
    original=canonical(selection["candidates"])
    selected=choose(selection["candidates"])
    if selected!=selection["selected_candidate_id"] or canonical(selection["candidates"])!=original:
        raise ValueError("The saved decision is not the declared fixed selection")
    split,values=candidates_on_split(store,anchor,reference,training_root,training,"evaluation")
    result={"schema":"hepta.external-feasibility.evaluation.v1","status":"completed","profile":PROFILE,
        "binding":binding,"training_phase_manifest_sha256":training_sha,
        "selection_phase_manifest_sha256":selection_sha,"split":split,"selected_candidate_id":selected,
        "candidates":values,"aliases":training["aliases"],
        "selected_candidate":next(r for r in values if r["candidate_id"]==selected),
        "reselection_performed":False,"optimizer_updates":0,
        "scope":"one declared synthetic target law and finite unseen task cohort; no population guarantee"}
    write_json(store.root/"EVALUATION.json",result)
    return result

