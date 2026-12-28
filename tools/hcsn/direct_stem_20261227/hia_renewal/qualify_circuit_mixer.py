"""Predeclared finite four-cell experiment, with retained native returns and failures."""
import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import platform
import sys
import time
from unittest.mock import patch

from research.cell_federation.circuit_admission.affine_admission import admit_affine_edit
from . import circuit_mixer
from .circuit_mixer import (
    Q, INITIAL_STATE, LOCAL_GAIN, CircuitEditSession, circuit_version, edit_peer, identity_peers,
)
from .native_renewal import (
    MODEL_SHA, NativeRenewal, NativeReturnPrefix, durable_json, exact_integer_step,
    exception_record, prepare, require, require_unoptimized, rk4,
)
from .qualify_edit_admission import EventLog, IntegerReference, plain

PROTOCOL_SHA = "d7b6842ac5332c887ae3f0c57116031fdecb8f7fb65c61355ff3365583a910a6"


def frozen_plan():
    weights, result = identity_peers(), []
    for k in range(256):
        cell = k % 4
        weights = edit_peer(weights, cell, (cell+1+(k//64) % 3) % 4)
        result.append(dict(index=k, peers=weights,
                           state_ages=tuple(min(k, (k+r) % 3) for r in range(8)),
                           parameter_age=min(k, (2*k+1) % 3)))
    return result


def fixed_point(version):
    """Exact elimination of (I-B)y=c, followed by physical-coordinate translation."""
    b, c = version.affine.matrix, version.affine.bias
    rows = [[F(i == j)-b[i][j] for j in range(8)]+[c[i]] for i in range(8)]
    for col in range(8):
        pivot = next(i for i in range(col, 8) if rows[i][col])
        rows[col], rows[pivot] = rows[pivot], rows[col]
        divisor = rows[col][col]
        rows[col] = [v/divisor for v in rows[col]]
        for i in range(8):
            if i != col:
                factor = rows[i][col]
                rows[i] = [rows[i][j]-factor*rows[col][j] for j in range(9)]
    center = tuple(row[-1] for row in rows)
    require(all(center[i] == c[i]+sum((b[i][j]*center[j] for j in range(8)), F(0))
                for i in range(8)), "fixed-point exact residual")
    physical = tuple(v+F(1, 2) for v in center)
    require(all(0 <= v <= 1 for v in physical), "fixed-point physical domain")
    return physical


def fault_checks(log):
    """Explicit reference-only faults; retain observed returns before owner checks."""
    class FaultReference:
        def __init__(self, mode):
            self.mode, self.attempts = mode, 0

        def step(self, state, coefficients, *, location):
            self.attempts += 1
            log.append("reference_fault_request", dict(mode=self.mode, state=state,
                                                       coefficients=coefficients, location=location))
            if self.mode == "exception":
                error = RuntimeError("injected_reference_failure")
                log.append("reference_fault_exception", exception_record(error))
                raise error
            result = exact_integer_step(state, coefficients)
            if self.mode == "domain":
                result = (Q+1, result[1])
            elif self.mode == "rounding":
                result = (result[0]+2, result[1])
            elif self.mode == "half_down":
                db, g, rb, _, _ = coefficients
                numerator = db*state[0]+g*state[1]+rb*Q
                require(numerator % Q == Q//2, "registered exact-half fixture")
                result = (numerator//Q, result[1])
            log.append("reference_fault_return", dict(mode=self.mode, result=result))
            return result

    expected_errors = dict(exception="injected_reference_failure", domain="backend_state_domain",
                           rounding="backend_rounding_error_budget", half_down="backend_rounding_rule",
                           mixer_half_down="mixer_rounding_rule")
    for mode, message in expected_errors.items():
        backend = FaultReference(mode)
        db = circuit_version(identity_peers()).cells[0].coefficients[0]
        initial = (Q//(2*(db & -db)), 0)+INITIAL_STATE[2:]
        weights = edit_peer(identity_peers(), 3, 0)
        if mode == "mixer_half_down":
            initial, weights = (0, 0, 2048, 0, 0, 0, 0, 0), edit_peer(identity_peers(), 0, 1)
        owner = CircuitEditSession(backend, initial)
        verdict = owner.stage(weights, expected=owner.snapshot())
        require(verdict.accepted, "fault fixture admission")
        before = owner.snapshot()
        log.append("reference_fault_owner_before", dict(mode=mode, snapshot=before))
        observed = None
        try:
            if mode == "mixer_half_down":
                with patch.object(circuit_mixer, "mix_q24",
                                  side_effect=lambda w, x: sum(a*b for a, b in zip(w, x))//Q):
                    owner.advance(state_ages=(0,)*8, parameter_age=0, expected=before)
            else:
                owner.advance(state_ages=(0,)*8, parameter_age=0, expected=before)
        except (RuntimeError, ArithmeticError) as error:
            observed = exception_record(error)
        after = owner.snapshot()
        log.append("reference_fault_owner_after", dict(mode=mode, snapshot=after, exception=observed,
                                                      backend_step_attempts=backend.attempts))
        require(observed is not None and observed["message"] == message, "fault refusal reason")
        require(after.poisoned and (after.transition, after.active, after.staged, after.state) ==
                (before.transition, before.active, before.staged, before.state), "fault publication")
        retry = None
        try:
            owner.advance(state_ages=(0,)*8, parameter_age=0, expected=after)
        except RuntimeError as error:
            retry = exception_record(error)
        log.append("reference_fault_retry", dict(mode=mode, exception=retry,
                                                snapshot=owner.snapshot(), attempts=backend.attempts))
        require(retry is not None and retry["message"] == "circuit_poisoned"
                and owner.snapshot() == after and backend.attempts == int(mode != "mixer_half_down"),
                "fault retry was not refused")
    return len(expected_errors)


def execute(owner, backend, log, plan):
    initial, contract = owner.snapshot(), owner.contract
    states, versions, errors = [INITIAL_STATE], [], []
    real_states = [tuple(x/Q for x in INITIAL_STATE)]
    coefficients = [prepare(*cell.parameters) for cell in initial.active.cells]
    log.append("actual_local_profiles", dict(cells=initial.active.cells, binary_float64=coefficients))
    for coeff in coefficients:
        db, g, rb, da, ra = (F.from_float(coeff[key]) for key in ("db", "g", "rb", "da", "ra"))
        require(min(db, g, rb, da, ra) >= 0 and db+g+rb <= 1 and da+ra <= 1,
                "binary Float64 physical domain")
        require(db <= LOCAL_GAIN[0][0] and g <= LOCAL_GAIN[0][1] and da <= LOCAL_GAIN[1][1],
                "binary Float64 common local gain")
    accepted = rejected = refusals = 0
    counts, witnesses = [0]*4, [0]*4
    max_drift = max_mixing = max_native = max_physical = F(0)
    real_error = ode_error = 0.

    def proposal(weights, expected_accept):
        nonlocal accepted, rejected, max_drift
        before = owner.snapshot()
        log.append("proposal_request", dict(before=before, peers=weights))
        verdict = owner.stage(weights, expected=before)
        after = owner.snapshot()
        log.append("proposal_result", dict(after=after, verdict=verdict))
        require(verdict.accepted == expected_accept, "unexpected circuit admission")
        require((before.active, before.state, before.transition) ==
                (after.active, after.state, after.transition), "staging published state or generation")
        if verdict.accepted:
            accepted += 1
            max_drift = max(max_drift, verdict.nu_pair)
        else:
            rejected += 1
            require(after == before, "refusal changed active or pending circuit")
        return verdict

    def refuse(name, invoke):
        nonlocal refusals
        before, calls, observed = owner.snapshot(), backend.calls, None
        log.append("guard_request", dict(name=name, before=before))
        try:
            invoke()
        except ValueError as error:
            observed = exception_record(error)
        log.append("guard_result", dict(name=name, exception=observed, after=owner.snapshot(),
                                       scalar_calls_before=calls, scalar_calls_after=backend.calls))
        require(observed is not None and owner.snapshot() == before and calls == backend.calls,
                "guard changed circuit or called backend")
        refusals += 1

    for item in plan:
        k = item["index"]
        verdict = proposal(item["peers"], True)
        if k == 0:
            first = owner.snapshot().staged
            both = edit_peer(first.peers, 0, 2)
            second = circuit_version(both, parent=first)
            pair = admit_affine_edit(contract, first.affine, second.affine)
            log.append("hypothetical_two_peer_pair", pair)
            require(pair.accepted, "registered sequential pair must pass")
            aggregate = proposal(both, False)
            require(aggregate.rejection_codes == ("drift_budget_exceeded",),
                    "registered aggregate refusal reason")
            bad_rows = [
                ((Q-1, 0, 0, 0),)+identity_peers()[1:],
                ((Q-1, True, 0, 0),)+identity_peers()[1:],
                ((Q-Q//20-1, Q//20+1, 0, 0),)+identity_peers()[1:],
            ]
            for name, rows in zip(("row_sum", "boolean_word", "peer_cap"), bad_rows):
                refuse(name, lambda rows=rows: owner.stage(rows, expected=owner.snapshot()))
        if k == 6:
            refuse("stale_snapshot", lambda: owner.stage(identity_peers(), expected=initial))
            refuse("state_age", lambda: owner.advance(state_ages=(3,)+(0,)*7, parameter_age=0,
                                                      expected=owner.snapshot()))
            refuse("parameter_age", lambda: owner.advance(state_ages=(0,)*8, parameter_age=3,
                                                          expected=owner.snapshot()))
        before = owner.snapshot()
        log.append("transition_request", dict(before=before, state_ages=item["state_ages"],
                                             parameter_age=item["parameter_age"]))
        step = owner.advance(state_ages=tuple(item["state_ages"]),
                             parameter_age=item["parameter_age"], expected=before)
        log.append("transition", step)  # Actual results precede scientific comparisons.
        cell = step.cell
        versions.append(step.logical)
        require(cell == k % 4 and step.executed == versions[k-item["parameter_age"]],
                "actual fairness or map-age mismatch")
        require(step.read_state == tuple(states[k-item["state_ages"][r]][r] for r in range(8)),
                "actual old-state clock mismatch")
        weights = step.executed.peers[cell]
        mixed = tuple((sum(weights[j]*step.read_state[2*j+r] for j in range(4))+Q//2)//Q
                      for r in range(2))
        native_coeff = step.executed.cells[cell].coefficients
        expected = exact_integer_step(mixed, native_coeff)
        require(step.mixed_state == mixed and step.next_state[2*cell:2*cell+2] == expected,
                "native result differs from independent mixed integer recurrence")
        require(all(step.next_state[r] == step.prestate[r] for r in range(8) if r//2 != cell),
                "held coordinates changed")
        counterfactual = exact_integer_step(step.read_state[2*cell:2*cell+2], native_coeff)
        witnesses[cell] += counterfactual != expected
        counts[cell] += 1
        p = fixed_point(step.logical)
        error = max(abs(F(step.prestate[r], Q)-p[r]) for r in range(8))
        errors.append(error)
        states.append(step.next_state)
        max_mixing = max(max_mixing, *(abs(e) for e in step.mixing_errors))
        max_native = max(max_native, *(abs(e) for e in step.native_rounding_errors))
        max_physical = max(max_physical, *(abs(e) for e in step.physical_errors))
        real_mixed = tuple(sum(weights[j]/Q*real_states[step.state_indices[2*j+r]][2*j+r]
                               for j in range(4)) for r in range(2))
        coeff = coefficients[cell]
        b, a = real_mixed
        local_real = (coeff["db"]*b+coeff["g"]*a+coeff["rb"], coeff["da"]*a+coeff["ra"])
        ode = rk4(real_mixed, coeff)
        real = real_states[-1][:2*cell]+local_real+real_states[-1][2*cell+2:]
        real_states.append(real)
        real_error = max(real_error, *(abs(step.next_state[r]/Q-real[r]) for r in range(8)))
        ode_error = max(ode_error, *(abs(ode[r]-local_real[r]) for r in range(2)))
        log.append("comparison", dict(index=k, fixed_point=p, prestate_tracking_error=error,
                                     self_only_counterfactual=counterfactual, coupled_result=expected,
                                     float64_state=real, local_rk4_state=ode))
        require(all(0 <= v <= 1 for v in real), "Float64 recurrence physical domain")
    alpha, nu = verdict.alpha, verdict.nu_max
    require(alpha == F(69, 80) and nu == F(2643267, 13421772800), "registered contract constants")
    length = contract.H+contract.D
    forcing = (contract.H+alpha*contract.D)*nu/(1-alpha)+contract.epsilon+contract.P*nu
    for t in range(length, len(errors)):
        require(errors[t] <= alpha*max(errors[t-length:t])+forcing, "delayed circuit recurrence")
    excess = [max(F(0), *(x-contract.error_budget for x in errors[t-length+1:t+1]))
              for t in range(length-1, len(errors))]
    for t in range(len(excess)-length):
        require(excess[t+length] <= alpha*excess[t], "circuit window-excess contraction")
    float_bound = (4/Q+32*2.**-53)/(1-float(alpha))
    require(real_error <= float_bound and ode_error <= 2e-9, "independent numeric comparison")
    require(counts == [64]*4 and all(witnesses), "missing real cross-cell influence or fairness")
    return dict(transitions=len(plan), accepted_proposals=accepted, rejected_proposals=rejected,
                expected_guard_refusals=refusals, cell_updates=counts, peer_influence_witnesses=witnesses,
                final_peer_matrix=owner.snapshot().active.peers,
                alpha=alpha, nu_max=nu, maximum_admitted_drift=max_drift,
                maximum_mixer_error=max_mixing, maximum_native_error=max_native,
                maximum_full_map_physical_error=max_physical, epsilon=contract.epsilon,
                maximum_prestate_tracking_error=max(errors), tail_128_maximum_tracking_error=max(errors[-128:]),
                delayed_recurrence_checks=len(errors)-length, window_excess_checks=len(excess)-length,
                exact_integer_word_error=0, binary_float64_maximum_error=real_error,
                binary_float64_comparison_bound=float_bound, local_rk4_maximum_error=ode_error,
                local_rk4_comparisons=len(plan), reference_only_fault_cases=fault_checks(log))


def qualify(output, backend_kind):
    require_unoptimized()
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    started, cpu_started = time.perf_counter_ns(), time.process_time_ns()
    prefix = log = backend = owner = None
    sources = {}
    try:
        directory = Path(__file__).resolve().parent
        repo = directory.parents[3]
        protocol_path = repo/"research/cell_federation/hcsn_circuit/PROTOCOL.json"
        paths = [directory/name for name in ("qualify_circuit_mixer.py", "circuit_mixer.py",
                 "edit_admission.py", "qualify_edit_admission.py", "native_renewal.py", "profile.json",
                 "renewal.core.json", "renewal.so.base64")]
        paths += [directory.parent/"upstream/model.py", protocol_path,
                  repo/"research/cell_federation/circuit_admission/affine_admission.py"]
        for path in paths:
            sources[str(path.relative_to(repo))] = hashlib.sha256(path.read_bytes()).hexdigest()
        require(sources[str(protocol_path.relative_to(repo))] == PROTOCOL_SHA, "protocol changed")
        require(sources[str((directory.parent/"upstream/model.py").relative_to(repo))] == MODEL_SHA,
                "pinned upstream changed")
        plan = frozen_plan()
        durable_json(output/"PREDECLARED.json", plain(dict(
            schema="hepta.hcsn.four-cell-retained-plan.v1", backend=backend_kind, sources=sources,
            protocol=json.loads(protocol_path.read_text()), steps=plan,
            algorithm_changes_after_results=False, external_costs_complete=False, model_tokens=None,
            numeric_diagnostics=dict(binary_float64_bound="(4/Q+32*2^-53)/(1-alpha)",
                                     local_rk4_absolute_bound="2e-9", clipping=False))))
        log = EventLog(output)
        if backend_kind == "native":
            prefix = NativeReturnPrefix(output)
            backend = NativeRenewal(directory, prefix)
        elif backend_kind == "integer":
            backend = IntegerReference()
        else:
            raise ValueError("explicit native or integer backend required")
        owner = CircuitEditSession(backend)
        result = execute(owner, backend, log, plan)
        require(sources == {str(p.relative_to(repo)): hashlib.sha256(p.read_bytes()).hexdigest()
                            for p in paths}, "source changed during execution")
        log.append("scientific_checks_completed", result)
        retained = prefix.finish("scientific_checks_completed") if prefix else None
        events = log.finish()
        result.update(schema="hepta.hcsn.four-cell-qualification.v1", passed=True, backend=backend_kind,
                      scalar_calls=backend.calls, events=events, native_return_retention=retained,
                      sources=sources, contract=owner.contract, python=sys.version, platform=platform.platform(),
                      measured_wall_ns_through_journal_readback=time.perf_counter_ns()-started,
                      measured_process_cpu_ns_through_journal_readback=time.process_time_ns()-cpu_started,
                      model_tokens=None, external_costs_complete=False, peer_mixer_backend="host Python",
                      existing_native_artifact_reused=backend_kind == "native", new_native_codegen=False,
                      runtime_slot_changed=False, dense_weights_edited=False, full_stem_executed=False,
                      automatic_topology_formation=False, production_reward_authorized=False)
        durable_json(output/"QUALIFICATION.json", plain(result))
        return plain(result)
    except BaseException as error:
        failure = dict(schema="hepta.hcsn.four-cell-failure.v1", passed=False, backend=backend_kind,
                       exception=exception_record(error), sources=sources, protocol_expected_sha256=PROTOCOL_SHA,
                       owner_snapshot=None if owner is None else owner.snapshot(),
                       completed_pair_scalar_calls=None if backend is None else backend.calls,
                       wall_ns=time.perf_counter_ns()-started, cpu_ns=time.process_time_ns()-cpu_started,
                       model_tokens=None, external_costs_complete=False, retention_errors=[])
        if prefix is not None:
            try:
                if not prefix.closed and not prefix.poisoned:
                    prefix.finish("failed")
                prefix.release()
            except BaseException as storage_error:
                failure["retention_errors"].append(exception_record(storage_error))
            failure["native_return_retention"] = prefix.snapshot()
        if log is not None:
            try:
                if not log.failed:
                    log.append("failed", failure)
                    failure["events"] = log.finish()
                else:
                    log.handle.close()
            except BaseException as storage_error:
                failure["retention_errors"].append(exception_record(storage_error))
            failure["event_prefix"] = log.snapshot()
        try:
            durable_json(output/"FAILURE.json", plain(failure))
        except BaseException as storage_error:
            print("failure retention error: "+repr(storage_error), file=sys.stderr)
        print(json.dumps(plain(failure), sort_keys=True), file=sys.stderr)
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    parser.add_argument("--backend", required=True, choices=("native", "integer"))
    args = parser.parse_args()
    print(json.dumps(qualify(args.output, args.backend), sort_keys=True, indent=2))
