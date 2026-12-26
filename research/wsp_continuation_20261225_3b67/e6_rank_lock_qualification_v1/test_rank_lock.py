"""Fixed synthetic rank-lock menu; prepare-only until separately approved.
Hand words and exact expected gaps; no real rows, RN calls or model imports.
"""
from fractions import Fraction
from rn64_reference import ContractError
from rank_lock import continuation_rank_lock

S = 1 << 63
ONE = 0x3ff0000000000000
HALF = 0x3fe0000000000000
TWO = 0x4000000000000000
P52 = 0x3cb0000000000000
BIG = 0x7fb0000000000000
PAIR_NORMAL = 0x3cf3000000000000  # hand value 19 * 2**-52
D = Fraction(1, 1 << 1074)
E0 = Fraction(19, 1 << 53) + D
P0 = Fraction(19, 1 << 52) + 2 * D
E1 = Fraction(19, 1 << 52) + D
EBIG = Fraction(19 << 967) + D
F52 = Fraction(1, 1 << 52)
STATE = {"invoked": False, "api_started": 0, "returned": 0, "refused": 0,
         "proved": 0, "unproved": 0, "comparisons": 0, "rows": [], "pending": None}

# expected comparison: other, strict, exact gap, uniform, dominance, basis, proved
U = "uniform_rounding_margin"
C = "componentwise_monotonicity"
N = "not_proved"
CASES = (
 ("known_rounding_counterexample", (0,ONE+1,0), (P52,S|ONE,0), 1,(1,2),1,
  False,E1, ((2,False,Fraction(0),False,False,N,False),)),
 ("weak_exact_bound", (PAIR_NORMAL,0,0), (2,0,0),1,(1,2),0,
  True,E0, ((2,False,P0,True,True,U,True),)),
 ("strict_exact_bound", (0,PAIR_NORMAL,0), (0,2,0),2,(1,2),0,
  False,E0, ((1,True,P0,False,False,N,False),)),
 ("strict_above_bound", (0,PAIR_NORMAL,0), (0,3,0),2,(1,2),0,
  True,E0, ((1,True,P0+D,True,False,U,True),)),
 ("identical_function_low_index", (ONE,ONE,0), (0,0,0),1,(1,2),0,
  True,E0, ((2,False,Fraction(0),False,True,C,True),)),
 ("identical_function_high_index", (ONE,ONE,0), (0,0,0),2,(1,2),0,
  False,E0, ((1,True,Fraction(0),False,False,N,False),)),
 ("tiny_componentwise_low_index", (1,0,0), (0,0,0),1,(1,2),0,
  True,E0, ((2,False,D,False,True,C,True),)),
 ("tiny_componentwise_high_index", (0,1,0), (0,0,0),2,(1,2),0,
  False,E0, ((1,True,D,False,False,N,False),)),
 ("tradeoff_uniform_only", (ONE,0,0), (S|HALF,0,0),1,(1,2),0,
  True,E0, ((2,False,Fraction(1,2),True,False,U,True),)),
 ("three_actions_mixed_proofs", (0,PAIR_NORMAL,PAIR_NORMAL),(0,3,3),2,(1,2,3),0,
  True,E0, ((1,True,P0+D,True,False,U,True),(3,False,Fraction(0),False,True,C,True))),
 ("one_unproved_among_three", (0,ONE+1,S|ONE),(P52,S|ONE,0),1,(1,2,3),1,
  False,E1, ((2,False,Fraction(0),False,False,N,False),(3,False,1+F52,True,True,U,True))),
 ("single_legal_Q", (0,0,ONE),(0,0,0),3,(3,),0, True,E0, ()),
 ("maximum_scale", (BIG,0,0),(0,0,0),1,(1,2),1020,
  True,EBIG, ((2,False,Fraction(1<<1020),True,True,U,True),)),
 ("signed_zero_components", (S,0,0),(ONE,ONE,0),1,(1,2),0,
  True,E0, ((2,False,Fraction(0),False,True,C,True),)),
)

REFUSALS = (
 ("u_not_tuple", ([0,0,0],(0,0,0),1,(1,2),0)),
 ("bias_extent", ((0,0,0),(0,0),1,(1,2),0)),
 ("word_bool", ((False,0,0),(0,0,0),1,(1,2),0)),
 ("word_nan", ((0x7ff8000000000000,0,0),(0,0,0),1,(1,2),0)),
 ("word_inf", ((0,0,0),(0,0x7ff0000000000000,0),1,(1,2),0)),
 ("exponent_bool", ((0,0,0),(0,0,0),1,(1,2),True)),
 ("exponent_negative", ((0,0,0),(0,0,0),1,(1,2),-1)),
 ("exponent_above_domain", ((0,0,0),(0,0,0),1,(1,2),1021)),
 ("unused_u_exceeds_scale", ((0,0,TWO),(0,0,0),1,(1,),0)),
 ("bias_exceeds_scale", ((0,0,0),(TWO,0,0),1,(1,2),0)),
 ("legal_not_tuple", ((0,0,0),(0,0,0),1,[1,2],0)),
 ("legal_empty", ((0,0,0),(0,0,0),1,(),0)),
 ("legal_duplicate", ((0,0,0),(0,0,0),1,(1,1),0)),
 ("legal_unsorted", ((0,0,0),(0,0,0),1,(2,1),0)),
 ("legal_bool", ((0,0,0),(0,0,0),1,(True,2),0)),
 ("legal_noncontinuation", ((0,0,0),(0,0,0),1,(1,4),0)),
 ("old_action_bool", ((0,0,0),(0,0,0),True,(1,2),0)),
 ("old_action_not_legal", ((0,0,0),(0,0,0),3,(1,2),0)),
)

