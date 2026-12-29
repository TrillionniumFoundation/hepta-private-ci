"""The fixed 49-case matrix, with all returned values retained before assertions."""
from dataclasses import replace
from fractions import Fraction as Q
from head_qp_bridge import (HeadDirection, HeadRequest, admit as admit_head,
    check_candidate,column_problem,convert_direction,proposals,solve_head)
from qp_active_set import solve
from qp_arithmetic import Invalid, Limited, Work
from qp_face_reference import COUNTS as REF_COUNTS
from qp_face_reference import all_faces,dot,total
from qp_fixtures import head_request,known_nine,small
from qp_problem import Problem,Solution


def save_case(store,name,record,predicate):
    store.save("case_"+name+".json",record)
    store.event("qualification_case_before_assert",name=name,record=record)
    if not callable(predicate):raise TypeError("A callable qualification predicate is required")
    if not predicate():raise AssertionError("Fixed Gram-QP case failed: "+name)


def known_check(problem,d,lam):
    """REF_COUNTS tracks wrapped operations, not every direct Fraction expression."""
    hd=tuple(dot(row,d) for row in problem.h)
    slack=tuple(b-dot(row,d) for row,b in zip(problem.a,problem.b))
    residual=tuple(problem.g[i]-hd[i]-total(lam[j]*problem.a[j][i]
        for j in range(len(lam))) for i in range(len(d)))
    return {"primal":slack,"dual":lam,"stationarity":residual,
            "complementarity":tuple(x*y for x,y in zip(lam,slack))}


def scoped_head_admission(request,work):
    complete=False
    work.begin_head("qualification/standalone-admission")
    try:
        result=admit_head(request,work)
        complete=True
        return result
    finally:
        work.end_head(complete)


