#!/usr/bin/env python3
"""observability_control_v1: fixed exact-rational reference, SOURCE_ONLY authoring.

No model, old reference, network, package installation, numeric exp/log or PDE.
This source has not been executed by its author. Root owns the one fixed run.
The result is an algebraic finite-population check, not natural-data evidence.
"""
import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import re
import sys

EXPECTED_INPUT_BYTES = 1898
EXPECTED_INPUT_SHA256 = "25b597179b66ab07e22593ddc7e3979aa9b58efdfee005c4490db9f4ce914280"
SCHEMA = "hepta.observability-control.input.v1"
PROTOCOL = "fixed-two-world-public-cohort-v1"
ZERO = Fraction(0)
ONE = Fraction(1)
CHECK_NAMES = (
    "fixed_case_shape_and_probability",
    "jensen_conditional_mean_variance",
    "condition_before_phi",
    "rowwise_phi",
    "jensen_gap_bounds",
    "phi_second_derivative_endpoints",
    "condition_before_max",
    "fixed_public_actor",
    "hidden_lookup_rejected",
    "disclosed_profile_changes_problem",
    "fixed_public_actor_after_wait",
    "finite_temperature_log_certificate",
    "row_soft_actor_is_hidden_policy",
    "conditional_probability_derivative",
    "full_probability_clock_derivative",
    "missing_DP_changes_direction",
    "missing_Dkappa_changes_direction",
    "public_actor_credit",
    "hidden_cohort_public_actor_credit_zero",
    "hard_tie_directional_not_single_gradient",
    "edge_and_bad_domain_refusals",
)

class Refusal(ValueError):
    pass

def require(condition, code):
    if not condition:
        raise Refusal(code)

def token(value):
    require(isinstance(value, str), "OBS_RATIONAL_TYPE")
    require(re.fullmatch(r"-?(?:0|[1-9][0-9]*)(?:/[1-9][0-9]*)?", value) is not None,
            "OBS_RATIONAL_SYNTAX")
    result = Fraction(value)
    require(qtext(result) == value, "OBS_RATIONAL_CANONICAL")
    return result

def qtext(value):
    return str(value.numerator) if value.denominator == 1 else str(value.numerator)+"/"+str(value.denominator)

def qvector(values):
    require(isinstance(values, list) and len(values) > 0, "OBS_VECTOR_SHAPE")
    return [token(value) for value in values]

def qmatrix(values):
    require(isinstance(values, list) and len(values) > 0, "OBS_MATRIX_SHAPE")
    rows = [qvector(row) for row in values]
    require(all(len(row) == len(rows[0]) for row in rows), "OBS_MATRIX_SHAPE")
    return rows

def probability(values):
    require(all(ZERO <= value <= ONE for value in values) and sum(values, ZERO) == ONE,
            "OBS_PROBABILITY_SIMPLEX")
    return values

def dot(left, right):
    require(len(left) == len(right), "OBS_DOT_SHAPE")
    return sum((a*b for a, b in zip(left, right)), ZERO)

def mean(values, weights):
    require(len(values) == len(weights), "OBS_MEAN_SHAPE")
    probability(weights)
    return dot(values, weights)

def phi(E, y):
    require(E >= ONE, "OBS_E_RANGE")
    require(Fraction(-4) <= y <= ZERO, "OBS_Y_RANGE")
    denominator = 4 + (1-E)*y
    require(denominator > ZERO, "OBS_PHI_DENOMINATOR")
    return 4*E*y/denominator

def phi_second(E, y):
    phi(E, y)
    denominator = 4 + (1-E)*y
    return 32*E*(E-1)/(denominator**3)

def action_means(rows, weights):
    require(len(rows) == len(weights), "OBS_ACTION_SHAPE")
    return [mean([row[a] for row in rows], weights) for a in range(len(rows[0]))]

def public_policy(groups, policy, action_count):
    require(len(groups) == len(policy) and len(groups) > 0, "OBS_POLICY_SHAPE")
    representatives = {}
    for group, row in zip(groups, policy):
        require(isinstance(group, str) and len(group) > 0, "OBS_PUBLIC_GROUP")
        require(len(row) == action_count, "OBS_POLICY_SHAPE")
        probability(row)
        if group in representatives:
            require(row == representatives[group], "OBS_POLICY_NOT_PUBLIC")
        else:
            representatives[group] = row
    return True

def counterfactual_row_score(rows, weights, row_policy):
    """Audit arithmetic only; this function never certifies policy admissibility."""
    require(len(rows) == len(row_policy), "OBS_POLICY_SHAPE")
    for row in row_policy:
        probability(row)
    return mean([dot(row, policy) for row, policy in zip(rows, row_policy)], weights)

