"""Unique bounded first qualification for the new external objective and method."""
import hashlib
import json
from pathlib import Path
import time
import numpy as np
from anchor import validate_observed
from recording import write_json
from feasible_assessment import FeasibleEvaluator
from feasible_config import PROFILE,QUALIFICATION_INPUT_SHA256
from feasible_qualification_math import run as math_checks
from feasible_qualification_atoms import run as atoms
from feasible_qualification_resume import algorithm,stopping,real_cache
from feasible_qualification_search import run as search_checks
from feasible_qualification_contracts import run as contracts

def run(store,anchor,reference,binding,parent_qualified,input_path):
    path=Path(input_path)
    if hashlib.sha256(path.read_bytes()).hexdigest()!=QUALIFICATION_INPUT_SHA256:
        raise ValueError("Only the exact original two-row synthetic qualification input is admitted")
    observed=np.load(path,allow_pickle=False);validate_observed(observed,reference)
    if observed.shape!=(2,64):raise ValueError("The fixed qualification cohort changed")
    np.save(store.root/"qualification_observed.npy",observed,allow_pickle=False)
    split={"split":"qualification_fixture","seed":None,"count":2,
           "input_f64_sha256":hashlib.sha256(observed.tobytes()).hexdigest(),"new_rng_draws":0}
    qualification={"profile":PROFILE,"parent":parent_qualified,"fixture":True}
    store.journal("before_external_fixed_emit")
    evaluator=FeasibleEvaluator(anchor,reference,observed);store.emit(evaluator.emit,observed)
    store.journal("before_shared_forward_two_reverses")
    before=time.perf_counter()
    base=evaluator.assess(anchor.parameters,gradient=True,gradient_targets=("external","ndu"))
    gradient_seconds=time.perf_counter()-before
    store.journal("after_shared_forward_two_reverses",wall_seconds=gradient_seconds)
    store.assessment("complete_external_and_ndu",base,anchor,reference,full=True)
    atomic=atoms(store,reference,base,evaluator)
    derivatives=math_checks(store,anchor,reference,base)
    gates=search_checks(store)
    parity,first_fixture,_=algorithm(store,anchor,reference,binding,qualification,observed,split)
    terminal=stopping(store,anchor,reference,binding,qualification,observed,split)
    cache=real_cache(store,anchor,reference,binding,qualification,observed,split)
    refusals=contracts(store,anchor,reference,evaluator,base,first_fixture,binding)
    write_json(store.root/"QUALIFICATION_OPERATION_RECORDS.json",evaluator.operation_records)
    result={"schema":"hepta.external-feasibility.qualification.v1","status":"passed",
        "profile":PROFILE,"binding":binding,"parent_qualification":parent_qualified,
        "input_npy_sha256":QUALIFICATION_INPUT_SHA256,"input_words":split,
        "physical_atom_count":atomic["physical_atoms"],"derivative_comparisons":derivatives["comparisons"],
        "baseline_input_comparisons":derivatives["baseline_input_comparisons"],
        "omitted_chain_controls":derivatives["omitted_controls"],
        "omitted_comparisons":derivatives["omitted_comparisons"],
        "total_derivative_or_baseline_comparisons":46,
        "early_interface_refusals":refusals["early_refusals"],"paid_prefix_failures":1,
        "pure_search_early_refusals":gates["pre_evaluation_failures"],"terminal_resume_refusals":2,
        "resume_fixture":parity,"stopping_fixtures":terminal,"real_cache":cache,
        "f_max":max(derivatives["f_max"],cache["maximum_complete_forward_seconds"]),
        "g_max":gradient_seconds,
        "timing_definition":"two-row actual calls; g includes shared forward and BOTH reverse sweeps",
        "new_context_rng_draws":0,"training_updates":0,"old_qualification_repeated":False,
        "maximum_derivative_scaled_error":derivatives["maximum_scaled_error"],
        "qualification_is_not_training_or_generalization_evidence":True}
    write_json(store.root/"QUALIFICATION.json",result)
    return result

