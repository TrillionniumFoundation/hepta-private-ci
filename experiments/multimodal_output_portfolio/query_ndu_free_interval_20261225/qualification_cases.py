"""Fixed 21 positive/semantic and 15 refusal cases; no retained data or coefficient call."""
from fractions import Fraction as Q
import traceback
from assembly_arithmetic import (AssemblyWork, Coefficients, Engine, Interval, Invalid,
    ResourceLimit, PRICE, sqrt_interval, tanh_square, cubic_point, h1_point, h1, pooled)
from assembly_analysis import assemble
from qualification_reference import Reference

WIDTH=Q(1,1<<60)
C=Coefficients(Q(1,10),Q(1,40),Q(1,5))
CASE_NAMES=(
 "sqrt_zero","sqrt_one","sqrt_two","sqrt_nine_sixteenths",
 "tanh_zero","tanh_crosses_zero","tanh_negative_interval",
 "cubic_zero","cubic_positive","cubic_negative","cubic_known_half",
 "h1_endpoint_zero","h1_endpoint_one","h1_equal_children","h1_half_unequal",
 "h1_quarter_unequal","h1_rare_event","h1_monotone_intervals",
 "pooled_constant","pooled_unequal","synthetic_fee_assembly",
 "reject_negative_sqrt","reject_float_sqrt","reject_tanh_domain","reject_negative_cubic_rho",
 "reject_negative_probability","reject_bool_probability","reject_missing_possible_child",
 "reject_present_impossible_child","reject_child_box","reject_coefficient_box",
 "reject_coefficient_type","reject_reversed_interval","reject_log_zero",
 "reject_zero_work_cap","reject_elapsed_deadline")


def overlap(value,reference):
    return value.lower<=reference[1] and reference[0]<=value.upper


def precise(value,reference):
    return (overlap(value,reference) and value.upper-value.lower<=WIDTH
            and reference[1]-reference[0]<=WIDTH)


class Prefix:
    def __init__(self,store,name):self.store=store;self.name=name
    def save(self,name,value):self.store.save(self.name+"/"+name,value)


