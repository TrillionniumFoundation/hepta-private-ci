"""Complete only the unfinished gates, with byte-bound original math evidence."""
import hashlib
import json
from pathlib import Path
import shutil
import time
import numpy as np
from anchor import validate_observed
from recording import write_json
from feasible_assessment import FeasibleEvaluator
from feasible_config import PROFILE,QUALIFICATION_INPUT_SHA256
from feasible_qualification_resume import algorithm,stopping,real_cache
from feasible_qualification_contracts import run as contracts

def actual_work(root,paid_prefix):
    paths=("emit3/call_counts.json","new_interface_base/call_counts.json",
           "new_real_cache/emit3/call_counts.json","new_real_cache/anchor_full_tree/call_counts.json",
           "new_real_cache/resumed/call_counts.json")
    totals={}
    def add(value):
        if isinstance(value,dict) and "counts" in value:
            for name,row in value["counts"].items():
                destination=totals.setdefault(name,{k:0 for k in row})
                for key,number in row.items():destination[key]+=number
        elif isinstance(value,dict):
            for child in value.values():add(child)
    for name in paths:add(json.loads((Path(root)/name).read_bytes()))
    add(paid_prefix)
    return {"counts":totals,"distinct_count_files":list(paths),
            "additional_count_record":"EXTERNAL_INTERFACE_REFUSALS.json.paid_prefix_counts"}

def run(store,anchor,reference,binding,parent_qualified,input_path,first_phase,reuse):
    original=reuse["original_binding"]
    excluded={"execution_source_commit","execution_source_manifest_sha256"}
    if ({k:v for k,v in original.items() if k not in excluded}
            !={k:v for k,v in binding.items() if k not in excluded}):
        raise ValueError("The reused science has a different physical or environment binding")
    path=Path(input_path)
    if hashlib.sha256(path.read_bytes()).hexdigest()!=QUALIFICATION_INPUT_SHA256:
        raise ValueError("The exact first qualification input is required")
    observed=np.load(path,allow_pickle=False);validate_observed(observed,reference)
    if observed.shape!=(2,64):raise ValueError("The fixed qualification cohort changed")
    np.save(store.root/"qualification_observed.npy",observed,allow_pickle=False)
    write_json(store.root/"REUSED_FIRST_ATTEMPT.json",reuse)
    retained=store.root/"reused_summaries";retained.mkdir()
    for name in ("EXTERNAL_VJP_QUALIFICATION.json","INDEPENDENT_LAW_RESULT.json",
                 "TWO_PHASE_GATE_CASES.json","BASELINE_INPUT_PULLBACK.json"):
        shutil.copyfile(Path(first_phase)/name,retained/name)
    derivatives=json.loads((retained/"EXTERNAL_VJP_QUALIFICATION.json").read_bytes())
    split={"split":"qualification_fixture","seed":None,"count":2,
           "input_f64_sha256":hashlib.sha256(observed.tobytes()).hexdigest(),"new_rng_draws":0}
    qualification={"profile":PROFILE,"parent":parent_qualified,"fixture":True,
                   "reused_first_phase_sha256":reuse["original_phase_manifest_sha256"]}
    store.journal("before_new_interface_emit",declared_new_constructor=True)
    evaluator=FeasibleEvaluator(anchor,reference,observed);store.emit(evaluator.emit,observed)
    store.journal("before_new_interface_base",gradient=False)
    tick=time.perf_counter()
    base=evaluator.assess(anchor.parameters,gradient=False)
    base_seconds=time.perf_counter()-tick
    store.assessment("new_interface_base",base,anchor,reference,full=True)
    store.journal("after_new_interface_base",wall_seconds=base_seconds,calls=base.calls)
    parity,first_fixture,_=algorithm(store,anchor,reference,binding,qualification,observed,split)
    terminal=stopping(store,anchor,reference,binding,qualification,observed,split)
    cache=real_cache(store,anchor,reference,binding,qualification,observed,split)
    refusals=contracts(store,anchor,reference,evaluator,base,first_fixture,binding)
    write_json(store.root/"QUALIFICATION_OPERATION_RECORDS.json",evaluator.operation_records)
    physical={"new_complete_trees":4,"new_emit3_constructors":2,"new_fd_forwards":0,
              "new_reverse_sweeps":0,"interface_base":base.calls,
              "expected_failed_reverse_prefix":refusals["paid_prefix_counts"],
              "cache":cache,"original_paid_work_not_removed":True}
    physical["actual_calls"]=actual_work(store.root,refusals["paid_prefix_counts"])
    write_json(store.root/"NEW_QUALIFICATION_WORK.json",physical)
    counts=physical["actual_calls"]["counts"]
    if (counts["qvi_step"]["attempted"]!=1280 or counts["qvi_step"]["completed"]!=1280
            or counts["initial_state"]["completed"]!=6
            or any(row["attempted"] for name,row in counts.items() if "reverse" in name)):
        raise AssertionError("The new qualification exceeded its declared four forwards and zero reverses")
    result={"schema":"hepta.external-feasibility.controlled-qualification.v1","status":"passed",
        "profile":PROFILE,"binding":binding,"parent_qualification":parent_qualified,
        "original_attempt_status":"failed","reuse_admission":reuse,
        "scope":"old byte-identical atom/math/search slices plus newly completed remaining gates",
        "input_npy_sha256":QUALIFICATION_INPUT_SHA256,"input_words":split,
        "reused_physical_atom_count":1260,"reused_derivative_comparisons":30,
        "reused_omitted_comparisons":12,"reused_baseline_input_comparisons":4,
        "reused_pure_search_cases":3,"reused_pure_search_early_refusals":4,
        "new_finite_difference_calls":0,"new_reverse_sweeps":0,
        "early_interface_refusals":refusals["early_refusals"],"paid_prefix_failures":1,
        "terminal_resume_refusals":2,"resume_fixture":parity,"stopping_fixtures":terminal,
        "real_cache":cache,"new_work":physical,
        "pure_fixture_assessments_new":2*parity["global_assessments"]+sum(r["assessments"] for r in terminal),
        "original_pure_fixture_prefix":reuse["original_pure_prefix"],
        "pure_fixture_resume_claim":False,
        "f_max":max(reuse["original_f_max"],base_seconds,cache["maximum_complete_forward_seconds"]),
        "g_max":reuse["original_g_max"],
        "timing_definition":"same environment; original dual reverse span on identical math; maximum old/new full forward span",
        "new_context_rng_draws":0,"training_updates":0,
        "maximum_reused_derivative_scaled_error":derivatives["maximum_scaled_error"],
        "complete_original_qualification_rerun":False,
        "qualification_is_not_training_or_generalization_evidence":True}
    write_json(store.root/"QUALIFICATION.json",result)
    return result

