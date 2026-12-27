"""Event-only analytic identification of the frozen three-cell, five-parameter task.

Only a masked known configuration and the BP learner's four observation keys are
accepted. The first two event steps identify parameters under explicit interior
and rank assumptions. Forward label sensitivities diagnose conditioning; no
dynamic reverse pass, parameter-gradient update or optimizer is used.
"""

import copy
import hashlib
import importlib.util
import math
from pathlib import Path
import time

import numpy as np


MODEL_SHA256 = "3c1a1508e3208f8674158e578ee50d86975548ea8abeea117daf9a1ab84cd463"
PARAMETER_ORDER = ("W[1,0]", "W[2,1]", "H[0,0]", "cell2.weight_call", "cell2.weight_risk")
DEFAULT_THRESHOLDS = {"mass_floor": 1e-10, "logit_margin": 1e-8,
                      "design_singular_floor": 1e-10, "condition_limit": 1e8,
                      "coupling_floor": 1e-8, "moment_norm_floor": 1e-10,
                      "prefix_residual_tolerance": 1e-7}
_MODEL = None


class IdentificationRejected(ValueError):
    """This prefix route is unavailable; global unidentifiability is not asserted."""

    def __init__(self, code, message, evidence):
        super().__init__(message)
        self.code, self.evidence = code, evidence


def modules():
    global _MODEL
    if _MODEL is None:
        path = Path(__file__).resolve().parent.parent / "qvi_dynamic_v1/qvi_dynamic.py"
        if hashlib.sha256(path.read_bytes()).hexdigest() != MODEL_SHA256:
            raise ValueError("Frozen dynamic model source changed")
        spec = importlib.util.spec_from_file_location("_event_id_frozen_dynamic", path)
        _MODEL = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(_MODEL)
    return _MODEL, *_MODEL.modules()


def mask_unknowns(config):
    """Prepare the known-only API payload; all five unknown positions become None."""
    result = copy.deepcopy(config)
    result["W"] = np.asarray(result["W"], dtype=object).tolist()
    result["H"] = np.asarray(result["H"], dtype=object).tolist()
    result["W"][1][0] = result["W"][2][1] = result["H"][0][0] = None
    result["cells"][2]["weight_call"] = result["cells"][2]["weight_risk"] = None
    return result


class _Jet:
    """Value and an explicit forward derivative with respect to event labels."""

    def __init__(self, value, gradient):
        self.v, self.g = float(value), np.asarray(gradient, dtype=float)
        if not math.isfinite(self.v) or not np.isfinite(self.g).all():
            raise ArithmeticError("Nonfinite prefix value or sensitivity")

    def other(self, value):
        return value if isinstance(value, _Jet) else _Jet(value, np.zeros_like(self.g))

    def __add__(self, other):
        other = self.other(other)
        return _Jet(self.v+other.v, self.g+other.g)

    __radd__ = __add__

    def __neg__(self):
        return _Jet(-self.v, -self.g)

    def __sub__(self, other):
        return self + (-self.other(other))

    def __rsub__(self, other):
        return self.other(other) - self

    def __mul__(self, other):
        other = self.other(other)
        return _Jet(self.v*other.v, self.g*other.v+self.v*other.g)

    __rmul__ = __mul__

    def __truediv__(self, other):
        other = self.other(other)
        if other.v == 0:
            raise ArithmeticError("Zero denominator in prefix inverse")
        return _Jet(self.v/other.v, (self.g-(self.v/other.v)*other.g)/other.v)

    def __rtruediv__(self, other):
        return self.other(other) / self