def run(work,engine,store):
    reference=Reference(work.deadline,store.event)
    names=[];records=[];auxiliary=[]
    def case(name,inputs,call,predicate):
        if name!=CASE_NAMES[len(names)] or not callable(predicate):
            raise Invalid("Fixed case order and callable predicate")
        work.tick("qual_case_attempts")
        store.save("cases/"+name+"/INPUT.json",inputs)
        before=dict(work.counts);rbefore=dict(reference.counts)
        value=None;error=None
        try:value=call()
        except BaseException as caught:
            error={"type":type(caught).__name__,"message":str(caught),
                   "traceback":traceback.format_exc()}
        row={"name":name,"input":inputs,"value":value,"error":error,
             "work_before":before,"work_after":dict(work.counts),
             "reference_before":rbefore,"reference_after":dict(reference.counts)}
        store.save("cases/"+name+"/RETURN_BEFORE_ASSERT.json",row)
        if not predicate(value,error):raise AssertionError("Fixed case failed: "+name)
        store.save("cases/"+name+"/CASE_RESULT.json",{"passed":True,"name":name})
        names.append(name);records.append(row)

    def numerical(call,ref):
        a=call();b=ref()
        return {"actual":a,"reference":b}
    good=lambda value,error:error is None and precise(value["actual"],value["reference"])
    for name,x in (("sqrt_zero",Q()),("sqrt_one",Q(1)),
                   ("sqrt_two",Q(2)),("sqrt_nine_sixteenths",Q(9,16))):
        case(name,{"x":x},lambda x=x:numerical(lambda:sqrt_interval(x,engine),
             lambda:reference.sqrt(x)),good)
    for name,a,b in (("tanh_zero",Q(),Q()),("tanh_crosses_zero",Q(-1,4),Q(1,4)),
                     ("tanh_negative_interval",Q(-3,4),Q(-1,4))):
        def call(a=a,b=b):
            return numerical(lambda:tanh_square(Interval(a,b),engine),
                             lambda:reference.tanh_square((a,b)))
        # A non-point input has genuine width; do not apply the point width gate.
        case(name,{"interval":(a,b)},call,
             lambda v,e:e is None and overlap(v["actual"],v["reference"])
                 and v["actual"].lower>=0 and v["actual"].upper<=1)
    exact_half=(1+C.rho)/2+C.cubic/8
    for name,rhs in (("cubic_zero",Q()),("cubic_positive",Q(3,5)),
                     ("cubic_negative",Q(-1,5)),("cubic_known_half",exact_half)):
        case(name,{"rhs":rhs,"coefficients":C},
             lambda rhs=rhs:numerical(lambda:cubic_point(rhs,C.rho,C.cubic,engine),
                                     lambda:reference.cubic(rhs,C.rho,C.cubic)),good)
    hcases=(
      ("h1_endpoint_zero",(Q(1,2),None),Q(0)),
      ("h1_endpoint_one",(None,Q(1,2)),Q(1)),
      ("h1_equal_children",(Q(1,2),Q(1,2)),Q(1,2)),
      ("h1_half_unequal",(Q(3,10),Q(7,10)),Q(1,2)),
      ("h1_quarter_unequal",(Q(-1,10),Q(4,5)),Q(1,4)),
      ("h1_rare_event",(Q(1,4),Q(3,4)),Q(1,1<<40)))
    for name,children,p in hcases:
        def call(children=children,p=p,name=name):
            result=numerical(lambda:h1_point(children,p,C,engine),
                lambda:reference.h1(children,p,(C.rho,C.cubic,C.amplitude)))
            if name=="h1_half_unequal":
                mean=sum(w*x for w,x in zip((1-p,p),children))
                result["omitted_tanh_risk"]=reference.cubic(mean,C.rho,C.cubic)
            return result
        case(name,{"children":children,"p":p,"coefficients":C},call,
             lambda v,e,name=name:good(v,e) and (name!="h1_half_unequal"
                 or v["actual"].upper<v["omitted_tanh_risk"][0]))
    def interval_call():
        children=(Interval(Q(1,5),Q(3,10)),Interval(Q(1,2),Q(7,10)))
        actual=h1(children,Q(1,3),C,engine)
        refs=[reference.h1(pair,Q(1,3),(C.rho,C.cubic,C.amplitude)) for pair in
              ((Q(1,5),Q(1,2)),(Q(1,4),Q(3,5)),(Q(3,10),Q(7,10)))]
        return {"actual":actual,"reference_low_mid_high":refs}
    case("h1_monotone_intervals",{"p":Q(1,3),"coefficients":C},interval_call,
         lambda v,e:e is None and v["actual"].lower<=v["reference_low_mid_high"][0][1]
             and v["actual"].upper>=v["reference_low_mid_high"][2][0]
             and overlap(v["actual"],v["reference_low_mid_high"][1]))
    case("pooled_constant",{"values":(Q(1,2),Q(1,2))},
         lambda:{"actual":pooled((Interval(Q(1,2),Q(1,2)),)*2,engine),
                 "reference":(Q(1,2),Q(1,2))},good)
    case("pooled_unequal",{"values":(Q(1,3),Q(2,3))},
         lambda:numerical(lambda:pooled((Interval(Q(1,3),Q(1,3)),
                    Interval(Q(2,3),Q(2,3))),engine),lambda:reference.pooled((Q(1,3),Q(2,3)))),good)
    def synthetic():
        a,b=reference.exp(Q(-2));moment=Interval(a,b)
        keys=("static_context0_event0","static_context1_event0",
              "query_context0_event0","query_context0_event1",
              "query_context1_event0","query_context1_event1")
        data={"histories":{k:{"moment":moment} for k in keys},
              "probability_rows":({"p_original_fraction":Q(1,4)},{"p_original_fraction":Q(3,4)}),
              "baseline":Q(1,2)}
        actual=assemble(data,(C,C),engine,Prefix(store,"synthetic_assembly"))
        y=reference.cubic(Q(1,2)-18*PRICE,C.rho,C.cubic)
        correct=(y[0]-19*PRICE,y[1]-19*PRICE)
        wrong=reference.cubic(Q(1,2),C.rho,C.cubic)
        wrong=(wrong[0]-37*PRICE,wrong[1]-37*PRICE)
        return {"actual":actual,"query_reference":correct,"wrong_flat_fee_reference":wrong,
                "external_exact":Q(1,2)-37*PRICE,"static_exact":Q(1,2)-19*PRICE,
                "input_kind":"synthetic moment intervals, zero old files"}
    def synthetic_ok(v,e):
        if e is not None:return False
        a=v["actual"];ext=a["free_query_external_ce"];sta=a["free_static_ndu"]
        return (precise(a["free_query_ndu"],v["query_reference"])
            and ext.lower<=v["external_exact"]<=ext.upper
            and sta.lower<=v["static_exact"]<=sta.upper
            and v["query_reference"][0]>v["wrong_flat_fee_reference"][1]
            and a["supplied_free_terminal_intervals"]==6
            and a.get("retained_terminal_results_reused",0)==0)
    case("synthetic_fee_assembly",{"terminal_CE":Q(1,2),"p":(Q(1,4),Q(3,4)),
                                "future_fee":18*PRICE,"current_fee":19*PRICE},synthetic,synthetic_ok)
    def refused(kind):
        return lambda value,error:value is None and error is not None and error["type"]==kind
    invalids=(
      ("reject_negative_sqrt",lambda:sqrt_interval(Q(-1),engine)),
      ("reject_float_sqrt",lambda:sqrt_interval(.25,engine)),
      ("reject_tanh_domain",lambda:tanh_square(Interval(Q(-5),Q(0)),engine)),
      ("reject_negative_cubic_rho",lambda:cubic_point(Q(1),Q(-1,10),Q(1,10),engine)),
      ("reject_negative_probability",lambda:h1_point((Q(0),Q(0)),Q(-1),C,engine)),
      ("reject_bool_probability",lambda:h1_point((Q(0),Q(0)),True,C,engine)),
      ("reject_missing_possible_child",lambda:h1_point((Q(0),None),Q(1,2),C,engine)),
      ("reject_present_impossible_child",lambda:h1_point((Q(0),Q(0)),Q(0),C,engine)),
      ("reject_child_box",lambda:h1_point((Q(-1),Q(0)),Q(1,2),C,engine)),
      ("reject_coefficient_box",lambda:h1_point((Q(0),Q(0)),Q(1,2),
                  Coefficients(Q(1,10),Q(1,40),Q(1,2)),engine)),
      ("reject_coefficient_type",lambda:h1_point((Q(0),Q(0)),Q(1,2),
                  (C.rho,C.cubic,C.amplitude),engine)),
      ("reject_reversed_interval",lambda:Interval(Q(1),Q(0))),
      ("reject_log_zero",lambda:engine.log(Interval(Q(0),Q(1)))))
    for name,call in invalids:
        case(name,{"expected":"Invalid","fixed_case":name},call,refused("Invalid"))
    def auxiliary_refusal(kind):
        limits=dict(work.limits)
        if kind=="cap":limits["sqrt_requests"]=0
        auxiliary_work=AssemblyWork(deadline=work.deadline if kind=="cap" else -1,
                                   emit=store.event,limits=limits)
        try:return sqrt_interval(Q(1),Engine(auxiliary_work))
        finally:
            row={"kind":kind,"counts":dict(auxiliary_work.counts),"limits":dict(auxiliary_work.limits)}
            auxiliary.append(row);store.save("auxiliary_"+kind+".json",row)
    case("reject_zero_work_cap",{"sqrt_cap":0},lambda:auxiliary_refusal("cap"),refused("ResourceLimit"))
    case("reject_elapsed_deadline",{"deadline":-1},lambda:auxiliary_refusal("deadline"),refused("ResourceLimit"))
    result={"passed":True,"role":"qualify","fixed_cases":36,"positive_semantic_cases":21,
            "refusal_cases":15,"passed_names":names,"case_records":records,
            "work_counts":dict(work.counts),"reference_counts":dict(reference.counts),
            "auxiliary_refusal_work":auxiliary,"new_coefficient_calls":0,"new_model_calls":0,
            "new_terminal_oracle_calls":0,"old_input_archive_reads":0,"new_data":0,
            "new_parameter_updates":0,"candidate_interval_width_gate":WIDTH,
            "reference_interval_overlap_is_finite_qualification_not_an_IEEE_error_theorem":True}
    store.save("QUALIFICATION_BEFORE_FINAL_CHECK.json",result)
    if names!=list(CASE_NAMES) or work.counts["qual_case_attempts"]!=36:
        raise AssertionError("Complete fixed qualification matrix")
    return result
