"""Unique prospective qualification of new restricted-training wiring only."""
import numpy as np
from assessment import Evaluator
from qualification_gradient import run as gradient_checks
from qualification_contracts import run as contract_checks
from qualification_search import run as search_checks
from recording import write_json
from settings import PROFILE
from synthetic_contexts import generate


def run(store,anchor,reference):
    observed,split=generate("qualification",reference.core.VISIBLE,reference.core.MISSING)
    np.save(store.root/"qualification_observed.npy",observed,allow_pickle=False)
    write_json(store.root/"split.json",split)
    store.journal("before_qualification_emit3",split=split)
    evaluator=Evaluator(anchor,reference,observed)
    store.emit(evaluator.emit,observed)
    store.journal("before_qualification_full_gradient")
    try:
        base=evaluator.assess(anchor.parameters,gradient=True)
    except Exception as error:
        store.failure("base_failure",error,anchor.parameters)
        raise
    store.assessment("base_full_tree",base,anchor,reference,full=True)
    gradients=gradient_checks(store,evaluator,base)
    contracts=contract_checks(store,evaluator,base)
    search=search_checks(store)
    result={"schema":"hepta.frozen-emit.qualification.v1","status":"passed","profile":PROFILE,
            "anchor_parameter_id":anchor.parameter_id,"split":split,
            "gradient_checks":gradients,"contract_checks":contracts,"search_checks":search,
            "actual_new_training_updates":0,"fit_selection_evaluation_generated":False,
            "original_weighted_root_qualification_repeated":False,
            "scope":"new restriction, finite differences, frozen boundary, real accounting and optimizer wiring"}
    write_json(store.root/"QUALIFICATION.json",result)
    return result
