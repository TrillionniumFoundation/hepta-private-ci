"""Frozen 32-group plan. Source only until a separately frozen executor runs it."""
from fractions import Fraction as Q
from probability_words import (
    SQ, ProbabilityInputError, decode_probability_word, upper_endpoint)
from risk_exact_records import clone
from risk_upper_gate import EXP_SCALE, prepare_upper_gate, interpret_abi_return
from qualification_reference import reference_request, grid_reference

def fixture(word="3fe0000000000000", *, m0=Q(1), m1=Q(2), parent=Q(2),
            cost=Q(), lower=EXP_SCALE, upper=EXP_SCALE):
    return {
        "p_word":word, "cost":cost, "child0":m0, "child1":m1, "parent":parent,
        "probability_binding":{
            "kind":"synthetic_fixture", "producer_source_sha256":"1"*64,
            "owner_sha256":"2"*64, "visible_history_sha256":"3"*64,
            "return_artifact_sha256":"4"*64, "field_path":("synthetic","p_word"),
            "action_id":"fixture-only", "event":"child1_visible_successor",
            "word_be_hex":word, "target_free":True},
        "exp_evidence":{
            "kind":"synthetic_fixture", "producer_source_sha256":"5"*64,
            "return_artifact_sha256":"6"*64, "x":4*cost,
            "denominator":EXP_SCALE, "lower_numerator":lower,
            "upper_numerator":upper},
    }

def positive_cases():
    return (
        ("P01_plus_zero",fixture("0000000000000000",m0=Q(),m1=Q(1),parent=Q()),0,1),
        ("P02_minus_zero",fixture("8000000000000000",m0=Q(),m1=Q(1),parent=Q()),0,1),
        ("P03_one",fixture("3ff0000000000000"),256,1),
        ("P04_exact_half",fixture(parent=Q(3,2)),128,1),
        ("P05_tenth_up",fixture("3fb999999999999a"),26,1),
        ("P06_tenth_down",fixture("3fb999999999999a",m0=Q(2),m1=Q(1)),25,1),
        ("P07_equal_children",fixture("3fb999999999999a",m0=Q(1),m1=Q(1),parent=Q(1)),26,1),
        ("P08_next_above_half",fixture("3fe0000000000001"),129,1),
        ("P09_next_below_half",fixture("3fdfffffffffffff",m0=Q(2),m1=Q(1)),127,1),
        ("P10_min_subnormal_false_negative",
         fixture("0000000000000001",m0=Q(),m1=Q(1),parent=Q(1,512)),1,0),
        ("P11_all_rounding_layers",
         fixture("3fb999999999999a",m0=Q(1,3),m1=Q(2,3),
                 parent=Q(1,2)+Q(1,3*SQ),upper=EXP_SCALE+1),26,1),
        ("P12_profile_maxima",
         fixture("3ff0000000000000",m0=Q(256),m1=Q(256),parent=Q(256),
                 cost=Q(1),upper=55*EXP_SCALE-1),256,0),
    )

def request_refusals():
    rows=[]
    r=fixture();r["child0"]=True;rows.append(("R22_bool_child",r))
    r=fixture();r["parent"]=Q(257);rows.append(("R23_parent_over_range",r))
    r=fixture();r["cost"]=Q(-1);rows.append(("R24_negative_cost",r))
    r=fixture();r["exp_evidence"]["upper_numerator"]=55*EXP_SCALE
    rows.append(("R25_upper_not_below55",r))
    r=fixture();r["probability_binding"]["word_be_hex"]="0000000000000000"
    rows.append(("R26_probability_artifact_word_mismatch",r))
    return tuple(rows)

