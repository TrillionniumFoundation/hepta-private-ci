"""Predeclared finite checks. No original archive, training or model call."""
from fractions import Fraction as Q
from exact_arithmetic import Engine, Interval, Invalid, LIMITS, ResourceLimit, Work
from terminal_problem import Problem
from terminal_oracle import evaluate, solve_token
from independent_reference import COUNTS as REFERENCE_COUNTS
from independent_reference import exponential, known_moment, logarithm


def contains(result, reference):
    return result.lower <= reference[0] <= reference[1] <= result.upper


def case(store, name, record, predicate):
    record["reference_work_counts"] = dict(REFERENCE_COUNTS)
    store.save("case_"+name+".json",record)
    store.event("case_before_assert",name=name,record=record)
    if not predicate():
        raise AssertionError("Fixed qualification failed: "+name)


def make(identity,beta,labels,values,visible=None):
    return Problem(identity,tuple(beta),tuple(labels),tuple((Q(x),)*32 for x in values),
                   tuple(Q() for _ in beta) if visible is None else tuple(visible))


def qualify(engine,store):
    rows = []
    tiny = Q(1,1<<288)
    exp_points = (-Q(8),-Q(4),-Q(2),-Q(1),-Q(1,2),-tiny,Q(),tiny,Q(1,2),Q(1),Q(2),Q(4),Q(8))
    for index,x in enumerate(exp_points):
        value = engine.exp(x);reference = exponential(x)
        record = {"input":x,"returned":value,"independent_exact_reference":reference}
        case(store,"exp_"+str(index),record,lambda:contains(value,reference));rows.append(record)
    log_points = (Q(1,256),Q(1,2),1-tiny,Q(1),1+tiny,Q(4,3),Q(2),Q(3),Q(8),Q(256))
    for index,x in enumerate(log_points):
        value = engine.log(Interval(x,x));reference = logarithm(x)
        record = {"input":x,"returned":value,"independent_exact_reference":reference}
        case(store,"log_"+str(index),record,lambda:contains(value,reference));rows.append(record)
    known = (
        (make("single",(Q(1),),(2,),(Q(1,4),)),(Q(1,4),)*32),
        (make("mirror",(Q(1,2),Q(1,2)),(2,2),(Q(),Q(1))), (Q(1,2),)*32),
        (make("max_covariance",(Q(1,4),Q(1,2),Q(1,4)),(2,2,2),(Q(),Q(1),Q())),(Q(1,2),)*32),
        (make("visible_constant",(Q(1,5),Q(3,10),Q(1,2)),(2,2,2),(Q(1,4),)*3,
              (Q(),Q(1,4),Q(1,2))),(Q(1,4),)*32))
    for problem,optimizer in known:
        returned = solve_token(problem,2,engine,store.event)
        reference = known_moment(problem,2,optimizer)
        record = {"result":returned,"known_exact_optimizer":optimizer,"reference":reference,
                  "max_covariance_example_eigenvalue":Q(8) if problem.identity=="max_covariance" else None}
        case(store,problem.identity,record,lambda:contains(returned["optimal_terminal_moment"],reference)
             and returned["utility_gap_upper"]<Q(1,10**18))
        rows.append(record)
    tilted = make("tilted_token",(Q(1,2),Q(1,3),Q(1,6)),(0,1,2),(Q(),Q(1),Q()))
    fixed = tuple(evaluate(tilted,j,(Q(),)*32,engine)["moment"] for j in (0,1,2))
    record = {"same_pixel_action":(Q(),)*32,"moments":fixed,
              "largest_prior_label":0,"strict_best_fixed_pixel_token":1}
    case(store,"tilted_token",record,lambda:fixed[1].upper<min(fixed[0].lower,fixed[2].lower));rows.append(record)
    correlated = make("correlation",(Q(1,2),Q(1,2),Q()),(0,1,2),(Q(),Q(1),Q()))
    actual = evaluate(correlated,0,(Q(),)*32,engine)["moment"]
    deco = tuple(exponential(-Q(k)) for k in (4,3,2,1))
    reference = (sum((v[0] for v in deco),Q())/4,sum((v[1] for v in deco),Q())/4)
    record = {"joint_moment":actual,"incorrect_independent_marginal_moment":reference}
    case(store,"correlation",record,lambda:actual.lower>reference[1]);rows.append(record)
    base = make("valid",(Q(1),),(0,),(Q(),))
    refusal_specs = (
        ("identity",lambda:make("",(Q(1),),(0,),(Q(),)),Invalid),
        ("negative_beta",lambda:make("bad",(-Q(1),Q(2)),(0,1),(Q(),Q())),Invalid),
        ("unnormalized",lambda:make("bad",(Q(1,2),),(0,),(Q(),)),Invalid),
        ("too_many",lambda:make("bad",(Q(1,4),)*4,(0,1,2,3),(Q(),)*4),Invalid),
        ("label",lambda:make("bad",(Q(1),),(10,),(Q(),)),Invalid),
        ("dimension",lambda:Problem("bad",(Q(1),),(0,),((Q(),)*31,),(Q(),)),Invalid),
        ("pixel",lambda:make("bad",(Q(1),),(0,),(Q(2),)),Invalid),
        ("visible",lambda:make("bad",(Q(1),),(0,),(Q(),),(-Q(1),)),Invalid),
        ("unsupported_token",lambda:evaluate(base,1,(Q(),)*32,engine),Invalid),
        ("pixel_action",lambda:evaluate(base,0,(-Q(1),)*32,engine),Invalid),
        ("exp_domain",lambda:engine.exp(Q(9)),Invalid),
        ("log_zero",lambda:engine.log(Interval(Q(),Q())),Invalid),
        ("integer_bits",lambda:engine.work.checked(Q(1<<16384)),ResourceLimit),
        ("reversed_interval",lambda:Interval(Q(2),Q(1)),Invalid))
    refusals = []
    for name,operation,expected in refusal_specs:
        observed = None
        try:operation()
        except BaseException as exc:
            observed={"type":type(exc).__name__,"message":str(exc)}
            matched=isinstance(exc,expected)
        else:matched=False
        record={"name":name,"exception":observed,"counts":dict(engine.work.counts)}
        case(store,"reject_"+name,record,lambda:matched);refusals.append(record)
    for name,deadline,limits in (
        ("work_limit",engine.work.deadline,{**LIMITS,"exp_requests":0}),
        ("deadline",-1,LIMITS)):
        local = Work(deadline=deadline,emit=store.event,limits=limits)
        observed = None
        try:Engine(local).exp(Q())
        except BaseException as exc:
            observed={"type":type(exc).__name__,"message":str(exc)}
            matched=isinstance(exc,ResourceLimit)
        else:matched=False
        record={"name":name,"exception":observed,"separate_attempted_work":dict(local.counts)}
        case(store,"reject_"+name,record,lambda:matched);refusals.append(record)
    result={"passed":True,"fixed_cases":45,"arithmetic_cases":23,
        "known_optimizer_cases":4,"joint_semantic_cases":2,"refusals":refusals,
        "primary_work_counts":dict(engine.work.counts),"reference_work_counts":dict(REFERENCE_COUNTS),"new_model_calls":0,
        "new_original_data_reads":0,"new_neural_optimizer_updates":0,"rows":rows}
    store.save("QUALIFICATION_BEFORE_FINAL_CHECK.json",result)
    if len(rows)!=29 or len(refusals)!=16:
        raise AssertionError("The fixed 45-case matrix differs")
    return result
