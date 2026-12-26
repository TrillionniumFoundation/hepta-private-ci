"""Twelve fixed synthetic readout contract cases. No saved data, model or exp.
One 2-row, 1-feature normalization/ridge qualification solve; no candidate fit.
All cases execute once in this exact order or stop with the first saved error.
"""
import copy
import math
import struct
from fractions import Fraction
import numpy as np
import pen_stop_readout as core
from pen_stop_readout_saved import admit_saved_test
from pen_constrained_backoff import gate

DATA = "11"*32
TARGET_WORDS = ["000000000000f03f","25f494c08503b53f","76530de03f997b3f"]
NAMES = (
    "sum_over_eight_and_F32_subnormal_ties",
    "nonfinite_or_nonword_state_rejected_before_feature_work",
    "three_distinct_stop_heads_and_lowest_class_tie",
    "nonzero_sum_last_head_uses_separate_F64_operations",
    "wrong_head_wire_identity_rejected",
    "nine_targets_preserve_each_output_and_joint_correctness",
    "joint_best_with_worse_right_risk_is_filtered",
    "clipping_and_lowest_action_tie_match_independent_reference",
    "two_row_ridge_keeps_intercept_and_constant_feature_floor",
    "risk_artifact_for_another_head_rejected",
    "calibration_and_full_freeze_required_before_test",
    "joint_gain_alone_fails_original_per_output_gate",
)

def _need(ok,name):
    if not ok:raise AssertionError(name)

def _reject(call,message,work):
    work["expected_rejection_attempts"]+=1
    try:call()
    except ValueError as exc:
        _need(str(exc)==message,"exact_rejection:"+message)
        work["expected_rejection_returns"]+=1
        return
    raise AssertionError("missing_rejection:"+message)

def _head_wire(blocks):
    return (core.HEAD_MAGIC+bytes.fromhex(core.MODEL_SHA)+bytes.fromhex(DATA)+
            bytes.fromhex(core.CONTRACT_SHA)+struct.pack("<1758d",*
                [v for b in blocks for v in b]))

def _blocks():
    return [[0.0]*48+[1.0]*48+[0.0]*490 for _ in range(3)]

def _risk_wire(head,values):
    weights=[0.0]*1737
    for a,value in enumerate(values):weights[a*193+192]=value
    return (core.RISK_MAGIC+bytes.fromhex(core.MODEL_SHA)+bytes.fromhex(DATA)+
            bytes.fromhex(core.pin(head)["sha256"])+bytes.fromhex(core.CONTRACT_SHA)+
            struct.pack("<2121d",*([0.0]*192+[1.0]*192+weights)))

def _reference(scores,minimum):
    clipped=[]
    for a in range(3):
        clipped.extend([max(minimum,min(1.0,scores[3*a])),
                        max(0.0,min(1.0,scores[3*a+1])),
                        max(0.0,min(1.0,scores[3*a+2]))])
    allowed=[a for a in range(3) if clipped[3*a+1]<=clipped[7] and
             clipped[3*a+2]<=clipped[8]]
    best=min(allowed,key=lambda a:(clipped[3*a],a))
    return best,clipped,allowed

