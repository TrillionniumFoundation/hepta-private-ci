"""Read-only audit of saved stationary QVI qualification evidence.

No import of the model/driver, no Lambert-W evaluation, no root finder,
no quadrature, and no training. All numerical reconstructions use already
saved boundaries and elementary algebra, with unchanged original gates.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import platform
import sys
import tarfile
import time
import traceback
import numpy as np

PARAMETERS = ("drift", "diffusion", "discount", "refractory", "reset_level",
              "reward_center", "reward_slope", "event_cost")
AUDIT_ATOL = 1e-11
AUDIT_RTOL = 1e-11
EXPECTED_FREEZE = "9a14aacb6ddf461054fa14d3a8b60090d75f65257128ccdf11c7750edd4732e4"

def identity(path):
    data = path.read_bytes()
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()}

def dump_new(path, value):
    with path.open("x", encoding="utf-8") as f:
        json.dump(value, f, ensure_ascii=False, indent=2, allow_nan=False)
        f.write("\n")

def boundary_fields(arrays, prefix):
    return {k[len(prefix):]: v for k, v in arrays.items() if k.startswith(prefix)}

def algebra_from_saved_boundary(p, q):
    """Differentiate implicit root equation; never solve a root."""
    mu, sigma, rho, refractory, H, center, slope, cost = p
    lam, y, b = (float(q[n]) for n in ("lambda", "y", "boundary"))
    decay = math.exp(-rho * refractory)
    discriminant = math.sqrt(mu * mu + 2 * sigma * sigma * rho)
    denominator = 1 - decay * math.exp(-y)
    e = np.eye(8)
    dmu, dsigma, drho, dr, dH, dc, da, dK = e
    dlam = (lam * dmu + drho - sigma * lam * lam * dsigma) / discriminant
    dq = -decay * (refractory * drho + rho * dr)
    z = H - center + mu / rho
    dz = dH - dc + dmu / rho - mu * drho / rho**2
    ell = (1-decay) * z + rho * cost / slope
    dell = -dq * z + (1-decay) * dz + cost / slope * drho
    dell += rho / slope * dK - rho * cost / slope**2 * da
    chi = 1 + lam * ell
    dchi = ell * dlam + lam * dell
    dy = (dchi - math.exp(-y) * dq) / denominator
    db = dH - dy / lam + y * dlam / lam**2
    dden = math.exp(-y) * (decay * dy - dq)
    return {"lambda": lam, "q": decay, "chi": chi, "y": y, "boundary": b,
            "reset_gap": H-b, "renewal_denominator": denominator,
            "regime_margin": chi-decay,
            "lambert_argument": -decay * math.exp(-chi),
            "discriminant": discriminant,
            "lambda_jacobian": dlam, "q_jacobian": dq,
            "chi_jacobian": dchi, "y_jacobian": dy,
            "boundary_jacobian": db, "denominator_jacobian": dden}

def evaluate_saved_boundary(p, q, x):
    """Use active value formula directly, independently of source intercept form."""
    mu, sigma, rho, refractory, H, center, slope, cost = p
    lam, b = q["lambda"], q["boundary"]
    x = np.asarray(x)
    s = x-b
    active = s > 0
    sp = np.maximum(s, 0)
    exponential = np.exp(-lam * sp)
    e = np.eye(8)
    dmu, dsigma, drho, dr, dH, dc, da, dK = e
    dlam, db = q["lambda_jacobian"], q["boundary_jacobian"]
    ratio = slope/rho
    dratio = da/rho-slope*drho/rho**2
    f = sp + np.expm1(-lam*sp)/lam
    surplus = ratio*f
    ds = -np.broadcast_to(db, (len(x), 8)).copy()
    ds[~active] = 0
    dlam_term = (1-(1+lam*sp)*exponential)/lam**2
    dsurplus = dratio[None, :]*f[:, None]
    dsurplus += ratio*((1-exponential)[:, None]*ds
                       + dlam_term[:, None]*dlam[None, :])
    dsurplus[~active] = 0
    risk = (1+lam*sp)*exponential
    dz = sp[:, None]*dlam[None, :]+lam*ds
    drisk = -(lam*sp*exponential)[:, None]*dz
    ub_core = b-center+mu/rho+1/lam
    ub = ratio*ub_core
    dub = dratio*ub_core + ratio*(db-dc+dmu/rho-mu*drho/rho**2-dlam/lam**2)
    value = slope*((x-center)/rho+mu/rho**2)+ratio/lam*exponential
    value[~active] = ub
    L = (x-center)/rho+mu/rho**2
    dL = -dc[None, :]/rho - (x-center)[:, None]*drho[None, :]/rho**2
    dL += dmu[None, :]/rho**2-2*mu*drho[None, :]/rho**3
    prefactor = ratio/lam
    dprefactor = prefactor*(da/slope-drho/rho-dlam/lam)
    dvalue = L[:, None]*da[None, :]+slope*dL
    dvalue += exponential[:, None]*(dprefactor[None, :]-prefactor*dz)
    dvalue[~active] = dub
    return {"state": x, "margin": s, "active": active, "surplus": surplus,
            "smooth_risk": risk, "value": value,
            "surplus_parameter_jacobian": dsurplus,
            "risk_parameter_jacobian": drisk,
            "value_parameter_jacobian": dvalue,
            "surplus_state_derivative": ratio*(1-exponential),
            "risk_state_derivative": -lam*lam*sp*exponential,
            "value_at_boundary": ub, "value_at_boundary_jacobian": dub}

def vector_from_saved_boundary(p, q, x, event_x):
    o = evaluate_saved_boundary(p, q, x)
    distance = event_x-q["boundary"]
    transform = np.exp(-q["lambda"]*distance)
    dtransform = -transform[:, None]*(distance[:, None]*q["lambda_jacobian"][None, :]
                                     -q["lambda"]*q["boundary_jacobian"][None, :])
    denominator = q["renewal_denominator"]
    count = transform/denominator
    dcount = dtransform/denominator - transform[:, None]*q["denominator_jacobian"][None, :]/denominator**2
    vector = np.concatenate(([q["boundary"], q["lambda"], q["y"]],
                             o["surplus"], o["smooth_risk"], o["value"], transform, count))
    jacobian = np.vstack((q["boundary_jacobian"], q["lambda_jacobian"], q["y_jacobian"],
                          o["surplus_parameter_jacobian"], o["risk_parameter_jacobian"],
                          o["value_parameter_jacobian"], dtransform, dcount))
    return vector, jacobian

class SavedAudit:
    def __init__(self, root, output):
        self.root, self.output = root, output
        self.results = root/"results_v1"
        self.protocol = json.loads((root/"protocol.json").read_text())
        self.summary = json.loads((self.results/"summary.json").read_text())
        self.checks = []
        self.inventory = {}
        self.cases = []
        self.original_gates = []
        self.fd_count = self.quad_count = self.quad_evaluations = 0
        self.maxima = {"fd_absolute_error": 0., "fd_fraction": 0., "integral_difference": 0.,
                       "ode_absolute_residual": 0., "envelope_absolute_error": 0.}

    def check(self, name, passed, **details):
        self.checks.append({"name": name, "passed": bool(passed), **details})
        return bool(passed)

    def close(self, name, actual, expected, atol=AUDIT_ATOL, rtol=AUDIT_RTOL):
        a, b = np.asarray(actual), np.asarray(expected)
        if a.shape != b.shape:
            return self.check(name, False, actual_shape=list(a.shape), expected_shape=list(b.shape))
        error = np.abs(a-b)
        allowed = atol+rtol*np.abs(b)
        return self.check(name, np.isfinite(a).all() and np.isfinite(b).all() and np.all(error <= allowed),
                          maximum_absolute_error=float(error.max(initial=0)),
                          absolute_tolerance=atol, relative_tolerance=rtol)

    def exact(self, name, actual, expected):
        return self.check(name, np.array_equal(np.asarray(actual), np.asarray(expected)))

    def load(self, path):
        with np.load(path, allow_pickle=False) as payload:
            arrays = {n: payload[n] for n in payload.files}
        name = str(path.relative_to(self.root))
        self.inventory[name] = {"identity": identity(path), "arrays": {
            k: {"shape": list(v.shape), "dtype": str(v.dtype),
                "sha256_c_order_bytes": hashlib.sha256(v.tobytes(order="C")).hexdigest()}
            for k, v in arrays.items()}}
        self.check(name+"/finite_numeric_arrays",
                   all(v.dtype.kind in "biufc" and np.isfinite(v).all() for v in arrays.values()))
        return arrays

    def audit_boundary(self, name, p, saved):
        q = algebra_from_saved_boundary(p, saved)
        for key, value in q.items():
            self.close(name+"/"+key, saved[key], value)
        lam, y, decay, chi, b = (float(q[n]) for n in ("lambda", "y", "q", "chi", "boundary"))
        self.close(name+"/lambda_characteristic", .5*p[1]**2*lam**2-p[0]*lam-p[2], 0.,
                   atol=self.protocol["algebra_absolute_tolerance"], rtol=0)
        self.close(name+"/root_equation", y+decay*math.exp(-y)-chi, 0.,
                   atol=self.protocol["algebra_absolute_tolerance"], rtol=0)
        self.close(name+"/boundary_identity", b, p[4]-y/lam)
        W = float(saved["lambert_w0"])
        self.close(name+"/lambert_identity", W*math.exp(W), saved["lambert_argument"])
        self.close(name+"/lambert_root_relation", chi+W, y)
        self.check(name+"/principal_branch_and_domain", -1 < W <= 0 and 0 < decay < 1
                   and lam > 0 and y >= self.protocol["source_minimum_dimensionless_gap"]
                   and q["renewal_denominator"] >= self.protocol["source_minimum_denominator"]
                   and chi > decay and p[4] > b)
        return q

    def gate(self, case, checks, name, passed, evidence="saved_arrays"):
        row = checks[name]
        self.check(case+"/original_gate/"+name, row["passed"] == bool(passed) and bool(passed))
        self.original_gates.append({"case": case, "name": name, "passed": bool(passed),
                                   "evidence": evidence})

    def audit_case(self, spec):
        case = spec["id"]
        folder = self.results/case
        summary = json.loads((folder/"summary.json").read_text())
        row = next(x for x in self.summary["positive_cases"] if x["case"] == case)
        self.check(case+"/summary_identity", summary == row)
        self.check(case+"/parameters", summary["parameters"] == {k: spec[k] for k in PARAMETERS})
        checks = {x["check"]: x for x in row["checks"]}
        p = np.asarray([spec[k] for k in PARAMETERS], dtype=float)
        base = self.load(folder/"base.npz")
        self.exact(case+"/base_parameters", base["parameters"], p)
        q = self.audit_boundary(case+"/base", p, boundary_fields(base, "boundary_"))
        x = base["output_state"]
        self.exact(case+"/qvi_points", x, q["boundary"]+np.asarray(self.protocol["qvi_margins"]))
        reconstructed = evaluate_saved_boundary(p, q, x)
        for key, value in reconstructed.items():
            if key == "active":
                self.exact(case+"/output/"+key, base["output_"+key], value)
            else:
                self.close(case+"/output/"+key, base["output_"+key], value)
        mu, sigma, rho, refractory, H, center, slope, cost = p
        lam, b = q["lambda"], q["boundary"]
        ub = reconstructed["value_at_boundary"]
        uH = float(evaluate_saved_boundary(p, q, np.asarray([H]))["value"][0])
        obstacle = -cost+q["q"]*uH
        second = np.where(x>b, slope/rho*lam*np.exp(-lam*np.maximum(x-b, 0)), 0)
        generator = mu*reconstructed["surplus_state_derivative"]+.5*sigma**2*second
        generator += -rho*reconstructed["value"]+slope*(x-center)
        obstacle_residual = obstacle-reconstructed["value"]
        diagnostic = {"generator_residual": generator, "obstacle_residual": obstacle_residual,
                      "qvi_residual": np.maximum(generator, obstacle_residual),
                      "value_matching_residual": ub-obstacle, "smooth_pasting_right_derivative": 0.,
                      "continuation_curvature_right_at_boundary": slope*lam/rho,
                      "action_generator_limit": -slope*sigma**2*lam/(2*rho)}
        for key, value in diagnostic.items():
            self.close(case+"/diagnostic/"+key, base["diagnostic_"+key], value)
        root = checks["principal_branch_matches_bracketed_root"]
        self.gate(case, checks, "principal_branch_matches_bracketed_root",
                  root["error"] >= 0 and root["error"] <= root["limit"]
                  and isinstance(root["iterations"], int) and root["iterations"] > 0,
                  evidence="saved_summary_only_independent_brent_root_not_saved")
        self.gate(case, checks, "dimensionless_boundary_equation",
                  abs(float(base["boundary_root_residual"])) <= self.protocol["algebra_absolute_tolerance"])
        self.gate(case, checks, "value_matching", abs(ub-obstacle) <= self.protocol["qvi_absolute_tolerance"])
        self.gate(case, checks, "qvi_active_and_action_regions",
                  np.max(abs(diagnostic["qvi_residual"])) <= self.protocol["qvi_absolute_tolerance"])
        self.gate(case, checks, "strict_reset_gap", H>b)
        self.gate(case, checks, "derived_action_generator_is_negative",
                  diagnostic["action_generator_limit"] < 0)

        ode = self.load(folder/"independent_ode.npz")
        h = float(ode["state_step"])
        self.exact(case+"/ode_step", h, self.protocol["ode_state_step"])
        self.exact(case+"/ode_points", ode["state"], b+np.asarray(self.protocol["ode_state_margins"]))
        for suffix, shift in [("minus", -h), ("plus", h), ("", 0)]:
            key = "value" + ("_"+suffix if suffix else "")
            self.close(case+"/ode/"+key, ode[key],
                       evaluate_saved_boundary(p, q, ode["state"]+shift)["value"])
        first = (ode["value_plus"]-ode["value_minus"])/(2*h)
        second = (ode["value_plus"]-2*ode["value"]+ode["value_minus"])/(h*h)
        residual = mu*first+.5*sigma**2*second-rho*ode["value"]+slope*(ode["state"]-center)
        for key, val in [("first_difference", first), ("second_difference", second), ("ode_residual", residual)]:
            self.exact(case+"/ode/"+key, ode[key], val)
        self.maxima["ode_absolute_residual"] = max(self.maxima["ode_absolute_residual"], float(np.max(abs(residual))))
        self.gate(case, checks, "independent_value_ode", np.max(abs(residual)) <= self.protocol["ode_absolute_tolerance"])

        c1 = self.load(folder/"c1_readouts.npz")
        eps = np.asarray(self.protocol["c1_probes"])
        self.exact(case+"/c1_eps", c1["eps"], eps)
        for prefix, points in [("right_", b+eps), ("left_", b-eps), ("at_", np.asarray([b]))]:
            for key, val in evaluate_saved_boundary(p, q, points).items():
                if key == "active":
                    self.exact(case+"/c1/"+prefix+key, c1[prefix+key], val)
                else:
                    self.close(case+"/c1/"+prefix+key, c1[prefix+key], val)
        bounds = {"surplus": slope*lam*eps**2/(2*rho), "risk_deficit": lam**2*eps**2/2,
                  "surplus_state_derivative": slope*lam*eps/rho, "risk_state_derivative": lam**2*eps}
        for key, val in bounds.items():
            self.close(case+"/c1_bound/"+key, c1["bound_"+key], val)
        rounding = self.protocol["c1_roundoff_absolute_allowance"]
        c1_pass = (np.all(c1["right_surplus"] >= -rounding)
                   and np.all(c1["right_surplus"] <= bounds["surplus"]+rounding)
                   and np.all(1-c1["right_smooth_risk"] >= -rounding)
                   and np.all(1-c1["right_smooth_risk"] <= bounds["risk_deficit"]+rounding)
                   and np.all(abs(c1["right_surplus_state_derivative"]) <= bounds["surplus_state_derivative"]+rounding)
                   and np.all(abs(c1["right_risk_state_derivative"]) <= bounds["risk_state_derivative"]+rounding)
                   and np.all(c1["left_surplus"] == 0) and np.all(c1["left_smooth_risk"] == 1)
                   and np.all(c1["at_surplus"] == 0) and np.all(c1["at_smooth_risk"] == 1)
                   and np.all(c1["at_surplus_parameter_jacobian"] == 0)
                   and np.all(c1["at_risk_parameter_jacobian"] == 0))
        self.gate(case, checks, "c1_value_and_smooth_risk_bounds", c1_pass)

        analytic = self.load(folder/"analytic_derivatives.npz")
        fixed_x, event_x = analytic["fixed_state"], analytic["fixed_event_state"]
        self.exact(case+"/gradient_points", fixed_x, b+np.asarray(self.protocol["gradient_margins"]))
        self.exact(case+"/event_points", event_x, b+np.asarray(self.protocol["event_margins"]))
        value, jac = vector_from_saved_boundary(p, q, fixed_x, event_x)
        self.close(case+"/vector", analytic["value_vector"], value)
        self.close(case+"/analytic_jacobian", analytic["parameter_jacobian"], jac)
        case_fd_max = 0.
        for column, parameter in enumerate(PARAMETERS):
            for index, relative in enumerate(self.protocol["fd_relative_steps"]):
                tag = parameter+"_step_"+str(index)
                saved = self.load(folder/("fd_"+tag+".npz"))
                step = relative*max(1., abs(p[column]))
                self.exact(case+"/"+tag+"/index", saved["parameter_index"], column)
                self.exact(case+"/"+tag+"/step", saved["step"], step)
                for sign, direction in [("plus", 1), ("minus", -1)]:
                    pp = p.copy()
                    pp[column] += direction*step
                    qq = self.audit_boundary(case+"/"+tag+"/"+sign, pp,
                                             boundary_fields(saved, sign+"_boundary_"))
                    vv, _ = vector_from_saved_boundary(pp, qq, fixed_x, event_x)
                    self.close(case+"/"+tag+"/value_"+sign, saved["value_"+sign], vv)
                finite = (saved["value_plus"]-saved["value_minus"])/(2*step)
                derivative = analytic["parameter_jacobian"][:, column]
                error = abs(finite-derivative)
                allowed = self.protocol["fd_absolute_tolerance"]+self.protocol["fd_relative_tolerance"]*abs(derivative)
                for key, val in [("finite_difference", finite), ("analytic_derivative", derivative),
                                 ("absolute_error", error), ("allowed_error", allowed)]:
                    self.exact(case+"/"+tag+"/"+key, saved[key], val)
                self.gate(case, checks, "parameter_derivative_"+tag, np.all(error <= allowed))
                self.close(case+"/"+tag+"/recorded_error", checks["parameter_derivative_"+tag]["maximum_absolute_error"],
                           error.max(), atol=0, rtol=0)
                self.close(case+"/"+tag+"/recorded_fraction", checks["parameter_derivative_"+tag]["maximum_error_fraction"],
                           np.max(error/allowed), atol=0, rtol=0)
                self.fd_count += 1
                case_fd_max = max(case_fd_max, float(np.max(error)))
                self.maxima["fd_absolute_error"] = max(self.maxima["fd_absolute_error"], float(np.max(error)))
                self.maxima["fd_fraction"] = max(self.maxima["fd_fraction"], float(np.max(error/allowed)))

        env = self.load(folder/"reset_cost_envelope.npz")
        self.exact(case+"/envelope_points", env["state"], event_x)
        hit = np.exp(-lam*(event_x-b))
        count = hit/q["renewal_denominator"]
        surplus_cost = (1-hit)/q["renewal_denominator"]
        boundary_cost = -rho/(slope*q["renewal_denominator"])
        event_outputs = evaluate_saved_boundary(p, q, event_x)
        for key, val in [("discounted_event_count", count), ("surplus_cost_expected", surplus_cost),
                         ("boundary_cost_expected", boundary_cost),
                         ("value_cost_derivative", event_outputs["value_parameter_jacobian"][:, 7]),
                         ("surplus_cost_derivative", event_outputs["surplus_parameter_jacobian"][:, 7]),
                         ("boundary_cost_derivative", q["boundary_jacobian"][7])]:
            self.close(case+"/envelope/"+key, env[key], val)
        envelope_error = max(float(np.max(abs(env["value_cost_derivative"]+count))),
                             float(np.max(abs(env["surplus_cost_derivative"]-surplus_cost))),
                             abs(float(env["boundary_cost_derivative"])-boundary_cost))
        self.maxima["envelope_absolute_error"] = max(self.maxima["envelope_absolute_error"], envelope_error)
        self.gate(case, checks, "reset_cost_envelope_identities",
                  envelope_error <= self.protocol["envelope_absolute_tolerance"])

        for index, distance in enumerate(self.protocol["event_margins"]):
            quad = self.load(folder/("first_passage_integral_"+str(index)+".npz"))
            self.exact(case+"/integral/"+str(index)+"/distance", quad["distance"], distance)
            analytic_hit = math.exp(-lam*distance)
            self.close(case+"/integral/"+str(index)+"/analytic", quad["analytic"], analytic_hit)
            difference = abs(float(quad["integral"])-float(quad["analytic"]))
            n, neval = int(quad["last"]), int(quad["neval"])
            order = np.argsort(quad["alist"])
            a, bcuts = quad["alist"][order], quad["blist"][order]
            self.check(case+"/integral/"+str(index)+"/intervals",
                       0 < n <= self.protocol["quadrature_limit"] and len(a) == n
                       and all(len(quad[k]) == n for k in ("alist", "blist", "rlist", "elist", "iord"))
                       and np.all(a < bcuts) and a[0] == 0 and bcuts[-1] == 1
                       and np.array_equal(a[1:], bcuts[:-1]))
            self.check(case+"/integral/"+str(index)+"/work_arrays",
                       np.all(quad["rlist"] >= 0) and np.all(quad["elist"] >= 0)
                       and np.array_equal(np.sort(quad["iord"]), np.arange(n))
                       and neval >= 15 and float(quad["reported_error"]) >= 0)
            self.close(case+"/integral/"+str(index)+"/partition_sum", np.sum(quad["rlist"]),
                       quad["integral"], atol=self.protocol["quadrature_comparison_tolerance"], rtol=0)
            recorded = checks["independent_first_passage_integral_"+str(index)]
            self.exact(case+"/integral/"+str(index)+"/neval", recorded["evaluations"], neval)
            self.exact(case+"/integral/"+str(index)+"/reported_error", recorded["reported_error"], quad["reported_error"])
            self.exact(case+"/integral/"+str(index)+"/recorded_difference", recorded["difference"], difference)
            self.gate(case, checks, "independent_first_passage_integral_"+str(index),
                      recorded["message"] is None and difference <= self.protocol["quadrature_comparison_tolerance"])
            self.quad_count += 1
            self.quad_evaluations += neval
            self.maxima["integral_difference"] = max(self.maxima["integral_difference"], difference)
        self.check(case+"/original_gate_coverage",
                   set(checks) == {g["name"] for g in self.original_gates if g["case"] == case})
        self.cases.append({"case": case, "boundary": float(q["boundary"]), "reset_gap": float(q["reset_gap"]),
                           "fd_max_absolute_error": case_fd_max,
                           "saved_science_seconds_before_case_summary": row["elapsed_before_summary_seconds"]})

    def run(self):
        manifest = json.loads((self.root/"ORIGINAL_RESULT_FILES.json").read_text())
        freeze = json.loads((self.root/"SOURCE_FREEZE.json").read_text())
        started = json.loads((self.results/"started.json").read_text())
        self.check("source_manifest_hash", identity(self.root/"SOURCE_FREEZE.json")["sha256"] == EXPECTED_FREEZE)
        self.check("source_manifest_binding", started["source_manifest_sha256"] == EXPECTED_FREEZE
                   and self.summary["source_manifest_sha256"] == EXPECTED_FREEZE)
        self.check("frozen_environment", (started["python"], started["numpy"], started["scipy"]) ==
                   ("3.12.16", "2.3.5", "1.17.0"))
        self.check("parameter_order", tuple(self.protocol["parameters"]) == PARAMETERS)
        self.check("saved_protocol_semantics",
                   json.loads((self.results/"protocol.json").read_text()) == self.protocol)
        before = {}
        for row in manifest["files"]:
            path = self.root/row["file"]
            ident = identity(path)
            before[row["file"]] = ident
            self.check("original_file/"+row["file"], ident["bytes"] == row["bytes"] and ident["sha256"] == row["sha256"])
        for row in freeze["files"]:
            self.check("source_git_blob/"+row["name"], identity(self.root/row["name"])["git_blob"] == row["git_blob"])
        self.check("execution_source_binding", started["sources"] == freeze["files"])
        for row in self.summary["files_before_summary"]:
            ident = identity(self.results/row["path"])
            self.check("original_summary_manifest/"+row["path"], ident["bytes"] == row["bytes"]
                       and ident["sha256"] == row["sha256"] and ident["git_blob"] == row["git_blob"])
        bundle = json.loads((self.root/"ORIGINAL_BUNDLE_IDENTITY.json").read_text())
        archive = self.root/bundle["file"]
        archive_id = identity(archive)
        self.check("original_archive_identity", archive_id["bytes"] == bundle["bytes"]
                   and archive_id["sha256"] == bundle["sha256"] and archive_id["git_blob"] == bundle["git_blob_sha1"])
        with tarfile.open(archive, "r:gz") as tar:
            members = tar.getmembers()
            self.check("archive_member_count", len(members) == bundle["files"] == 135)
            self.check("archive_safe_members", all(m.isfile() and not Path(m.name).is_absolute()
                       and ".." not in Path(m.name).parts for m in members))
            for row in manifest["files"]:
                raw = tar.extractfile(row["file"]).read()
                self.check("archive_member/"+row["file"], len(raw) == row["bytes"]
                           and hashlib.sha256(raw).hexdigest() == row["sha256"])
        self.check("original_science_summary", self.summary["passed"] and not self.summary["failures"]
                   and self.summary["sources_unchanged"] and self.summary["training"] is False)
        self.check("positive_case_coverage",
                   [v["case"] for v in self.summary["positive_cases"]] == [s["id"] for s in self.protocol["positive_cases"]])
        for spec in self.protocol["positive_cases"]:
            self.audit_case(spec)
        controls = json.loads((self.results/"domain_controls.json").read_text())
        self.check("controls_summary_binding", controls["controls"] == self.summary["domain_controls"]
                   and controls["exact_api"] == self.summary["exact_api"])
        for spec, recorded in zip(self.protocol["domain_controls"], controls["controls"]):
            self.check("domain_rejection_summary/"+spec["id"], recorded["case"] == spec["id"]
                       and recorded["passed"] and spec["expected_reason"] in recorded["reason"])
        self.check("negative_control_counts", len(controls["controls"]) == self.protocol["expected_domain_rejections"] == 6)
        self.check("exact_api_rejection_summary", controls["exact_api"]["passed"]
                   and "strictly above" in controls["exact_api"]["reason"])
        self.check("expected_array_counts", self.fd_count == 80 and self.quad_count == 15 and len(self.inventory) == 120)
        self.check("original_140_check_coverage", len(self.original_gates) == 140)
        self.check("original_files_unchanged", before == {n: identity(self.root/n) for n in before})
        return {"source_manifest": EXPECTED_FREEZE, "original_archive": bundle,
                "original_result_files": sum(p.is_file() for p in self.results.rglob("*")),
                "read_npz_files": len(self.inventory), "fd_comparisons": self.fd_count,
                "integrals": self.quad_count, "saved_quadrature_function_evaluations": self.quad_evaluations,
                "original_science_gates": len(self.original_gates),
                "array_reconstructed_original_gates": sum(g["evidence"] == "saved_arrays" for g in self.original_gates),
                "summary_only_brent_gates": sum(g["evidence"] != "saved_arrays" for g in self.original_gates),
                "saved_science_seconds_before_final_summary": self.summary["elapsed_before_summary_seconds"],
                "case_science_seconds_sum_before_case_summaries": sum(c["saved_science_seconds_before_case_summary"] for c in self.cases),
                "source_inferred_call_counts": {"boundary_api_attempts": 172, "brentq": 5, "quad": 15},
                "maxima": self.maxima}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    target = args.output/"AUDIT.json"
    if target.exists():
        raise FileExistsError("Audit result already exists; preserve it")
    protocol = {"schema": "hcsn.stationary-qvi.saved-audit.v1",
                "read_only_originals": True, "no_source_model_import": True,
                "no_root_solver": True, "no_quadrature": True, "no_training": True,
                "algebra_absolute_tolerance": AUDIT_ATOL, "algebra_relative_tolerance": AUDIT_RTOL,
                "fd_gates": "Unmodified frozen protocol; same-order saved FD arithmetic exact",
                "integral_partition_sum_tolerance": "Original 2e-9 comparison tolerance",
                "all_failures_retained": True, "source_identity": identity(Path(__file__))}
    dump_new(args.output/"AUDIT_PROTOCOL.json", protocol)
    start = time.perf_counter()
    audit = SavedAudit(args.source, args.output)
    details, exception = {}, None
    try:
        details = audit.run()
    except Exception as exc:
        exception = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}
        audit.check("unhandled_audit_exception", False, **exception)
    seconds = time.perf_counter()-start
    result = {"schema": "hcsn.stationary-qvi.saved-audit.result.v1",
              "passed": exception is None and all(c["passed"] for c in audit.checks),
              "audit_seconds": seconds, "python": platform.python_version(), "numpy": np.__version__,
              "check_count": len(audit.checks), "failed_check_count": sum(not c["passed"] for c in audit.checks),
              "details": details, "cases": audit.cases, "checks": audit.checks,
              "original_gates": audit.original_gates, "read_array_inventory": audit.inventory,
              "limitations": [
                  "Brent root scalar/trace was not saved; its five comparison gates are summary-level evidence only.",
                  "Domain/API rejection records are original execution logs; rejection calls were not replayed.",
                  "Saved quadrature arrays and comparison values were checked without reintegrating the density.",
                  "Quadrature error estimates are not interval-certified error bounds.",
                  "This is stationary mathematical qualification, not training, time-varying optimality, or a speed advantage claim."
              ], "exception": exception}
    receipt = args.source/"EXECUTION_RECEIPT_V1.json"
    if receipt.exists():
        result["original_execution_receipt_identity"] = identity(receipt)
        result["original_execution_receipt"] = json.loads(receipt.read_text())
    dump_new(target, result)
    print(json.dumps({k: result[k] for k in ("passed", "audit_seconds", "check_count", "failed_check_count", "details", "exception")}, ensure_ascii=False))
    return 0 if result["passed"] else 1

if __name__ == "__main__":
    raise SystemExit(main())