def identify(known_config, observations, *, parameter_bounds, thresholds=None):
    """Return a candidate and local noise diagnostics, or an explicit rejection.

All five unknown entries must be None. No teacher states/configuration are
accepted. Prefix consistency is reported separately from the candidate; full
train/heldout replay is the caller's responsibility and must be charged.
"""
    started = time.perf_counter()
    evidence = {"schema": "hcsn.dynamic-event-prefix-id.v1", "parameter_order": PARAMETER_ORDER,
                "counts": {"scalar_qvi_solves": 0, "scalar_root_iterations": 0,
                           "analytic_inverse_boundaries": 0, "rate_evaluations": 0,
                           "event_logit_inversions": 0, "rate_logit_inversions": 0,
                           "direct_sigmoid_evaluations": 0, "linear_fits": 0,
                           "channel_2x2_solves": 0, "design_svd_calls": 0,
                           "full_network_forward_calls": 0, "model_reverse_calls": 0,
                           "parameter_gradient_updates": 0, "optimizer_iterations": 0},
                "scalar_calls": [], "event_inverse_diagnostics": [], "trajectory_reconstructions": []}

    def reject(code, message):
        evidence.update({"status": "rejected", "reason": message, "code": code,
                         "global_unidentifiability_claimed": False})
        raise IdentificationRejected(code, message, evidence)

    try:
        _identify(known_config, observations, parameter_bounds, thresholds, evidence, reject)
    except IdentificationRejected:
        evidence["wall_seconds"] = time.perf_counter()-started
        raise
    except Exception as error:
        evidence["wall_seconds"] = time.perf_counter()-started
        reject("input_or_numerical_failure", type(error).__name__ + ": " + str(error))
    evidence["wall_seconds"] = time.perf_counter()-started
    return evidence


