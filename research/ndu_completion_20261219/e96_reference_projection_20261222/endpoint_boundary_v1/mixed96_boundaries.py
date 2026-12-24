"""Twenty finite word/margin cases. No real model data, NPZ, rank search or LP."""
import copy
import math
import time
from fractions import Fraction as F
from e96_pair_slot import form,verify,Work
from mixed96_boundary_fixtures import fixed_sparse,old_slot,new_role

NAMES=("exact_axis","off_support_negative_zero","exact_target_zero","even_halfway","odd_halfway",
       "nullspace_not_preserved_by_rounding","negative_underflow_zero","largest_finite_word","eighth_scale",
       "wrong_role_SHA","noncanonical_input_word","wrong_checked_gamma","changed_old_word",
       "wrong_RN_word","forged_extra_inward_word","bool_int_substitution","off_support_zero_sign_tamper",
       "stored_actual_step_tamper","derived_bit_cap","raw_row_bit_cap")


def execute(checkpoint):
    wall,cpu=time.perf_counter_ns(),time.process_time_ns()
    state=dict(schema="hepta.e96.mixed96.finite-boundaries.v1",passed=False,failure=None,
        names=list(NAMES),cases=[dict(index=i+1,name=n,status="not_run") for i,n in enumerate(NAMES)],
        fixtures={},old={},setup={},form_attempts=0,form_returns=0,verify_attempts=0,verify_returns=0,
        sparse_checker_calls=0,sparse_solver_calls=0,rank_search_calls=0,LP_calls=0,
        models_AD_NPZ_endpoint_calls=0,direct_return_bit_cap_checks=0)
    mapping=dict(complete=True,status="mapped_only",seed=7103,raw_units_preserved=True,rows_normalized=False)
    def need(ok,label):
        if not ok:raise ValueError(label)
    def fresh(kind="zero",k=0,words=None):
        fixture=copy.deepcopy(state["fixtures"][kind])
        original=["0x0.0p+0"]*32 if words is None else list(words)
        return [fixture["document"],fixture["saved"],fixture["checked"],dict(mapping),
                copy.deepcopy(state["old"][str(k)]["wrapper"]),original,new_role(original)]
    def positive(index,args,expected,extra):
        record=state["cases"][index-1];record.update(status="running",form={},verification={})
        checkpoint(12)
        state["form_attempts"]+=1
        value=form(*args,record["form"]);state["form_returns"]+=1
        record["formed"]=value
        checkpoint(12);state["verify_attempts"]+=1
        qualified=verify(*args,copy.deepcopy(value),record["verification"]);state["verify_returns"]+=1
        need(qualified is expected and value["qualified"] is expected,"expected_finite_qualification")
        extra(value)
        record.update(status="passed",expected_qualified=expected)
        checkpoint()
        return value
    def negative(index,args,message,stored=None):
        record=state["cases"][index-1];record.update(status="running",observation={})
        checkpoint(12)
        try:
            if stored is None:
                state["form_attempts"]+=1;form(*args,record["observation"]);state["form_returns"]+=1
            else:
                state["verify_attempts"]+=1
                verify(*args,stored,record["observation"]);state["verify_returns"]+=1
        except (ValueError,RuntimeError) as error:
            need(str(error)==message,"unexpected_rejection:"+str(error))
            need(record["observation"]["complete"] is False,"rejection_preserves_incomplete")
            record.update(status="passed",expected_rejection=message,
                          observed_failure=dict(type=type(error).__name__,message=str(error)))
        else:raise ValueError("missing_expected_rejection:"+message)
        checkpoint()
    try:
        for kind in ("zero","quality_cancellation","underflow"):
            checkpoint(12);state["setup"][kind]={}
            state["fixtures"][kind]=fixed_sparse(kind,state["setup"][kind])
        for k in (0,7):
            checkpoint();state["setup"]["old_"+str(k)]={}
            state["old"][str(k)]=old_slot(k,state["setup"]["old_"+str(k)])
        baseline=positive(1,fresh(),True,lambda v:need(v["new_changed_words"]==1,"single_axis_word"))
        words=["0x0.0p+0"]*32;words[31]="-0x0.0p+0"
        negative_zero=positive(2,fresh(words=words),True,
            lambda v:need(v["new_proposed_bias_hex"][31]=="-0x0.0p+0","copied_negative_zero"))
        words=["0x0.0p+0"]*32;words[0]=(-1/16).hex()
        positive(3,fresh(words=words),True,
            lambda v:need(v["new_rounded_bias_hex"][0]=="0x0.0p+0","exact_zero_RN_sign"))
        words=["0x0.0p+0"]*32;words[0]=float(2**49).hex()
        positive(4,fresh(words=words),False,
            lambda v:need(v["new_inward_adjustments"]==[] and v["new_changed_words"]==0,"even_midpoint"))
        words[0]="0x1.0000000000001p+49"
        positive(5,fresh(words=words),False,
            lambda v:need(v["new_inward_adjustments"]==[0] and v["new_changed_words"]==0,"one_inward_odd_midpoint"))
        words=["0x0.0p+0"]*32;words[0]=float(2**53).hex()
        positive(6,fresh("quality_cancellation",words=words),False,
            lambda v:need(v["algebraic_gates"]["quality_half_margin"] is False
                and v["algebraic_gates"]["new_block_half_root_survival"] is True,"actual_auxiliary_loss"))
        positive(7,fresh("underflow"),True,
            lambda v:need(v["new_rounded_bias_hex"][0]=="-0x0.0p+0","active_signed_underflow"))
        words=["0x0.0p+0"]*32;words[0]="0x1.fffffffffffffp+1023"
        positive(8,fresh(words=words),False,
            lambda v:need(v["new_changed_words"]==0,"finite_large_word_unchanged"))
        positive(9,fresh(k=7),True,
            lambda v:need(v["scale"]=={"numerator_hex":"0x1","denominator_hex":"0x80"},"eighth_fixed_scale"))
        args=fresh();args[-1]["sha256"]="0"*64
        negative(10,args,"same_STEP600_new_bias_words")
        args=fresh();args[-2][0]="0x0p+0"
        negative(11,args,"canonical_finite_binary64")
        args=fresh();args[2]["gamma"]=[2,1]
        negative(12,args,"same_positive_sparse_root_gamma")
        args=fresh();args[4]["slot"]["proposed_bias_hex"][0]="0x0.0p+0"
        negative(13,args,"preserved_old_actual_word_steps")
        value=copy.deepcopy(baseline);value["new_rounded_bias_hex"][0]=(1/8).hex()
        negative(14,fresh(),"saved_RN_even_neighbor",value)
        value=copy.deepcopy(baseline);value["new_proposed_bias_hex"][0]=math.nextafter(1/16,0.0).hex()
        negative(15,fresh(),"one_inward_step_only",value)
        value=copy.deepcopy(baseline);value["new_model_calls"]=False
        negative(16,fresh(),"complete_saved_mixed_slot_exact_types",value)
        words=["0x0.0p+0"]*32;words[31]="-0x0.0p+0"
        value=copy.deepcopy(negative_zero)
        value["new_rounded_bias_hex"][31]=value["new_proposed_bias_hex"][31]="0x0.0p+0"
        negative(17,fresh(words=words),"zero_coordinate_copies_all_original_bits",value)
        value=copy.deepcopy(baseline);value["actual_steps"][0]={"numerator_hex":"0x0","denominator_hex":"0x1"}
        negative(18,fresh(),"complete_saved_mixed_slot_exact_types",value)
        record=state["cases"][18];record["status"]="running"
        work=Work("finite_32768_return_bit_boundary")
        state["direct_return_bit_cap_checks"]+=1
        try:work.checked(F(1<<32768))
        except RuntimeError as error:
            need(str(error)=="returned_fraction_bit_cap","only_expected_local_bit_failure")
            record.update(status="passed",expected_rejection=str(error),cost=work.report())
        else:raise ValueError("missing_returned_fraction_bit_cap")
        checkpoint()
        args=fresh();args[0]["b0"][0]=[1<<4096,1]
        negative(20,args,"bounded_positive_denominator")
        need(all(v["status"]=="passed" for v in state["cases"]),"all_twenty_boundary_cases")
        need((state["form_attempts"],state["form_returns"],state["verify_attempts"],state["verify_returns"])==
             (14,9,14,9),"exact_boundary_API_attempts_and_returns")
        state["passed"]=True
    except BaseException as error:
        state["failure"]=dict(type=type(error).__name__,message=str(error))
    finally:
        state["sparse_checker_calls"]=sum(v.get("checker_started",False) for v in state["setup"].values())
        state["sparse_checker_returns"]=sum(v.get("checker_returned",False) for v in state["setup"].values())
        state.update(wall_ns=time.perf_counter_ns()-wall,cpu_ns=time.process_time_ns()-cpu,
            scope="Synthetic math/word contract only; no real input provenance, NumPy parser or endpoint qualification.")
    return state
