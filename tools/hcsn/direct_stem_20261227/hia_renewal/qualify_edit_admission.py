"""Retained continuous editing experiment for the real HCSN affine operator.

No fallback. --backend native uses the existing pinned HIA ELF through the
a09 native-return journal; --backend integer is explicitly a reference run.
This changes preactivations at a frozen operator boundary, not dense weights.
"""
import argparse
from dataclasses import asdict, is_dataclass
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import platform
import sys
import time
import traceback

from research.cell_federation.circuit_admission.affine_admission import admit_affine_edit
from .edit_admission import RenewalEditSession, prepared_version
from .native_renewal import (
    Q, MODEL_SHA, NativeRenewal, NativeReturnPrefix, durable_json, exact_integer_step,
    exception_record, prepare, require, require_unoptimized, rk4,
)


def plain(value):
    def default(item):
        if type(item) is Fraction:
            return str(item.numerator)+"/"+str(item.denominator)
        if is_dataclass(item):
            return asdict(item)
        raise TypeError(type(item).__name__)
    return json.loads(json.dumps(value, default=default, sort_keys=True, allow_nan=False))


class EventLog:
    """Bounded, flushed experiment prefix; retain each observation before checks."""
    def __init__(self, directory):
        self.path = directory/"EVENTS.jsonl"
        self.handle = self.path.open("xb")
        self.records = self.bytes = 0
        self.failed = False
        self.digest = hashlib.sha256()

    def append(self, kind, data):
        require(not self.failed, "experiment journal is failed")
        line = (json.dumps(plain(dict(sequence=self.records, kind=kind, data=data)),
                           sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()
        require(len(line) <= 65536 and self.bytes+len(line) <= 16*1024*1024
                and self.records < 4096, "experiment journal capacity")
        try:
            require(self.handle.write(line) == len(line), "short experiment journal write")
            self.handle.flush()
            os.fsync(self.handle.fileno())
        except BaseException:
            self.failed = True
            raise
        self.digest.update(line)
        self.bytes += len(line)
        self.records += 1

    def snapshot(self):
        return dict(path=self.path.name, durable_records=self.records, durable_bytes=self.bytes,
                    durable_prefix_sha256=self.digest.hexdigest(), failed=self.failed)

    def finish(self):
        self.handle.close()
        require(not self.failed, "failed experiment prefix is not complete")
        require(self.path.stat().st_size == self.bytes, "experiment readback size")
        require(hashlib.sha256(self.path.read_bytes()).hexdigest() == self.digest.hexdigest(),
                "experiment readback digest")
        return dict(path=self.path.name, records=self.records, bytes=self.bytes,
                    sha256=self.digest.hexdigest())


class IntegerReference:
    def __init__(self):
        self.calls = 0

    def step(self, state, coefficients, *, location):
        self.calls += 2
        return exact_integer_step(state, coefficients)


def frozen_plan():
    ticks, direction = 2, 1
    steps = []
    for k in range(256):
        if k:
            if ticks == 40:
                direction = -1
            elif ticks == -40:
                direction = 1
            ticks += direction
        steps.append(dict(index=k, drive=ticks/200, time_pre=0.,
                          state_ages=(min(k, k % 3), min(k, (k+1) % 3)),
                          parameter_age=min(k, (2*k+1) % 3)))
    return steps


def fixed_point(version):
    db, g, rb, da, ra = version.coefficients
    ready = Fraction(ra, Q-da)
    boundary = (g*ready+rb)/(Q-db)
    return boundary, ready


def execute(owner, backend, log, plan):
    contract = owner.contract
    accepted = rejected = 0
    errors, real_states = [], [(3/8, 5/8)]
    real_error = ode_error = 0.
    maximum_rounding = Fraction(0)
    maximum_drift = Fraction(0)
    initial = owner.snapshot()

    def proposal(drive, time_pre, expected_accept):
        nonlocal accepted, rejected, maximum_drift
        before = owner.snapshot()
        started = time.perf_counter_ns()
        verdict = owner.stage(drive, time_pre, expected=before)
        after = owner.snapshot()
        log.append("proposal", dict(drive=drive, time_pre=time_pre, before=before,
                                   after=after, verdict=verdict,
                                   elapsed_ns=time.perf_counter_ns()-started))
        require(verdict.accepted == expected_accept, "unexpected admission result")
        require(after.active == before.active and after.transition == before.transition,
                "staging exposed a generation before a transition")
        if verdict.accepted:
            accepted += 1
            maximum_drift = max(maximum_drift, verdict.nu_pair)
        else:
            rejected += 1
            require(after == before, "rejected edit changed active or staged generation")
        return verdict

    for item in plan:
        k = item["index"]
        verdict = proposal(item["drive"], item["time_pre"], True)
        if k == 0:
            staged = owner.snapshot().staged
            sequential = prepared_version(contract, .02, 0., parent=staged)
            pair = admit_affine_edit(contract, staged.affine, sequential.affine)
            log.append("hypothetical_sequential_pair", pair)
            require(pair.accepted, "physical pairwise counterexample precondition")
            aggregate = proposal(.02, 0., False)
            require(aggregate.rejection_codes == ("drift_budget_exceeded",),
                    "aggregate rejection reason")
            gain = proposal(-5., 0., False)
            require("candidate_gain_exceeds_common_upper" in gain.rejection_codes,
                    "actual physical gain rejection reason")
        if k == 6:
            for name, invoke in (
                ("stale_snapshot", lambda: owner.stage(.01, 0., expected=initial)),
                ("state_age", lambda: owner.advance(state_ages=(3, 0), parameter_age=0,
                                                    expected=owner.snapshot())),
                ("parameter_age", lambda: owner.advance(state_ages=(0, 0), parameter_age=3,
                                                        expected=owner.snapshot())),
            ):
                before, calls = owner.snapshot(), backend.calls
                observed = None
                try:
                    invoke()
                except ValueError as error:
                    observed = exception_record(error)
                log.append("expected_runtime_rejection",
                           dict(name=name, before=before, after=owner.snapshot(),
                                exception=observed, calls_before=calls, calls_after=backend.calls))
                require(observed is not None and owner.snapshot() == before
                        and backend.calls == calls, "runtime guard changed owner or invoked backend")
        before_step = owner.snapshot()
        log.append("transition_request", dict(snapshot=before_step, state_ages=item["state_ages"],
                                             parameter_age=item["parameter_age"]))
        started = time.perf_counter_ns()
        step = owner.advance(state_ages=tuple(item["state_ages"]),
                             parameter_age=item["parameter_age"], expected=before_step)
        log.append("transition", dict(step=step, elapsed_ns=time.perf_counter_ns()-started))
        require(step.next_state == exact_integer_step(step.read_state, step.executed.coefficients),
                "actual backend differs from independent integer recurrence")
        p = fixed_point(step.logical)
        error = max(abs(Fraction(step.prestate[i], Q)-p[i]) for i in range(2))
        errors.append(error)  # e_k uses x_k against F_k, not x_(k+1) against F_k.
        maximum_rounding = max(maximum_rounding, *(abs(x) for x in step.rounding_errors))
        coeff = prepare(*step.executed.parameters)
        log.append("prepared_float64", dict(index=k, parameters=step.executed.parameters,
                                           coefficients=coeff))
        for i, row in enumerate(((coeff["db"], coeff["g"]), (0., coeff["da"]))):
            require(all(Fraction.from_float(float(v)) <= contract.gain_upper[i][j]
                        for j, v in enumerate(row)), "binary Float64 map exceeds common gain")
        b, a = (real_states[step.state_indices[i]][i] for i in range(2))
        real = (coeff["db"]*b+coeff["g"]*a+coeff["rb"], coeff["da"]*a+coeff["ra"])
        ode = rk4((b, a), coeff)
        real_states.append(real)
        real_error = max(real_error, *(abs(step.next_state[i]/Q-real[i]) for i in range(2)))
        ode_error = max(ode_error, *(abs(ode[i]-real[i]) for i in range(2)))
        log.append("comparison", dict(index=k, fixed_point=p, prestate_tracking_error=error,
                                     float64_next_state=real, rk4_next_state=ode))
    alpha, nu = verdict.alpha, verdict.nu_max
    length = contract.H+contract.D
    forcing = ((contract.H+alpha*contract.D)*nu/(1-alpha)
               + contract.epsilon+contract.P*nu)
    for t in range(length, len(errors)):
        require(errors[t] <= alpha*max(errors[t-length:t])+forcing,
                "moving-map delayed recurrence failed")
    excess = [max(Fraction(0), *(x-contract.error_budget for x in errors[t-length+1:t+1]))
              for t in range(length-1, len(errors))]
    for t in range(len(excess)-length):
        require(excess[t+length] <= alpha*excess[t], "window excess contraction failed")
    # This bound compares exact Q24 maps with the returned binary Float64
    # coefficients. It does not prove accuracy of exp/channels against real ODEs.
    float_bound = (3.5/Q+5*2.**-53)/(1-float(alpha))
    require(real_error <= float_bound, "binary Float64 recurrence comparison failed")
    require(ode_error <= 2e-9, "independent RK4 comparison failed")
    log.append("scientific_checks_completed", dict(transitions=len(plan), accepted=accepted,
                                                  rejected=rejected, maximum_drift=maximum_drift))
    return dict(transitions=len(plan), accepted_proposals=accepted, rejected_proposals=rejected,
                expected_runtime_rejections=3, backend_integer_word_error=0,
                alpha=alpha, nu_max=nu, maximum_admitted_drift=maximum_drift,
                maximum_rounding_error=maximum_rounding, physical_epsilon=contract.epsilon,
                tracking_budget=contract.error_budget,
                maximum_prestate_tracking_error=max(errors),
                tail_128_maximum_prestate_tracking_error=max(errors[-128:]),
                delayed_recurrence_checks=len(errors)-length,
                window_excess_checks=len(excess)-length,
                binary_float64_maximum_state_error=real_error,
                binary_float64_uniform_comparison_bound=float_bound,
                independent_rk4_maximum_error=ode_error, rk4_comparisons=len(plan))


def qualify(output, backend_kind):
    require_unoptimized()
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    started, cpu_started = time.perf_counter_ns(), time.process_time_ns()
    prefix = log = backend = owner = None
    try:
        directory = Path(__file__).resolve().parent
        repo = directory.parents[3]
        source_paths = [
            Path(__file__).resolve(), directory/"edit_admission.py", directory/"native_renewal.py",
            directory/"profile.json", directory/"renewal.core.json", directory/"renewal.so.base64",
            directory.parent/"upstream/model.py",
            repo/"research/cell_federation/circuit_admission/affine_admission.py",
        ]
        sources = {str(path.relative_to(repo)): hashlib.sha256(path.read_bytes()).hexdigest()
                   for path in source_paths}
        require(sources[str((directory.parent/"upstream/model.py").relative_to(repo))] == MODEL_SHA,
                "pinned upstream source mismatch")
        plan = frozen_plan()
        durable_json(output/"PREDECLARED.json", plain(dict(
            schema="hepta.hcsn.edit-admission-plan.v1", backend=backend_kind, sources=sources,
            steps=plan, probes="k=0 aggregate .02 and gain -5; k=6 stale snapshot and ages 3",
            model_tokens=None, model_wall_ns=None, discovery_wall_ns=None,
            external_costs_complete=False, algorithm_changes_after_results=False)))
        log = EventLog(output)
        if backend_kind == "native":
            prefix = NativeReturnPrefix(output)
            backend = NativeRenewal(directory, prefix)
        elif backend_kind == "integer":
            backend = IntegerReference()
        else:
            raise ValueError("explicit native or integer backend required")
        owner = RenewalEditSession(backend)
        result = execute(owner, backend, log, plan)
        retained = prefix.finish("scientific_checks_completed") if prefix else None
        events = log.finish()
        result.update(schema="hepta.hcsn.edit-admission-qualification.v1", passed=True,
                      backend=backend_kind, scalar_calls=backend.calls, events=events,
                      native_return_retention=retained, sources=sources,
                      contract=owner.contract, python=sys.version, platform=platform.platform(),
                      measured_wall_ns_through_journal_readback=time.perf_counter_ns()-started,
                      measured_process_cpu_ns_through_journal_readback=time.process_time_ns()-cpu_started,
                      model_tokens=None, external_costs_complete=False,
                      existing_native_artifact_reused=backend_kind == "native",
                      new_native_codegen=False, runtime_slot_changed=False,
                      dense_weights_edited=False, full_stem_executed=False,
                      scope="fixed-space two-state preactivation edits; no topology/reset/full-model claim")
        durable_json(output/"QUALIFICATION.json", plain(result))
        return plain(result)
    except BaseException as error:
        failure = dict(schema="hepta.hcsn.edit-admission-failure.v1", passed=False,
                       exception=exception_record(error), backend=backend_kind,
                       completed_pair_scalar_calls=None if backend is None else backend.calls,
                       owner_snapshot=None if owner is None else owner.snapshot(),
                       wall_ns=time.perf_counter_ns()-started,
                       process_cpu_ns=time.process_time_ns()-cpu_started,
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
