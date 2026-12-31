"""Independent saved-output verification; no candidate imports or optimization."""
from fractions import Fraction as Q
import hashlib
import json
from pathlib import Path
import sys
import zipfile

ROOT = Path(sys.argv[1])
checks = []
def need(label, ok):
    checks.append({"name": label, "ok": bool(ok)})
    if not ok:
        raise AssertionError(label)

def pin(b):
    return {"bytes": len(b), "sha256": hashlib.sha256(b).hexdigest()}

def exact(x):
    if type(x) not in (int, str):
        raise TypeError("saved exact rational required")
    return Q(x)

def interval(x):
    a, b = map(exact, x)
    need("interval_order", a <= b)
    return a, b

def square_enclosure(ab, target):
    a, b = interval(ab)
    need("saved_square_enclosure", 0 <= a <= b and a*a <= target <= b*b)
    return a, b

def risk(s):
    p = list(map(exact, s["p"]))
    y = list(map(exact, s["values"]))
    q = list(map(exact, s["feasible_q"]))
    beta, delta = exact(s["beta"]), exact(s["delta"])
    need("risk_domain", len(p) == len(y) == len(q) and all(v > 0 for v in p)
         and sum(p) == sum(q) == 1 and all(v >= 0 for v in q)
         and beta >= 0 and delta > 0)
    mu = sum(a*b for a, b in zip(p, y))
    var = sum(a*(b-mu)**2 for a, b in zip(p, y))
    need("risk_saved_moments", mu == exact(s["mean"]) and var == exact(s["variance"]))
    value, old, primal = (interval(s[k]) for k in ("value", "original_value", "primal_value"))
    chi = sum((b-a)**2/a for a, b in zip(p, q))
    need("risk_saved_chi", chi == exact(s["chi_square"]))
    original_ok = all(v <= mu or beta**2*(v-mu)**2 <= 1+var/delta for v in y)
    need("original_feasibility_flag", original_ok == s["original_optimizer_nonnegative"])
    need("no_bracket_expansions", s["bracket_expansions"] == 0)
    if beta == 0 or var == 0:
        need("degenerate_solution", value == old == primal == (mu, mu) and q == p
             and chi == 0 and s["iterations"] == 0 and exact(s["inner_gap_upper"]) == 0)
        need("degenerate_root", s["root"] is None if beta == 0
             else interval(s["root"]) == (y[0]+1/beta, y[0]+1/beta))
        return
    old_sqrt = square_enclosure(
        (str(1-(old[1]-mu)/(beta*delta)),
         str(1-(old[0]-mu)/(beta*delta))), 1+var/delta)
    # R0 = mu + beta*delta*(1-sqrt(1+var/delta)).
    need("old_value_reconstruction",
         old == (mu+beta*delta*(1-old_sqrt[1]), mu+beta*delta*(1-old_sqrt[0])))
    lower, upper = interval(s["root"])
    def terms(t):
        z = [max(Q(0), t-v) for v in y]
        return sum(a*b for a,b in zip(p,z)), sum(a*b*b for a,b in zip(p,z)), z
    def residual(t):
        a,b,_ = terms(t)
        return b+delta-(1+beta*beta*delta)*a*a
    need("root_signs_and_precision", residual(lower) >= 0 >= residual(upper)
         and upper-lower <= Q(1, 1 << 80))
    need("root_saved_residuals",
         tuple(map(exact,s["root_residuals"])) == (residual(lower),residual(upper)))
    il, iu = interval(s["root_initial_bracket"])
    expected_lower = min(y)+1/beta
    if original_ok:
        expected_lower = max(expected_lower,mu+old_sqrt[0]/beta)
    need("initial_proved_bracket", (il,iu) == (expected_lower,mu+old_sqrt[1]/beta)
         and il <= lower <= upper <= iu and residual(il) >= 0 >= residual(iu))
    fl, _, zl = terms(lower)
    fu, _, zu = terms(upper)
    need("root_positive_normalizer", fl > 0 and fu >= fl)
    expected_q = [a*b/fu for a,b in zip(p,zu)]
    bounds = [interval(v) for v in s["q_bounds"]]
    need("probability_enclosures", q == expected_q and
         bounds == [(a*b/fu,min(Q(1),a*c/fl)) for a,b,c in zip(p,zl,zu)])
    need("strict_ball_feasibility", 0 <= chi < beta*beta*delta)
    eqy = sum(a*b for a,b in zip(q,y))
    penalty = (primal[0]-eqy,primal[1]-eqy)
    sqrt_penalty = square_enclosure(
        (str(1-penalty[1]/(beta*delta)),str(1-penalty[0]/(beta*delta))),
        1-chi/(beta*beta*delta))
    need("primal_penalty_reconstruction",
         penalty == (beta*delta*(1-sqrt_penalty[1]),beta*delta*(1-sqrt_penalty[0])))
    ymin = min(y)
    expected_low = max(ymin,ymin+sum(b[0]*(v-ymin) for b,v in zip(bounds,y))+penalty[0])
    need("risk_value_enclosure", value == (expected_low,min(mu,primal[1]))
         and exact(s["inner_gap_upper"]) == primal[1]-value[0])
    zero = [i for i,v in enumerate(y) if upper <= v]
    positive = [i for i,v in enumerate(y) if v < lower]
    unresolved = [i for i in range(len(y)) if i not in zero and i not in positive]
    need("support_partition", s["guaranteed_zero"] == zero and
         s["guaranteed_positive"] == positive and s["unresolved_support"] == unresolved)