def _case(index,checkpoint,work):
    arithmetic=core.fresh_work();work["case_arithmetic"].append(arithmetic)
    if index==0:
        words=[0]*48
        words[:6]=[0x41000000,0x80000000,4,12,0x8000000c,0x7f7fffff]
        words[24]=0x40000000
        got=core.state_feature(words,arithmetic)
        bits=[struct.unpack("<I",struct.pack("<f",x))[0] for x in got]
        _need(bits[:6]==[0x3f800000,0x80000000,0,2,0x80000002,0x7dffffff]
              and bits[24]==0x40000000,"exact_power_two_rounding_and_last")
    elif index==1:
        for bad in (0x7f800000,0x7fc00001,-1,2**32,True):
            words=[0]*48;words[0]=bad
            _reject(lambda:core.state_feature(words,arithmetic),
                    "48_finite_sum_last_F32_words",work)
        _need(arithmetic==core.fresh_work(),"reject_before_arithmetic")
    elif index==2:
        blocks=_blocks()
        for a in range(3):
            blocks[a][96+a*49+48]=1.0
            blocks[a][96+9*49+48]=1.0
        heads=core.StopHeads(_head_wire(blocks),DATA)
        for a,stop in enumerate(core.STOPS):
            selected,words=heads.predict(stop,[0]*48,arithmetic)
            _need(selected==a and words[a]==struct.pack("<d",1.0).hex(),"stop_head_order")
        # Class nine ties the selected class; the lower class index must win.
    elif index==3:
        blocks=_blocks();blocks[0][96+49]=1.0;blocks[0][96+49+24]=2.0
        heads=core.StopHeads(_head_wire(blocks),DATA)
        words=[0]*48;words[0]=0x41000000;words[24]=0x40000000
        selected,scores=heads.predict(4,words,arithmetic)
        _need(selected==1 and scores[1]==struct.pack("<d",5.0).hex()
              and arithmetic["head_multiplies"]==480
              and arithmetic["head_additions"]==480,"nonzero_readout_graph")
    elif index==4:
        raw=_head_wire(_blocks())
        _reject(lambda:core.StopHeads(raw[:-1],DATA),"bound_three_head_artifact",work)
        _reject(lambda:core.StopHeads(raw,"22"*32),"bound_three_head_artifact",work)
        bad=bytearray(raw);bad[72]^=1
        _reject(lambda:core.StopHeads(bytes(bad),DATA),"bound_three_head_artifact",work)
        _reject(lambda:core.StopHeads(raw,DATA).predict(5,[0]*48,arithmetic),
                "one_fixed_stop_head",work)
    elif index==5:
        classes=np.zeros((256,3,2),dtype="u1");labels=np.zeros((256,2),dtype="u1")
        classes[0]=[[0,0],[1,0],[0,1]]
        classes[1]=[[1,1],[1,0],[0,0]]
        target=core.risk_targets(classes,labels,TARGET_WORDS)
        v=core.target_values(TARGET_WORDS)
        _need(target[0].tolist()==[v[2],0.0,0.0,v[1],1.0,0.0,v[1],0.0,1.0]
              and target[1].tolist()==[v[0],1.0,1.0,v[1],1.0,0.0,v[2],0.0,0.0],
              "same_head_correctness_and_risk_target_order")
    elif index==6:
        head=_head_wire(_blocks())
        values=[0.01,0.1,0.9, 0.02,0.2,0.1, 0.5,0.2,0.2]
        risk=core.RiskCritic(_risk_wire(head,values),core.pin(head),DATA,TARGET_WORDS)
        actual=risk.predict([0]*192,arithmetic)
        _need(actual["selected"]==1 and actual["estimated_feasible_actions"]==[1,2]
              and actual["certified_risk"] is False,"per_output_constraint_not_joint_only")
    elif index==7:
        values=[-1.0,-2.0,4.0, -2.0,0.0,1.0, 3.0,2.0,5.0]
        result=core.choose(values,0.125,arithmetic)
        _need(result==_reference(values,0.125) and result[0]==0,
              "independent_fixed_controller_reference")
        bad=list(values);bad[2]=math.nan
        _reject(lambda:core.choose(bad,0.125,arithmetic),"finite_nine_risk_scores",work)
    elif index==8:
        solve={};work["synthetic_ridge_attempts"]+=1
        mean,scale,weights,residual=core._ridge(
            np.asarray([[2.0],[2.0]],dtype="<f8"),
            np.asarray([[0.0],[1.0]],dtype="<f8"),checkpoint,solve)
        work["synthetic_ridge_returns"]+=1;work["synthetic_ridge"]=solve
        _need(mean.tolist()==[2.0] and scale.tolist()==[1e-6]
              and weights.tolist()==[[0.0,0.5]] and residual==0.0
              and solve["attempts"]==solve["returns"]==1,
              "constant_feature_and_unpenalized_intercept")
    elif index==9:
        head=_head_wire(_blocks());raw=_risk_wire(head,[0.5,0.0,0.0]*3)
        other=_blocks();other[0][96]=1.0
        _reject(lambda:core.RiskCritic(raw,core.pin(_head_wire(other)),DATA,TARGET_WORDS),
                "same_final_head_risk_artifact",work)
        bad=bytearray(raw);bad[104]^=1
        _reject(lambda:core.RiskCritic(bytes(bad),core.pin(head),DATA,TARGET_WORDS),
                "same_final_head_risk_artifact",work)
    elif index==10:
        names=("FAMILY.json","HEADS.bin","RISK.bin","FIT.json","CALIBRATION.json","SELECTION.json")
        writes=[dict(name=name,returned=True) for name in names]
        inputs=dict(test_rows=0,attempts=[])
        _need(admit_saved_test(dict(adopted=True),writes,inputs),"complete_freeze")
        _reject(lambda:admit_saved_test(dict(adopted=False),writes,inputs),
                "frozen_sole_candidate_before_first_test_read",work)
        bad=copy.deepcopy(writes);bad[1]["returned"]=False
        _reject(lambda:admit_saved_test(dict(adopted=True),bad,inputs),
                "frozen_sole_candidate_before_first_test_read",work)
        _reject(lambda:admit_saved_test(dict(adopted=True),writes,
            dict(test_rows=0,attempts=[dict(name="science/test_00.jsonl")])),
            "frozen_sole_candidate_before_first_test_read",work)
    elif index==11:
        old=[[1,1],[1,0],[0,0],[0,0]]
        proposed=[[0,1],[0,1],[0,0],[0,0]]
        atoms=[Fraction(1),Fraction(1,8),Fraction(1,64)]
        qwork=dict(vertex_rows=0,coefficient_terms=0,error_terms=0)
        first=gate(old,proposed,atoms,atoms,checkpoint,qwork)
        second=gate(old,[[0,0]]*4,atoms,atoms,checkpoint,qwork)
        _need(first["strict_moment_improvement"] and not first["quality_passed"]
              and first["per_output_error_support"][1]>0 and second["quality_passed"],
              "unchanged_per_output_and_strict_moment_gate")
        work["synthetic_quality_work"]=qwork
    else:
        raise AssertionError("fixed_twelve_case_index")

def run_cases(checkpoint,work):
    _need(callable(checkpoint) and type(work) is dict and not work,"fresh_qualification")
    work.update(attempted=[],complete=[],first_error=None,passed=False,
        expected_rejection_attempts=0,expected_rejection_returns=0,
        synthetic_ridge_attempts=0,synthetic_ridge_returns=0,
        synthetic_ridge=None,synthetic_quality_work=None,case_arithmetic=[])
    try:
        for index,name in enumerate(NAMES):
            checkpoint();work["attempted"].append(name)
            _case(index,checkpoint,work);work["complete"].append(name);checkpoint()
        _need(work["expected_rejection_attempts"]==work["expected_rejection_returns"]==15
              and work["synthetic_ridge_attempts"]==work["synthetic_ridge_returns"]==1,
              "fixed_qualification_call_counts")
        work["passed"]=True
        return dict(schema="hepta.pen-pair.stop-readout-cases.v1",passed=True,
                    cases=list(NAMES),candidate_fits=0,model_calls=0,exp_calls=0)
    except BaseException as exc:
        work["first_error"]=dict(type=type(exc).__name__,message=str(exc)[:2000])
        raise
