"""Portable, standard-library-only audit of frozen direct-gain-edit evidence.

No candidate/oracle imports, optimization solves, roots, or model forwards.
Decimal reconstructs the saved QP residual/KKT conditions and physical
controller/error accounting. Saved oracle prices are not re-evaluated.
"""
import argparse
import ast
from collections import Counter
from decimal import Decimal, localcontext
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import time

RESULT_SHA = "1765a0756ab56d7f4e2b71db9e384f40e6679180e797f62750be108a070c846b"
MANIFEST_SHA = "2ac11115442042969941212357cba069881ee84e843e67900b56cd7db51841c5"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def D(x):
    return Decimal.from_float(x) if isinstance(x, float) else Decimal(x)


def close(a, b, tol="3e-68"):
    a, b = D(a), D(b)
    assert abs(a-b) <= D(tol)*max(D(1), abs(a), abs(b)), (str(a), str(b), tol)


def dot(a, b):
    return sum((D(x)*D(y) for x,y in zip(a,b)), D(0))


def vmax(values):
    return max((abs(D(v)) for v in values), default=D(0))


def check_lists(value):
    if isinstance(value, dict):
        for key, child in value.items():
            if key == "checks" and isinstance(child, list):
                yield from child
            else:
                yield from check_lists(child)
    elif isinstance(value, list):
        for child in value:
            yield from check_lists(child)


class CheckAudit:
    def __init__(self):
        self.visited = set()

    def expect(self, checks, name, expected, limit=None, relation="<="):
        found = [v for v in checks if v["name"] == name]
        assert len(found) == 1, name
        rec = found[0]
        assert id(rec) not in self.visited, name
        self.visited.add(id(rec))
        if limit is None:
            assert rec["relation"] == "is_true" and rec["value"] == bool(expected)
            assert rec["passed"] == bool(expected) is True, name
        else:
            close(rec["value"], expected)
            close(rec["limit"], limit)
            assert rec["relation"] == relation and rec["finite"] is True
            a, b = D(expected), D(limit)
            passed = {"<=": a <= b, ">=": a >= b, "<": a < b, ">": a > b}[relation]
            assert rec["passed"] == passed is True, name


def problem(inputs, epsilon):
    matrix = [[D(v) for v in h+b] for h,b in zip(inputs["H"], inputs["B"])]
    z = list(map(D, inputs["z"]))
    lam = D(inputs["lambda"])
    n = len(matrix[0])
    F = [[sum((row[i]*row[j] for row in matrix), D(0))+(lam if i == j else D(0))
          for j in range(n)] for i in range(n)]
    rhs = [sum((row[i]*value for row,value in zip(matrix,z)), D(0)) for i in range(n)]
    return matrix, z, lam, F, rhs, D(epsilon)


def kkt(p, theta, multipliers):
    matrix, z, lam, F, rhs, eps = p
    theta, dual = list(map(D, theta)), list(map(D, multipliers))
    residual = [dot(row, theta)-value for row,value in zip(matrix,z)]
    objective = (dot(residual,residual)+lam*dot(theta,theta))/2
    slack = [theta[-2]-eps, theta[-1]-eps, 1-eps-theta[-2]-theta[-1]]
    gradient = [dot(row,theta)-value for row,value in zip(F,rhs)]
    gradient[-2] += -dual[0]+dual[2]
    gradient[-1] += -dual[1]+dual[2]
    scale = 1+vmax(rhs)+max(sum(map(abs,row)) for row in F)*vmax(theta)
    return dict(objective=objective, constraint_slacks=slack, design_residual=residual,
                stationarity_scaled=vmax(gradient)/scale,
                complementarity_scaled=vmax(a*b for a,b in zip(dual,slack))/(1+abs(objective)),
                primal_violation=max(D(0),-min(slack)), dual_violation=max(D(0),-min(dual)))


def feasible(u, epsilon):
    a,b = [Fraction.from_float(float(v)) for v in u]
    eps = Fraction.from_float(float(epsilon))
    return a >= eps and b >= eps and a+b <= 1-eps


def active(u, epsilon):
    a,b = [Fraction.from_float(float(v)) for v in u]
    eps = Fraction.from_float(float(epsilon))
    return [i for i,v in enumerate((a == eps, b == eps, a+b == 1-eps)) if v]


