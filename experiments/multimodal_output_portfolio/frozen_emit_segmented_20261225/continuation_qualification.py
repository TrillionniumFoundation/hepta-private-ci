"""One continuation qualification; no fit/selection/evaluation generation."""
import json
from pathlib import Path
import numpy as np
from recording import write_json
from continuation_qualification_parity import algorithm_parity,physical_cache_parity
from continuation_qualification_refusals import run_refusals
from continuation_qualification_stopping import run_stopping

def run(store,anchor,reference,binding,parent_qualification,parent_root):
    parent_root=Path(parent_root)
    observed=np.load(parent_root/"qualification_observed.npy",allow_pickle=False)
    split=json.loads((parent_root/"split.json").read_bytes())
    if split["seed"]!=20261225030 or split["count"]!=2 or observed.shape!=(2,64):
        raise ValueError("Only the original two-row qualification input is admitted")
    fixture=dict(split,split="continuation_qualification_fixture",
                 generator="reuse original qualification F64; no RNG")
    algorithm,first_checkpoint,_=algorithm_parity(
        store,anchor,reference,binding,parent_qualification,observed,fixture)
    physical=physical_cache_parity(
        store,anchor,reference,binding,parent_qualification,observed,split)
    stopping=run_stopping(store,anchor,reference,binding,parent_qualification,observed,fixture)
    refusals=run_refusals(store,first_checkpoint,binding,anchor,reference)
    if refusals["count"]!=16 or refusals["physical_calls"]!=0:
        raise AssertionError("The fixed refusal matrix is incomplete")
    result={"schema":"hepta.frozen-emit.continuation-qualification.v1","status":"passed",
            "binding":binding,"parent_qualification":parent_qualification,
            "algorithm_parity":algorithm,"physical_cache_parity":physical,
            "continuation_refusals":refusals["count"],"stopped_boundary_checks":stopping,"new_rng_draws":0,
            "fit_selection_evaluation_generated":False,"actual_new_hepta_training_updates":0,
            "old_gradient_qualification_repeated":False,
            "qualification_scope":"resumable execution, complete-state admission and cached Emit comparison"}
    write_json(store.root/"QUALIFICATION.json",result)
    return result
