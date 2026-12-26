"""Fourteen fixed pure groups for the new visible-class routing source."""
import copy
from fractions import Fraction as Q
import conditional_route_lp as lp
from route_risk_rounding import round_risk_safe
from route_reference import enumerate_vertices, audit_dual
from route_fixtures import cases, CASE_NAMES, EXPECTED_COUNTS, point, row, problem

def build(spec):
    def p(value):
        return None if value is None else lp.Point(value["loss"],value["external"])
    return lp.Problem(spec["owner_identity"],spec["contract_identity"],spec["ceiling"],
        tuple(lp.Row(r["identity"],r["visible_class"],r["weight"],p(r["static"]),p(r["dynamic"]))
              for r in spec["rows"]))

KEYS = {
 "relaxed":("relaxed_calls","relaxed_returns"),
 "deterministic":("deterministic_calls","deterministic_returns"),
 "reference":("independent_vertex_calls","independent_vertex_returns"),
 "audit":("independent_dual_checks",None),
 "rounding":("rounding_calls","rounding_returns"),
 "verifier":("explicit_verifier_calls",None),
 "admission":("admission_calls",None)}

def call(name, inputs, fn, args, counts, retain):
    retain("REQUEST",{"operation":name,"input":inputs})
    before, after = KEYS[name]
    counts[before] += 1
    try:
        result = fn(*args)
    except BaseException as error:
        retain("EXCEPTION_BEFORE_ASSERT",{"operation":name,"type":type(error).__name__,
                                        "message":str(error)})
        raise
    if after is not None: counts[after] += 1
    retain("RETURN_BEFORE_ASSERT",{"operation":name,"return":result})
    return result