def qualify(work,store):
    passed=[]
    for pb in small():
        result=solve(pb,work)
        store.save("solver_"+pb.identity+".json",result)
        reference=all_faces(pb,store.event)
        record={"problem":pb,"solution":result,"independent_reference":reference}
        save_case(store,pb.identity,record,lambda:
            (result.direction,result.witness["objective"])==reference)
        passed.append(pb.identity)
    tiny_solution=None
    for pb,d,lam in known_nine():
        result=solve(pb,work)
        store.save("solver_"+pb.identity+".json",result)
        exact=known_check(pb,d,lam)
        record={"problem":pb,"solution":result,"independent_given_kkt":exact,
                "known_optimum":d}
        save_case(store,pb.identity,record,lambda:
            result.direction==d and all(x>=0 for x in exact["primal"])
            and all(x>=0 for x in exact["dual"]) and not any(exact["stationarity"])
            and not any(exact["complementarity"]))
        if pb.identity=="nonzero_below_binary64_9":tiny_solution=result
        passed.append(pb.identity)
    main_direction=None
    for collapsed in (False,True):
        name="head_collapse" if collapsed else "head42"
        request=head_request(name,collapsed)
        result=solve_head(request,work)
        store.save("solver_"+name+".json",result)
        proposal=proposals(request,result,work)
        expected=tuple(tuple(Q.from_float(float.fromhex(request.gradient_words[i][j]))/
            (Q(9)+Q(1,64)) for j in range(42)) for i in range(9))
        record={"request":request,"direction":result,"proposal":proposal,
                "independent_rank1_solution":expected}
        save_case(store,name,record,lambda:
            result.direction==expected and proposal["status"]=="proposed"
            and len(proposal["proposals"])==3
            and all(row["status"]==("candidate_collapsed" if collapsed else "admissible")
                    for row in proposal["proposals"]))
        if not collapsed:main_direction=result
        passed.append(name)
    matrix=tuple((value,)*42 for value in tiny_solution.direction)
    converted=convert_direction(matrix,work)
    save_case(store,"nonzero_cast_underflow",{"input":matrix,"returned":converted},
        lambda:len(converted["nonzero_coordinates_rounded_to_zero"])==378
               and all(x!=0 for row in matrix for x in row))
    passed.append("nonzero_cast_underflow")
    geometry=main_direction.geometry
    for name,value,expected_box in (("candidate_box_reject",2.0,False),
                                    ("candidate_trust_reject",0.1,True)):
        words=tuple((float(value).hex(),)*42 for _ in range(9))
        returned=check_candidate(geometry,words,work)
        save_case(store,name,{"words":words,"checks":returned},
                  lambda:returned["box_feasible"] is expected_box
                         and not returned["exact_saved_x_trust_feasible"])
        passed.append(name)

    base=small()[0]
    req=head_request("invalid_head")
    def bad_feature():
        rows=list(req.x_words);row=list(rows[0]);row[0]=float(2).hex();rows[0]=tuple(row)
        return replace(req,x_words=tuple(rows))
    def bad_theta():
        rows=list(req.theta_words);row=list(rows[0]);row[0]=float(2).hex();rows[0]=tuple(row)
        return replace(req,theta_words=tuple(rows))
    def bad_gradient():
        rows=list(req.gradient_words);row=list(rows[0]);row[0]="inf";rows[0]=tuple(row)
        return replace(req,gradient_words=tuple(rows))
    def cross_direction():
        cols=list(main_direction.columns)
        pb=cols[0].problem
        wrong=replace(pb,g=tuple(x+1 for x in pb.g))
        cols[0]=Solution(wrong,cols[0].direction,cols[0].multipliers,cols[0].witness)
        return replace(main_direction,columns=tuple(cols))
    invalid=(
        ("identity",lambda:solve(replace(base,identity=""),work)),
        ("n0",lambda:solve(Problem("n0",(),(),(),()),work)),
        ("n10",lambda:solve(Problem("n10",(),(Q(),)*10,(),()),work)),
        ("m27",lambda:solve(replace(base,a=((Q(1),),)*27,b=(Q(1),)*27),work)),
        ("matrix_shape",lambda:solve(replace(base,h=((Q(1),Q(1)),)),work)),
        ("asymmetric",lambda:solve(Problem("asymmetric",((Q(1),Q(1)),(Q(),Q(1))),
                                           (Q(),Q()),(),()),work)),
        ("non_positive",lambda:solve(replace(base,h=((-Q(1),),)),work)),
        ("negative_bound",lambda:solve(replace(base,b=(-Q(1),Q(1))),work)),
        ("non_fraction",lambda:solve(replace(base,g=(1.0,)),work)),
        ("head_rows3",lambda:scoped_head_admission(replace(req,x_words=req.x_words[:3],
                                               weights=(Q(1,3),)*3),work)),
        ("head_feature",lambda:scoped_head_admission(bad_feature(),work)),
        ("head_weights",lambda:scoped_head_admission(replace(req,weights=(Q(1,8),)*4),work)),
        ("head_theta",lambda:scoped_head_admission(bad_theta(),work)),
        ("head_gradient",lambda:scoped_head_admission(bad_gradient(),work)),
        ("column42",lambda:column_problem(geometry,42,work)),
        ("mixed_witness",lambda:proposals(main_direction.geometry.request,cross_direction(),work)))
    refused=[]
    for name,operation in invalid:
        store.event("invalid_case_attempt",name=name)
        exception=None;matched=False
        try:operation()
        except BaseException as exc:
            exception={"type":type(exc).__name__,"message":str(exc)}
            matched=isinstance(exc,Invalid)
        record={"exception":exception,"counts":dict(work.counts)}
        save_case(store,"reject_"+name,record,lambda:matched)
        refused.append(name)
    zero_matrix=tuple((Q(),)*42 for _ in range(9))
    zero_columns=tuple(replace(column,direction=(Q(),)*9)
                       for column in main_direction.columns)
    coherent_zero=replace(main_direction,columns=zero_columns,direction=zero_matrix)
    forged_geometry=replace(main_direction.geometry,gradient=zero_matrix)
    forged_columns=tuple(replace(column,problem=replace(column.problem,g=(Q(),)*9),
                                 direction=(Q(),)*9,
                                 multipliers=(Q(),)*len(column.problem.b))
                         for column in main_direction.columns)
    coherent_geometry=replace(main_direction,geometry=forged_geometry,
                               columns=forged_columns,direction=zero_matrix)
    consumer_refused=[]
    for name,claimed in (("coherent_zero_direction",coherent_zero),
                         ("coherent_forged_geometry",coherent_geometry)):
        request=main_direction.geometry.request
        before=dict(work.counts)
        store.save("consumer_input_"+name+".json",
                   {"declared_request":request,"claimed_direction":claimed})
        store.event("consumer_refusal_attempt",name=name,counts_before=before,
                    new_column_solves_planned=0)
        exception=None;matched=False
        try:proposals(request,claimed,work)
        except BaseException as exc:
            exception={"type":type(exc).__name__,"message":str(exc)}
            matched=isinstance(exc,Invalid)
        record={"exception":exception,"counts_before":before,"counts_after":dict(work.counts),
                "work_delta":{k:work.counts[k]-before[k] for k in before},
                "active_head_after_failure":work.head_identity,
                "completed_solves_unchanged":
                    work.counts["columns_completed"]==before["columns_completed"]}
        save_case(store,"reject_"+name,record,lambda:
                  matched and work.head_start is None
                  and work.counts["columns_completed"]==before["columns_completed"])
        consumer_refused.append(name)
    large_p=(1<<16382)-1
    large_q=(1<<16382)+1
    intermediate_weights=(Q(1,2*large_p),Q(1,2*large_q),
                          Q(large_p-1,2*large_p),Q(large_q-1,2*large_q))
    intermediate_request=replace(req,weights=intermediate_weights)
    store.save("intermediate_weight_inputs.json",
               {"request":intermediate_request,"declared_exact_total":Q(1),
                "first_two_sum_denominator_bits":32764,
                "weight_sum_not_evaluated_at_fixture_creation":True})
    resource_specs=(
        ("iteration",{},lambda local:solve(base,local,iteration_cap=0)),
        ("column_work",{"column_cap":0},lambda local:solve(base,local)),
        ("total_work",{"total_cap":0},lambda local:solve(base,local)),
        ("integer_bits",{"bit_cap":16},lambda local:solve(replace(base,h=((Q(1<<20),),)),local)),
        ("deadline",{"deadline":-1},lambda local:solve(base,local)),
        ("head_work",{"head_cap":0},lambda local:solve_head(req,local)),
        ("head_weight_sum_bits",{},lambda local:solve_head(intermediate_request,local)))
    resources=[]
    for name,changes,operation in resource_specs:
        store.event("resource_case_attempt",name=name,tightened_limits=changes)
        options={"deadline":work.deadline,"emit":store.event,**changes}
        local=Work(**options)
        exception=None;matched=False
        try:operation(local)
        except BaseException as exc:
            exception={"type":type(exc).__name__,"message":str(exc)}
            matched=isinstance(exc,Limited)
        specific=(name not in ("head_work","head_weight_sum_bits")
                  or (local.counts["columns_started"]==0 and local.counts["float_parses"]==0
                      and local.counts["arithmetic_attempts"]==(1 if name=="head_work" else 2)
                      and (name=="head_work" or local.counts["max_integer_bits_seen"]==32764)))
        record={"exception":exception,"separate_work_counts":dict(local.counts),
                "specific_pre_column_boundary":specific,
                "weight_sum_work_semantics":(
                    "first counted addition attempt refused before arithmetic" if name=="head_work"
                    else "second addition executed; its resulting rational then refused for bit length"
                    if name=="head_weight_sum_bits" else None),
                "active_column_after_failure":local.column,
                "active_head_after_failure":local.head_identity}
        save_case(store,"limit_"+name,record,lambda:
                  matched and specific and local.column is None and local.head_start is None)
        resources.append(name)
    result={"passed":True,"fixed_cases":49,"small_face_cases":12,"known_nine_cases":7,
        "head_batches":2,"head_columns":84,"successful_column_solves":103,
        "conversion_cases":1,"candidate_rejections":2,"invalid_cases":16,"consumer_refusal_cases":2,"resource_cases":7,
        "passed_names":passed,"refused_names":refused,"consumer_refused_names":consumer_refused,
        "resource_names":resources,
        "work_counts":dict(work.counts),"independent_reference_counts":dict(REF_COUNTS),
        "new_model_calls":0,"new_head_training_updates":0,"retained_input_reads":0,
        "future_training_columns_not_executed":1344}
    store.save("QUALIFICATION_BEFORE_FINAL_CHECK.json",result)
    if (len(passed)!=24 or len(refused)!=16 or len(consumer_refused)!=2 or len(resources)!=7
            or work.counts["columns_completed"]!=103 or REF_COUNTS["face_attempts"]!=213):
        raise AssertionError("The fixed qualification matrix or completed-column count differs")
    return result
