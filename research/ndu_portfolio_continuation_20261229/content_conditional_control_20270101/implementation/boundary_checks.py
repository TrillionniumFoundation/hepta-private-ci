"""Read-only rejection checks against a real committed empirical response."""
from copy import deepcopy
from dataclasses import replace
import struct

from shared_capture_critic_contract_v1.artifact_contract import target_for
from shared_capture_conditional_selector_qualification_v1.qualification_io import canonical, write
from response_contract import objective, validate_value


def run_checks(session, meter, directory):
    version, original = session.version, session.value()
    validate_value(version, original)
    before = canonical(session.owner.inspect("conditional"))
    work = dict(meter.totals())
    history = canonical(session.predictor.history)
    rows = []

    def reject(name, call, expected=None):
        try:
            call()
        except ValueError as error:
            if expected is not None and str(error) != expected:
                raise ValueError("wrong rejection boundary: "+name) from error
            rows.append(dict(case=name, rejected=True, error=str(error)))
        else:
            raise ValueError("tampered contract accepted: "+name)

    def change(name, mutate):
        value = deepcopy(original)
        mutate(value)
        reject(name, lambda: validate_value(version, value))

    first = original["selected_key"]
    def outside(value, word):
        value["decimal_values"][first] = word
        for prediction in value["response"]["predictions"]:
            if prediction["plan_key"] == first:
                prediction["generation_value_bits"] = struct.pack(">d",float(word)).hex()

    change("finite_below_domain_matching_f64",lambda v:outside(v,"-4.25"))
    change("finite_above_domain_matching_f64",lambda v:outside(v,"0.25"))
    change("nonfinite_decimal",lambda v:v["decimal_values"].__setitem__(first,"NaN"))
    change("missing_catalog_plan",lambda v:v["decimal_values"].pop(first))
    for field, bad in (("precision",89),("completed_roots",80),("residual_evaluations",22922),
                       ("maximum_residual","1e-60"),("termination_residual_tolerance","1e-60")):
        change("wrong_"+field,lambda v,f=field,b=bad:v["numerical"].__setitem__(f,b))
    change("wrong_setup_fee",lambda v:v.__setitem__("setup_fee_ticks",1322922))
    change("wrong_setup_cost_rule",lambda v:v["setup_cost_rule"].__setitem__("fixed_ticks",1000001))
    change("full_setup_value_outside_domain",lambda v:v.__setitem__("full_setup_ndu_value","-4.25"))
    change("invented_conditional_error_bound",lambda v:v.__setitem__("true_conditional_error_bound",0))
    change("invented_native_call",lambda v:v.__setitem__("native_calls",1))
    change("unsupported_generated_observation",lambda v:v.__setitem__("generated_prefix_conditioning",True))

    for name, field, value in (("rho",1,0.03),("beta",3,0.05)):
        words = list(version.task.profile_words)
        words[field] = struct.pack(">d",value).hex()
        task = replace(version.task,profile_words=tuple(words))
        bank = replace(version.bank,task_preference_digest=task.identity())
        target_for(task,bank)  # This is a valid, internally consistent alternate task.
        reject("self_consistent_changed_"+name,
            lambda t=task,b=bank:replace(version,task=t,bank=b,
                objective_digest=objective(t,b,version.source_generation)),
            "Decimal backend supports only the original frozen profile and prices")
    task = replace(version.task,owner_operation_ticks=version.task.owner_operation_ticks+1)
    bank = replace(version.bank,task_preference_digest=task.identity())
    target_for(task,bank)
    reject("self_consistent_changed_price",
        lambda:replace(version,task=task,bank=bank,
            objective_digest=objective(task,bank,version.source_generation)),
        "Decimal backend supports only the original frozen profile and prices")

    if (canonical(session.owner.inspect("conditional")) != before or meter.totals() != work
            or canonical(session.predictor.history) != history):
        raise ValueError("pure rejection checks changed owner, neural work or predictor work")
    report = dict(schema="hepta.content-control-boundary-rejections.v1",passed=True,
        rows=rows,cases=len(rows),model_calls=0,new_roots=0,owner_unchanged=True,
        scope="contract boundary checks on the actual response; not an independent quality experiment")
    write(directory/"BOUNDARY_REJECTIONS.json",report)
    return report
