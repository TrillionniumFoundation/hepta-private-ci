"""Pure rejection cases on the actually committed R5 response; no root solves."""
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

    def outside(value, word):
        value["selected_generation_value"] = word
        value["evaluation"]["selected_generation_value"] = word
        value["evaluation"]["numerical"]["roots"][7]["value"] = word

    change("finite_below_domain", lambda v: outside(v,"-4.25"))
    change("finite_above_domain", lambda v: outside(v,"0.25"))
    change("nonfinite_selected_value", lambda v: outside(v,"NaN"))
    change("inherited_r4_schema",lambda v:v.__setitem__("schema","hepta.content-empirical-value.v1"))
    change("invented_discarded_plan_values",lambda v:v.__setitem__("decimal_values",{}))
    change("offline_capability_elevation",lambda v:v["evaluation"].__setitem__("owner_commit_eligible",True))
    change("offline_authority_elevation",lambda v:v["evaluation"].__setitem__("authority","ALLOW"))
    change("missing_feasible_plan",lambda v:v["evaluation"]["feasible_plan_keys"].pop())
    change("false_dominance_margin",lambda v:v["evaluation"]["dominance"]["comparisons"][0]
           ["generation_value_gap_lower"].__setitem__("numerator","0"))
    change("witness_bank_substitution",lambda v:v["law_witness"].__setitem__("bank_raw_sha256","0"*64))
    change("witness_unpaired_video_coordinate",lambda v:v["law_witness"]["rows"][0]
           ["video_frame_mse"].__setitem__(0,struct.pack(">d",0.03125).hex()))
    change("witness_claims_independent_membership",lambda v:v["law_witness"]
           .__setitem__("standalone_membership_certificate",True))
    for field, bad in (("precision",89),("completed_roots",8),("residual_evaluations",2546),
                       ("maximum_residual","1e-60"),("termination_residual_tolerance","1e-60")):
        change("wrong_"+field,lambda v,f=field,b=bad:v["evaluation"]["numerical"].__setitem__(f,b))
    change("wrong_root_argument",lambda v:v["evaluation"]["numerical"]["roots"][8]
           .__setitem__("argument","-0.125"))
    change("wrong_setup_fee",lambda v:v.__setitem__("setup_fee_ticks",1302546))
    change("wrong_setup_cost_rule",lambda v:v["setup_cost_rule"].__setitem__("fixed_ticks",1000001))
    change("full_setup_outside_domain",lambda v:v["evaluation"].__setitem__("full_setup_ndu_value","-4.25"))
    change("invented_conditional_bound",lambda v:v["evaluation"].__setitem__("true_conditional_error_bound",0))
    change("invented_native_call",lambda v:v["evaluation"].__setitem__("native_calls",1))
    change("unsupported_generated_observation",lambda v:v.__setitem__("generated_prefix_conditioning",True))

    for name, field, value in (("rho",1,0.03),("beta",3,0.05)):
        words = list(version.task.profile_words)
        words[field] = struct.pack(">d",value).hex()
        task = replace(version.task,profile_words=tuple(words))
        bank = replace(version.bank,task_preference_digest=task.identity())
        target_for(task,bank)
        reject("self_consistent_changed_"+name,
            lambda t=task,b=bank:replace(version,task=t,bank=b,
                objective_digest=objective(t,b,version.source_generation)),
            "dominance backend supports only the original frozen profile and prices")
    task = replace(version.task,owner_operation_ticks=version.task.owner_operation_ticks+1)
    bank = replace(version.bank,task_preference_digest=task.identity())
    target_for(task,bank)
    reject("self_consistent_changed_price",
        lambda:replace(version,task=task,bank=bank,
            objective_digest=objective(task,bank,version.source_generation)),
        "dominance backend supports only the original frozen profile and prices")
    if (canonical(session.owner.inspect("conditional")) != before or meter.totals() != work
            or canonical(session.predictor.history) != history):
        raise ValueError("pure rejection checks changed owner, neural work or predictor work")
    report = dict(schema="hepta.content-dominance-boundary-rejections.v1", passed=True,
        rows=rows, cases=len(rows), model_calls=0, new_roots=0, owner_unchanged=True,
        scope="actual response boundary qualification, not a model-quality experiment")
    write(directory/"BOUNDARY_REJECTIONS.json",report)
    return report