def _identify(known_config, observations, parameter_bounds, supplied_thresholds, evidence, reject):
    limits = dict(DEFAULT_THRESHOLDS)
    if supplied_thresholds is not None:
        if not isinstance(supplied_thresholds, dict) or set(supplied_thresholds)-set(limits):
            reject("threshold_domain", "Unknown threshold fields")
        limits.update(supplied_thresholds)
    if not all(isinstance(x, (float, int)) and not isinstance(x, bool) and math.isfinite(x) and x > 0 for x in limits.values()) or limits["logit_margin"] >= .5:
        reject("threshold_domain", "Finite positive thresholds and logit margin below one half are required")
    evidence["thresholds"] = limits
    required = {"cells", "physics", "L", "readout_owners", "W", "Z", "H", "beta"}
    if not isinstance(known_config, dict) or not required <= set(known_config) <= required | {"center_limit"}:
        reject("known_payload_fields", "Only the dynamic model's known configuration fields are admitted")
    config = copy.deepcopy(known_config)
    W, H = np.asarray(config["W"], dtype=object), np.asarray(config["H"], dtype=object)
    if W.shape != (3, 3) or H.ndim != 2 or H.shape[0] != 3 or H.shape[1] < 1 or len(config["cells"]) != 3:
        reject("structure_shape", "Exactly three cells and the declared local readout shape are required")
    if any(value is not None for value in (W[1, 0], W[2, 1], H[0, 0],
            config["cells"][2]["weight_call"], config["cells"][2]["weight_risk"])):
        reject("unknowns_not_masked", "Every one of the five unknown parameters must be None")
    W[1, 0] = W[2, 1] = H[0, 0] = 0.
    config["W"], config["H"] = W.astype(float), H.astype(float)
    config["cells"][2]["weight_call"] = config["cells"][2]["weight_risk"] = 0.
    model, layer, core = modules()
    p, layout, _, _ = model.checked(config)
    if np.any(p["W"] != 0):
        reject("unsupported_topology", "Known W entries outside the two masked chain edges must be exactly zero")
    if np.any(p["Z"] != 0):
        reject("unsupported_state_feedback", "Z must be exactly zero; nonzero Z2 can create an unresolved inverse-state coupling")
    if p["readout_owners"][0] != 0:
        reject("unknown_readout_owner", "H[0,0] must address a local cell0 readout")
    if any(p["cells"][i]["maximum_speed"] <= p["cells"][i]["minimum_speed"] for i in (1, 2)):
        reject("zero_speed_width", "Receiver rate maps must have strictly positive sigmoid width")
    if not isinstance(observations, (list, tuple)) or not 2 <= len(observations) <= 64:
        reject("trajectory_count", "Two to64 observed trajectories are required")
    bounds = np.asarray(parameter_bounds, dtype=float)
    if bounds.shape != (5, 2) or not np.isfinite(bounds).all() or np.any(bounds[:, 0] >= bounds[:, 1]):
        reject("parameter_bounds", "Five finite ordered parameter bounds are required")
    data, dimension = [], layout[-1][2]
    if dimension > 4096:
        reject("resource_domain", "This bounded prefix API admits at most4096 state coordinates")
    for raw in observations:
        if not isinstance(raw, dict) or set(raw) != {"u", "x0", "b0", "target"}:
            reject("observation_fields", "Only u,x0,b0,target are admitted; teacher trajectories and parameters are forbidden")
        row = {key: np.asarray(value, dtype=float).copy() for key, value in raw.items()}
        steps = len(row["u"])
        if not 2 <= steps <= 4096 or row["u"].shape != (steps, 3) or row["target"].shape != (steps, 2) or row["x0"].shape != (dimension,) or row["b0"].shape != (3,) or not all(np.isfinite(x).all() for x in row.values()):
            reject("observation_shape", "Finite initial values and at least two correctly shaped event steps are required")
        if np.any(row["x0"] < 0) or any(abs(row["x0"][a:c].sum()-1.) > 1e-12 for a, _, c in layout):
            reject("initial_probability", "Known initial cell distributions must be nonnegative and normalized")
        data.append(row)
    count, label_count = len(data), 4*len(data)
    counts = evidence["counts"]
    features = [core.features(cell) for cell in p["cells"]]
    moments = [p["L"] @ row["x0"] for row in data]
    labels = []
    for j, row in enumerate(data):
        local = []
        for t in range(2):
            step = []
            for col in range(2):
                gradient = np.zeros(label_count)
                gradient[4*j+2*t+col] = 1.
                step.append(_Jet(row["target"][t, col], gradient))
            local.append(step)
        labels.append(local)

    def constant(value):
        return _Jet(value, np.zeros(label_count))

    def rate_logit(cell, down, bin_index, stage):
        h, width = cell["spacing"], cell["maximum_speed"]-cell["minimum_speed"]
        base = cell["diffusion_coefficient"]/h**2
        offset = base*(2 if bin_index == cell["nodes"]-1 else 1)
        ell = (h*(down-offset)-cell["minimum_speed"])/width
        if not limits["logit_margin"] <= ell.v <= 1-limits["logit_margin"]:
            reject("noninterior_rate", stage + " does not admit an interior logit; no clipping is performed")
        slope = 1/(ell.v*(1-ell.v))
        return _Jet(math.log(ell.v)-math.log1p(-ell.v), slope*ell.g), ell.v

    def event_logit(cell_index, event, mass, stage):
        if not isinstance(mass, _Jet):
            mass = constant(mass)
        if mass.v <= limits["mass_floor"]:
            reject("small_active_mass", stage + " has insufficient first-bin probability")
        cell = p["cells"][cell_index]
        down = event/(cell["step"]*mass)
        value, ell = rate_logit(cell, down, 0, stage)
        counts["event_logit_inversions"] += 1
        evidence["event_inverse_diagnostics"].append({"stage": stage, "mass": mass.v, "logistic": ell,
            "partial_input_per_event": cell["spacing"]/((cell["maximum_speed"]-cell["minimum_speed"])*cell["step"]*mass.v*ell*(1-ell)),
            "partial_input_per_mass": -cell["spacing"]*event.v/((cell["maximum_speed"]-cell["minimum_speed"])*cell["step"]*mass.v**2*ell*(1-ell))})
        return value, down

    def boundary(physical, center, stage):
        if not math.isfinite(center) or abs(center) > p["center_limit"]:
            reject("center_domain", stage + " leaves the frozen center admission domain")
        result = layer.boundary_map(physical, center)
        counts["scalar_qvi_solves"] += 1
        counts["scalar_root_iterations"] += result["qvi"]["iterations"]
        evidence["scalar_calls"].append({"stage": stage, "physics": physical, "center": center, "result": result})
        return result

    def inverse_boundary(physical, target, stage):
        physical, geometry = layer._physics(physical)
        lam, q, eps = (geometry[k] for k in ("lambda", "q", "epsilon"))
        y = max(lam*(physical["reset_level"]-target.v), 0.)
        F = layer.reference().positive_reference._surplus_kernel(np.array([y]))[0]
        center = (target.v+physical["drift"]/physical["discount"]+1/lam
                  +physical["discount"]*physical["event_cost"]/(physical["reward_slope"]*eps)-q*F/(lam*eps))
        derivative = (eps-q*np.expm1(-y))/eps
        counts["analytic_inverse_boundaries"] += 1
        restored = boundary(physical, float(center), stage+":roundtrip")
        error = abs(restored["boundary"]-target.v)
        if error > 5e-12*max(1., abs(target.v), abs(physical["reset_level"])):
            reject("inverse_boundary_roundtrip", "Analytic inverse failed its frozen numerical forward check")
        return _Jet(center, derivative*target.g), error, float(derivative)

    b00 = np.array([row["b0"][0] for row in data])
    if np.linalg.norm(b00) <= limits["design_singular_floor"]:
        reject("initial_sender_degeneracy", "Known cell0 initial boundaries do not identify the first coupling")
    c1, c2 = p["cells"][1], p["cells"][2]
    a1, _, _ = layout[1]
    a2, end2, _ = layout[2]
    channel1 = c1["weight_risk"]*features[1]["risk"]-c1["weight_call"]*features[1]["call"]
    drive10, logit20, down20 = [], [], []
    for j, row in enumerate(data):
        l1, _ = event_logit(1, labels[j][0][0], row["x0"][a1], "cell1.t0."+str(j))
        drive10.append(l1-channel1[0])
        l2, d2 = event_logit(2, labels[j][0][1], row["x0"][a2], "cell2.t0."+str(j))
        logit20.append(l2-row["u"][0, 2])
        down20.append(d2)
    W10 = sum((b00[j]*(drive10[j]-row["u"][0, 1]) for j, row in enumerate(data)), constant(0))/float(b00@b00)
    counts["linear_fits"] += 1
    if abs(W10.v) <= limits["coupling_floor"]:
        reject("zero_first_coupling", "This two-step route cannot recover H00 through a zero or tiny W10")
    b10 = np.array([row["b0"][1] for row in data])
    design = np.column_stack((b10, np.ones(count)))
    singular = np.linalg.svd(design, compute_uv=False)
    counts["design_svd_calls"] += 1
    if singular[-1] <= limits["design_singular_floor"] or singular[0]/singular[-1] > limits["condition_limit"]:
        reject("initial_boundary_rank", "Cell1 initial boundaries do not give a qualified two-column design")
    centered = b10-b10.mean()
    W21 = sum((centered[j]*logit20[j] for j in range(count)), constant(0))/float(centered@centered)
    alpha = sum(logit20, constant(0))/count-W21*float(b10.mean())
    counts["linear_fits"] += 1
    gammas, h_rhs = [], []
    for j, row in enumerate(data):
        # Cell1 first-bin state is computable without teacher states or H00.
        input10 = row["u"][0, 1]+W10*row["b0"][0]
        rates1 = core.coefficients(c1, input10.v, features[1])
        counts["rate_evaluations"] += 1
        dt1 = c1["step"]
        _, end1, _ = layout[1]
        mass11_value = ((1-dt1*(rates1["down"][0]+rates1["up"][0]))*row["x0"][a1]
                        +dt1*rates1["down"][1]*row["x0"][a1+1]+c1["reset_distribution"][0]*row["x0"][end1])
        mass11_gradient = dt1*(-rates1["down_input_derivative"][0]*row["x0"][a1]
                               +rates1["down_input_derivative"][1]*row["x0"][a1+1])*input10.g
        mass11 = _Jet(mass11_value, mass11_gradient)
        l11, _ = event_logit(1, labels[j][1][0], mass11, "cell1.t1."+str(j))
        input11 = l11-channel1[0]
        b01 = (input11-row["u"][1, 1])/W10
        center0, roundtrip_error, inverse_slope = inverse_boundary(p["physics"][0], b01, "cell0.inverse."+str(j))
        fixed_center0 = p["beta"][0]+float(p["H"][0]@moments[j])
        h_rhs.append(center0-fixed_center0)
        center1 = float(p["beta"][1]+p["H"][1]@moments[j])
        b11 = boundary(p["physics"][1], center1, "cell1.initial_state."+str(j))["boundary"]
        argument = row["u"][1, 2]+W21*b11+alpha
        exponential = math.exp(-abs(argument.v))
        logistic = 1/(1+exponential) if argument.v >= 0 else exponential/(1+exponential)
        if not limits["logit_margin"] <= logistic <= 1-limits["logit_margin"]:
            reject("noninterior_predicted_rate", "Recovered cell2 first-bin t1 rate is not safely interior")
        sigmoid = _Jet(logistic, exponential/(1+exponential)**2*argument.g)
        counts["direct_sigmoid_evaluations"] += 1
        h, dt, base = c2["spacing"], c2["step"], c2["diffusion_coefficient"]/c2["spacing"]**2
        next_down0 = base+(c2["minimum_speed"]+(c2["maximum_speed"]-c2["minimum_speed"])*sigmoid)/h
        mass21 = labels[j][1][1]/(dt*next_down0)
        if mass21.v <= limits["mass_floor"] or row["x0"][a2+1] <= limits["mass_floor"]:
            reject("small_reconstructed_mass", "Cell2 reconstructed first mass or initial second mass is too small")
        down1 = (mass21-(1-dt*(down20[j]+base))*row["x0"][a2]
                 -c2["reset_distribution"][0]*row["x0"][end2])/(dt*row["x0"][a2+1])
        logit1, ell1 = rate_logit(c2, down1, 1, "cell2.second_bin.t0."+str(j))
        counts["rate_logit_inversions"] += 1
        gamma = logit1-row["u"][0, 2]-W21*row["b0"][1]
        gammas.append(gamma)
        evidence["trajectory_reconstructions"].append({"index": j, "cell1_first_mass_t1": mass11.v,
            "cell0_boundary_t1": b01.v, "cell0_center_t0": center0.v, "inverse_roundtrip_error": roundtrip_error,
            "inverse_boundary_slope": inverse_slope, "cell1_boundary_t1": b11,
            "cell2_first_mass_t1": mass21.v, "cell2_second_down_t0": down1.v,
            "cell2_second_bin_logistic_t0": ell1, "gamma": gamma.v})
    moment0 = np.array([m[0] for m in moments])
    if np.linalg.norm(moment0) <= limits["moment_norm_floor"]:
        reject("initial_moment_degeneracy", "Initial readouts do not identify H00")
    H00 = sum((moment0[j]*h_rhs[j] for j in range(count)), constant(0))/float(moment0@moment0)
    counts["linear_fits"] += 1
    matrix = np.column_stack((-features[2]["call"][:2], features[2]["risk"][:2]))
    channel_singular = np.linalg.svd(matrix, compute_uv=False)
    counts["design_svd_calls"] += 1
    if channel_singular[-1] <= limits["design_singular_floor"] or channel_singular[0]/channel_singular[-1] > limits["condition_limit"]:
        reject("channel_feature_conditioning", "The two channel feature vectors cannot be stably separated")
    inverse = np.linalg.solve(matrix, np.eye(2))
    counts["channel_2x2_solves"] += 1
    gamma = sum(gammas, constant(0))/count
    wc, wp = [inverse[k, 0]*alpha+inverse[k, 1]*gamma for k in range(2)]
    jets = [W10, W21, H00, wc, wp]
    values, jacobian = np.array([x.v for x in jets]), np.stack([x.g for x in jets])
    if np.any(values < bounds[:, 0]) or np.any(values > bounds[:, 1]) or min(wc.v, wp.v) < 0:
        reject("recovered_parameter_domain", "Candidate leaves the declared parameter bounds; no clipping is performed")
    residuals = {
        "W10": np.array([drive10[j].v-data[j]["u"][0, 1]-W10.v*b00[j] for j in range(count)]),
        "W21_alpha": np.array([logit20[j].v-W21.v*b10[j]-alpha.v for j in range(count)]),
        "gamma_across_trajectories": np.array([x.v-gamma.v for x in gammas]),
        "H00": np.array([h_rhs[j].v-H00.v*moment0[j] for j in range(count)])}
    maximum = max(float(np.max(np.abs(x))) for x in residuals.values())
    evidence.update({"status": "candidate", "parameters": values, "prefix_equation_residuals": residuals,
        "prefix_maximum_residual": maximum, "prefix_consistency_passed": maximum <= limits["prefix_residual_tolerance"],
        "known_structure_checks": {"Z_exactly_zero": True, "only_two_chain_edges": True, "all_five_unknowns_masked": True},
        "used_observation_keys": ["u", "x0", "b0", "target"], "used_event_steps": [0, 1],
        "used_event_cells": [1, 2], "used_prefix_labels": label_count,
        "observation_jacobian": jacobian, "observation_jacobian_column_order": "trajectory, event step0/1, cell1/2",
        "local_label_to_parameter_linf_amplification": float(np.linalg.norm(jacobian, ord=np.inf)),
        "initial_boundary_design_singular_values": singular, "initial_boundary_design_condition": float(singular[0]/singular[-1]),
        "channel_feature_matrix": matrix, "channel_feature_determinant": float(np.linalg.det(matrix)),
        "channel_feature_condition": float(channel_singular[0]/channel_singular[-1]),
        "alpha": alpha.v, "gamma": gamma.v, "model_source_sha256": MODEL_SHA256,
        "sensitivity_scope": "Explicit local forward derivative with respect to event labels; known inputs held exact. Not a finite-noise or all-roundoff certificate.",
        "validation_scope": "Candidate from a two-step prefix; complete train and heldout forward replay remains required and separately charged."})
