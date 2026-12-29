"""Five columns over one real Joint R1 forward; no regenerated candidate."""
import math
import numpy as np
import gain_contract as old_contract
import gain_primitive as old_gain
import h2_raw
import learned_mass_readout as readout
from natural400_common import owned, stable_tanh_derivative
from multi_contract import COLUMNS, MODES, SHAPES, boundary_seed, call, keep, failure


def reverse_budget():
    one = old_contract.reverse_work()
    return {k: 5 * v for k, v in one.items()}


def _column(live, tape, seed, retain, label):
    """Product state R/O: unselected coordinates have two identity carries."""
    owner, parent = live["owner"], live["parent"]
    raw_previous = [np.array(a, copy=True) for a in seed["raw"]]
    out_previous = [np.array(a, copy=True) for a in seed["output"]]
    features = np.zeros((1, 16), dtype="<f8")
    locals_ = []
    gain_bar = np.zeros(4, dtype="<f8")
    duration_terms = []
    for m, flow in enumerate(tape["flows"]):
        candidate_bar = np.zeros(SHAPES[m], dtype="<f8")
        terms = []
        activation = None if m == 0 else stable_tanh_derivative(tape["output"]["raws"][m])
        for k, index in enumerate(flow["indices"]):
            fresh = seed["output"][m][index]
            if m:
                fresh *= activation[index]
            merged = float(seed["raw"][m][index]) + float(fresh)
            candidate_bar[index] = flow["alpha"] * merged
            raw_previous[m][index] = (1.0 - flow["alpha"]) * merged
            out_previous[m][index] = 0.0
            terms.append(float(flow["delta"][k]) * merged)
        dot = math.fsum(terms)
        gain_bar[m] = tape["duration"] * flow["decay"] * dot
        duration_terms.append(float(tape["gains"][m]) * flow["decay"] * dot)
        keep(retain, label + ".split.%d" % m, {
            "forward_identity": tape["identity"], "candidate_raw_bar": owned(candidate_bar),
            "parent_raw_bar": owned(raw_previous[m]), "parent_output_bar": owned(out_previous[m]),
            "dot_terms": tuple(terms), "gain_bar": float(gain_bar[m]),
            "duration_term": duration_terms[-1]})
        def reverse_candidate(base, packet, source, candidate, bar):
            return h2_raw.candidate_raw_pullback(base, packet, source, candidate, bar, retain=retain)
        result = call(retain, label + ".candidate.%d" % m,
            reverse_candidate, live["base"], live["packet"],
            parent["composed"], live["candidates"][m], owned(candidate_bar))
        locals_.append(result)
        features += result["features"]
    rp = call(retain, label + ".once_readout", readout.pullback,
              parent["composed"].readout_tape, owned(features))
    parameters = {
        "text_weight": owned(sum((v["text_weight"] for v in locals_),
                                np.zeros_like(owner.text_owner.weight))),
        "text_bias": owned(sum((v["text_bias"] for v in locals_),
                              np.zeros_like(owner.text_owner.bias))),
        "numeric_weights": tuple(owned(sum((v["numeric_weights"][m] for v in locals_),
                                     np.zeros_like(owner.weights[m]))) for m in range(3)),
        "numeric_biases": tuple(owned(sum((v["numeric_biases"][m] for v in locals_),
                                    np.zeros_like(owner.biases[m]))) for m in range(3))}
    return {
        "forward_identity": tape["identity"], "definition_identity": seed["definition_identity"],
        "parameters": parameters, "gain": owned(gain_bar), "duration": math.fsum(duration_terms),
        "parent_raw": tuple(owned(x) for x in raw_previous),
        "parent_output": tuple(owned(x) for x in out_previous),
        "parent_physical": {k: owned(seed["state"][k] + rp["state"][k]) for k in MODES},
        "feature_bar": owned(features), "fixed_readout_parameter_diagnostic": rp["weights"],
        "fixed_head_parameters_trained": False, "encoder_parameter_gradient": None,
        "actor_or_C0_seed_builder_in_this_port": False,
        "candidate_reverse_calls": 4, "readout_reverse_calls": 1,
        "raw_and_output_are_distinct_inputs": True,
        "selected_text_constraint": "R=O; admissible dot sums both parent bars",
        "scope": "positive-gain real-expression VJP evaluated in F64"}


class JointFiveColumns:
    """Move, do not copy or reopen, one actual producer context into one batch."""
    def __init__(self, primitive, tape, *, retain):
        if type(primitive) is not old_gain.JointStepPrimitive or not callable(retain):
            raise TypeError("Exact inherited producer and complete retention")
        live = primitive.context
        if live is None or live["identity"] != tape["identity"]:
            raise ValueError("One unused actual producer context")
        primitive.validate(tape, live["owner"], live["parent"])
        if np.any(tape["gains"] <= 0.0):
            raise ValueError("This differentiable profile excludes gain-zero identity branches")
        # Reject before taking ownership if the originally supplied work budget cannot pay five PBs.
        remaining = old_contract.reserve(tape["remaining_after"], reverse_budget())
        self.used = False
        self.primitive, self.tape, self.retain = primitive, tape, retain
        self.live = dict(live, base=primitive.base, packet=primitive.packet)
        self.remaining = remaining
        primitive.context = None
        self.admission = keep(retain, "multi_gain.ownership_transfer", {
            "forward_identity": tape["identity"],
            "original_forward_receipt": primitive.last_forward_receipt,
            "columns": COLUMNS, "charge": reverse_budget(), "remaining_after": remaining,
            "original_context_detached": True, "new_candidate_calls": 0})

    def pullback(self, seeds):
        if self.used:
            raise RuntimeError("One batch, including any failed prefix; never reopen old tape")
        self.used = True
        complete = []
        try:
            if type(seeds) is not dict or tuple(seeds) != COLUMNS:
                raise ValueError("Fixed ordered J,H_T,H_I,H_A,H_V columns")
            admitted = {name: boundary_seed(seeds[name], self.tape["identity"]) for name in COLUMNS}
            keep(self.retain, "multi_gain.complete_seed_matrix", admitted)
            for name in COLUMNS:
                self.primitive.validate(self.tape, self.live["owner"], self.live["parent"])
                result = _column(self.live, self.tape, admitted[name], self.retain,
                                 "multi_gain." + name)
                receipt = keep(self.retain, "multi_gain." + name + ".complete_return", result)
                complete.append({"name": name, "returned": result, "receipt": receipt})
            result = {"schema": "ndu.joint-gain-five-columns.v1",
                "forward_identity": self.tape["identity"], "columns": tuple(complete),
                "remaining_after": self.remaining, "new_candidate_forwards": 0,
                "candidate_vjp": 20, "readout_vjp": 5,
                "same_primal_not_five_new_models": True,
                "utility_or_hard_quality_closure_supplied_by_caller": True}
            keep(self.retain, "multi_gain.complete_batch_return", result)
            return result
        except BaseException as exc:
            failure(self.retain, "multi_gain.failure", exc, {
                "forward_identity": self.tape["identity"],
                "completed_columns": tuple((v["name"], v["receipt"]) for v in complete),
                "no_retry": True})
            raise
        finally:
            self.live = None
