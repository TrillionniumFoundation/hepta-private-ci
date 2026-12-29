"""One independent seam FD supplement; never rerun the old qualification."""
import argparse
import ast
import hashlib
import json
import math
import os
from pathlib import Path
import stat
import sys
from . import config as C
from .evidence import Evidence, clean


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read_bound(path, cap, evidence):
    fd = os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    primary = None
    try:
        before = os.fstat(fd)
        require(stat.S_ISREG(before.st_mode) and before.st_size <= cap,"bounded regular file required")
        chunks, total = [], 0
        while True:
            part = os.read(fd,65536)
            if not part:
                break
            total += len(part)
            require(total <= cap,"read cap")
            chunks.append(part)
        after = os.fstat(fd)
        fields = lambda s:(s.st_dev,s.st_ino,s.st_mode,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
        require(fields(before)==fields(after) and total==after.st_size,"file changed during read")
        raw = b"".join(chunks)
        return raw, {"bytes":total,"sha256":hashlib.sha256(raw).hexdigest(),
                     "metadata":list(fields(after))}
    except BaseException as error:
        primary = error
        raise
    finally:
        try:
            os.close(fd)
        except BaseException as error:
            if primary is None:
                error.evidence_where = "read:"+str(path)+":close"
                raise
            evidence.error(error,"read:"+str(path)+":close",cleanup=True)


def frozen_sources(root, expected, e):
    raw, pin = read_bound(root/"SOURCE_FREEZE.json",262144,e)
    require(pin["sha256"]==expected,"source freeze pin")
    freeze = json.loads(raw)
    require(freeze["schema"]=="ndu.scalar-envelope.seam-source-freeze.v1","source schema")
    require(len(freeze["files"])==8,"eight frozen source/config/doc files")
    seen, rows = set(), [{"path":"SOURCE_FREEZE.json",**pin}]
    for item in freeze["files"]:
        rel = Path(item["path"])
        require(not rel.is_absolute() and ".." not in rel.parts and str(rel)==item["path"]
                and item["path"] not in seen,"safe unique frozen path")
        seen.add(item["path"])
        body, identity = read_bound(root/rel,262144,e)
        require(all(identity[k]==item[k] for k in ("bytes","sha256")),"frozen member drift")
        if rel.suffix==".py":
            ast.parse(body.decode(),filename=str(rel))
        rows.append({"path":item["path"],**identity})
    core = next(row for row in rows if row["path"]=="source/scalar_seam/scalar_control.py")
    require(core["bytes"]==C.CORE_BYTES and core["sha256"]==C.CORE_SHA256,"adopted core pin")
    return rows


def bound_input(root, expected, e):
    raw, pin = read_bound(root/"INPUT_FREEZE.json",262144,e)
    require(pin["sha256"]==expected,"input freeze pin")
    manifest = json.loads(raw)
    require(manifest["schema"]=="ndu.scalar-envelope.seam-input-freeze.v1","input schema")
    require(len(manifest["files"])==1,"one original result input")
    item = manifest["files"][0]
    require(item["path"]=="inputs/ORIGINAL_RESULT.json","fixed input path")
    body, identity = read_bound(root/item["path"],65536,e)
    require(identity["bytes"]==item["bytes"]==C.ORIGINAL_RESULT_BYTES
            and identity["sha256"]==item["sha256"]==C.ORIGINAL_RESULT_SHA256,"original result identity")
    return manifest, body, [{"path":"INPUT_FREEZE.json",**pin},{"path":item["path"],**identity}]


def close(actual, expected, atol, rtol):
    return math.isfinite(actual) and math.isfinite(expected) and abs(actual-expected)<=atol+rtol*abs(expected)


def original_menu(original, manifest, e):
    require(original["schema"]=="ndu.scalar-envelope.gradient-qualification.v1","original schema")
    require(original["complete"] is True and original["all_passed"] is False,"retain original failed completion")
    require(original["first_error"] is None and original["cleanup_errors"]==[]
            and original["active_core"] is None and original["pending_event"] is None,"original completed prefix")
    require(original["counts"]==manifest["original_expected_counts"],"original exact counts")
    source = manifest["original_source_identities"]
    require(original["source_before"]==source and original["source_after"]==source,"original source binding")
    checks = original["checks"]
    require(len(checks)==102 and len({row["name"] for row in checks})==102,"original check inventory")
    failed = [row for row in checks if not row["passed"]]
    require(len(failed)==1 and failed[0]["name"]=="optimal_carry_seam:service_cost:reoptimized_value_fd"
            and original["first_failed_check"]==failed[0],"original failure retained")
    envelopes = original["envelopes"]
    require(len(envelopes)==14 and envelopes[4]==envelopes[9],"original seam baseline/batch identity")
    require(all(row["gradient_fields"]==list(C.FIELDS) for row in envelopes),"gradient coordinate order")
    base = envelopes[4]
    p = base["profile"]
    require(p["budget"]==1 and p["utility_curvature"]==0 and p["risk_weight"]==0
            and p["dt"]==.5 and p["discount"]==.4,"original predeclared seam family")
    require(base["status"]=="observed_interior_bracket","original seam interior control")
    fd_rows = [row for row in checks if row["name"].endswith(":reoptimized_value_fd")]
    require(len(fd_rows)==35,"all original profile FD directions")
    cross, forward = [], []
    for row in fd_rows:
        e.take("saved_fd_recomputations")
        label,field,suffix = row["name"].split(":")
        require(label in C.LABELS and field in C.FIELDS and suffix=="reoptimized_value_fd","original FD name")
        obs = row["observed"]
        index, coordinate = C.LABELS.index(label), C.FIELDS.index(field)
        baseline = envelopes[index]
        require(obs["step"]==C.ORIGINAL_H and len(obs["values"])==len(obs["activities"])==2,"original FD shape")
        require(obs["analytic"]==baseline["gradient"][coordinate],"original analytic gradient binding")
        a,b = obs["values"]
        if row["name"] in C.FORWARD_KEYS:
            require(obs["scheme"]=="forward_order2","domain-boundary scheme")
            fd = (-3*baseline["value"]+4*a-b)/(2*C.ORIGINAL_H)
            forward.append(row)
        else:
            require(obs["scheme"]=="central","central scheme")
            fd = (b-a)/(2*C.ORIGINAL_H)
            if obs["activities"][0]!=obs["activities"][1]:
                cross.append(row)
        require(fd==obs["finite_difference"] and fd-obs["analytic"]==obs["difference"],"saved FD arithmetic")
        require(row["passed"]==close(fd,obs["analytic"],C.FD_ATOL,C.FD_RTOL),"original tolerance verdict")
    expected_names = ["optimal_carry_seam:"+f+":reoptimized_value_fd" for f in C.CROSS_FIELDS]
    require([row["name"] for row in cross]==expected_names,"all and only five frozen cross-activity directions")
    require([row["name"] for row in forward]==list(C.FORWARD_KEYS),"all original one-sided cases retained")
    for _ in cross:
        e.take("selected_cross_rows")
    e.state["original_qualification_all_passed"] = False
    e.state["original_checks"] = checks
    e.state["original_first_failed_check"] = failed[0]
    e.state["original_counts"] = original["counts"]
    e.state["original_forward_order2_checks"] = forward
    e.state["original_unselected_fd_checks"] = [row for row in fd_rows if row not in cross]
    e.state["original_baseline"] = base
    e.state["original_report_scope"] = "Original 101/102 stays unchanged; this result cannot reclassify it."
    return base, cross


def price_curvature(base, cost_row, e):
    e.case("price_curvature_diagnostic")
    e.take("curvature_diagnostics")
    p = base["profile"]
    alpha, a = 51*p["budget"]/160, 1+p["dt"]*p["discount"]
    w, delta, d = (1-p["deadline_probability"])/a, p["deadline_probability"], p["service_cost"]*p["budget"]
    den = -math.expm1(-alpha)
    def curve(s):
        e.take("curvature_curve_evaluations")
        g = -math.expm1(-alpha*s)/den
        gp = alpha*math.exp(-alpha*s)/den
        return g,gp,-alpha*gp
    u0,s0 = 1/32,29/32
    gu,gpu,gppu = curve(u0)
    gs,gps,gpps = curve(s0)
    coefficient = 4*delta+3*w
    kp = 2*delta*gpu-2*coefficient*gu*gpu
    k2 = 2*delta*gppu-2*coefficient*(gpu*gpu+gu*gppu)
    marginal = 2*(1-gs)*gps
    m2 = -2*gps*gps+2*(1-gs)*gpps
    require(k2<0 and m2<0 and 0<w<1 and a>0,"curvature diagnostic domain")
    interior = -((4-w)**2/k2+w/m2)/a
    binding = -(4*(1-w))**2/(a*(k2+9*w*m2))
    aa,cc = -k2,-m2
    positive_form = w*(aa+3*(4-w)*cc)**2/(a*aa*cc*(aa+9*w*cc))
    jump = interior-binding
    leading = C.ORIGINAL_H*jump/4
    record = {"scope":"F64 diagnostic at predeclared rational u0/s0; not a derivative-error certificate",
        "profile":p,"u0":u0,"s0":s0,"saved_u":base["u"],"saved_v":base["v"],
        "a":a,"w":w,"K_second":k2,"M_prime":m2,
        "interior_second_d":interior,"binding_second_d":binding,
        "second_derivative_jump":jump,"positive_square_form":positive_form,
        "predicted_leading_old_central_bias":leading,
        "observed_old_central_error":cost_row["observed"]["difference"],
        "old_error_minus_leading":cost_row["observed"]["difference"]-leading,
        "ideal_seam_marginal_residual_at_saved_profile":marginal-d,
        "ideal_seam_early_stationarity_residual_at_saved_profile":kp-(4-w)*d,
        "u_derivative_interior_d":(4-w)/k2,"s_derivative_interior_d":1/m2,
        "u_derivative_binding_d":4*(1-w)/(k2+9*w*m2),
        "price_coordinate_budget":p["budget"]}
    require(all(math.isfinite(v) for v in record.values() if isinstance(v,(int,float))),"finite curvature diagnostic")
    e.state["price_curvature_diagnostic"] = record
    e.event("price_curvature_diagnostic",record)
    e.check("price:two_curvature_forms",close(jump,positive_form,C.CHAIN_ATOL,C.CHAIN_RTOL),record)


def supplement(base, cross, core, e):
    e.state["comparisons"] = []
    for field,old in zip(C.CROSS_FIELDS,cross):
        e.case("half_step:"+field)
        e.take("fd_directions")
        active = {"field":field,"original_check":old,"new_endpoints":[]}
        e.state["active_direction"] = active
        for sign in (-1,1):
            e.take("half_step_perturbations")
            point = dict(base["profile"])
            point[field] += sign*C.HALF_H
            e.state["active_profile"] = point
            e.take("profile_construction_attempts")
            profile = core.Profile(**point)
            e("core_solve_begin",{"profile":point,"field":field,"sign":sign,"step":C.HALF_H})
            result = core.solve(profile,bisection_steps=C.BISECTION_STEPS,root_tolerance=C.ROOT_TOLERANCE)
            e("core_solve_complete",result)
            if result["status"]!="observed_interior_bracket" or result["profile"]!=point:
                error = ArithmeticError("half-step solver status/profile gate")
                error.diagnostics = result
                raise error
            active["new_endpoints"].append({"sign":sign,"profile":point,"value":result["value"],
                "value_hex":float(result["value"]).hex(),"u":result["u"],"v":result["v"],
                "status":result["status"],"activity":result["final_reduced"]["activity"],
                "counts":result["counts"],"outer_root_residual":result["outer_root_residual"]})
            e.state["active_profile"] = None
        minus,plus = active["new_endpoints"]
        half = (plus["value"]-minus["value"])/(2*C.HALF_H)
        old_fd,analytic = old["observed"]["finite_difference"],old["observed"]["analytic"]
        e.take("richardson_estimates")
        richardson = 2*half-old_fd
        observed = {"field":field,"original_check":old,"original_h":C.ORIGINAL_H,
            "new_half_h":C.HALF_H,"new_endpoints":active["new_endpoints"],
            "original_D_h":old_fd,"new_D_half":half,"richardson":richardson,
            "analytic_from_original":analytic,"difference":richardson-analytic,
            "original_atol":C.FD_ATOL,"original_rtol":C.FD_RTOL,
            "current_acceptance_bound":C.FD_ATOL+C.FD_RTOL*abs(analytic),
            "half_step_error":half-analytic,
            "scope":"Independent four-point seam estimator; original failure is not overwritten"}
        e.state["comparisons"].append(observed)
        e.event("richardson_observation",observed)
        activities = [minus["activity"],plus["activity"]]
        e.check(field+":activity_pair",activities==old["observed"]["activities"],
                {"old":old["observed"]["activities"],"new":activities})
        e.check(field+":richardson_fd",close(richardson,analytic,C.FD_ATOL,C.FD_RTOL),observed)
        e.state["active_direction"] = None


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-freeze-sha256",required=True)
    parser.add_argument("--input-freeze-sha256",required=True)
    parser.add_argument("--output-dir",required=True)
    args = parser.parse_args(argv)
    root = Path(__file__).resolve().parents[2]
    e = Evidence(args.output_dir)
    e.state.update({"supplement_only":True,"original_qualification_all_passed":None,
                    "active_direction":None,"active_profile":None})
    before_source = before_input = None
    try:
        require(sys.dont_write_bytecode,"-B required from interpreter start")
        require(not any(n=="torch" or n.startswith("torch.") for n in sys.modules),"no Torch in supplement process")
        before_source = frozen_sources(root,args.source_freeze_sha256,e)
        manifest,raw,before_input = bound_input(root,args.input_freeze_sha256,e)
        e.state["source_before"],e.state["input_before"] = before_source,before_input
        e.take("original_result_parses")
        original = json.loads(raw)
        e.take("scientific_entry_attempts")
        base,cross = original_menu(original,manifest,e)
        from . import scalar_control as core
        require(Path(core.__file__).resolve()==root/"source/scalar_seam/scalar_control.py","core origin")
        e.state["runtime"] = {"python":sys.version,"executable":sys.executable,
                              "core_file":str(Path(core.__file__).resolve()),"Torch_imports":0}
        e.write_json("PLAN.json",{"original_result":manifest["files"][0],"original_all_passed":False,
            "selected_fields":C.CROSS_FIELDS,"all_original_cross_rows":cross,
            "original_forward_order2_keys":C.FORWARD_KEYS,"new_h":C.HALF_H,"old_h":C.ORIGINAL_H,
            "original_fd_atol":C.FD_ATOL,"original_fd_rtol":C.FD_RTOL,
            "expected_counts":C.EXPECTED,"core_upper":C.CORE_UPPER,
            "expected_checks":C.EXPECTED_CHECKS,"new_Torch_or_encoder_work":0},65536)
        price_curvature(base,cross[-1],e)
        supplement(base,cross,core,e)
        e.case("fixed_count_join")
        for name,expected in C.EXPECTED.items():
            e.check("count:"+name,e.state["counts"][name]==expected,
                    {"actual":e.state["counts"][name],"expected":expected})
        totals = e.state["core_counts_from_completed_solves"]
        for name,upper in C.CORE_UPPER.items():
            exact = name in C.CORE_EXACT_FIELDS
            actual = totals.get(name,0)
            e.check("core_count:"+name,actual==upper if exact else actual<=upper,
                    {"actual":actual,"bound":upper,"mode":"exact" if exact else "upper"})
        e.check("core:all_roots_completed",totals.get("implicit_root_calls")==totals.get("implicit_root_completions"),
                {k:totals.get(k) for k in ("implicit_root_calls","implicit_root_completions")})
        e.check("core:residual_accounting",totals.get("implicit_residual_evaluations")
                ==totals.get("implicit_iterations",0)+totals.get("implicit_root_calls",0),
                {k:totals.get(k) for k in ("implicit_residual_evaluations","implicit_iterations","implicit_root_calls")})
        e.check("check_count",len(e.state["checks"])==C.EXPECTED_CHECKS-1,len(e.state["checks"]))
        require(not any(n=="torch" or n.startswith("torch.") for n in sys.modules),"unexpected Torch import")
        e.state["complete"] = True
    except BaseException as error:
        e.error(error,"supplement")
    finally:
        try:
            after_source = frozen_sources(root,args.source_freeze_sha256,e)
            e.state["source_after"] = after_source
            require(before_source is not None and before_source==after_source,"source before/after join")
        except BaseException as error:
            e.error(error,"source_after")
        try:
            _,_,after_input = bound_input(root,args.input_freeze_sha256,e)
            e.state["input_after"] = after_input
            require(before_input is not None and before_input==after_input,"input before/after join")
        except BaseException as error:
            e.error(error,"input_after")
    try:
        report = e.finish()
    except BaseException as error:
        e.error(error,"finish_result")
        print(json.dumps(clean({"complete":False,"failure_prefix":e.state}),allow_nan=False),flush=True)
        return 1
    print(json.dumps({"complete":e.state["complete"],"supplement_all_passed":e.state["all_passed"],
                      "original_all_passed":e.state["original_qualification_all_passed"],"counts":e.state["counts"],
                      "first_error":e.state["first_error"],"result":report},allow_nan=False),flush=True)
    return 0 if e.state["all_passed"] else 1


if __name__=="__main__":
    raise SystemExit(main())