def verify():
    raw = (ROOT/"COUPLING_PUBLIC.zip").read_bytes()
    need("normal_zip_pin", pin(raw) == {"bytes":151617,
         "sha256":"ba434cad833bd5637c364c564e2c4978db3543656db99d6fdddf66574070807b"})
    with zipfile.ZipFile(ROOT/"COUPLING_PUBLIC.zip") as z:
        names = z.namelist()
        need("archive_complete", len(names) == len(set(names)) == 24 and z.testzip() is None)
        files = {n:z.read(n) for n in names}
    parent = json.loads(files["parent/PARENT_BUNDLE.original.json"])
    for f in parent["files"]:
        need("original_source:"+f["name"], files["source/"+f["name"]] == f["content"].encode()
             and pin(f["content"].encode()) == {"bytes":f["bytes"],"sha256":f["sha256"]})
    result = json.loads(files["result/RESULT.json"])
    need("result_pin", pin(files["result/RESULT.json"]) == {"bytes":209805,
         "sha256":"c1c4f6e1e2ffc5bd6f48450e4b731e94d0fd62b937f02bbab457411144076369"})
    need("all_scientific_checks", len(result["checks"]) == 230
         and len({v["name"] for v in result["checks"]}) == 230
         and all(v["ok"] is True for v in result["checks"]))
    need("no_primary_integrity_failure", result["status"] == "PASS"
         and result["primary_failure"] is None and not result["integrity_failures"]
         and not result["failed_partial_scientific_work_unknown"])
    need("unchanged_sources", result["source_before"] == result["source_after"])
    menu = json.loads(files["source/MENU.json"])
    records = result["records"]
    pairs = records[:9]
    need("all_frozen_pairs", len(records) == 19 and [r["input"] for r in pairs] == menu["pairs"])
    solved = []
    for r in pairs:
        a = r["parsed"]
        p, pp = (list(map(exact,a[side]["p"])) for side in ("left","right"))
        matrix = [list(map(exact,row)) for row in a["matrix"]]
        need(r["id"]+".marginals", [sum(row) for row in matrix] == p and
             [sum(row[j] for row in matrix) for j in range(len(pp))] == pp)
        ys = {}
        for side in ("left","right"):
            obs = a[side]["observations"]
            ys[side] = [exact(o["reward"])-exact(o["cost"])+
                        exact(o["discount"])*exact(o["continuation"]) for o in obs]
            need(r["id"]+"."+side+".payoff", ys[side] == list(map(exact,a[side]["values"])))
        entries = [(i,j,v) for i,row in enumerate(matrix) for j,v in enumerate(row) if v > 0]
        ws = [v for _,_,v in entries]
        diffs = [ys["left"][i]-ys["right"][j] for i,j,_ in entries]
        mu = sum(w*d for w,d in zip(ws,diffs))
        var = sum(w*(d-mu)**2 for w,d in zip(ws,diffs))
        second = sum(w*d*d for w,d in zip(ws,diffs))
        need(r["id"]+".coupled_moments", mu == exact(a["mean"]) and
             var == exact(a["variance"]) and second == exact(a["second"]) == var+mu*mu)
        b2 = exact(a["beta"])**2*exact(a["delta"])
        b = r["bound"]
        radius = square_enclosure(b["centered_radius"],b2*var)
        coarse = square_enclosure(b["coarse_absolute"],(1+b2)*second)
        signed = (mu-radius[1],mu+radius[1])
        need(r["id"]+".transport_bound", interval(b["signed_interval"]) == signed and
             exact(b["absolute_upper"]) == min(abs(mu)+radius[1],coarse[1]))
        for name,s in r["solves"].items():
            risk(s)
            solved.append(s)
            side = name.removeprefix("joint_")
            if name.startswith("joint_"):
                ep, ey = ws,[ys[side][ij[0 if side=="left" else 1]] for ij in entries]
            else:
                allp = p if side=="left" else pp
                indices = [i for i,v in enumerate(allp) if v > 0]
                ep, ey = [allp[i] for i in indices],[ys[side][i] for i in indices]
            need(r["id"]+"."+name+".source_law", ep == list(map(exact,s["p"]))
                 and ey == list(map(exact,s["values"])))
        lv, rv = (interval(r["solves"][side]["value"]) for side in ("left","right"))
        diff = (lv[0]-rv[1],lv[1]-rv[0])
        width = lv[1]-lv[0]+rv[1]-rv[0]
        need(r["id"]+".difference_accounting", interval(r["actual_risk_difference_interval"]) == diff
             and max(diff[0],signed[0]) <= min(diff[1],signed[1])
             and signed[0]-width <= diff[0] <= diff[1] <= signed[1]+width)
        if "root_actions" in r:
            stop = exact(r["direct_stop_value"])
            for side,v in (("left",lv),("right",rv)):
                action = "stop" if v[1] < stop else ("continue" if stop < v[0] else "unresolved")
                need(r["id"]+"."+side+".stop", action == r["root_actions"][side]
                     == r["input"]["expected"][side+"_action"] and action != "unresolved")
            if "real_regret_of_reference_stop_interval" in r:
                regret = (lv[0]-stop,lv[1]-stop)
                need("nonzero_reference_policy_regret",
                     interval(r["real_regret_of_reference_stop_interval"]) == regret
                     and 0 < regret[0] <= regret[1] <= exact(r["dynamic_2e_upper"])
                     and exact(r["dynamic_2e_upper"]) == 2*exact(b["absolute_upper"]))
    d = records[-1]
    for key in ("left_solve","right_solve"):
        risk(d[key]); solved.append(d[key])
    need("discontinuous_readout_counterexample", interval(d["risk_difference"]) == (Q(-1),Q(-1))
         and exact(d["claimed_unit_lipschitz_bound_squared"]) < 1)
    work = result["work"]
    need("complete_fixed_work", len(solved) == 38 and
         sum(s["iterations"] for s in solved) == work["risk_bisection_iterations"] == 326
         and work["risk_solve_calls_started"] == work["risk_solve_calls_completed"] == 38
         and work["pair_cases_started"] == work["pair_cases_completed"] == 9
         and work["bound_sqrt_calls_started"] == work["bound_sqrt_calls_completed"] == 21
         and result["model_calls"] == result["native_calls"] == result["training_steps"] == 0)
    owner = json.loads((ROOT/"COUPLING_OWNER.json").read_bytes())
    final = json.loads((ROOT/"stdout.log").read_bytes())
    collect = json.loads((ROOT/"NORMAL_COLLECT.original.json").read_bytes())["result"]
    need("owner_and_outer_completion", owner["status"] == final["status"] == "PASS"
         and owner["child"]["returncode"] == 0 and owner["child"]["reaped"]
         and owner["child"]["streams"]["stdout"]["eof"] and owner["child"]["streams"]["stderr"]["eof"]
         and final["owner"] == pin((ROOT/"COUPLING_OWNER.json").read_bytes()))
    need("normal_collect_and_release", collect["state"] == "COLLECTED"
         and collect["receipts"]["observation"]["submit_attempts"] == 1
         and collect["receipts"]["observation"]["cloud_execution_stopped"] is True
         and collect["receipts"]["release"]["phase"] == "released"
         and collect["receipts"]["release"]["release_submit_attempts"] == 1
         and collect["outputs"]["missing_expected_artifacts"] == [])
    return {"verified_saved_risk_outputs":len(solved),"new_root_solves":0,"new_sqrt_calls":0,
            "model_calls":0,"provider_calls":0,"source_imports":0}

report = {"schema":"ndu-coupling-independent-saved-review-v1","passed":False,"checks":checks}
try:
    report["scope"] = verify()
    report["passed"] = True
except BaseException as exc:
    report["error"] = {"type":type(exc).__name__,"message":str(exc)}
report["check_count"] = len(checks)
target = ROOT/"SAVED_REVIEW.original.json"
target.open("xb").write((json.dumps(report,sort_keys=True,separators=(",",":"))+"\n").encode())
print(json.dumps({"passed":report["passed"],"checks":len(checks),"error":report.get("error"),
                  "receipt":pin(target.read_bytes())},sort_keys=True))
raise SystemExit(0 if report["passed"] else 1)
