"""Read-only independent audit of saved log-chart qualification artifacts.
No tested module, producer driver, Lambert W, root or linear solver is called.
"""
import argparse
import hashlib
import itertools
import json
import math
from pathlib import Path
import sys
import time

sys.dont_write_bytecode = True
import mpmath
from mpmath import mp
import numpy as np

HERE = Path(__file__).resolve().parent
EXPECTED_COMMIT = "718dd5adab56f10987ab867e3127d85a40e630a0"
EXPECTED_MANIFEST = "980f8aa4762120b00a2cecdc76c7bd1a9e7721787180b7034ca6d0d75336dc62"


def identity(path, base=None):
    b = path.read_bytes()
    return {"file": str(path.relative_to(base)) if base else path.name,
            "bytes": len(b), "sha256": hashlib.sha256(b).hexdigest()}


def read_json(path):
    return json.loads(path.read_text())


def arrays(path):
    with np.load(path, allow_pickle=False) as z:
        return {k: z[k].copy() for k in z.files}


def maxabs(a):
    a = np.asarray(a)
    return float(np.max(np.abs(a))) if a.size else 0.


def equal(a, b):
    a, b = np.asarray(a), np.asarray(b)
    if a.dtype.kind in "fc" or b.dtype.kind in "fc":
        return np.array_equal(a, b, equal_nan=True)
    return np.array_equal(a, b)


def nested_float(x):
    if isinstance(x, list):
        return [nested_float(v) for v in x]
    return float(mp.mpf(x))


def flatten(x):
    if isinstance(x, (list, tuple)):
        return [v for item in x for v in flatten(item)]
    return [mp.mpf(x)]


def mp_text(x):
    return mp.nstr(x, 60, min_fixed=0, max_fixed=0)


def mp_primitive_z(z):
    """Elementary equations at a saved root; no W or root solve."""
    g = z - mp.log1p(z)
    f = z + mp.expm1(-z)
    tail = -mp.expm1(-g)
    a = z * (-mp.expm1(-z)) / f
    b = tail / f
    w = (1 + z) * tail / (z*z)
    return {"log_f": mp.log(f), "log_g": mp.log(g),
            "risk_logit": -g-mp.log(tail), "alpha": a, "beta": b,
            "omega": w, "probability": mp.exp(-g), "log_z": mp.log(z),
            "forward_jacobian": [[a, b], [-1/w, -1/w]],
            "inverse_jacobian": [[mp.mpf(1), b*w], [-mp.mpf(1), -a*w]]}


def mp_forward_at_float_input(uv):
    u, v = (mp.mpf(float(x)) for x in uv)
    p = mp_primitive_z(mp.exp(u+v))
    return {"log_channels": [p["log_f"]-v, p["risk_logit"]],
            "jacobian": p["forward_jacobian"],
            "inverse_jacobian": p["inverse_jacobian"], "log_z": u+v}