def legal_policy_score(rows, weights, groups, policy):
    public_policy(groups, policy, len(rows[0]))
    return counterfactual_row_score(rows, weights, policy)

def refusal_code(callback):
    try:
        callback()
    except Refusal as error:
        return str(error)
    raise Refusal("OBS_EXPECTED_REFUSAL_MISSING")

def conditional_direction(p, dp, indices):
    probability(p)
    require(len(p) == len(dp) and sum(dp, ZERO) == ZERO, "OBS_PROBABILITY_TANGENT")
    require(len(indices) > 0 and len(set(indices)) == len(indices), "OBS_COHORT_INDICES")
    require(all(type(i) is int and 0 <= i < len(p) for i in indices), "OBS_COHORT_INDICES")
    mass = sum((p[i] for i in indices), ZERO)
    dmass = sum((dp[i] for i in indices), ZERO)
    require(mass > ZERO, "OBS_ZERO_MASS_COHORT")
    return ([p[i]/mass for i in indices],
            [(dp[i]*mass-p[i]*dmass)/(mass*mass) for i in indices])

def action_direction(p, dp, v, dv, E, dkappa):
    probability(p)
    require(len(p) == len(dp) == len(v) == len(dv), "OBS_ACTION_DIRECTION_SHAPE")
    require(sum(dp, ZERO) == ZERO, "OBS_PROBABILITY_TANGENT")
    m = dot(p, v)
    dm = dot(p, dv) + dot(dp, v)
    q = phi(E, m)
    denominator = 4+(1-E)*m
    A = 16*E/(denominator*denominator)
    B = q*(1+q/4)
    return {"m":m, "dm":dm, "q":q, "A":A, "B":B, "dq":A*dm+B*dkappa}

def encode(value):
    if isinstance(value, Fraction):
        return qtext(value)
    if isinstance(value, dict):
        return {key:encode(item) for key,item in value.items()}
    if isinstance(value, (tuple,list)):
        return [encode(item) for item in value]
    return value

def identity(raw):
    header = b"blob "+str(len(raw)).encode("ascii")+b"\0"
    return {"bytes":len(raw), "sha256":hashlib.sha256(raw).hexdigest(),
            "git_blob":hashlib.sha1(header+raw).hexdigest()}