def run(retain):
    if not callable(retain):
        raise TypeError("A complete immediate retainer is required")
    counts = {key:0 for key in EXPECTED_COUNTS}
    group_rows = []
    cached = {}
    def group(name, checks):
        returned = {"name":name,"checks":checks,"passed":all(checks.values())}
        retain("GROUP_RETURN_BEFORE_ASSERT",returned)
        group_rows.append(returned)
        if not returned["passed"]:
            raise AssertionError(name)
        counts["groups"] += 1
    for item in cases():
        checks = {}
        for j, (spec, expected) in enumerate(zip(item["problems"],item["expected"])):
            actual = build(spec)
            result = call("relaxed",spec,lp.solve_relaxed,(actual,),counts,retain)
            deterministic = call("deterministic",spec,lp.solve_deterministic,(actual,),counts,retain)
            reference = call("reference",spec,enumerate_vertices,(spec,),counts,retain)
            audit = call("audit",{"problem":spec,"witness":result},audit_dual,(spec,result),counts,retain)
            counts["dual_evaluations"] += len(result.get("dual_candidates",()))
            counts["deterministic_tables"] += deterministic["tables_evaluated"]
            counts["reference_corners"] += reference["corner_count"]
            counts["reference_edge_attempts"] += reference["edge_attempt_count"]
            prefix = str(j)+":"
            feasible = expected.get("feasible",True)
            checks[prefix+"status"] = result["feasible"] is feasible
            checks[prefix+"independent_status"] = reference["feasible"] is feasible
            checks[prefix+"deterministic_status"] = deterministic["feasible"] is feasible
            if feasible:
                checks[prefix+"fixed_q"] = result["probabilities"] == expected["q"]
                checks[prefix+"fixed_loss"] = result["loss"] == expected["loss"]
                checks[prefix+"fixed_external"] = result["external"] == expected["external"]
                checks[prefix+"fixed_dual"] = result["dual_price"] == expected["lambda"]
                checks[prefix+"independent_vertices"] = result["loss"] == reference["best"]["return"]["loss"]
                checks[prefix+"independent_duality"] = audit["passed"]
                checks[prefix+"deterministic_vertices"] = (
                    deterministic["selected"]["loss"] == reference["deterministic"]["return"]["loss"]
                    and deterministic["selected"]["q"] == reference["deterministic"]["q"])
                checks[prefix+"relaxation_bound"] = result["loss"] <= deterministic["selected"]["loss"]
                if "fixed_loss" in expected:
                    checks[prefix+"fixed_contributions"] = (
                        result["compiled"]["A_fixed"] == expected["fixed_loss"]
                        and result["compiled"]["E_fixed"] == expected["fixed_external"])
            else:
                checks[prefix+"exact_minimum"] = (
                    result["minimum_external"] == reference["minimum_external"]
                    == deterministic["minimum_external"] == expected["minimum_external"]
                    and expected["minimum_external"] > spec["ceiling"])
            cached[(item["name"],j)] = (spec,actual,result)
        group(item["name"],checks)
    checks = {}
    for name, probability, direction in (
            ("C01_positive_active",Q(1,4),"floor"),
            ("C02_negative_active",Q(3,4),"ceil")):
        spec,actual,result = cached[(name,0)]
        rounded = call("rounding",{"problem":spec,"witness":result,"bits":2},
                       round_risk_safe,(actual,result,2),counts,retain)
        checks[name+":probability"] = rounded["probabilities"] == (probability,)
        checks[name+":direction"] = rounded["changes"][0]["direction"] == direction
        checks[name+":exact_values"] = (rounded["loss"] == Q(7,4)
                                        and rounded["external"] == Q(5,4))
        checks[name+":risk_and_gap"] = (rounded["external"] <= result["external"]
            and rounded["external"] <= spec["ceiling"]
            and rounded["loss_increase"] == Q(1,12)
            and rounded["loss_increase_bound"] == Q(1,4))
        checks[name+":finite_bit_no_sampling"] = (
            rounded["denominator"] == 4 and rounded["rng_calls"] == 0
            and (rounded["probabilities"][0]*4).denominator == 1)
    group("C10_two_sign_risk_safe_rounding",checks)

    def refused(name, operation, inputs, fn, args, phrase):
        observed = None
        try:
            call(operation,inputs,fn,args,counts,retain)
        except ValueError as error:
            observed = {"type":type(error).__name__,"message":str(error)}
        passed = observed is not None and phrase in observed["message"]
        group(name,{"expected_refusal":passed})
        if passed: counts["expected_refusals"] += 1

    conflict = problem("no-common-mode",2,(
        row("a","same",Q(1,2),point(1,1),None),
        row("b","same",Q(1,2),None,point(1,1))))
    refused("R01_no_common_legal_mode","admission",conflict,lp.compile_problem,
            (build(conflict),),"no commonly legal")
    spec,actual,result = cached[("C04_same_visible_class",1)]
    bad = copy.deepcopy(result)
    bad["row_probabilities"] = (("a",Q(0)),("b",Q(1)))
    refused("R02_forged_visible_row_mapping","verifier",{"problem":spec,"witness":bad},
            lp.verify_relaxed,(actual,bad),"primal/dual witness differs")
    spec,actual,result = cached[("C01_positive_active",0)]
    refused("R03_boolean_random_bit_count","rounding",{"problem":spec,"witness":result,"bits":True},
            round_risk_safe,(actual,result,True),"integer bit count")
    bad_spec = copy.deepcopy(spec)
    bad_spec["rows"][0]["static"]["loss"] = True
    refused("R04_non_fraction_coefficient","admission",bad_spec,lp.compile_problem,
            (build(bad_spec),),"Positive bounded exact rational")

    returned = {"schema":"conditional-route.pure-qualification.v1",
        "passed":True,"groups":tuple(group_rows),"actual_counts":dict(counts),
        "counter_scope":"Named public calls and returned tables/vertices; not every internal Fraction primitive",
        "original_lp18_replayed":False,"natural_data_or_result_read":False,
        "randomized_router_or_hard_media_run":False,
        "scope":"New declared synthetic visible-class LP, exact independent small vertices/duality and finite-bit risk-safe rounding"}
    retain("QUALIFICATION_RETURN_BEFORE_ASSERT",returned)
    if tuple(row["name"] for row in group_rows) != CASE_NAMES or counts != EXPECTED_COUNTS:
        raise AssertionError("Frozen complete fourteen-group matrix/counts")
    return returned