def audit_qp(row, epsilon, gates):
    assert row["status"] == "passed" and "exception" not in row
    inp, candidate = row["inputs"], row["candidate"]
    p = problem(inp, epsilon)
    assert candidate["epsilon"] == epsilon and candidate["regularization"] == inp["lambda"] > 0
    assert candidate["theta"] == candidate["w"]+candidate["u"]
    assert len(candidate["w"]) == len(inp["H"][0])
    all_sets = [[], [0], [1], [2], [0,1], [0,2], [1,2]]
    oracle_systems = 0
    for digits in (80,110):
        reference = row["reference"+str(digits)]
        assert reference["digits"] == digits
        records = reference["all_active_systems"]
        assert [v["active_system"] for v in records] == all_sets
        admitted = []
        for record in records:
            assert "exception" not in record
            rebuilt = kkt(p, record["theta"], record["multipliers"])
            for key in ("objective", "stationarity_scaled", "complementarity_scaled", "primal_violation", "dual_violation"):
                close(rebuilt[key], record[key])
            for a,b in zip(rebuilt["constraint_slacks"], record["constraint_slacks"]): close(a,b)
            valid = all(rebuilt[key] <= D("1e-60") for key in
                        ("stationarity_scaled", "complementarity_scaled", "primal_violation", "dual_violation"))
            assert record["valid"] == valid
            if valid: admitted.append(record)
            oracle_systems += 1
        assert len(admitted) == reference["valid_system_count"] and admitted
        selected = min(admitted, key=lambda v:D(v["objective"]))
        assert reference["theta"] == selected["theta"] and reference["multipliers"] == selected["multipliers"]
        assert reference["active_constraints"] == [i for i,v in enumerate(selected["constraint_slacks"]) if abs(D(v)) <= D("1e-55")]
        for key in ("objective", "stationarity_scaled", "complementarity_scaled", "primal_violation", "dual_violation"):
            assert reference[key] == selected[key]
    r80, r110 = row["reference80"], row["reference110"]
    errors = [abs(D(a)-D(b))/(1+abs(D(b))) for a,b in zip(candidate["theta"],r80["theta"])]
    precision = [abs(D(a)-D(b))/(1+abs(D(b))) for a,b in zip(r80["theta"],r110["theta"])]
    for i,(a,b) in enumerate(zip(errors,row["parameter_errors_normalized"])):
        close(a,b); gates.expect(row["checks"], "candidate_parameter_"+str(i), a, "2e-10")
    for a,b in zip(precision,row["reference_precision_parameter_errors"]): close(a,b)
    gates.expect(row["checks"], "candidate_full_objective", abs(D(candidate["objective"])-D(r80["objective"]))/
                 (1+abs(D(r80["objective"]))), "2e-11")
    gates.expect(row["checks"], "reference_precision_parameters", max(precision), "1e-60")
    gates.expect(row["checks"], "reference_precision_objective", abs(D(r80["objective"])-D(r110["objective"]))/
                 (1+abs(D(r110["objective"]))), "1e-60")
    rebuilt = kkt(p,candidate["theta"],r80["multipliers"])
    inspector = row["independent_candidate_kkt"]
    for key in ("objective", "stationarity_scaled", "complementarity_scaled"):
        close(rebuilt[key],inspector[key])
    for key in ("constraint_slacks", "design_residual"):
        for a,b in zip(rebuilt[key],inspector[key]): close(a,b)
    gates.expect(row["checks"], "candidate_kkt_stationarity", rebuilt["stationarity_scaled"], "5e-10")
    gates.expect(row["checks"], "candidate_kkt_complementarity", rebuilt["complementarity_scaled"], "2e-10")
    gates.expect(row["checks"], "candidate_objective_reporting", abs(D(candidate["objective"])-rebuilt["objective"])/
                 (1+abs(rebuilt["objective"])), "2e-11")
    for digits in (80,110):
        ref = row["reference"+str(digits)]
        values = kkt(p,ref["theta"],ref["multipliers"])
        for key in ("stationarity_scaled", "complementarity_scaled", "primal_violation", "dual_violation"):
            gates.expect(row["checks"], "reference_"+str(digits)+"_"+key, values[key], "1e-60")
    gates.expect(row["checks"], "exact_binary_triangle_feasibility", feasible(candidate["u"],epsilon))
    raw = candidate["raw_coordinates"]["raw_gain_logits"]
    gates.expect(row["checks"], "finite_raw_gain_coordinates", all(math.isfinite(v) for v in raw))
    exps = [D(1),D(raw[0]).exp(),D(raw[1]).exp()]
    recovered = [v/sum(exps) for v in exps]
    true_u = [1-D(candidate["u"][0])-D(candidate["u"][1]),*map(D,candidate["u"])]
    for a,b in zip(recovered,row["independent_softmax_roundtrip"]): close(a,b)
    gates.expect(row["checks"], "raw_gain_softmax_roundtrip", vmax(a-b for a,b in zip(recovered,true_u)), "5e-15")
    if "expected_active" in inp:
        gates.expect(row["checks"], "declared_geometry_active_set", r80["active_constraints"] == inp["expected_active"])
    gates.expect(row["checks"], "candidate_active_set_matches_reference", candidate["active_constraints"] == r80["active_constraints"])
    assert candidate["active_constraints"] == active(candidate["u"],epsilon)
    points = candidate["candidates"]
    gates.expect(row["checks"], "three_edge_minima_retained", [v["edge_index"] for v in points if "edge_index" in v] == [0,1,2])
    for j,point in enumerate(points):
        gates.expect(row["checks"], "candidate_"+str(j)+"_exact_feasible", feasible(point["u"],epsilon))
        vals = kkt(p,point["w"]+point["u"],[0,0,0])
        close(point["objective"],vals["objective"],"2e-12")
        for a,b in zip(point["design_residual"],vals["design_residual"]): close(a,b,"2e-12")
        assert point["active_constraints"] == active(point["u"],epsilon)
    selected = min(range(len(points)), key=lambda i:points[i]["objective"])
    assert candidate["selected_candidate_index"] == selected
    for key in ("w","u","objective","design_residual","active_constraints"):
        assert candidate[key] == points[selected][key]
    assert candidate["unconstrained_feasible"] == feasible(candidate["unconstrained_u"],epsilon)
    assert len(points) == 3+int(candidate["unconstrained_feasible"])
    S,t = [[D(v) for v in rr] for rr in candidate["reduced"]["S"]], list(map(D,candidate["reduced"]["t"]))
    assert S[0][1] == S[1][0] and S[0][0] > 0 and S[0][0]*S[1][1]-S[0][1]**2 > 0
    for rr,target in zip(S,t): close(dot(rr,candidate["unconstrained_u"]),target,"2e-12")
    op = candidate["operations"]
    gates.expect(row["checks"], "one_large_factorization", op["large_cholesky_attempts"] == op["large_cholesky_completed"] == 1)
    gates.expect(row["checks"], "zero_candidate_backward_calls", op["backward_calls"] == 0)
    assert op["triangular_solves"] == 2 and op["reduced_2x2_solves"] == 1 and op["edge_minimizations"] == 3
    assert op["full_objective_evaluations"] == len(points)
    return dict(name=inp["name"], active_constraints=candidate["active_constraints"],
                max_parameter_normalized=float(max(errors)), candidate_objective=candidate["objective"],
                stationary_kkt=float(rebuilt["stationarity_scaled"]), oracle_systems=oracle_systems)