def run_fixed(data, records):
    def record(name, actual, expected):
        records.append({"name":name, "pass":actual == expected,
                        "actual":encode(actual), "expected":encode(expected)})

    require(data["schema"] == SCHEMA and data["protocol"] == PROTOCOL, "OBS_PROTOCOL")
    weights = probability(qvector(data["weights"]))
    values = qvector(data["terminal_values"])
    rows = qmatrix(data["action_values"])
    groups = data["hidden_public_groups"]
    disclosed = data["disclosed_before_choice_groups"]
    E = token(data["wait_E"])
    actor = qmatrix(data["public_actor"])
    lookup = qmatrix(data["hidden_lookup_actor"])
    record("fixed_case_shape_and_probability",
           {"worlds":len(data["worlds"]), "actions":len(data["actions"]),
            "weights":weights, "groups":groups},
           {"worlds":2,"actions":2,"weights":[Fraction(1,2),Fraction(1,2)],
            "groups":["h0","h0"]})

    mu = mean(values, weights)
    variance = mean([(y-mu)**2 for y in values], weights)
    record("jensen_conditional_mean_variance",
           {"mean":mu,"variance":variance},{"mean":Fraction(-2),"variance":ONE})
    correct = phi(E, mu)
    record("condition_before_phi",correct,Fraction(-8,3))
    transformed = [phi(E,y) for y in values]
    wrong = mean(transformed,weights)
    record("rowwise_phi",{"rows":transformed,"mean":wrong},
           {"rows":[Fraction(-8,5),Fraction(-24,7)],"mean":Fraction(-88,35)})
    gap = wrong-correct
    lower = (E-1)*variance/(4*E*E)
    upper = E*(E-1)*variance/4
    record("jensen_gap_bounds",{"gap":gap,"lower":lower,"upper":upper,
                              "strict_positive_and_bounded":ZERO < gap and lower <= gap <= upper},
           {"gap":Fraction(16,105),"lower":Fraction(1,16),"upper":Fraction(1,2),
            "strict_positive_and_bounded":True})
    record("phi_second_derivative_endpoints",
           {"minus4":phi_second(E,Fraction(-4)),"zero":phi_second(E,ZERO)},
           {"minus4":Fraction(1,8),"zero":ONE})

    means = action_means(rows,weights)
    public_best = max(means)
    oracle = mean([max(row) for row in rows],weights)
    record("condition_before_max",
           {"action_means":means,"public_optimum":public_best,"ex_post_oracle":oracle,
            "information_gap":oracle-public_best},
           {"action_means":[Fraction(-2),Fraction(-2)],"public_optimum":Fraction(-2),
            "ex_post_oracle":Fraction(-1),"information_gap":ONE})
    record("fixed_public_actor",
           {"legal":public_policy(groups,actor,len(means)),
            "value":legal_policy_score(rows,weights,groups,actor)},
           {"legal":True,"value":Fraction(-2)})
    record("hidden_lookup_rejected",
           refusal_code(lambda:legal_policy_score(rows,weights,groups,lookup)),
           "OBS_POLICY_NOT_PUBLIC")
    record("disclosed_profile_changes_problem",
           {"legal_in_new_profile":public_policy(disclosed,lookup,len(means)),
            "new_profile_value":legal_policy_score(rows,weights,disclosed,lookup)},
           {"legal_in_new_profile":True,"new_profile_value":Fraction(-1)})
    wait_values = [phi(E,m) for m in means]
    public_wait = dot(actor[0],wait_values)
    oracle_wait = mean([phi(E,max(row)) for row in rows],weights)
    record("fixed_public_actor_after_wait",
           {"public_value":public_wait,"hidden_oracle_value":oracle_wait,
            "information_gap":oracle_wait-public_wait},
           {"public_value":Fraction(-8,3),"hidden_oracle_value":Fraction(-8,5),
            "information_gap":Fraction(16,15)})

    z = token(data["soft_certificate_z"])
    require(z > ONE, "OBS_TEMPERATURE_CERTIFICATE")
    ratio = (z+1/z)/2
    record("finite_temperature_log_certificate",
           {"z":z,"cosh_log_z":ratio,"strict_between_one_and_z":ONE < ratio < z},
           {"z":Fraction(2),"cosh_log_z":Fraction(5,4),
            "strict_between_one_and_z":True})
    row_soft = qmatrix(data["row_soft_actor"])
    shared_soft = qmatrix(data["shared_soft_actor"])
    high = z*z/(z*z+1)
    low = 1/(z*z+1)
    record("row_soft_actor_is_hidden_policy",
           {"derived_rows_match":row_soft == [[high,low],[low,high]],
            "hidden_policy_refusal":refusal_code(lambda:legal_policy_score(rows,weights,groups,row_soft)),
            "counterfactual_only_score":counterfactual_row_score(rows,weights,row_soft),
            "shared_public_score":legal_policy_score(rows,weights,groups,shared_soft)},
           {"derived_rows_match":True,"hidden_policy_refusal":"OBS_POLICY_NOT_PUBLIC",
            "counterfactual_only_score":Fraction(-7,5),"shared_public_score":Fraction(-2)})

    cd = data["conditional_derivative"]
    cp, cdp = conditional_direction(qvector(cd["unconditional_p"]),
                                    qvector(cd["unconditional_dp"]),cd["cohort_indices"])
    record("conditional_probability_derivative",
           {"conditional_p":cp,"conditional_dp":cdp,"sum_dp":sum(cdp,ZERO)},
           {"conditional_p":[Fraction(1,3),Fraction(2,3)],
            "conditional_dp":[Fraction(5,36),Fraction(-5,36)],"sum_dp":ZERO})

    ad = data["action_derivative"]
    p = qvector(ad["p"])
    dp = qvector(ad["dp"])
    v = qvector(ad["v"])
    dv = qvector(ad["dv"])
    dE = token(ad["E"])
    dkappa = token(ad["dkappa"])
    direction = action_direction(p,dp,v,dv,dE,dkappa)
    record("full_probability_clock_derivative",direction,
           {"m":Fraction(-2),"dm":Fraction(3,10),"q":Fraction(-8,3),
            "A":Fraction(8,9),"B":Fraction(-8,9),"dq":Fraction(-4,135)})
    without_dp = direction["A"]*dot(p,dv)+direction["B"]*dkappa
    record("missing_DP_changes_direction",
           {"without_DP":without_dp,"differs":without_dp != direction["dq"]},
           {"without_DP":Fraction(-34,135),"differs":True})
    without_dkappa = direction["A"]*direction["dm"]
    record("missing_Dkappa_changes_direction",
           {"without_Dkappa":without_dkappa,"differs":without_dkappa != direction["dq"]},
           {"without_Dkappa":Fraction(4,15),"differs":True})

    ac = data["actor_derivative"]
    q = qvector(ac["q"])
    dq = qvector(ac["dq"])
    pi = probability(qvector(ac["pi"]))
    dpi = qvector(ac["dpi"])
    dlogits = qvector(ac["dlogits"])
    require(sum(dpi,ZERO) == ZERO,"OBS_ACTOR_TANGENT")
    derived_dpi = [pi[i]*(dlogits[i]-dot(pi,dlogits)) for i in range(len(pi))]
    require(derived_dpi == dpi,"OBS_ACTOR_DIRECTION_BINDING")
    J = dot(pi,q)
    child_credit = dot(pi,dq)
    actor_credit = dot(dpi,q)
    logit_credit = [pi[i]*(q[i]-J) for i in range(len(pi))]
    record("public_actor_credit",
           {"J":J,"child_credit":child_credit,"actor_credit":actor_credit,
            "total":child_credit+actor_credit,"logit_credit":logit_credit,
            "logit_direction_credit":dot(logit_credit,dlogits)},
           {"J":Fraction(-7,3),"child_credit":ZERO,"actor_credit":Fraction(2,9),
            "total":Fraction(2,9),"logit_credit":[Fraction(4,9),Fraction(-4,9)],
            "logit_direction_credit":Fraction(2,9)})
    record("hidden_cohort_public_actor_credit_zero",dot(dpi,means),ZERO)
    active = [i for i,value in enumerate(means) if value == max(means)]
    trial_direction = [ONE,-ONE]
    forward = max(trial_direction[i] for i in active)
    reverse = max(-trial_direction[i] for i in active)
    record("hard_tie_directional_not_single_gradient",
           {"forward":forward,"reverse":reverse,"violates_linearity":forward+reverse != ZERO},
           {"forward":ONE,"reverse":ONE,"violates_linearity":True})
    record("edge_and_bad_domain_refusals",
           {"E1_identity":[phi(ONE,y) for y in values],
            "endpoints":[phi(E,Fraction(-4)),phi(E,ZERO)],
            "refusals":[refusal_code(lambda:phi(Fraction(1,2),Fraction(-2))),
                        refusal_code(lambda:phi(E,ONE)),
                        refusal_code(lambda:probability([Fraction(-1,2),Fraction(3,2)]))]},
           {"E1_identity":[Fraction(-1),Fraction(-3)],"endpoints":[Fraction(-4),ZERO],
            "refusals":["OBS_E_RANGE","OBS_Y_RANGE","OBS_PROBABILITY_SIMPLEX"]})
    require(tuple(record["name"] for record in records) == CHECK_NAMES,"OBS_CHECK_INVENTORY")
    require(all(record["pass"] for record in records),"OBS_EXACT_ASSERTION")