class Audit:
    def __init__(self, stage, output, protocol):
        self.stage, self.result, self.output = stage, stage/"results_v1", output
        self.protocol = protocol
        self.cfg = read_json(stage/"protocol.json")
        self.original = read_json(self.result/"summary.json")
        self.original_by_name = {x["check"]: x for x in self.original["checks"]}
        self.checks = []
        self.reproduced = {}
        self.metrics = {}
        self.mp_metrics = {}
        self.diagnostic_arrays = {}
        self.output_calls = []
        self.mp_cached = {}
        self.mp_primitive_evaluations = 0
        self.root_records = {}
        self.reference = arrays(self.result/"oracle_float_references.npz")
        self.tol = self.cfg["tolerances"]

    def check(self, name, passed, **detail):
        row = {"name": name, "passed": bool(passed), **detail}
        self.checks.append(row)
        return bool(passed)

    def close(self, name, a, b, atol, rtol=0.):
        a, b = np.asarray(a), np.asarray(b)
        valid = a.shape == b.shape and np.isfinite(a).all() and np.isfinite(b).all()
        error = np.abs(a-b) if valid else None
        bound = atol + rtol*np.abs(b)
        details = {"max_abs_error": maxabs(error) if valid else None,
                   "max_gate_fraction": float(np.max(error/bound)) if valid and error.size else None}
        self.check(name, valid and np.all(error <= bound), **details)
        return details

    def metric(self, name, value, location):
        value = float(value)
        if name not in self.metrics or value > self.metrics[name]["value"]:
            self.metrics[name] = {"value": value, "location": location}

    def mp_close(self, name, a, b):
        aa, bb = flatten(a), flatten(b)
        if len(aa) != len(bb):
            self.check(name, False, reason="shape mismatch")
            return
        atol = mp.mpf(self.protocol["extra_saved_string_consistency_atol"])
        rtol = mp.mpf(self.protocol["extra_saved_string_consistency_rtol"])
        errors = [abs(x-y) for x, y in zip(aa, bb)]
        limits = [atol+rtol*abs(y) for y in bb]
        self.check(name, all(e <= lim for e, lim in zip(errors, limits)),
                   max_abs_error=mp_text(max(errors, default=mp.mpf(0))),
                   tolerance_scope="saved-string algebra; not interval certification")

    def mp_metric(self, name, value, location):
        value = abs(value)
        if name not in self.mp_metrics or value > self.mp_metrics[name][0]:
            self.mp_metrics[name] = (value, location)

    def producer(self, name, passed, **metrics):
        if name in self.reproduced:
            self.check("duplicate_reconstructed_gate/"+name, False)
        self.reproduced[name] = {"passed": bool(passed), **metrics}
        self.check("producer_gate/"+name, passed)
        saved = self.original_by_name.get(name)
        self.check("producer_status_identity/"+name,
                   saved is not None and saved["passed"] == bool(passed))
        if metrics:
            self.check("producer_metric_identity/"+name,
                       saved is not None and all(saved.get(k) == v for k, v in metrics.items()),
                       reconstructed=metrics,
                       saved={k: saved.get(k) for k in metrics} if saved else None)

    def producer_close(self, name, a, b, atol, rtol=0.):
        a, b = np.asarray(a), np.asarray(b)
        valid = a.shape == b.shape and np.isfinite(a).all() and np.isfinite(b).all()
        e = np.abs(a-b) if valid else None
        bound = atol+rtol*np.abs(b)
        self.producer(name, valid and np.all(e <= bound),
                      maximum_absolute_error=float(np.max(e)) if valid and e.size else None,
                      maximum_error_fraction=float(np.max(e/bound)) if valid and e.size else None)

    def npz(self, name):
        return arrays(self.result/(name+".npz"))

    def successful(self, name, mode):
        inp = self.npz(name+"_input")["value"]
        out = self.npz(name+"_output")
        self.output_calls.append((name, mode, inp, out))
        self.producer(name+"_call", True)
        self.check("success_fields_finite/"+name,
                   all(np.isfinite(v).all() for v in out.values()))
        expected_key = "log_coordinates" if mode == "forward" else "log_channels"
        self.check("success_input_identity/"+name, equal(out[expected_key], inp))
        prefix = inp.shape[:-1]
        self.check("success_shapes/"+name,
                   out["log_channels"].shape == prefix+(2,)
                   and out["log_coordinates"].shape == prefix+(2,)
                   and out["jacobian"].shape == prefix+(2, 2)
                   and all(out[k].shape == prefix for k in
                           ["log_z","log_f","log_g","alpha","beta","omega","risk_logit"]))
        return inp, out

    def inverse_diagnostics(self, name, result, target):
        cfg, tol = self.cfg, self.tol
        self.producer(name+"_all_required_fields",
                      set(cfg["required_saved_inverse_fields"]) <= set(result))
        self.producer(name+"_fixed_bisection_count",
                      np.all(result["bisection_iterations"] == cfg["library"]["bisection_iterations"]))
        err = result["replayed_log_channels"]-target
        threshold = cfg["library"]["replay_atol"]+cfg["library"]["replay_rtol"]*abs(target)
        qerr = result["log_coordinates"][...,0]+result["log_coordinates"][...,1]-result["log_z"]
        self.producer(name+"_saved_replay_error", np.array_equal(result["replay_error"], err))
        self.producer(name+"_saved_replay_tolerance", np.array_equal(result["replay_tolerance"], threshold))
        self.producer(name+"_saved_coordinate_sum_error", np.array_equal(result["coordinate_sum_error"], qerr))
        self.producer(name+"_actual_replay_gate", np.all(abs(err) <= threshold))
        self.producer(name+"_actual_coordinate_sum_gate",
                      np.all(abs(qerr) <= cfg["library"]["replay_atol"]+
                             cfg["library"]["replay_rtol"]*abs(result["log_z"])))
        self.producer(name+"_log_root_residual",
                      np.all(abs(result["log_root_residual"]) <=
                             tol["root_residual_eps_multiplier"]*np.finfo(float).eps*
                             (1+abs(result["log_ell"]))))
        self.producer(name+"_ordered_brackets",
                      np.all(result["initial_lower"] <= result["initial_upper"])
                      and np.all(result["final_lower"] <= result["final_upper"]))
        self.producer(name+"_final_brackets_nested",
                      np.all(result["final_lower"] >= result["initial_lower"])
                      and np.all(result["final_upper"] <= result["initial_upper"]))
        self.check("saved_log_residual_identity/"+name,
                   equal(result["log_root_residual"], result["log_g"]-result["log_ell"]))
        self.check("saved_bisection_midpoint_identity/"+name,
                   equal(result["log_z"], result["final_lower"]+
                         .5*(result["final_upper"]-result["final_lower"])))
        self.metric("returned_coordinate_sum_error", maxabs(qerr), name)
        self.metric("returned_channel_replay_error", maxabs(err), name)
        self.metric("saved_log_root_residual", maxabs(result["log_root_residual"]), name)

    def check_references(self):
        cfg, ref = self.cfg, self.reference
        grid = np.array([[x, y] for x in cfg["grid"]["xi"] for y in cfg["grid"]["eta"]], dtype=float)
        self.check("frozen_grid_identity", equal(ref["target"], grid)
                   and equal(self.npz("declared_grid")["targets"], grid))
        self.branch_rows = []
        for i, eta in enumerate(cfg["grid"]["eta"]):
            record = read_json(self.result/f"oracle_eta_{i:02d}.json")
            inp = read_json(self.result/f"oracle_eta_{i:02d}_input.json")
            self.check(f"oracle_eta_{i}/metadata", record["eta"] == eta
                       and inp == {"eta": eta, "decimal_precision": 600, "lambert_branch": -1}
                       and record["working_decimal_precision"] == 600
                       and record["serialized_significant_digits"] == 600)
            z = mp.mpf(record["z"])
            w = mp.mpf(record["lambert_w_minus_one"])
            probability = mp.mpf(record["probability"])
            self.check(f"oracle_eta_{i}/lower_branch_domain",
                       w < -1 and z > 0 and 0 < probability < 1)
            p = mp_primitive_z(z)
            self.root_records[eta] = (record, p, z, probability)
            self.mp_close(f"oracle_eta_{i}/z_and_w", z+1+w, 0)
            expected_probability = 1/(1+mp.exp(-mp.mpf(eta)))
            self.mp_close(f"oracle_eta_{i}/probability", probability, expected_probability)
            self.mp_close(f"oracle_eta_{i}/probability_logit",
                          mp.log(probability)-mp.log1p(-probability), eta)
            self.mp_close(f"oracle_eta_{i}/root_logit", p["risk_logit"], eta)
            for field in ["log_z","log_f","log_g","alpha","beta","omega"]:
                self.mp_close(f"oracle_eta_{i}/"+field, record[field], p[field])
            lambert_residual = w*mp.exp(w)+probability/mp.e
            logit_residual = p["risk_logit"]-eta
            logg_residual = p["log_g"]-mp.log(mp.log1p(mp.exp(-mp.mpf(eta))))
            for field, value in [
                ("lambert_equation_residual", lambert_residual),
                ("logit_replay_residual", logit_residual),
                ("log_g_equation_residual", logg_residual)]:
                self.mp_close(f"oracle_eta_{i}/saved_"+field, record[field], value)
                self.mp_metric("independent_"+field, value, "eta="+str(eta))
            self.branch_rows.append({"eta": eta, "probability": record["probability"],
                "raw_probability_float": float(probability),
                "one_minus_probability": mp_text(1-probability),
                "distance_from_branch_w_minus_one": mp_text(-1-w),
                "z": record["z"],
                "independent_lambert_residual": mp_text(lambert_residual),
                "independent_logit_residual": mp_text(logit_residual),
                "independent_logg_residual": mp_text(logg_residual)})
        self.producer("seven_unique_eta_lambert_references", len(self.root_records) == 7)
        for i, (xi, eta) in enumerate(grid):
            r = read_json(self.result/f"oracle_point_{i:02d}.json")
            root, p, z, probability = self.root_records[eta]
            uv_mp = [p["log_z"]-(p["log_f"]-mp.mpf(float(xi))),
                     p["log_f"]-mp.mpf(float(xi))]
            self.check(f"oracle_point_{i}/metadata", r["point"] == i
                       and equal(r["target"], grid[i])
                       and r["working_decimal_precision"] == 600
                       and r["serialized_significant_digits"] == 600)
            self.mp_close(f"oracle_point_{i}/inverse_coordinates", r["inverse_log_coordinates"], uv_mp)
            self.mp_close(f"oracle_point_{i}/inverse_jacobian", r["inverse_jacobian"], p["inverse_jacobian"])
            uv = np.asarray(nested_float(r["inverse_log_coordinates"]))
            self.check(f"oracle_point_{i}/coordinate_rounding",
                       equal(uv, ref["reference_uv"][i]) and equal(uv, r["rounded_forward_input"]))
            direct = mp_forward_at_float_input(uv)
            self.mp_close(f"oracle_point_{i}/direct_forward_values",
                          r["forward_at_rounded_input"], direct["log_channels"])
            self.mp_close(f"oracle_point_{i}/direct_forward_jacobian",
                          r["forward_jacobian_at_rounded_input"], direct["jacobian"])
            for field, string_field in [
                ("inverse_jacobian","inverse_jacobian"),
                ("forward_at_rounded_uv","forward_at_rounded_input"),
                ("forward_jacobian_at_rounded_uv","forward_jacobian_at_rounded_input")]:
                self.check(f"oracle_point_{i}/float_"+field,
                           equal(ref[field][i], nested_float(r[string_field])))
            self.check(f"oracle_point_{i}/float_root_and_probability",
                       ref["true_log_z"][i] == float(mp.mpf(root["log_z"]))
                       and ref["raw_probability"][i] == float(probability))

    def check_main_gates(self):
        ref, tol = self.reference, self.tol
        target, uv = ref["target"], ref["reference_uv"]
        inverse_input, inv = self.successful("inverse_grid", "inverse")
        forward_input, fwd = self.successful("forward_grid", "forward")
        self.check("grid_call_inputs", equal(inverse_input, target) and equal(forward_input, uv))
        self.producer_close("inverse_coordinates_mp_reference", inv["log_coordinates"], uv,
                            tol["coordinate_atol"])
        self.producer_close("inverse_jacobian_mp_reference", inv["jacobian"], ref["inverse_jacobian"],
                            tol["jacobian_atol"])
        self.producer_close("inverse_log_z_mp_reference", inv["log_z"], ref["true_log_z"],
                            tol["coordinate_atol"])
        self.inverse_diagnostics("inverse_grid", inv, target)
        allowance = tol["root_bracket_eps_multiplier"]*np.finfo(float).eps*(1+abs(ref["true_log_z"]))
        self.producer("initial_brackets_contain_mp_log_root_with_roundoff",
                      np.all(inv["initial_lower"] <= ref["true_log_z"]+allowance)
                      and np.all(inv["initial_upper"] >= ref["true_log_z"]-allowance))
        replay_input, replay = self.successful("forward_of_returned_inverse", "forward")
        self.check("returned_inverse_replay_input", equal(replay_input, inv["log_coordinates"]))
        self.producer("independently_called_forward_matches_saved_replay",
                      np.array_equal(replay["log_channels"], inv["replayed_log_channels"]))
        self.producer_close("returned_inverse_forward_roundtrip", replay["log_channels"], target,
                            tol["coordinate_atol"])
        self.producer_close("forward_mp_reference_at_same_float_inputs", fwd["log_channels"],
                            ref["forward_at_rounded_uv"], tol["coordinate_atol"])
        self.producer_close("forward_jacobian_mp_reference_at_same_float_inputs", fwd["jacobian"],
                            ref["forward_jacobian_at_rounded_uv"], tol["jacobian_atol"])
        self.producer_close("rounded_reference_coordinate_forward_roundtrip", fwd["log_channels"], target,
                            tol["coordinate_atol"])
        self.metric("grid_inverse_coordinate_error", maxabs(inv["log_coordinates"]-uv), "inverse_grid")
        self.metric("grid_inverse_jacobian_error", maxabs(inv["jacobian"]-ref["inverse_jacobian"]), "inverse_grid")
        self.metric("grid_forward_value_error", maxabs(fwd["log_channels"]-ref["forward_at_rounded_uv"]), "forward_grid")
        self.metric("grid_forward_jacobian_error", maxabs(fwd["jacobian"]-ref["forward_jacobian_at_rounded_uv"]), "forward_grid")
        for mode, source, baseline, key in [
            ("forward", uv, fwd, "log_channels"), ("inverse", target, inv, "log_coordinates")]:
            for column in self.cfg["finite_differences"]["columns"]:
                for index, step in enumerate(self.cfg["finite_differences"]["absolute_steps"]):
                    name = f"{mode}_column_{column}_step_{index}"
                    plus_input, plus = self.successful(name+"_plus", mode)
                    minus_input, minus = self.successful(name+"_minus", mode)
                    expected_plus, expected_minus = source.copy(), source.copy()
                    expected_plus[:,column] += step
                    expected_minus[:,column] -= step
                    self.check("fd_declared_inputs/"+name, equal(plus_input, expected_plus)
                               and equal(minus_input, expected_minus))
                    if mode == "inverse":
                        self.inverse_diagnostics(name+"_plus", plus, plus_input)
                        self.inverse_diagnostics(name+"_minus", minus, minus_input)
                    saved = self.npz(name+"_comparison")
                    numerical = (plus[key]-minus[key])/(2*step)
                    analytic = baseline["jacobian"][:,:,column]
                    actual = {"base_input":source,"plus_input":plus_input,"minus_input":minus_input,
                              "plus_output":plus[key],"minus_output":minus[key],"nominal_step":step,
                              "actual_plus_increment":plus_input[:,column]-source[:,column],
                              "actual_minus_increment":source[:,column]-minus_input[:,column],
                              "numerical":numerical,"analytic":analytic}
                    self.check("fd_all_saved_arrays/"+name,
                               set(saved) == set(actual) and all(equal(saved[k], v) for k,v in actual.items()))
                    error = abs(numerical-analytic)
                    fraction = error/(tol["fd_atol"]+tol["fd_rtol"]*abs(analytic))
                    self.metric(mode+"_fd_absolute_error", np.max(error), name)
                    self.metric(mode+"_fd_gate_fraction", np.max(fraction), name)
                    self.diagnostic_arrays[name+"_errors"] = error
                    self.diagnostic_arrays[name+"_gate_fractions"] = fraction
                    for point in range(len(source)):
                        self.producer_close(f"{name}_point_{point:02d}", numerical[point], analytic[point],
                                            tol["fd_atol"], tol["fd_rtol"])
        raw = ref["raw_probability"]
        saved = self.npz("raw_probability_saturation")
        self.check("raw_probability_saved_arrays",
                   equal(saved["targets"], target) and equal(saved["raw_probability"], raw)
                   and equal(saved["raw_strictly_interior"], (raw>0)&(raw<1)))
        self.producer("negative_extreme_raw_probability_zero", np.all(raw[target[:,1] == -1000] == 0))
        self.producer("positive_extreme_raw_probability_one", np.all(raw[target[:,1] == 1000] == 1))
        self.producer("all_frozen_log_targets_have_finite_returned_coordinates",
                      np.isfinite(inv["log_coordinates"]).all())
        self.pair_audit(target, inv["log_coordinates"])

    def pair_audit(self, target, coordinates):
        saved = self.npz("all_pair_lipschitz")
        pairs = np.asarray(list(itertools.combinations(range(len(target)), 2)), dtype=np.int64)
        dt = target[pairs[:,1]]-target[pairs[:,0]]
        du = coordinates[pairs[:,1]]-coordinates[pairs[:,0]]
        nt = np.column_stack([np.linalg.norm(dt, ord=o, axis=1) for o in (1,2,np.inf)])
        nu = np.column_stack([np.linalg.norm(du, ord=o, axis=1) for o in (1,2,np.inf)])
        ratios = nu/nt
        passed = ratios <= self.tol["lipschitz_limit"]
        actual = {"pair_indices":pairs,"delta_targets":dt,"delta_coordinates":du,
                  "target_norms":nt,"coordinate_norms":nu,"ratios":ratios,"passed":passed,
                  "norm_order":np.array(["1","2","inf"]),"limit":self.tol["lipschitz_limit"]}
        self.check("pair_all_saved_arrays",
                   set(saved) == set(actual) and all(equal(saved[k], v) for k,v in actual.items()))
        for i in range(len(pairs)):
            self.producer(f"lipschitz_pair_{i:04d}", np.all(passed[i]),
                          points=pairs[i].tolist(), ratios=ratios[i].tolist())
        for i, norm in enumerate(["l1","l2","linf"]):
            j = int(np.argmax(ratios[:,i]))
            self.metric("pair_max_"+norm, ratios[j,i], str(pairs[j].tolist()))
        self.diagnostic_arrays["pair_ratios"] = ratios

    def check_auxiliary(self):
        cfg, tol = self.cfg, self.tol
        for i, offset in enumerate(cfg["switch_points"]["relative_offsets"]):
            declared = self.npz(f"switch_{i}_declared")
            saved = self.npz(f"switch_{i}_float_reference")
            record = read_json(self.result/f"switch_{i}_mp_reference.json")
            z = cfg["switch_points"]["z_base"]*(1+offset)
            uv = np.array([math.log(z), cfg["switch_points"]["log_lambda"]])
            self.check(f"switch_{i}/declared_input", equal(declared["requested_z"], z)
                       and equal(declared["relative_offset"], offset)
                       and equal(declared["coordinates"], uv)
                       and equal(saved["coordinates"], uv))
            self.check(f"switch_{i}/mp_metadata",
                       record["working_decimal_precision"] == 600
                       and record["serialized_significant_digits"] == 600
                       and equal(record["exact_float_input"], uv))
            direct = mp_forward_at_float_input(uv)
            self.mp_close(f"switch_{i}/mp_values", record["log_channels"], direct["log_channels"])
            self.mp_close(f"switch_{i}/mp_forward_jacobian", record["forward_jacobian"], direct["jacobian"])
            self.mp_close(f"switch_{i}/mp_inverse_jacobian", record["inverse_jacobian"], direct["inverse_jacobian"])
            for key, field in [("targets","log_channels"), ("forward_jacobian","forward_jacobian"),
                               ("inverse_jacobian","inverse_jacobian")]:
                self.check(f"switch_{i}/rounding_"+key, equal(saved[key], nested_float(record[field])))
            finput, fwd = self.successful(f"switch_{i}_forward", "forward")
            iinput, inv = self.successful(f"switch_{i}_inverse", "inverse")
            self.check(f"switch_{i}/call_inputs", equal(finput, uv) and equal(iinput, saved["targets"]))
            self.producer_close(f"switch_{i}_forward_reference", fwd["log_channels"],
                                saved["targets"], tol["coordinate_atol"])
            self.producer_close(f"switch_{i}_forward_jacobian", fwd["jacobian"],
                                saved["forward_jacobian"], tol["jacobian_atol"])
            self.producer(f"switch_{i}_expected_series_side",
                          bool(fwd["log_z"] <= math.log(cfg["library"]["series_cutoff_z"])) == bool(offset <= 0))
            self.producer_close(f"switch_{i}_inverse_coordinates", inv["log_coordinates"],
                                uv, tol["coordinate_atol"])
            self.producer_close(f"switch_{i}_inverse_jacobian", inv["jacobian"],
                                saved["inverse_jacobian"], tol["jacobian_atol"])
            self.inverse_diagnostics(f"switch_{i}_inverse", inv, saved["targets"])
        tags = {"nan":np.nan,"inf":np.inf,"-inf":-np.inf}
        reasons = {
            "inverse_nonfinite_eta":"Expected finite last-axis coordinate pairs",
            "forward_nonfinite_u":"Expected finite last-axis coordinate pairs",
            "inverse_invalid_shape":"Expected finite last-axis coordinate pairs",
            "forward_invalid_shape":"Expected finite last-axis coordinate pairs",
            "forward_coordinate_sum_overflow":"Dimensionless log margin is nonfinite",
            "forward_primitive_overflow":"Derived log-domain primitive is outside floating range",
            "inverse_returned_coordinate_cancellation":"Returned inverse coordinates fail forward replay precision"}
        self.control_rows = []
        for control in cfg["controls"]:
            name = "control_"+control["id"]
            expected = np.asarray([tags[x] if isinstance(x,str) else x for x in control["value"]],dtype=float)
            value = self.npz(name+"_input")["value"]
            failure = read_json(self.result/(name+"_failure.json"))
            self.check("domain_input/"+name, equal(value, expected))
            passed = failure["expected_domain_rejection"] and failure["exception_type"] == "DomainError"
            self.producer(name+"_call", passed, exception_type=failure["exception_type"],
                          reason=failure["reason"])
            self.check("domain_specific_reason/"+name, failure["reason"] == reasons[control["id"]])
            self.check("domain_traceback_preserved/"+name,
                       bool(failure["traceback"]) and "DomainError" in failure["traceback"]
                       and not (self.result/(name+"_output.npz")).exists())
            self.control_rows.append({"name":control["id"],"exception_type":failure["exception_type"],
                                      "reason":failure["reason"],"expected_domain_rejection":passed})

    def cached_primitive(self, q):
        key = float(q).hex()
        if key not in self.mp_cached:
            self.mp_cached[key] = mp_primitive_z(mp.exp(mp.mpf(float(q))))
            self.mp_primitive_evaluations += 1
        return self.mp_cached[key]

    def check_all_outputs_independently(self):
        for name, mode, inp, out in self.output_calls:
            prefix = inp.shape[:-1]
            qflat = out["log_z"].reshape(-1)
            inpflat = inp.reshape((-1,2))
            plist = [self.cached_primitive(q) for q in qflat]
            for field in ["log_f","log_g","risk_logit","alpha","beta","omega"]:
                expected = np.array([float(p[field]) for p in plist]).reshape(prefix)
                tol = self.tol["coordinate_atol"] if field.startswith("log_") or field=="risk_logit" else self.tol["jacobian_atol"]
                detail = self.close("independent_primitive/"+name+"/"+field, out[field], expected, tol)
                self.metric("primitive_"+field+"_error", detail["max_abs_error"], name)
            jkey = mode+"_jacobian"
            expected_jac = np.array([nested_float(p[jkey]) for p in plist]).reshape(prefix+(2,2))
            detail = self.close("independent_jacobian/"+name, out["jacobian"],
                                expected_jac, self.tol["jacobian_atol"])
            self.metric(mode+"_all_output_jacobian_error", detail["max_abs_error"], name)
            if mode == "forward":
                self.check("risk_channel_field_identity/"+name,
                           equal(out["log_channels"][...,1], out["risk_logit"]))
                self.check("forward_floating_sum_identity/"+name,
                           equal(out["log_z"], inp[...,0]+inp[...,1]))
                expected = np.array([[float(p["log_f"]-mp.mpf(float(row[1]))),
                                      float(p["risk_logit"])] for row,p in zip(inpflat,plist)]).reshape(prefix+(2,))
                detail = self.close("independent_forward_values/"+name, out["log_channels"],
                                    expected, self.tol["coordinate_atol"])
                self.metric("forward_all_output_value_error", detail["max_abs_error"], name)
            else:
                self.close("inverse_risk_against_target/"+name, out["risk_logit"],
                           inp[...,1], self.tol["coordinate_atol"])
                coords = []
                root_residual = []
                expected_ell = []
                low_excess = []
                high_excess = []
                for i,(row,p,q) in enumerate(zip(inpflat,plist,qflat)):
                    log_ell = mp.log(mp.log1p(mp.exp(-mp.mpf(float(row[1])))))
                    expected_ell.append(float(log_ell))
                    residual = p["log_g"]-log_ell
                    root_residual.append(float(residual))
                    self.mp_metric("all_inverse_true_log_root_residual", residual, name+":"+str(i))
                    v = p["log_f"]-mp.mpf(float(row[0]))
                    coords.append([float(mp.mpf(float(q))-v),float(v)])
                    lp = self.cached_primitive(out["initial_lower"].reshape(-1)[i])
                    hp = self.cached_primitive(out["initial_upper"].reshape(-1)[i])
                    low_excess.append(float(lp["log_g"]-log_ell))
                    high_excess.append(float(log_ell-hp["log_g"]))
                root_residual = np.array(root_residual).reshape(prefix)
                expected_ell = np.array(expected_ell).reshape(prefix)
                self.close("independent_inverse_coordinates/"+name, out["log_coordinates"],
                           np.array(coords).reshape(prefix+(2,)), self.tol["coordinate_atol"])
                self.close("independent_log_softplus/"+name, out["log_ell"],
                           expected_ell, self.tol["coordinate_atol"])
                rlimit = self.tol["root_residual_eps_multiplier"]*np.finfo(float).eps*(1+abs(out["log_ell"]))
                blimit = self.tol["root_bracket_eps_multiplier"]*np.finfo(float).eps*(1+abs(out["log_ell"]))
                self.check("independent_root_residual_gate/"+name, np.all(abs(root_residual) <= rlimit),
                           maximum_absolute_error=maxabs(root_residual),
                           maximum_gate_fraction=float(np.max(abs(root_residual)/rlimit)))
                self.check("independent_initial_bracket_equations/"+name,
                           np.all(np.array(low_excess).reshape(prefix) <= blimit)
                           and np.all(np.array(high_excess).reshape(prefix) <= blimit))
                self.metric("independent_root_residual_gate_fraction",
                            np.max(abs(root_residual)/rlimit), name)
                replay = []
                for uv in out["log_coordinates"].reshape((-1,2)):
                    actual_q = float(uv[0]+uv[1])
                    p = self.cached_primitive(actual_q)
                    replay.append([float(p["log_f"]-mp.mpf(float(uv[1]))),
                                   float(p["risk_logit"])])
                replay = np.array(replay).reshape(prefix+(2,))
                detail = self.close("independent_returned_coordinate_replay/"+name,
                                    out["replayed_log_channels"], replay,
                                    self.tol["coordinate_atol"])
                self.metric("returned_replay_vs_elementary_error", detail["max_abs_error"], name)
                width = out["final_upper"]-out["final_lower"]
                ulp = np.spacing(np.abs(out["log_z"]))
                self.metric("final_bisection_width_ulps", np.max(width/ulp), name)
                self.diagnostic_arrays[name+"_independent_log_root_residual"] = root_residual

    def check_counts_and_summary(self):
        counts = {
            "forward_calls":len([x for x in self.output_calls if x[1]=="forward"])+
                            sum(c["function"]=="forward" for c in self.cfg["controls"]),
            "inverse_calls":len([x for x in self.output_calls if x[1]=="inverse"])+
                            sum(c["function"]=="inverse" for c in self.cfg["controls"]),
            "mp_lambert_calls":len(list(self.result.glob("oracle_eta_[0-9][0-9].json"))),
            "mp_direct_forward_references":len(list(self.result.glob("oracle_point_[0-9][0-9].json")))+
                                           len(list(self.result.glob("switch_*_mp_reference.json"))),
            "forward_fd_comparisons":sum(n.startswith("forward_column_") and "_point_" in n for n in self.reproduced),
            "inverse_fd_comparisons":sum(n.startswith("inverse_column_") and "_point_" in n for n in self.reproduced),
            "pairs":len(self.npz("all_pair_lipschitz")["pair_indices"]),
            "switch_points":len(list(self.result.glob("switch_*_declared.npz"))),
            "saved_successful_inverse_point_iterations":
                sum(int(np.sum(out["bisection_iterations"])) for _,mode,_,out in self.output_calls if mode=="inverse")}
        self.reconstructed_counts = counts
        self.check("all_original_counts_reconstructed", counts == self.original["counts"],
                   reconstructed=counts,saved=self.original["counts"])
        self.check("all_call_inputs_covered",
                   len(list(self.result.glob("*_input.npz"))) == counts["forward_calls"]+counts["inverse_calls"])
        self.check("all_successful_outputs_covered",
                   {n for n,_,_,_ in self.output_calls} ==
                   {p.name[:-len("_output.npz")] for p in self.result.glob("*_output.npz")})
        expected = {"mp_lambert_calls":7,"forward_fd_comparisons":196,"inverse_fd_comparisons":196,
                    "pairs":1176,"switch_points":3,"mp_direct_forward_references":52}
        for name,value in expected.items():
            self.producer("expected_count_"+name, counts[name] == value,
                          observed=counts[name], expected=value)
        self.check("original_unique_gate_names",
                   len(self.original_by_name) == len(self.original["checks"]) == self.original["checks_total"])
        self.check("all_1755_original_gates_reconstructed",
                   set(self.reproduced) == set(self.original_by_name) and len(self.reproduced)==1755,
                   missing=sorted(set(self.original_by_name)-set(self.reproduced)),
                   extra=sorted(set(self.reproduced)-set(self.original_by_name)))
        original_failures = [r for r in self.original["checks"] if not r["passed"]]
        self.check("original_summary_failure_accounting",
                   self.original["checks_failed"] == len(original_failures)
                   and self.original["failed_checks"] == original_failures
                   and self.original["passed"] == (not original_failures))

    def check_source_and_artifact_identities(self):
        manifest = read_json(self.stage/"SOURCE_FREEZE.json")
        self.check("frozen_manifest_sha256",
                   identity(self.stage/"SOURCE_FREEZE.json")["sha256"] == EXPECTED_MANIFEST)
        actual_source = [identity(self.stage/e["file"]) for e in manifest["files"]]
        for actual, expected in zip(actual_source, manifest["files"]):
            self.check("frozen_source_identity/"+expected["file"], actual == expected)
        source_record = {"manifest_sha256":EXPECTED_MANIFEST,"files":actual_source}
        self.producer("all_frozen_sources_unchanged",
                      self.original["source_identity_before"] == source_record
                      and self.original["source_identity_after"] == source_record)
        self.check("publication_and_manifest_identity",
                   self.original["source_commit"] == EXPECTED_COMMIT
                   and self.original["manifest_sha256"] == EXPECTED_MANIFEST)
        listed = self.original["files_before_summary"]
        self.check("no_unlisted_or_missing_original_results",
                   {e["file"] for e in listed}|{"summary.json"} ==
                   {p.name for p in self.result.iterdir() if p.is_file()})
        self.check("original_file_names_unique", len({e["file"] for e in listed}) == len(listed))
        for entry in listed:
            path = self.result/entry["file"]
            actual = identity(path)
            self.check("original_file_hash/"+entry["file"],
                       actual == {k:entry[k] for k in ["file","bytes","sha256"]})
            if "array_keys" in entry:
                data = arrays(path)
                self.check("original_npz_keys/"+entry["file"], sorted(data) == entry["array_keys"])
                self.check("original_npz_no_object_arrays/"+entry["file"],
                           all(v.dtype.kind != "O" for v in data.values()))
        started = read_json(self.result/"started.json")
        self.check("started_runtime_and_source",
                   started["source_commit"] == EXPECTED_COMMIT
                   and started["manifest_sha256"] == EXPECTED_MANIFEST
                   and all(started[k] == v for k,v in manifest["runtime"].items())
                   and started["empirical_training"] is False
                   and started["heldout"] is False
                   and started["old_qualification_replay"] is False)
        self.original_file_counts = {
            "results":len(list(self.result.iterdir())),
            "result_npz":len(list(self.result.glob("*.npz"))),
            "result_json":len(list(self.result.glob("*.json"))),
            "frozen_source_files":len(manifest["files"])}

    def check_cost(self):
        execution = self.stage/"execution_v1"
        receipt = read_json(execution/"CONTROLLER_RECEIPT.json")
        stdout = read_json(execution/"stdout.txt")
        before = self.original["phase_seconds_before_summary"]
        after = stdout["phase_seconds_after_summary"]
        wb = self.original["wall_before_summary_seconds"]
        wa = stdout["wall_after_summary_seconds"]
        wc = receipt["controller_wall_seconds"]
        command = receipt["command"]
        self.check("controller_source_and_output",
                   Path(command[1]).name == "qualify_log_chart.py"
                   and command[2:] == ["--output",str(self.result),
                                      "--manifest-sha256",EXPECTED_MANIFEST,
                                      "--source-commit",EXPECTED_COMMIT])
        self.check("controller_exit_and_retry", receipt["exit_code"] == 0
                   and receipt["automatic_retries"] == 0)
        self.check("original_stderr_empty", (execution/"stderr.txt").read_bytes() == b"")
        self.check("stdout_original_summary_agreement",
                   stdout["passed"] == self.original["passed"]
                   and stdout["checks_total"] == self.original["checks_total"]
                   and stdout["checks_failed"] == self.original["checks_failed"]
                   and stdout["counts"] == self.reconstructed_counts)
        self.check("cost_phase_nonnegative",
                   all(math.isfinite(x) and x >= 0 for x in [*before.values(),*after.values(),wb,wa,wc]))
        self.check("cost_wall_envelope", wc >= wa >= wb >= sum(before.values()))
        self.check("cost_unclassified_identity",
                   abs(wb-sum(before.values())-self.original["unclassified_before_summary_seconds"]) <= 1e-12)
        self.check("cost_after_summary_phase_identity",
                   set(before) == set(after)
                   and all(after[k] == before[k] for k in before if k != "artifact_io")
                   and after["artifact_io"] >= before["artifact_io"]
                   and after["artifact_io"]-before["artifact_io"] <= wa-wb+1e-12)
        self.cost = {
            "producer_internal_before_summary_seconds":wb,
            "producer_internal_after_summary_seconds":wa,
            "producer_controller_wall_seconds":wc,
            "producer_phase_before_summary_seconds":before,
            "producer_phase_after_summary_seconds":after,
            "producer_unclassified_before_summary_seconds":self.original["unclassified_before_summary_seconds"],
            "cost_interpretation":"Nested wall envelopes must not be added. Inverse includes its internal forward replay. Saved successful iteration count excludes failed-call internal iterations.",
            "raw_controller_receipt_sha256":identity(execution/"CONTROLLER_RECEIPT.json")["sha256"],
            "raw_stdout_sha256":identity(execution/"stdout.txt")["sha256"],
            "training_runs":0,"old_qualification_replays":0}