def audit_controller(record, H, w, gains, bounds, domain, finance, config):
    state = record["state"]
    c,x = D(state["threshold"]),D(state["x"])
    gamma,eta,b0,Bp = [D(domain[k]) for k in ("gamma_exact_shape","eta_exact_shape","b0_exact_shape","positive_homogeneous_exact_shape")]
    rho = 1-(-D(finance["r"])*D(config["delay"])-gamma*(D(config["reset_gap"])-c)).exp()
    Q = (1+gamma)*b0*c.exp()+eta*(eta+gamma)*Bp*(eta*c).exp()
    risk = (-gamma*(x-c)).exp()/rho
    close(state["rho"],rho); close(state["Q"],Q); close(state["risk"],risk)
    close(state["value_cost_derivative"],-risk)
    close(state["risk_cost_derivative"],-gamma**2*risk/(rho*rho*Q))
    close(state["physical_boundary"],b0*c.exp()); close(state["active_gap"],x-c)
    linear = dot(H,w)
    logit = linear+D(gains["g_E"])*D(state["value"])-D(gains["g_N"])*risk
    probability = 1/(1+(-logit).exp())
    output = D(bounds["cost_low"])+D(bounds["delta_cost"])*probability
    slope = D(bounds["delta_cost"])*probability*(1-probability)*(
        -D(gains["g_E"])*risk-D(gains["g_N"])*D(state["risk_cost_derivative"]))
    for key,value in (("linear_logit_exact_binary",linear),("logit",logit),("probability",probability),
                      ("controller_cost",output),("controller_cost_derivative",slope),
                      ("cost_minus_controller",D(state["cost"])-output)):
        close(record[key],value)