def main():
    parser = argparse.ArgumentParser(description="One fixed exact-rational observability reference.")
    parser.add_argument("--input",required=True)
    args = parser.parse_args()
    records = []
    first_error = None
    source_pin = None
    input_pin = None
    status = "FAIL"
    try:
        source_pin = identity(Path(__file__).read_bytes())
        input_path = Path(args.input)
        require(input_path.stat().st_size == EXPECTED_INPUT_BYTES,"OBS_INPUT_SIZE")
        raw = input_path.read_bytes()
        input_pin = identity(raw)
        require(input_pin["sha256"] == EXPECTED_INPUT_SHA256,"OBS_INPUT_IDENTITY")
        data = json.loads(raw.decode("utf-8"))
        run_fixed(data,records)
        status = "PASS"
    except Exception as error:
        first_error = type(error).__name__+": "+str(error)
    result = {
        "schema":"hepta.observability-control.result.v1",
        "status":status,
        "protocol":PROTOCOL,
        "reference_entries":1,
        "source":source_pin,
        "input":input_pin,
        "check_count":len(records),
        "expected_check_count":len(CHECK_NAMES),
        "all_checks_passed":status == "PASS" and all(record["pass"] for record in records),
        "first_error":first_error,
        "checks":records,
        "qualifications":{
            "exact_rational_finite_population_only":True,
            "natural_conditional_distribution_established":False,
            "physical_information_pipeline_authenticated":False,
            "neural_parameter_gradient_verified":False,
            "native_work_cap_verified":False,
            "all_finite_positive_temperature_claim":"Analytic proof; one exact z=2 symbolic certificate here.",
            "hidden_policy_scores":"Counterfactual audit only; illegal policies rejected by public evaluator.",
            "file_writes_from_reference":0,
            "model_calls_from_reference":0,
            "external_service_calls_from_reference":0,
            "old_reference_calls":0,
        },
    }
    print(json.dumps(result,ensure_ascii=False,sort_keys=True,separators=(",",":")))
    return 0 if status == "PASS" else 2

if __name__ == "__main__":
    sys.exit(main())
