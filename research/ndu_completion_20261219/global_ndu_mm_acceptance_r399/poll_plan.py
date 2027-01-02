"""Freeze the exact finite menu and its explicit integration declarations."""
from fractions import Fraction as F
from hashlib import sha256
import re

from cell_global_mm_adapter import Parameters
from cell_terminal_law import (FrozenLaw, admit_contract, admit_law, document,
                               identity, require)
from joint_moment_state import Work
from poll_protocol import (ACCURACY_ROLES, BASE_ROLES, MAX_COORDINATES,
                           Accuracy, Admission, PollBlocked, PollRequest, ProofSource)


def bounded_source(raw, name):
    require(type(raw) is bytes and 0 < len(raw) <= 65536,
            "complete bounded source required: " + name)
    return sha256(raw).hexdigest()


def source_set(sources, roles, journal):
    require(type(sources) is tuple and len(sources) == len(roles),
            "complete ordered proof-source roles required")
    pins = {}
    for expected, source in zip(roles, sources):
        require(type(source) is ProofSource and source.role == expected,
                "ordered proof-source role mismatch")
        pins[source.role] = document(journal, source.role, source.content)
    return pins


def check_admission(value, stage, subject):
    require(type(value) is Admission and value.stage == stage and value.subject == subject,
            "trusted boundary returned a mismatched admission")
    bounded_source(value.receipt, "verified " + stage + " receipt")
    return value


def prepare(request, accuracy, journal):
    with Work(journal, "finite_coordinate_poll_freeze") as work:
        require(type(request) is PollRequest, "exact PollRequest required")
        require(type(request.label) is str and
                re.fullmatch("[A-Za-z0-9_.:-]{1,128}", request.label) is not None,
                "bounded unique poll label required")
        require(type(request.coordinates) is tuple and
                1 <= len(request.coordinates) <= MAX_COORDINATES,
                "finite coordinate dimension bound")
        for value in (*request.coordinates, request.alpha, request.tau, request.sigma,
                      request.alpha_min, request.tolerance):
            work.number(value)
        require(0 < request.alpha_min <= request.alpha and request.tau > 0 and
                0 < request.sigma < 1 and request.tolerance >= 0,
                "positive finite forcing and step domain")
        require(request.search_cost_scope == "fixed_policy_value_search_costs_separate",
                "search-process net value is not the fixed-objective theorem")
        require(type(request.baseline) is FrozenLaw and type(request.parameters) is Parameters,
                "unchanged law and parameter types required")
        journal.update(documents={}, document_bytes=0, laws={}, current_atom=None)
        common = admit_contract(work, journal, "baseline", request.baseline.contract)
        old = admit_law(work, journal, "baseline", request.baseline)
        common["input_law"] = identity((common["input_law"], old["input_axis"]))
        p = request.parameters
        require(type(p.baseline_root) is tuple and len(p.baseline_root) == 2,
                "frozen original baseline root required")
        for value in (p.beta, p.delta, p.eta, p.scale, p.threshold, *p.baseline_root):
            work.number(value)
        alpha2 = work.op("mul", request.alpha, request.alpha)
        forcing = work.op("mul", request.tau, alpha2)
        require(p.threshold == forcing, "adapter threshold must equal tau alpha squared")
        base_docs = {"documents": {}, "document_bytes": 0}
        base_sources = source_set(request.sources, BASE_ROLES, base_docs)
        journal["base_sources"] = base_docs
        proof = None
        if accuracy is not None:
            require(type(accuracy) is Accuracy, "explicit Accuracy or absent required")
            constants = (accuracy.old_gap_coefficient, accuracy.new_gap_coefficient,
                         accuracy.interval_coefficient, accuracy.gradient_lipschitz)
            for value in constants:
                work.number(value)
                require(value >= 0, "nonnegative accuracy constants required")
            proof_docs = {"documents": {}, "document_bytes": 0}
            sources = source_set(accuracy.sources, ACCURACY_ROLES, proof_docs)
            journal["accuracy_sources"] = proof_docs
            proof = {"a": constants[0], "B": constants[1], "e": constants[2],
                     "L_grad": constants[3], "sources": sources}
        preimage = {
            "schema": "hepta.coordinate-poll.freeze.v1", "label": request.label,
            "checkpoint": bounded_source(request.checkpoint, "old checkpoint"),
            "axes": bounded_source(request.axes, "fixed orthonormal coordinate mapping"),
            "coordinates": request.coordinates, "common": common,
            "baseline": {"policy": old["policy"], "execution_law": old["execution_law"]},
            "baseline_evaluation_error": dict(journal["laws"]["baseline"]["evaluation_error"]),
            "objective_family": request.baseline.contract.family.value,
            "cost_mode": request.baseline.contract.cost_mode.value,
            "payoff_box": request.baseline.contract.payoff_box,
            "parameters": {"beta": p.beta, "delta": p.delta, "eta": p.eta,
                           "scale": p.scale, "baseline_root": p.baseline_root,
                           "threshold": p.threshold},
            "alpha": request.alpha, "tau": request.tau, "sigma": request.sigma,
            "alpha_min": request.alpha_min, "tolerance": request.tolerance,
            "search_cost_scope": request.search_cost_scope,
            "base_sources": base_sources, "accuracy": proof,
        }
        binding = identity(preimage)
        menu = []
        for axis in range(len(request.coordinates)):
            for sign in (1, -1):
                target = list(request.coordinates)
                target[axis] = work.op("add", target[axis],
                                       work.op("mul", F(sign), request.alpha))
                item = {"index": len(menu), "axis": axis, "sign": sign,
                        "coordinates": tuple(target)}
                item["identity"] = identity((binding, item))
                menu.append(item)
        journal["freeze_preimage"] = preimage
        journal["menu"] = menu
        return work.finish({"identity": binding, "preimage": preimage, "menu": tuple(menu),
                            "alpha_squared": alpha2, "forcing": forcing,
                            "required_direction_count": len(menu)})


def failure_plan(request, accuracy, prepared, journal):
    with Work(journal, "completed_coordinate_poll_bound") as work:
        if accuracy is None:
            raise PollBlocked("INCOMPLETE", "no second-order accuracy sources")
        kappa = work.total((accuracy.old_gap_coefficient, accuracy.new_gap_coefficient,
                           accuracy.interval_coefficient))
        coefficient = work.op("add", work.op("add", request.tau, kappa),
                              work.op("div", accuracy.gradient_lipschitz, F(2)))
        # 1/r <= 1/sqrt(r); this is a conservative bound in the declared subspace.
        bound = work.op("mul", F(len(request.coordinates)),
                        work.op("mul", coefficient, request.alpha))
        following = work.op("mul", request.sigma, request.alpha)
        return work.finish({
            "point": prepared["preimage"]["checkpoint"], "poll": prepared["identity"],
            "projected_gradient_bound": bound, "cosine_measure_lower": F(1, len(request.coordinates)),
            "scope": "only_the_declared_orthonormal_coordinate_subspace",
            "conditional_on_verified_sources": True,
            "requested_tolerance_met": bound <= request.tolerance,
            "alpha_next": following if following >= request.alpha_min else None,
            "continuation": "SHRINK" if following >= request.alpha_min else "NUMERIC_LIMIT",
            "whole_model_stationarity": False, "asymptotic_claim": False,
            "search_process_net_gain_claimed": False,
        })
