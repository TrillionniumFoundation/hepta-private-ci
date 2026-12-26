"""Twenty fixed synthetic cases; no retained inputs, model, oracle, or numerical tuning."""
from fractions import Fraction as Q
from exact_arithmetic import Invalid,ResourceLimit,Interval,Engine
from geometry_work import Work,LIMITS
from geometry_kernel import geometry,solve,interval_target,gauge_necessary,check_witness

NAMES=(
 "rank_zero_center","rank_zero_separation","near_rank_exact",
 "duplicate_rows_feasible","duplicate_rows_span_separation",
 "interval_interior","interval_outside","interval_straddles",
 "skew_boundary","rank_three_face","rank_four_nine_generators",
 "gauge_width_exclusion","fixed_gauge_witness","reject_forged_witness",
 "reject_bool","reject_zero_width","reject_zero_work_cap","reject_bit_cap",
 "log_one","log_two")
REFERENCE_COUNTS={"witnesses":0,"separators":0,"ordinary_exact_dot_terms":0}


def reference_dot(a,b):
    if len(a)!=len(b):raise AssertionError("Reference dimensions")
    REFERENCE_COUNTS["ordinary_exact_dot_terms"]+=len(a)
    return sum((x*y for x,y in zip(a,b)),Q())


def independent(a,b,t,result):
    """Direct original matrix/box or strict dual witness, not the producer geometry dict."""
    if result["status"]=="exact_real_witness":
        REFERENCE_COUNTS["witnesses"]+=1
        theta=result["theta"]
        return (len(theta)==len(b) and all(abs(x)<=width for x,width in zip(theta,b))
                and all(reference_dot(row,theta)==v for row,v in zip(a,t)))
    if result["status"]=="strictly_outside":
        REFERENCE_COUNTS["separators"]+=1
        v=result["separator"]["normal"]
        h=sum((b[j]*abs(reference_dot(v,tuple(row[j] for row in a))) for j in range(len(b))),Q())
        return reference_dot(v,t)>h
    return False