def require(ok, message):
    if not ok:
        raise AssertionError(message)

def wire(value):
    if type(value) is Fraction:
        return {"numerator":str(value.numerator),"denominator":str(value.denominator)}
    if type(value) is dict:
        return {k:wire(v) for k,v in value.items()}
    if type(value) in (tuple,list):
        return [wire(v) for v in value]
    if type(value) in (str,int,bool) or value is None:
        return value
    raise TypeError("unexpected result type")

TOP_KEYS = {"whole_domain_continuation_order_proved","parameter_first_word",
 "parameter_last_word","old_action","legal_q","component_error_bound","comparisons",
 "RN_operations_executed","model_calls","parameter_writes","quality_evaluated","scope"}
ROW_KEYS = {"other","strict_required","exact_center_margin","pair_error_bound",
 "uniform_margin_pass","componentwise_dominance_pass","proof_basis","proved"}
SCOPE = "specified two-RN program on supplied fixed u and bias words"

def run_fixed_menu():
    require(not STATE["invoked"], "this fixed menu may be invoked only once")
    STATE["invoked"] = True
    bases = {U:0,C:0,N:0}
    STATE["proof_bases"] = bases
    for case in CASES:
        name,u,b,old,legal,e,proved,error,expected_rows = case
        STATE["api_started"] += 1
        STATE["pending"] = {"id":name,"kind":"expected_return"}
        value = continuation_rank_lock(u,b,old,legal,e)
        STATE["returned"] += 1
        STATE["pending"]["actual_return"] = wire(value)
        require(type(value) is dict and set(value)==TOP_KEYS, name+": result keys")
        require(value["whole_domain_continuation_order_proved"] is proved, name+": proof classification")
        require(value["parameter_first_word"]==0 and value["parameter_last_word"]==((e+1026)<<52),
                name+": declared interval")
        require(value["old_action"]==old and value["legal_q"]==legal, name+": action identity")
        require(type(value["component_error_bound"]) is Fraction and value["component_error_bound"]==error,
                name+": exact absolute bound")
        require(value["RN_operations_executed"]==0 and value["model_calls"]==0
                and value["parameter_writes"]==0 and value["quality_evaluated"] is False
                and value["scope"]==SCOPE, name+": scope")
        actual=value["comparisons"]
        require(type(actual) is tuple and len(actual)==len(expected_rows), name+": comparison count")
        for row,expect in zip(actual,expected_rows):
            other,strict,gap,uniform,dominance,basis,passed=expect
            require(type(row) is dict and set(row)==ROW_KEYS, name+": comparison keys")
            require(row["other"]==other and row["strict_required"] is strict, name+": tie direction")
            require(type(row["exact_center_margin"]) is Fraction and row["exact_center_margin"]==gap,
                    name+": exact hand margin")
            require(row["pair_error_bound"]==2*error, name+": pair bound")
            require(row["uniform_margin_pass"] is uniform
                    and row["componentwise_dominance_pass"] is dominance
                    and row["proof_basis"]==basis and row["proved"] is passed, name+": hand basis")
            STATE["comparisons"] += 1
            bases[row["proof_basis"]] += 1
        STATE["proved" if proved else "unproved"] += 1
        STATE["rows"].append({"id":name,"returned":True,"actual":wire(value)})
        STATE["pending"] = None

    for name,args in REFUSALS:
        STATE["api_started"] += 1
        STATE["pending"] = {"id":name,"kind":"expected_contract_refusal"}
        try:
            unexpected = continuation_rank_lock(*args)
        except ContractError:
            STATE["refused"] += 1
            STATE["rows"].append({"id":name,"refused":True})
            STATE["pending"] = None
        else:
            STATE["pending"]["unexpected_return"] = wire(unexpected)
            raise AssertionError(name+": required refusal missing")
    actual_counts=(STATE["api_started"],STATE["returned"],STATE["refused"],
                   STATE["proved"],STATE["unproved"],STATE["comparisons"])
    require(actual_counts==(32,14,18,9,5,15), "fixed hand menu counts")
    require(bases=={U:6,C:4,N:5}, "fixed hand proof basis counts")
    return {"passed":True,"api_requests":STATE["api_started"],"returned":STATE["returned"],
            "expected_contract_refusals":STATE["refused"],
            "proved_supplied_program_cases":STATE["proved"],
            "unproved_supplied_program_cases":STATE["unproved"],
            "pair_comparisons":STATE["comparisons"],"proof_bases":bases,
            "rows":STATE["rows"],"RN_operations_executed":0,"model_calls":0,
            "Core_calls":0,"native_calls":0,"parameter_writes":0,
            "actual_rows_read":0,"TRAIN_TEST_access":False,"PMF_calls":0,
            "fit_calls":0,"threshold_queries":0,"decision":None,
            "quality_evaluated":False,"adoption_authorized":False,
            "scope":"Fixed synthetic mathematical rank-lock qualification only"}

