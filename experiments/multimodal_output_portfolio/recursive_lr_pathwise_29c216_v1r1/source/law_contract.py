"""Declared finite-law interface checks, not actual source/sampler admission."""
from exact_lr_algebra import simplex

REQUIRED = {"law_id","forward_id","support","probability","support_mode",
            "enumerated_or_sampled","law_used_by_objective","hard_map",
            "terminal_dependency","gradient_scope","normalizer_scope"}

def validate_law_contract(contract):
    if type(contract) is not dict or set(contract)!=REQUIRED:
        raise ValueError("Complete explicit law/terminal contract")
    for key in ("law_id","forward_id"):
        v=contract[key]
        if type(v) is not str or len(v)!=64 or any(c not in "0123456789abcdef" for c in v):
            raise ValueError("Bound forward/law SHA256 identity")
    s=contract["support"]
    if (type(s) is not tuple or not 1<=len(s)<=16
        or any(type(x) is not str or not x for x in s) or len(set(s))!=len(s)):
        raise ValueError("Unique bounded finite support")
    p=simplex(contract["probability"])
    if len(p)!=len(s): raise ValueError("Same law layout")
    if contract["support_mode"]!="fixed_on_declared_parameter_neighborhood":
        raise ValueError("Changing support needs a separate boundary proof")
    mode=contract["enumerated_or_sampled"]
    if mode not in ("complete_finite_enumeration","actual_sampler_source_bound"):
        raise ValueError("No invented sampling law for greedy/argmax outputs")
    if contract["law_used_by_objective"] is not True:
        raise ValueError("Actual objective must use this law")
    if contract["hard_map"]!="parameter_independent_on_fixed_outcome":
        raise ValueError("No differentiating codec/argmax boundary")
    dependency=contract["terminal_dependency"]
    if dependency not in ("fixed_hard_constants","separately_bound_smooth_path"):
        raise ValueError("Hard generator changes require new stochastic law or endpoints")
    if contract["gradient_scope"] not in ("conditional_policy_event",
                                         "score_law_plus_bound_pathwise"):
        raise ValueError("Declared gradient scope")
    normalizer=contract["normalizer_scope"]
    if normalizer not in ("exact_complete_enumeration","independently_exact_normalizer",
                          "finite_sample_biased_proposal"):
        raise ValueError("Explicit ratio-estimator status")
    return {"support":s,"probability":p,"normalizer_scope":normalizer,
            "unbiased_claim_permitted_by_algebra":
                mode=="actual_sampler_source_bound" and normalizer=="independently_exact_normalizer",
            "actual_sampler_or_primal_verified_here":False,
            "dominated_differentiation_and_score_integrability_still_required":True,
            "full_hard_generator_gradient_admitted":False}