def run(work,store):
    passed=[];engine=Engine(work);refusals=0
    def case(name,inputs,call,predicate,expected_error=None):
        nonlocal refusals
        if name!=NAMES[len(passed)]:raise AssertionError("Frozen case order")
        work.tick("qual_cases")
        store.save(name+"_INPUT.json",inputs)
        value=None;error=None
        try:value=call()
        except (Invalid,ResourceLimit) as caught:
            error={"type":type(caught).__name__,"message":str(caught)}
        row={"name":name,"value":value,"error":error,"work_counts":dict(work.counts),
             "reference_counts":dict(REFERENCE_COUNTS),"expected_error":expected_error}
        store.save(name+"_RETURN_BEFORE_ASSERT.json",row)
        matched=(error is not None and error["type"]==expected_error) if expected_error is not None else (
            error is None and bool(predicate(value)))
        store.save(name+"_CHECK_BEFORE_ASSERT.json",
                   {"matched":matched,"reference_counts":dict(REFERENCE_COUNTS)})
        if not matched:raise AssertionError(name)
        if expected_error is not None:refusals+=1
        passed.append(name)
    def geometry_case(name,a,b,t,rank,status):
        def call():
            g=geometry(a,b,work)
            return {"geometry":g,"result":solve(g,t,work)}
        case(name,{"a":a,"b":b,"target":t},call,
            lambda x:x["geometry"]["rank"]==rank and x["result"]["status"]==status
                     and independent(a,b,t,x["result"]))
    z=((Q(),Q()),(Q(),Q()));b=(Q(1),Q(1))
    geometry_case(NAMES[0],z,b,(Q(),Q()),0,"exact_real_witness")
    geometry_case(NAMES[1],z,b,(Q(1),Q()),0,"strictly_outside")
    a=((Q(1),Q(1)),(Q(1),Q(1)+Q(1,1<<40)))
    t=tuple(reference_dot(row,(Q(1,4),Q(-1,3))) for row in a)
    geometry_case(NAMES[2],a,b,t,2,"exact_real_witness")
    a=((Q(1),Q(1)),(Q(1),Q(1)))
    geometry_case(NAMES[3],a,b,(Q(1),Q(1)),1,"exact_real_witness")
    geometry_case(NAMES[4],a,b,(Q(1),Q()),1,"strictly_outside")
    a=((Q(1),),);b1=(Q(1),);g=geometry(a,b1,work)
    for name,value,status in (
        (NAMES[5],Interval(Q(-1,4),Q(1,4)),"midpoint_witness"),
        (NAMES[6],Interval(Q(2),Q(3)),"whole_interval_excluded"),
        (NAMES[7],Interval(Q(1,2),Q(2)),"interval_undetermined")):
        case(name,{"a":a,"b":b1,"target":value},
             lambda value=value:interval_target(g,(value,),work),
             lambda x,status=status:x["status"]==status)
    a=((Q(1),Q(1),Q()),(Q(),Q(1),Q(1)));b3=(Q(1),)*3
    geometry_case(NAMES[8],a,b3,(Q(2),Q(1)),2,"exact_real_witness")
    a=((Q(1),Q(),Q(),Q(1)),(Q(),Q(1),Q(),Q(1)),(Q(),Q(),Q(1),Q()))
    geometry_case(NAMES[9],a,(Q(1),)*4,(Q(2),Q(2),Q(1)),3,"exact_real_witness")
    a=tuple(tuple(Q(int(i==j)) for j in range(8))+(Q(1),) for i in range(4))
    b9=(Q(1),)*8+(Q(2),)
    geometry_case(NAMES[10],a,b9,(Q(1,2),Q(-1,2),Q(1,4),Q(-1,4)),4,"exact_real_witness")
    a=((Q(1),Q(1)),(Q(-1),Q(1)));g=geometry(a,(Q(1),Q(2)),work)
    targets=((Q(8),Q()),(Q(),Q(8)))+((Q(),Q()),)*8
    case(NAMES[11],{"geometry":g,"targets":targets},
         lambda:gauge_necessary(g,targets,work),
         lambda x:x["status"]=="all_gauges_excluded" and x["width"]>x["twice_support"])
    a=((Q(1),Q()),(Q(),Q(1)));g=geometry(a,(Q(1),Q(1)),work)
    target=(Q(1,2),Q(-1,2))
    case(NAMES[12],{"geometry":g,"finite_gauge_target":target},
         lambda:solve(g,target,work),lambda x:independent(a,(Q(1),Q(1)),target,x))
    case(NAMES[13],{"a":a,"b":(Q(1),Q(1)),"target":target,"forged":(Q(),Q())},
         lambda:check_witness(a,(Q(1),Q(1)),target,(Q(),Q()),work),
         lambda _:False,expected_error="Invalid")
    case(NAMES[14],{"a":((True,),),"b":b1},
         lambda:geometry(((True,),),b1,work),lambda _:False,expected_error="Invalid")
    case(NAMES[15],{"a":((Q(1),),),"b":(Q(),)},
         lambda:geometry(((Q(1),),),(Q(),),work),lambda _:False,expected_error="Invalid")
    zero_limits={**LIMITS,"arithmetic_attempts":0}
    small=Work(work.deadline,work.emit,zero_limits)
    case(NAMES[16],{"tightened_limits":zero_limits},
         lambda:small.add(Q(1),Q(1)),lambda _:False,expected_error="ResourceLimit")
    store.save("ZERO_CAP_REFUSAL_COUNTS.json",dict(small.counts))
    small=Work(work.deadline,work.emit,bit_cap=4)
    case(NAMES[17],{"tightened_bit_cap":4,"input":Q(1,32)},
         lambda:small.checked(Q(1,32)),lambda _:False,expected_error="ResourceLimit")
    store.save("BIT_CAP_REFUSAL_COUNTS.json",dict(small.counts))
    case(NAMES[18],{"log_input":Interval(Q(1),Q(1))},
         lambda:engine.log(Interval(Q(1),Q(1))),
         lambda x:x.lower==0 and x.upper==0)
    case(NAMES[19],{"log_input":Interval(Q(2),Q(2)),
                   "independent_analytic_bounds":(Q(2,3),Q(3,4))},
         lambda:engine.log(Interval(Q(2),Q(2))),
         lambda x:Q(2,3)<x.lower<=x.upper<Q(3,4) and x.upper-x.lower<Q(1,1<<60))
    result={"passed":True,"fixed_cases":20,"positive_semantic_cases":15,"refusal_cases":refusals,
        "passed_names":passed,"reference_counts":dict(REFERENCE_COUNTS),
        "reference_counts_cover_only_named_dot_terms_and_checks":True,
        "new_model_calls":0,"new_oracle_solves":0,"new_parameter_updates":0,
        "new_data":0,"old_input_archive_reads":0,"new_coefficient_calls":0}
    store.save("QUALIFICATION_RETURN_BEFORE_ASSERT.json",result)
    if len(passed)!=20 or refusals!=5:raise AssertionError("Frozen twenty-case matrix")
    return result