def audit(root, result_path, receipt_path):
    started = time.monotonic()
    here = root/"hx_direct_gain_edit"
    assert sha(result_path) == RESULT_SHA and sha(here/"SOURCE_MANIFEST.json") == MANIFEST_SHA
    r,manifest,receipt = [json.loads(p.read_text()) for p in (result_path,here/"SOURCE_MANIFEST.json",receipt_path)]
    assert r["status"] == "passed" and not any(k in r for k in ("fatal_exception","summary_exception"))
    assert r["source_identity"]["manifest_sha256"] == MANIFEST_SHA and r["source_identity"]["manifest"] == manifest
    assert len(manifest["source_sha256"]) == 30
    for name,h in manifest["source_sha256"].items(): assert sha(root/name) == h,name
    assert r["source_identity"]["source_checks"] == [dict(path=n,expected_sha256=h,actual_sha256=h,passed=True)
                                                       for n,h in manifest["source_sha256"].items()]
    assert receipt["manifest_sha256"] == MANIFEST_SHA and receipt["result_sha256"] == RESULT_SHA
    assert receipt["result_bytes"] == result_path.stat().st_size and receipt["returncode"] == 0
    assert receipt["command"] == manifest["first_run_command"] and receipt["thread_environment"] == manifest["first_run_thread_environment"]
    assert receipt["first_and_only_candidate_run_for_this_manifest"] is True and receipt["new_remote_jobs"] == 0
    roster = json.loads((here/"ROSTER.json").read_text())
    assert r["roster"] == roster
    gates = CheckAudit()
    for entry in r["source_no_backward_audit"]["records"]:
        tree = ast.parse((root/entry["path"]).read_text())
        imports,backward = [],[]
        for node in ast.walk(tree):
            if isinstance(node,ast.Import): imports += [a.name for a in node.names]
            elif isinstance(node,ast.ImportFrom) and node.module: imports.append(node.module)
            elif isinstance(node,ast.Call):
                name = node.func.attr if isinstance(node.func,ast.Attribute) else node.func.id if isinstance(node.func,ast.Name) else ""
                if name in ("backward","value_and_grad","backward_function"): backward.append(dict(name=name,line=node.lineno))
        assert entry["imports"] == imports and entry["backward_api_calls_in_ast"] == backward == []
        assert entry["forbidden_framework_imports"] == [] and entry["passed"]
        assert all(i.split('.')[0] not in ("torch","tensorflow","jax","autograd") for i in imports)
    gates.expect(r["checks"],"source_no_backward_audit",r["source_no_backward_audit"]["passed"])
    gates.expect(r["checks"],"no_autodiff_framework_imported",not r["runtime_framework_audit"]["forbidden_imported_modules"])
    assert r["runtime_framework_audit"]["backward_calls"] == 0
    gates.expect(r["checks"],"all_eight_synthetic_cases_retained",len(r["synthetic"]) == 8)
    p = r["physical"]
    gates.expect(r["checks"],"all_four_physical_edits_retained",len(p["edits"]) == 4)
    gates.expect(r["checks"],"all_twenty_four_fixed_points_retained",sum(len(e["fixed_points"]) for e in p["edits"]) == 24)
    assert len(p["data_sets"]) == 2 and "exception" not in p
    specs = roster["geometry_cases"]+[roster["rank_deficient_case"]]
    basis = roster["synthetic_basis"]
    qp_summaries = []
    for i,(row,spec) in enumerate(zip(r["synthetic"],specs)):
        inp = row["inputs"]
        h,one,be,bn = [basis[k] for k in ("h","one","b_E","b_N")]
        lam = spec["lambda"]; ue,un=spec["u_unconstrained"]
        assert inp["name"] == spec["name"] and inp["lambda"] == lam
        assert inp["expected_active"] == spec["expected_active"]
        assert inp["B"] == [[a,b] for a,b in zip(be,bn)]
        H = [[a,b] for a,b in zip(h,one)] if i < 7 else [[a,2*a,b] for a,b in zip(h,one)]
        assert inp["H"] == H
        if i < 7:
            w0,w1=spec["w_unconstrained"]
            z=[(4+lam)/4*w0*a+(6+lam)/6*w1*b+(4+lam)/4*ue*c+(12+lam)/12*un*d for a,b,c,d in zip(h,one,be,bn)]
        else:
            z=[spec["z_h_coefficient"]*a+spec["z_constant_coefficient"]*b+(4+lam)/4*ue*c+(12+lam)/12*un*d for a,b,c,d in zip(h,one,be,bn)]
        assert inp["z"] == z
        qp_summaries.append(audit_qp(row,roster["epsilon"],gates))
    source_cases = json.loads((root/"hx_cost_boundary/cases.json").read_text())
    config = next(c for c in source_cases["configurations"] if c["name"] == roster["frozen_cost_cell"]["configuration_name"])
    assert p["frozen_configuration"] == config
    finance = {**source_cases["base_parameters"],**{k:config[k] for k in ("maturity","liquidity")}}
    assert p["financial_parameters"] == finance
    bounds,domain = p["domain"]["returned_bounds"],p["domain"]["reference80"]
    assert p["domain"]["status"] == "passed"
    cl,ch = map(D,bounds["wide_threshold_interval"])
    gamma,eta,b0,Bp = [D(domain[k]) for k in ("gamma_exact_shape","eta_exact_shape","b0_exact_shape","positive_homogeneous_exact_shape")]
    qraw = (1+gamma)*b0*cl.exp()+min(eta*(eta+gamma)*Bp,D(0))*(eta*ch).exp()
    rho = 1-(-D(finance["r"])*D(config["delay"])-gamma*(D(config["reset_gap"])-ch)).exp()
    nmax = (-gamma*(D(bounds["active_x_interval"][0])-ch)).exp()/rho
    exact = dict(q_raw_exact_shape=qraw,rho_lower_exact_shape=rho,N_upper_exact_shape=nmax,
                 M_N_upper_exact_shape=gamma**2*nmax/(rho*rho*qraw),M_b_upper_exact_shape=b0*ch.exp()*gamma/(rho*qraw))
    exact.update(sigmoid_low_exact_binary=D(bounds["cost_low"]),sigmoid_high_exact_binary_sum=D(bounds["cost_low"])+D(bounds["delta_cost"]))
    exact["binary_sigmoid_low_margin"] = exact["sigmoid_low_exact_binary"]-D(domain["wide_cost_low_exact_shape"])
    exact["binary_sigmoid_high_margin"] = D(domain["wide_cost_high_exact_shape"])-exact["sigmoid_high_exact_binary_sum"]
    for bound,key in (("Q_min","q_raw_exact_shape"),("N_max","N_upper_exact_shape"),("M_N","M_N_upper_exact_shape"),("M_b","M_b_upper_exact_shape")):
        exact["returned_"+bound+"_slack"] = exact[key]-D(bounds[bound]) if bound=="Q_min" else D(bounds[bound])-exact[key]
    for key,value in exact.items(): close(domain[key],value)
    for name in ("q_raw_exact_shape","rho_lower_exact_shape","N_upper_exact_shape","M_N_upper_exact_shape","M_b_upper_exact_shape",
                 "binary_sigmoid_low_margin","binary_sigmoid_high_margin","returned_Q_min_slack","returned_N_max_slack","returned_M_N_slack","returned_M_b_slack"):
        gates.expect(p["domain"]["checks"],name,exact[name],0,">")
    gates.expect(p["domain"]["checks"],"binary_float_upper_endpoint_inside_exact_wide_domain",D(domain["wide_cost_high_exact_shape"])-D(bounds["cost_high"]),0,">")
    gates.expect(p["domain"]["checks"],"wide_minimum_active_gap",D(bounds["active_x_interval"][0])-ch,D(bounds["minimum_active_gap"]),">=")
    gates.expect(p["domain"]["checks"],"all_returned_bounds_positive_finite",all(math.isfinite(bounds[k]) and bounds[k]>0 for k in ("Q_min","rho_positive_intermediate","N_max","M_N","M_b")))
    assert bounds["q_bar"] == roster["q_max"]*(1-roster["epsilon"])
    assert bounds["L_kappa"] == bounds["delta_cost"]/4
    targets_by_name = {}
    for targets,spec in zip(p["data_sets"],roster["controller_data_sets"]):
        assert targets["name"] == spec["name"] and targets["features"] == spec["features"]
        assert targets["target_origin"] == spec["target_origin"] and len(targets["records"]) == 6
        assert targets["H"] == [row+[1.0] for row in spec["features"]]
        for i,rec in enumerate(targets["records"]):
            assert rec["index"] == i and rec["supplied_threshold"] == spec["target_thresholds"][i]
            assert rec["active_state"] == spec["active_states"][i]
            assert rec["cost_target_float"] == rec["curve"]["stationary_cost"]
            probability = (rec["cost_target_float"]-bounds["cost_low"])/bounds["delta_cost"]
            assert 0 < probability < 1 and rec["probability_float"] == probability
            assert targets["z"][i] == rec["target_logit_float"] == math.log(probability)-math.log1p(-probability)
            state = rec["actual_target_state"]
            assert state["solution"]["cost"] == rec["cost_target_float"] and state["x"] == rec["active_state"]
            assert rec["inverse_threshold_error"] == abs(state["solution"]["threshold"]-rec["supplied_threshold"])
            assert targets["B"][i] == [roster["q_max"]*state["value"]/(bounds["L_kappa"]*bounds["N_max"]),
                                        -roster["q_max"]*state["risk"]/(bounds["L_kappa"]*bounds["M_N"])]
        targets_by_name[targets["name"]] = targets
    actual_traces,mp_traces = 0,0
    budget_records,values_seen = [],[]
    for ei,edit in enumerate(p["edits"]):
        targets = p["data_sets"][ei//2]
        lam = roster["controller_lambdas"][ei%2]
        assert edit["name"] == targets["name"]+"/lambda="+str(lam) and edit["lambda"] == lam
        assert edit["status"] == "passed" and "exception" not in edit
        qi = edit["qp"]["inputs"]
        assert qi == dict(name=edit["name"],H=targets["H"],B=targets["B"],z=targets["z"],**{"lambda":lam},kind="supplied_internal_threshold_controller")
        qp_summaries.append(audit_qp(edit["qp"],roster["epsilon"],gates))
        candidate,gains = edit["qp"]["candidate"],edit["gains"]
        w,u = candidate["w"],candidate["u"]
        assert [gains["u_E"],gains["u_N"]] == u
        assert gains["g_E"] == roster["q_max"]*u[0]/(bounds["L_kappa"]*bounds["N_max"])
        assert gains["g_N"] == roster["q_max"]*u[1]/(bounds["L_kappa"]*bounds["M_N"])
        lk = D(bounds["delta_cost"])/4
        qmat = lk*(D(gains["g_E"])*D(bounds["N_max"])+D(gains["g_N"])*D(bounds["M_N"]))
        close(edit["contraction"]["q_materialized_exact_binary"],qmat)
        qsafe = math.nextafter(max(bounds["q_bar"],float(qmat)),math.inf)
        assert edit["contraction"]["q_safe"] == qsafe and edit["contraction"]["q_bar"] == bounds["q_bar"]
        q = D(qsafe)
        gates.expect(edit["checks"],"materialized_gain_budget",qmat,D(bounds["q_bar"])+D("1e-12"))
        gates.expect(edit["checks"],"outward_contraction_bound",q,qmat,">=")
        gates.expect(edit["checks"],"contraction_strictly_below_one",q,1,"<")
        gates.expect(edit["checks"],"all_linear_and_constant_coefficients_edited",len(w)==len(targets["features"][0])+1 and candidate["constant_column_regularized"])
        for i,row in enumerate(edit["fixed_points"]):
            assert row["index"] == i and row["status"] == "passed" and "exception" not in row
            H,B,target = targets["H"][i],targets["B"][i],targets["records"][i]
            actual,at,ar,fp = [row[k] for k in ("actual","true_at_target","true_at_returned_threshold","true_edited_fixed_point")]
            assert len(actual["trace"]) == actual["controller_calls_including_final"] == actual["root_function_calls"]+1
            assert actual["final"] == actual["trace"][-1]
            for j,entry in enumerate(actual["trace"]):
                state=entry["state"]
                assert entry["input_cost"] == state["solution"]["cost"] and state["solution"]["semantic"] == "stationary"
                assert state["x"] == target["active_state"]
                assert state["financial_parameters_frozen"] is True and state["financial_parameter_gradients_implemented"] is False
                assert entry["logit"] == math.fsum((actual["linear_logit_float"],gains["g_E"]*state["value"],-gains["g_N"]*state["risk"]))
                close(actual["linear_logit_float"],dot(H,w),"2e-15")
                logit = entry["logit"]
                prob = 1/(1+math.exp(-logit)) if logit>=0 else math.exp(logit)/(1+math.exp(logit))
                assert entry["probability"] == prob
                assert entry["controller_cost"] == bounds["cost_low"]+bounds["delta_cost"]*prob
                assert entry["cost_minus_controller"] == entry["input_cost"]-entry["controller_cost"]
                slope = bounds["delta_cost"]*prob*(1-prob)*(gains["g_E"]*state["value_cost_derivative"]-gains["g_N"]*state["risk_cost_derivative"])
                assert entry["actual_controller_derivative"] == slope
                assert state["value_cost_derivative"] == -state["risk"]
                gates.expect(row["checks"],"actual_slope_"+str(j),abs(D(slope)),q+D("1e-12"))
                gates.expect(row["checks"],"actual_active_branch_"+str(j),state["risk_derivative_status"] == "continuation" and state["state_minus_threshold"]>=bounds["minimum_active_gap"])
                actual_traces += 1
            for record in (at,ar,fp["initial_left"],fp["initial_right"],fp["final"]):
                audit_controller(record,H,w,gains,bounds,domain,finance,config)
                values_seen.append(D(record["state"]["value"]))
            assert D(at["state"]["threshold"]) == D(target["supplied_threshold"])
            assert D(ar["state"]["threshold"]) == D(actual["final"]["state"]["solution"]["threshold"])
            left,right=cl,ch
            trace=fp["trace"]
            assert len(trace)==fp["function_evaluations"]==fp["iterations"]+2
            for j,record in enumerate(trace):
                cval=D(record["threshold"]); residual=D(record["cost_minus_controller"])
                if j<2:
                    close(cval,(left,right)[j]); assert (residual>0 if j==0 else residual<0)
                    close(residual,fp[("initial_left","initial_right")[j]]["cost_minus_controller"])
                else:
                    close(cval,(left+right)/2)
                    if j != len(trace)-1:
                        if residual>0:left=cval
                        else:right=cval
            for a,b in zip(fp["final_bracket"],(left,right)):close(a,b)
            close(fp["final"]["state"]["threshold"],trace[-1]["threshold"])
            close(fp["final"]["cost_minus_controller"],trace[-1]["cost_minus_controller"])
            mp_traces += len(trace)
            final=actual["final"]
            x=D(target["active_state"]); cret=D(final["state"]["solution"]["threshold"])
            Kstar,Khat,Keff,Kfixed = D(at["state"]["cost"]),D(actual["returned_cost"]),D(ar["state"]["cost"]),D(fp["final"]["state"]["cost"])
            Bstar,Bret,Beff = D(at["state"]["physical_boundary"]),D(final["state"]["solution"]["physical_boundary"]),D(ar["state"]["physical_boundary"])
            probstar=(Kstar-D(bounds["cost_low"]))/D(bounds["delta_cost"])
            assert 0<probstar<1
            zstar=probstar.ln()-(1-probstar).ln();zdesign=D(targets["z"][i])
            edesign=dot(H,w)+dot(B,u)-zdesign
            etrue=D(at["logit"])-zstar;deltae=etrue-edesign
            epsret=abs(Keff-Khat);epsfwd=abs(D(ar["controller_cost"])-D(final["controller_cost"]))
            rfp=abs(Khat-D(final["controller_cost"]));epsB=abs(Bret-Beff)
            common=(lk*(abs(edesign)+abs(deltae))+epsret+epsfwd+rfp)/(1-q)
            physical_bound=D(bounds["M_b"])*common+epsB
            oracle_resid=abs(D(fp["final"]["cost_minus_controller"]))
            truebound=(lk*abs(etrue)+oracle_resid)/(1-q)
            numerical_scale=1+abs(Khat)+D(bounds["delta_cost"])
            target_scale=1+abs(Kstar)+D(bounds["delta_cost"])
            deltascale=1+abs(zstar)+abs(D(gains["g_E"])*D(at["state"]["value"]))+abs(D(gains["g_N"])*D(at["state"]["risk"]))
            numeric_target=target["actual_target_state"]
            storedlogit=math.fsum((actual["linear_logit_float"],gains["g_E"]*numeric_target["value"],-gains["g_N"]*numeric_target["risk"]))
            designerror=abs(D(storedlogit)-(zdesign+edesign))
            budget=dict(K_target_true=Kstar,K_hat=Khat,K_effective=Keff,K_true_edited_fixed_point=Kfixed,
                        B_target_true=Bstar,B_returned=Bret,B_effective_true=Beff,z_target_true=zstar,
                        e_design=edesign,e_true=etrue,delta_e=deltae,eps_ret=epsret,eps_forward=epsfwd,
                        r_fp=rfp,eps_boundary=epsB,q_safe=q,common_cost_error_bound=common,physical_error_bound=physical_bound,
                        oracle_root_residual=oracle_resid,true_model_target_bound_including_oracle_residual=truebound,
                        actual_cost_target_error=abs(Khat-Kstar),effective_cost_target_error=abs(Keff-Kstar),
                        actual_physical_target_error=abs(Bret-Bstar),true_model_cost_target_error=abs(Kfixed-Kstar),
                        numerical_cost_error_vs_true_fixed_point=abs(Khat-Kfixed),numerical_cost_error_normalized=abs(Khat-Kfixed)/(1+abs(Kfixed)+D(bounds["delta_cost"])),
                        eps_ret_normalized=epsret/numerical_scale,eps_forward_normalized=epsfwd/numerical_scale,
                        eps_boundary_normalized=epsB/(1+abs(Beff)),delta_e_normalized=abs(deltae)/deltascale,
                        design_identity_error=designerror,design_identity_error_normalized=designerror/(1+abs(zdesign)+abs(edesign)),
                        actual_cost_bound_excess_normalized=max(D(0),abs(Khat-Kstar)-common)/target_scale,
                        effective_cost_bound_excess_normalized=max(D(0),abs(Keff-Kstar)-common)/target_scale,
                        physical_bound_excess_normalized=max(D(0),abs(Bret-Bstar)-physical_bound)/(1+abs(Bstar)),
                        true_model_target_bound_excess_normalized=max(D(0),abs(Kfixed-Kstar)-truebound)/target_scale,
                        target_cost_materialization_difference=D(target["cost_target_float"])-Kstar,stored_target_controller_logit=D(storedlogit))
            assert set(budget)==set(row["error_budget"])
            for k,v in budget.items():close(v,row["error_budget"][k])
            budget_records.append(budget)
            close(fp["residual_normalized"],oracle_resid/(1+abs(Kfixed)+D(bounds["delta_cost"])))
            assert actual["root_residual_normalized"] == abs(final["cost_minus_controller"])/(1+abs(actual["returned_cost"])+bounds["delta_cost"])
            gates.expect(row["checks"],"actual_outer_root_converged",actual["root_converged"])
            gates.expect(row["checks"],"actual_root_residual",actual["root_residual_normalized"],"2e-12")
            gates.expect(row["checks"],"independent_root_converged",fp["converged"])
            gates.expect(row["checks"],"independent_root_residual",D(fp["residual_normalized"]),"1e-55")
            gates.expect(row["checks"],"independent_initial_signs",D(fp["initial_left"]["cost_minus_controller"])>0 and D(fp["initial_right"]["cost_minus_controller"])<0)
            limits={"numerical_cost_error_normalized":"2e-9","eps_ret_normalized":"2e-11","eps_forward_normalized":"2e-9","eps_boundary_normalized":"2e-11","delta_e_normalized":"2e-9","design_identity_error_normalized":"5e-12","actual_cost_bound_excess_normalized":"2e-10","effective_cost_bound_excess_normalized":"2e-10","physical_bound_excess_normalized":"2e-10","true_model_target_bound_excess_normalized":"2e-10"}
            for k,limit in limits.items():gates.expect(row["checks"],k,budget[k],limit)
            gates.expect(row["checks"],"target_inverse_threshold_error",target["inverse_threshold_error"],"2e-12")
            low,high=map(D,(domain["wide_cost_low_exact_shape"],domain["wide_cost_high_exact_shape"]))
            for name,value in (("target",Kstar),("returned",Khat),("effective",Keff),("true_fixed_point",Kfixed)):
                gates.expect(row["checks"],name+"_cost_in_exact_wide_domain",low<value<high)
            gates.expect(row["checks"],"returned_threshold_in_wide_domain",cl<cret<ch)
            gates.expect(row["checks"],"returned_active_gap",x-cret,D(bounds["minimum_active_gap"]),">=")
            gates.expect(row["checks"],"true_fixed_point_active_gap",D(fp["final"]["state"]["active_gap"]),D(bounds["minimum_active_gap"]),">=")
            for name,record in (("target",at),("returned",ar),("true_fixed_point",fp["final"])):
                gates.expect(row["checks"],name+"_exact_slope",abs(D(record["controller_cost_derivative"])),q+D("1e-12"))
            gates.expect(row["checks"],"true_target_sigmoid_residual_bound_excess",max(D(0),abs(D(at["controller_cost"])-Kstar)-lk*abs(etrue))/target_scale,"2e-10")
    registered=list(check_lists(r))
    assert len(registered)==1332 and gates.visited==set(map(id,registered))
    assert all(v["passed"] for v in registered) and r["summary"]["failed_checks"]==[]
    summary=r["summary"]
    for k,v in dict(check_count=1332,passed_check_count=1332,synthetic_qp_count=8,physical_edit_count=4,actual_fixed_point_count=24,qp_completed_count=12,qp_passed_count=12,fixed_point_passed_count=24).items():assert summary[k]==v
    for k,v in summary["maxima"].items():close(max(b[k] for b in budget_records),v)
    all_qp=r["synthetic"]+[e["qp"] for e in p["edits"]]
    all_fp=[v for e in p["edits"] for v in e["fixed_points"]]
    for record,key in (([v["candidate"] for v in all_qp],"candidate_qp_total_cost"),([v["actual"] for v in all_fp],"actual_fixed_point_total_cost"),([v["true_edited_fixed_point"] for v in all_fp],"oracle_fixed_point_total_cost")):
        for field in ("wall_seconds","process_cpu_seconds"):
            assert math.fsum(v[field] for v in record)==summary[key][field]
    for k in ("large_cholesky_attempts","large_cholesky_completed","edge_minimizations","backward_calls"):
        assert sum(v["candidate"]["operations"][k] for v in all_qp)==summary["candidate_qp_total_cost"][k]
    ops=p["operation_receipt"]["operations"]
    assert actual_traces==149 and mp_traces==4727
    assert ops==dict(stationary_api_calls=actual_traces+12,target_curve_calls=12,target_state_calls=12,controller_evaluations=actual_traces,outer_root_solves=24,backward_calls=0)
    cache=p["operation_receipt"]
    assert cache["inverse_cache_misses_delta"]+cache["inverse_cache_hits_delta"]==ops["stationary_api_calls"]
    assert cache["inverse_cache_misses_delta"]==cache["inverse_cache_end"]["misses"]-cache["inverse_cache_start"]["misses"]
    assert cache["inverse_cache_hits_delta"]==cache["inverse_cache_end"]["hits"]-cache["inverse_cache_start"]["hits"]
    assert p["oracle_operations"]==dict(state_evaluations=mp_traces+48,positive_equity_cache_misses=6,controller_evaluations=mp_traces+48,fixed_point_bisections=24,bisection_function_evaluations=mp_traces,backward_calls=0)
    assert sum(v["oracle_systems"] for v in qp_summaries)==168
    return dict(schema="hepta.hcsn.direct-gain-edit.independent-saved-audit.v1",passed=True,
                result_sha256=RESULT_SHA,manifest_sha256=MANIFEST_SHA,source_count=30,
                registered_gates_rebuilt=1332,qp_count=12,full_kkt_systems_rebuilt=168,
                qp_rows=qp_summaries,controller_edits=4,actual_fixed_points=24,true_model_fixed_points=24,
                numerical_controller_traces=actual_traces,independent_bisection_trace_points=mp_traces,
                all_error_budget_fields_rebuilt=24*len(budget_records[0]),
                maxima={k:float(max(b[k] for b in budget_records)) for k in summary["maxima"]},
                q_safe_values=[e["contraction"]["q_safe"] for e in p["edits"]],
                net_regenerative_value_min=float(min(values_seen)),
                net_regenerative_value_max=float(max(values_seen)),
                qualified_costs={"candidate_qp_total":summary["candidate_qp_total_cost"],
                                 "actual_fixed_points":summary["actual_fixed_point_total_cost"],
                                 "oracle_fixed_points":summary["oracle_fixed_point_total_cost"],
                                 "qualification_wall_seconds":r["wall_seconds"],
                                 "qualification_process_cpu_seconds":r["process_cpu_seconds"],
                                 "enclosing_process_wall_seconds":receipt["enclosing_wall_seconds"]},
                new_candidate_imports=0,new_oracle_imports=0,new_root_solves=0,new_model_forwards=0,
                audit_wall_seconds=time.monotonic()-started,
                limitations=["Supplied internal targets, no external-label learning or BP speed comparator.",
                             "Positive ridge leaves true-model target error; it is not numerical solver error.",
                             "Net regenerative U can be negative at external costs and is retained without clipping.",
                             "Saved high-precision prices are not regenerated; this checks evidence algebra and source identity.",
                             "No joint physical-parameter editing, temporal population, or full-network learning claim."])


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--result",type=Path,required=True)
    parser.add_argument("--math-root",type=Path,required=True)
    parser.add_argument("--receipt",type=Path)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    if args.output.exists():raise FileExistsError("Create-only audit output already exists")
    receipt=args.receipt or args.result.with_name("RUN_RECEIPT.json")
    with localcontext() as ctx:
        ctx.prec=160
        report=audit(args.math_root,args.result,receipt)
    report["auditor_sha256"]=sha(Path(__file__))
    with args.output.open("x") as handle:json.dump(report,handle,indent=2,allow_nan=False);handle.write("\n")
    print(json.dumps({k:report[k] for k in ("passed","source_count","registered_gates_rebuilt","qp_count","full_kkt_systems_rebuilt","actual_fixed_points","all_error_budget_fields_rebuilt","audit_wall_seconds")},indent=2))


if __name__=="__main__":main()
