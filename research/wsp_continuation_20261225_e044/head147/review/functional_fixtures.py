"""Exact functional counterexamples for the proposed existing-weight edit API.

All arrays are synthetic. No checkpoint, training data, test data, optimizer,
candidate search, or production parameter write is used.
"""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import platform
import struct
import numpy as np


def word(value):
    return struct.pack('<d',float(value)).hex()


def actual_difference(old, new):
    return F(float(new))-F(float(old))


def first_argmax(scores, mask):
    assert len(scores)==len(mask)==6 and all(type(x) is bool for x in mask)
    if not any(mask):
        raise ValueError('no legal action')
    assert all(np.isfinite(float(s)) for s,legal in zip(scores,mask) if legal)
    return min((i for i,legal in enumerate(mask) if legal),key=lambda i:(-scores[i],i))


def main():
    checks={}
    old=np.asarray([float(2**53),-float(2**53)])
    delta=np.asarray([1.0,0.0]);h=np.ones(2)
    saved=np.add(old,delta,dtype=np.float64)
    residual_score=float(old@h+delta@h)
    saved_score=float(saved@h)
    assert residual_score==1.0 and saved_score==0.0
    assert all(actual_difference(a,b)==0 for a,b in zip(old,saved))
    checks['absorbed_weight_addition']={
        'planned_residual_score':residual_score,'actual_saved_weight_score':saved_score,
        'actual_parameter_change':False,
        'meaning':'nonzero requested delta can be absorbed by F64 storage rounding'}

    old=np.asarray([.5,2.0**-55]);delta=np.asarray([-.5,0.0])
    saved=old+delta
    assert all(actual_difference(a,b)==F(float(d)) for a,b,d in zip(old,saved,delta))
    residual_score=float(old@h+delta@h)
    saved_score=float(saved@h)
    assert residual_score==0.0 and saved_score==2.0**-55
    mask=[True,True,False,False,True,True]
    residual_action=first_argmax([0.,residual_score,0.,0.,0.,0.],mask)
    saved_action=first_argmax([0.,saved_score,0.,0.,0.,0.],mask)
    assert residual_action==0 and saved_action==1
    checks['same_delta_different_evaluation_order']={
        'realized_delta_exactly_equals_request':True,'planned_residual_score':residual_score,
        'actual_saved_weight_score':saved_score,'residual_action':residual_action,
        'saved_actor_action':saved_action,
        'meaning':'even exact parameter addition does not make old-output-plus-residual bit equivalent'}

    old=np.float64(-2.0**-55);requested=np.float64(.5)
    saved=np.float64(old+requested)
    exact=actual_difference(old,saved)
    rounded=F(float(saved-old));radius=F(1,2)
    assert rounded==radius and exact>radius
    assert rounded**2<=radius**2<exact**2
    checks['rounded_difference_can_false_accept_ball']={
        'old_word':word(old),'saved_word':word(saved),'requested':str(F(float(requested))),
        'exact_realized_difference':str(exact),'rounded_subtraction_difference':str(rounded),
        'radius':str(radius),'naive_ball_check':True,'exact_ball_check':False,
        'meaning':'lift both saved words to Fraction before subtracting'}

    minus_zero=np.float64(-0.0);added=np.float64(minus_zero+np.float64(0.0))
    assert minus_zero==added and word(minus_zero)!=word(added)
    checks['zero_addition_is_not_generic_bit_identity']={
        'old_word':word(minus_zero),'after_plus_zero_word':word(added),
        'numeric_equal':True,'bit_equal':False,
        'meaning':'zero edit should return the original bytes or copy unchanged words without addition'}

    ideal=F(1)-F(1,2**54)
    exact_scores=[F(0),ideal,F(-2),F(-2),F(-1),F(1)]
    mask=[True,True,False,False,True,True]
    rounded_scores=[float(x) for x in exact_scores]
    ideal_action=first_argmax(exact_scores,mask)
    rounded_action=first_argmax(rounded_scores,mask)
    assert ideal_action==5 and rounded_action==1
    checks['real_order_theorem_needs_float_margin_gate']={
        'ideal_continuation_score':str(ideal),'stored_continuation_score':rounded_scores[1],
        'terminal_score':1.,'real_teacher_action':ideal_action,'F64_action':rounded_action,
        'meaning':'a negative Bellman advantage may round to a tie that favors an earlier continuation index'}

    scores=[0.,100.,3.,3.,-1.,1.]
    mask=[True,False,True,True,True,True]
    assert first_argmax(scores,mask)==2
    try:
        first_argmax(scores,[False]*6)
    except ValueError:
        rejected=True
    else:
        rejected=False
    assert rejected
    checks['legal_mask_and_first_tie']={'illegal_maximum_excluded':True,
        'tied_legal_action':2,'empty_mask_rejected':True}

    advantages=[F(2),F(1)]
    common_scores=[a/F(10) for a in advantages]
    unequal_scores=[advantages[0]/100,advantages[1]]
    assert common_scores[0]>common_scores[1] and unequal_scores[0]<unequal_scores[1]
    checks['scale_must_be_common_and_positive']={'common_positive_preserves_order':True,
        'different_action_scales_can_reverse_order':True,'negative_scale_reverses_terminal_advantage':True}

    result={'schema':'hepta-head147-functional-contract-fixtures-v1','passed':True,
        'scope':'synthetic functional counterexamples and necessary contract conditions',
        'checks':checks,'checkpoint_reads':0,'world_reads':0,'gradient_calls':0,
        'production_parameter_writes':0,'candidate_selection':False,
        'runtime':{'python':platform.python_version(),'numpy':np.__version__},
        'source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    target=Path(__file__).parent/'FUNCTIONAL_FIXTURES.json'
    with target.open('x') as stream:
        json.dump(result,stream,indent=2,sort_keys=True,allow_nan=False)
        stream.write('\n')
    print(json.dumps({'passed':True,'checks':list(checks),'result':str(target)}))


if __name__=='__main__':main()