def inventory(stage):
    manifest = read_json(stage/"SOURCE_FREEZE.json")
    paths = [stage/"SOURCE_FREEZE.json"]+[stage/e["file"] for e in manifest["files"]]
    paths += [p for sub in ["results_v1","execution_v1"] for p in (stage/sub).rglob("*") if p.is_file()]
    return [identity(p, stage) for p in sorted(paths)]


def dump(path, value):
    path.write_text(json.dumps(value,indent=2,ensure_ascii=False,allow_nan=False)+"\n")


def main(args):
    protocol = read_json(HERE/"AUDIT_PROTOCOL.json")
    freeze = read_json(HERE/"AUDITOR_SOURCE_FREEZE.json")
    if identity(HERE/"AUDITOR_SOURCE_FREEZE.json")["sha256"] != args.expect_audit_manifest:
        raise ValueError("Auditor manifest identity differs")
    for entry in freeze["files"]:
        if identity(HERE/entry["file"]) != entry:
            raise ValueError("Auditor frozen source differs")
    stage, out = args.stage.resolve(), args.output.resolve()
    if stage != Path(protocol["source_stage"]):
        raise ValueError("Unexpected original stage")
    out.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    initial = inventory(stage)
    dump(out/"ORIGINAL_IDENTITIES_BEFORE.json", initial)
    a = Audit(stage,out,protocol)
    try:
        a.check_source_and_artifact_identities()
        with mp.workdps(protocol["extra_high_precision_working_dps"]):
            a.check_references()
            a.check_main_gates()
            a.check_auxiliary()
            a.check_all_outputs_independently()
        a.check_counts_and_summary()
        a.check_cost()
        final = inventory(stage)
        dump(out/"ORIGINAL_IDENTITIES_AFTER.json", final)
        a.check("all_original_bytes_unchanged", initial == final)
        a.check("tested_modules_not_imported",
                not any(n in sys.modules for n in ["log_chart","qualify_log_chart","hcsn_frozen_log_chart"]))
        a.check("auditor_sources_unchanged",
                all(identity(HERE/e["file"]) == e for e in freeze["files"]))
        np.savez_compressed(out/"INDEPENDENT_ARRAY_DIAGNOSTICS.npz", **a.diagnostic_arrays)
        dump(out/"MP_BRANCH_DIAGNOSTICS.json", a.branch_rows)
        dump(out/"DOMAIN_REVIEW.json", a.control_rows)
        dump(out/"PRODUCER_GATE_RECONSTRUCTION.json", a.reproduced)
        dump(out/"AUDIT_CHECKS.json", a.checks)
        failures = [x for x in a.checks if not x["passed"]]
        summary = {
            "schema":"hcsn.logchart.independent-saved-artifact-audit.v1",
            "passed":not failures,"checks_total":len(a.checks),"checks_failed":len(failures),
            "failed_checks":failures,"producer_gates_reconstructed":len(a.reproduced),
            "producer_gates_passed":sum(x["passed"] for x in a.reproduced.values()),
            "producer_original_gate_total":a.original["checks_total"],
            "publication":EXPECTED_COMMIT,"manifest_sha256":EXPECTED_MANIFEST,
            "auditor_manifest_sha256":args.expect_audit_manifest,
            "original_files_unchanged":initial == final,"original_files_hashed":len(initial),
            "original_file_counts":a.original_file_counts,
            "successful_call_outputs_reviewed":len(a.output_calls),
            "successful_output_points_reviewed":sum(np.size(v["log_z"]) for _,_,_,v in a.output_calls),
            "counts_reconstructed":a.reconstructed_counts,
            "maximum_errors":a.metrics,
            "high_precision_maximum_errors":{k:{"value":mp_text(v),"location":loc}
                                             for k,(v,loc) in a.mp_metrics.items()},
            "cost":a.cost,
            "audit_operations":{
                "tested_library_calls":0,"producer_driver_calls":0,"lambert_w_calls":0,
                "root_solves":0,"linear_solves":0,"training_runs":0,"ref_mutations":0,
                "saved_root_equation_checks":7,"saved_forward_reference_checks":52,
                "cached_output_primitive_evaluations":a.mp_primitive_evaluations,
                "mpmath_working_dps":protocol["extra_high_precision_working_dps"],
                "numpy":np.__version__,"mpmath":mpmath.__version__},
            "limitations":[
                "This audits saved evidence and elementary equations; it does not replay the producer.",
                "High-precision arithmetic is not interval certification and does not imply 600 correct digits.",
                "Saved domain exceptions are verified as recorded, not executed again.",
                "Successful iteration counts exclude iterations inside failed calls.",
                "No task learning, statistical generalization or comparative training-speed claim."],
            "audit_wall_before_summary_seconds":time.perf_counter()-started}
        dump(out/"AUDIT_SUMMARY.json",summary)
        answer={"passed":summary["passed"],"checks_total":len(a.checks),"checks_failed":len(failures),
                "producer_gates_reconstructed":len(a.reproduced),
                "audit_wall_after_summary_seconds":time.perf_counter()-started}
        dump(out/"AUDIT_EXECUTION_RECEIPT.json",answer)
        print(json.dumps(answer))
        return 0 if summary["passed"] else 1
    except Exception as e:
        import traceback
        dump(out/"AUDIT_FAILURE.json",{"type":type(e).__name__,"message":str(e),
             "traceback":traceback.format_exc(),"checks":a.checks,
             "original_bytes_unchanged":initial == inventory(stage),
             "audit_wall_seconds":time.perf_counter()-started})
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage",type=Path,default=Path("/tmp/hcsn-qvi-log-chart-v1"))
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--expect-audit-manifest",required=True)
    raise SystemExit(main(parser.parse_args()))