def run(*, check, retain):
    """Every wrapper request/return/exception precedes its correctness assertion."""
    if not callable(check) or not callable(retain):
        raise ValueError("Explicit execution check and durable retainer required")
    counts={"groups_started":0,"groups_completed":0,"wrapper_attempts":0,
            "wrapper_returned":0,"expected_exceptions":0,
            "reference_grid_completions":0,"reference_grid_points":0,
            "reference_f64_decodes":0,
            "producer_final_records":0,"word_decodes_returned":0,
            "quantizations_returned":0,"endpoint_returned":0,
            "gate_computations_returned":0,"producer_retention_errors":0}
    calls={}
    results=[]
    records=0
    primary=None
    saved=[]
    def record(stage, **fields):
        nonlocal records
        value=clone({"sequence":records,"stage":stage,**fields})
        retain(value)  # no check between computation and retention
        records+=1
    def produced(value):
        record("producer_prefix",value=value)
        if value["stage"]=="upper_gate_final":
            counts["producer_final_records"]+=1
            c=value["counts"]
            for name in ("word_decodes_returned","quantizations_returned",
                         "endpoint_returned","gate_computations_returned"):
                counts[name]+=c[name]
            counts["producer_retention_errors"]+=c["retention_errors"]
    def reference_retained(value):
        record("independent_reference_prefix",value=value)
        if value["error"] is None:
            counts["reference_grid_completions"]+=1
            counts["reference_grid_points"]+=len(value["rows"])
    def start(name):
        check();counts["groups_started"]+=1
        record("group_intent",name=name)
    def done(name, evidence, passed):
        row={"name":name,"passed":passed,"evidence":evidence}
        record("group_result_before_assert",row=row)
        results.append(row);counts["groups_completed"]+=1
        if passed is not True:
            raise AssertionError("Frozen probability group failed: "+name)
    def call(label, request, operation, expected_error=None):
        check();counts["wrapper_attempts"]+=1
        entry=calls.setdefault(label,{"attempted":0,"returned":0,"expected_errors":0})
        entry["attempted"]+=1
        record("wrapper_request",label=label,request=request)
        try:
            value=operation()
        except BaseException as error:
            body={"type":type(error).__name__,"message":str(error)}
            record("wrapper_exception",label=label,error=body)
            if expected_error is not None and type(error) is expected_error:
                entry["expected_errors"]+=1;counts["expected_exceptions"]+=1
                return body
            raise
        entry["returned"]+=1;counts["wrapper_returned"]+=1
        record("wrapper_returned_before_assert",label=label,value=value)
        if expected_error is not None:
            raise AssertionError("Expected fixed refusal returned")
        return value
    try:
        for name,request,n_expected,word_expected in positive_cases():
            start(name)
            answer=call("prepare_upper_gate",request,
                lambda:prepare_upper_gate(request,check=check,retain=produced))
            ref=call("reference_request",request,
                lambda:reference_request(request,check=check,retain=reference_retained))
            counts["reference_f64_decodes"]+=1
            compared=call("interpret_abi_return",
                {"arguments":answer["arguments"],"return":word_expected},
                lambda:interpret_abi_return(answer["arguments"],word_expected))
            ok=(answer["arguments"]==ref["arguments"]
                and answer["decoded_probability"]["exact_value"]==ref["p"]
                and answer["endpoint"]["risk_numerator"]==n_expected
                and answer["host_upper_gate_word"]==word_expected==ref["gate_word"]
                and answer["safe_child_upper_mixture"]==ref["grid"]["best_upper_mixture"]
                and answer["integer_gate_margin"]==ref["gate_margin"]
                and answer["rounding_rejection_loss_interval"]==
                    (ref["loss_at_upper"],ref["loss_at_lower"])
                and answer["coarse_rounding_loss_upper"]>=ref["loss_at_lower"])
            if name=="P02_minus_zero":
                ok=ok and answer["decoded_probability"]["negative_zero_preserved"]
            if name=="P10_min_subnormal_false_negative":
                p=answer["decoded_probability"]["exact_value"]
                ok=ok and p==Q(1,1<<1074) and p<request["parent"]
            if name=="P11_all_rounding_layers":
                ok=ok and all(e>0 for e in answer["child_slacks"])
                ok=ok and answer["parent_floor_slack"]>0
                ok=ok and answer["endpoint"]["probability_slack"]>0
                ok=ok and answer["fee_upper"]>1
            if name=="P12_profile_maxima":
                ok=ok and ref["fn"]==56320 and ref["q0"]==ref["q1"]==ref["qp"]==(1<<28)
                ok=ok and answer["left_integer"]<(1<<52) and answer["right_integer"]<=(1<<46)
            saved.append(answer)
            done(name,{"returned":answer,"reference":ref,"passive":compared},bool(ok))
        for name,p,q0,q1,n in (
                ("P13_rational_third_up",Q(1,3),SQ,2*SQ,86),
                ("P14_rational_third_down",Q(1,3),2*SQ,SQ,85)):
            start(name)
            result=call("upper_endpoint",(p,q0,q1),lambda:upper_endpoint(p,q0,q1))
            ref=call("grid_reference",(p,q0,q1),
                lambda:grid_reference(p,q0,q1,check=check,retain=reference_retained))
            done(name,{"result":result,"reference":ref},
                 result["risk_numerator"]==n and
                 result["risk_endpoint_child_mixture"]==ref["best_upper_mixture"])
        invalid_words=(
            ("R15_short_word","3ff000000000000"),
            ("R16_uppercase_word","3FB999999999999A"),
            ("R17_nan","7ff8000000000000"),
            ("R18_infinity","7ff0000000000000"),
            ("R19_negative_subnormal","8000000000000001"),
            ("R20_above_one","3ff0000000000001"),
            ("R21_bool_word",True))
        for name,word in invalid_words:
            start(name)
            error=call("decode_probability_word",word,
                lambda:decode_probability_word(word),ProbabilityInputError)
            done(name,error,True)
        for name,request in request_refusals():
            start(name)
            error=call("prepare_upper_gate",request,
                lambda:prepare_upper_gate(request,check=check,retain=produced),ProbabilityInputError)
            done(name,error,True)
        for name,args in (("R27_probability_over_one",(Q(2),SQ,2*SQ)),
                          ("R28_bool_quantized_child",(Q(1,2),True,SQ))):
            start(name)
            error=call("upper_endpoint",args,lambda:upper_endpoint(*args),ProbabilityInputError)
            done(name,error,True)
        name="R29_invalid_return_words";start(name);errors=[]
        for word in (2,True,7):
            errors.append(call("interpret_abi_return",
                {"arguments":saved[0]["arguments"],"return":word},
                lambda:interpret_abi_return(saved[0]["arguments"],word),ProbabilityInputError))
        done(name,tuple(errors),len(errors)==3)
        name="R30_inconsistent_return";start(name)
        error=call("interpret_abi_return",{"arguments":saved[0]["arguments"],"return":0},
            lambda:interpret_abi_return(saved[0]["arguments"],0),ArithmeticError)
        done(name,error,True)
        for name,stage in (("F31_retainer_after_decode","probability_word_returned"),
                           ("F32_retainer_after_full_answer","upper_gate_returned")):
            start(name);hit=[False];request=fixture()
            def injected(value):
                produced(value)
                if value["stage"]==stage and not hit[0]:
                    hit[0]=True
                    raise OSError("Fixed already-retained callback fault: "+stage)
            error=call("prepare_upper_gate",request,
                lambda:prepare_upper_gate(request,check=check,retain=injected),OSError)
            done(name,{"error":error,"injected":hit[0]},hit[0] is True)
        expected={
            "groups_started":32,"groups_completed":32,"wrapper_attempts":60,
            "wrapper_returned":40,"expected_exceptions":20,
            "reference_grid_completions":14,"reference_grid_points":3598,
            "reference_f64_decodes":12,"producer_final_records":19,
            "word_decodes_returned":14,"quantizations_returned":52,
            "endpoint_returned":13,"gate_computations_returned":13,
            "producer_retention_errors":2}
        expected_calls={
            "prepare_upper_gate":{"attempted":19,"returned":12,"expected_errors":7},
            "reference_request":{"attempted":12,"returned":12,"expected_errors":0},
            "interpret_abi_return":{"attempted":16,"returned":12,"expected_errors":4},
            "upper_endpoint":{"attempted":4,"returned":2,"expected_errors":2},
            "grid_reference":{"attempted":2,"returned":2,"expected_errors":0},
            "decode_probability_word":{"attempted":7,"returned":0,"expected_errors":7}}
        passed=(counts==expected and calls==expected_calls and records==323)
        result={"schema":"risk.visible-f64-upper.qualification.v1",
                "passed":passed,"counts":dict(counts),"expected_counts":expected,
                "calls":calls,"expected_calls":expected_calls,"groups":tuple(results),
                "records_before_summary":records,
                "expected_total_records_if_finalized":325,
                "model_calls":0,"exp_calls":0,"native_calls":0,"smt_calls":0,
                "actual_probability_source_authenticated":False,
                "scope":"synthetic exact arithmetic, independent grid and passive ABI only"}
        record("qualification_result_before_assert",result=result)
        if not passed:
            raise AssertionError("Frozen qualification counts or records differ")
        return result
    except BaseException as error:
        primary={"type":type(error).__name__,"message":str(error)}
        raise
    finally:
        try:
            record("qualification_final",counts=dict(counts),calls=calls,error=primary,
                   records_before_final=records)
        except BaseException:
            # A prior failure remains a failure; do not replace its identity.
            # The outer retainer must retain/latch its own I/O failure too.
            if primary is None:
                raise
