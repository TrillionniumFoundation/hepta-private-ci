"""Registered fixed-N scale experiment: sequential compute, atomic batch publication.

Backend-block failure poisons the core without publishing a batch. A subsequent
scientific or evidence failure reports the actual already-completed owner state;
the qualifier never rewrites history or rolls a completed transition back.
"""
import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import platform
import sys
import time

from .native_renewal import (
    MODEL_SHA, NativeRenewal, NativeReturnPrefix, durable_json, exact_integer_step,
    exception_record, prepare, require, require_unoptimized, rk4,
)
from .qualify_edit_admission import IntegerReference, plain
from .scalable_circuit import (
    ALPHA, EPSILON, TARGET, Q, LOCAL_CONTROLS, ScalableCircuitSession,
    ScalableContract, routing_version,
)
from .scalable_evidence import FactorEvidence, MeasuredWorker, ScaleJournal, worker_costs
from .scalable_probes import reference_probes, transfer

PROTOCOL_SHA = "1c288521f42269e1c93ebf4e8d885f69fc5361df5e86f038d42103a5301860e2"
IMPLEMENTATION_SHA = "2441cd8b2c720d483b1418b2e4743852ae582af4710abd6eabcf47171a04f29d"


def execute(owner, workers, log):
    contract, initial = owner.contract, owner.snapshot()
    count, batch, H = contract.cells, contract.batch_size, contract.H
    steps = 64*count if contract.scheduler == "serial" else 256
    should_accept = not (count == 32 and contract.scheduler == "serial")
    book = FactorEvidence(log, contract)
    book.snapshot(initial)
    states, versions, errors = [initial.state], [], []
    real_states = [tuple(word/Q for word in initial.state)]
    coefficients = tuple(prepare(*control) for control in LOCAL_CONTROLS)
    log.append("actual_prepared_profiles", dict(binary_float64=coefficients,
                                              integer_q24=contract.coefficients))
    for coefficient in coefficients:
        db, g, rb, da, ra = (F.from_float(coefficient[key]) for key in ("db", "g", "rb", "da", "ra"))
        require(min(db, g, rb, da, ra) >= 0 and db+g+rb <= 1 and da+ra <= 1,
                "binary Float64 local physical domain")
        require(max(db+g, da) <= ALPHA, "binary Float64 uniform norm")
    accepted = rejected = 0
    counts, witnesses, latencies = [0]*count, [0]*count, []
    max_drift = max_mix = max_native = max_physical = F(0)
    real_error = ode_error = 0.
    for k in range(steps):
        before = owner.snapshot()
        cells = tuple(range((k % H)*batch, (k % H)*batch+batch))
        endpoint = before.active.peers
        for cell in cells:
            endpoint = transfer(endpoint, cell, (cell+1) % count, 4096)
        candidate = routing_version(contract, endpoint, before.active)
        log.append("proposal_request", dict(scope="main", before=book.snapshot(before),
                                            candidate=book.version(candidate), updated_cells=cells))
        verdict = owner.stage(endpoint, expected=before)
        staged = owner.snapshot()
        log.append("proposal_result", dict(scope="main", verdict=verdict, after=book.snapshot(staged)))
        require(verdict.accepted == should_accept, "registered fixed-amplitude admission prediction")
        require((staged.active, staged.state, staged.transition) ==
                (before.active, before.state, before.transition), "staging published a transition")
        if verdict.accepted:
            accepted += 1
            max_drift = max(max_drift, verdict.nu_pair)
            require(staged.staged == candidate, "owner staged another complete endpoint")
        else:
            rejected += 1
            require(verdict.rejection_codes == ("drift_budget_exceeded",) and staged == before,
                    "registered serial-N32 refusal changed state or pending endpoint")
        ages = tuple(min(k, (k+r) % 3) for r in range(2*count))
        age = min(k, (2*k+1) % 3)
        log.append("transition_request", dict(scope="main", before=book.snapshot(staged),
                                             state_ages=ages, parameter_age=age))
        started = time.perf_counter_ns()
        step = owner.advance(state_ages=ages, parameter_age=age, expected=staged)
        elapsed = time.perf_counter_ns()-started
        book.transition(step)
        log.append("batch_latency", dict(index=k, elapsed_ns=elapsed, blocks=batch,
                                        execution="sequential compute and atomic publication"))
        latencies.append(elapsed)
        versions.append(step.logical)
        require(step.index == k and step.updated_cells == cells
                and step.executed == versions[k-age], "actual coverage or map transition clock")
        require(step.prestate == states[k] and
                step.read_state == tuple(states[k-ages[r]][r] for r in range(2*count)),
                "actual old-state clock")
        require(all(step.next_state[r] == step.prestate[r] for r in range(2*count)
                    if r//2 not in cells), "held coordinates changed")
        real_next, comparisons = list(real_states[-1]), []
        for slot, block in enumerate(step.blocks):
            cell = cells[slot]
            require((block.cell, block.worker) == (cell, slot), "cell/worker binding")
            row = step.executed.peers[cell]
            mixed = tuple((sum(row[j]*step.read_state[2*j+r] for j in range(count))+Q//2)//Q
                          for r in range(2))
            expected = exact_integer_step(mixed, contract.local(cell))
            require((block.mixed_state, block.result, step.next_state[2*cell:2*cell+2]) ==
                    (mixed, expected, expected), "independent mixed integer recurrence")
            self_only = exact_integer_step(step.read_state[2*cell:2*cell+2], contract.local(cell))
            witnesses[cell] += self_only != expected
            counts[cell] += 1
            max_mix = max(max_mix, *(abs(e) for e in block.mixing_errors))
            max_native = max(max_native, *(abs(e) for e in block.native_rounding_errors))
            max_physical = max(max_physical, *(abs(e) for e in block.physical_errors))
            real_mixed = tuple(sum(row[j]/Q*real_states[step.state_indices[2*j+r]][2*j+r]
                                   for j in range(count)) for r in range(2))
            coefficient = coefficients[cell % 4]
            b, a = real_mixed
            local = (coefficient["db"]*b+coefficient["g"]*a+coefficient["rb"],
                     coefficient["da"]*a+coefficient["ra"])
            ode = rk4(real_mixed, coefficient)
            real_next[2*cell:2*cell+2] = local
            ode_error = max(ode_error, *(abs(ode[r]-local[r]) for r in range(2)))
            comparisons.append(dict(cell=cell, self_only_counterfactual=self_only,
                                    coupled_result=expected, float64_local=local, rk4_local=ode))
        point = book.fixed_point(step.logical)
        error = max(abs(F(step.prestate[r], Q)-point[r]) for r in range(2*count))
        errors.append(error)
        states.append(step.next_state)
        real_states.append(tuple(real_next))
        real_error = max(real_error, *(abs(step.next_state[r]/Q-real_next[r]) for r in range(2*count)))
        log.append("comparison", dict(scope="main", index=k, fixed_point_version=step.logical.identity,
            prestate_tracking_error=error, float64_state=real_next, blocks=comparisons))
        require(all(0 <= x <= 1 for x in real_next), "Float64 state domain")
    nu, length = contract.nu_max, H+contract.D
    forcing = (H+ALPHA*contract.D)*nu/(1-ALPHA)+EPSILON+contract.P*nu
    for t in range(length, len(errors)):
        require(errors[t] <= ALPHA*max(errors[t-length:t])+forcing, "scalable delayed recurrence")
    excess = [max(F(0), *(x-TARGET for x in errors[t-length+1:t+1]))
              for t in range(length-1, len(errors))]
    for t in range(len(excess)-length):
        require(excess[t+length] <= ALPHA*excess[t], "scalable window-excess contraction")
    float_bound = (4/Q+128*2.**-53)/(1-float(ALPHA))
    require(real_error <= float_bound and ode_error <= 2e-9, "independent numeric comparison")
    require(counts == [64]*count, "registered updates per cell")
    require(all(witnesses) if should_accept else not any(witnesses),
            "peer influence inconsistent with admitted topology")
    require(all(worker.backend.calls == 2*steps for worker in workers), "per-worker scalar work")
    return dict(cells=count, scheduler=contract.scheduler, batch_size=batch, H=H, D=contract.D,
        P_age=contract.P, transitions=steps, updates_by_cell=counts, peer_influence_witnesses=witnesses,
        accepted_proposals=accepted, rejected_proposals=rejected, edit_words=4096,
        alpha=ALPHA, nu_max=nu, maximum_admitted_drift=max_drift,
        maximum_mixer_error=max_mix, maximum_native_error=max_native,
        maximum_full_map_physical_error=max_physical, epsilon=EPSILON,
        exact_integer_word_error=0, maximum_prestate_tracking_error=max(errors),
        tail_128_maximum_prestate_tracking_error=max(errors[-128:]), tracking_budget=TARGET,
        delayed_recurrence_checks=len(errors)-length, window_excess_checks=len(excess)-length,
        binary_float64_maximum_error=real_error, binary_float64_comparison_bound=float_bound,
        local_rk4_maximum_error=ode_error, local_rk4_comparisons=64*count,
        final_snapshot=book.snapshot(owner.snapshot()), final_peer_matrix=owner.snapshot().active.peers,
        registered_version_count=len(book.versions), exact_fixed_point_count=len(book.points),
        batch_latency_ns=dict(count=len(latencies), total=sum(latencies), minimum=min(latencies),
                              maximum=max(latencies)),
        worker_costs=worker_costs(workers))


def qualify(output, backend_kind, cells, scheduler):
    require_unoptimized()
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    started, cpu_started = time.perf_counter_ns(), time.process_time_ns()
    log = owner = None
    prefixes, workers = [], []
    try:
        directory = Path(__file__).resolve().parent
        repo = directory.parents[3]
        research = repo/"research/cell_federation/hcsn_scaling"
        protocol, implementation = research/"NEXT_PROTOCOL.json", research/"IMPLEMENTATION_PROTOCOL.json"
        require(hashlib.sha256(protocol.read_bytes()).hexdigest() == PROTOCOL_SHA, "registered plan hash")
        require(hashlib.sha256(implementation.read_bytes()).hexdigest() == IMPLEMENTATION_SHA,
                "registered implementation hash")
        paths = [directory/name for name in (
            "qualify_scalable_circuit.py", "scalable_circuit.py", "scalable_fixed_point.py",
            "scalable_evidence.py", "scalable_probes.py", "test_scalable_circuit.py",
            "test_scalable_evidence.py", "test_qualify_scalable_circuit.py",
            "edit_admission.py", "qualify_edit_admission.py", "native_renewal.py",
            "profile.json", "renewal.core.json", "renewal.so.base64")]
        paths += [protocol, implementation, research/"STRUCTURED_BOUND.md",
                  directory.parent/"upstream/model.py",
                  repo/"research/cell_federation/circuit_admission/affine_admission.py"]
        sources = {str(path.relative_to(repo)): hashlib.sha256(path.read_bytes()).hexdigest()
                   for path in paths}
        require(sources[str((directory.parent/"upstream/model.py").relative_to(repo))] == MODEL_SHA,
                "pinned upstream source")
        for name, digest in json.loads(implementation.read_text())["source_sha256"].items():
            require(hashlib.sha256((directory/name).read_bytes()).hexdigest() == digest,
                    "registered structural core source")
        contract = ScalableContract(cells, scheduler)
        require(backend_kind in ("native", "integer"), "explicit backend")
        durable_json(output/"PREDECLARED.json", plain(dict(
            schema="hepta.hcsn.scalable-case-plan.v1", backend=backend_kind, sources=sources,
            contract=contract, contract_identity=contract.identity,
            protocol_sha256=PROTOCOL_SHA, implementation_sha256=IMPLEMENTATION_SHA,
            expected_edit_acceptance=not (cells == 32 and scheduler == "serial"),
            transitions=64*cells if scheduler == "serial" else 256,
            expected_native_scalar_calls=128*cells if backend_kind == "native" else 0,
            expected_main_reference_scalar_evaluations=128*cells if backend_kind == "integer" else 0,
            reference_probes_native_calls=0, algorithm_changes_after_results=False,
            model_tokens=None, external_orchestration_wall_ns=None, external_costs_complete=False)))
        log = ScaleJournal(output)
        log.append("header", dict(schema="hepta.hcsn.scalable-factorized-evidence.v1",
                                 backend=backend_kind, sources=sources))
        probes = reference_probes(log, cells, scheduler)
        worker_directory = output/"workers"
        worker_directory.mkdir()
        for slot in range(contract.batch_size):
            if backend_kind == "native":
                slot_directory = worker_directory/str(slot)
                slot_directory.mkdir()
                prefix = NativeReturnPrefix(slot_directory)
                prefixes.append(prefix)
                backend = NativeRenewal(directory, prefix)
            else:
                backend = IntegerReference()
            workers.append(MeasuredWorker(backend, slot, log))
        owner = ScalableCircuitSession(tuple(workers), cells, scheduler)
        result = execute(owner, workers, log)
        log.append("scientific_checks_completed", dict(transitions=result["transitions"],
            worker_calls=[w.backend.calls for w in workers], reference_probes=probes))
        retained = []
        for slot, prefix in enumerate(prefixes):
            status = prefix.finish("scientific_checks_completed")
            require(status["requests"] == status["returns_observed"] == 2*result["transitions"]
                    and status["exceptions_observed"] == 0 and status["pending_request"] is None,
                    "native per-worker request/return count")
            retained.append(dict(slot=slot, directory="workers/"+str(slot), retention=status))
        events = log.finish("scientific_checks_completed")
        result.update(schema="hepta.hcsn.scalable-qualification.v1", passed=True,
            backend=backend_kind, sources=sources, events=events, native_returns=retained,
            reference_probes=probes, native_scalar_calls=128*cells if backend_kind == "native" else 0,
            main_reference_scalar_evaluations=128*cells if backend_kind == "integer" else 0,
            measured_wall_ns_through_journal_readback=time.perf_counter_ns()-started,
            measured_process_cpu_ns_through_journal_readback=time.process_time_ns()-cpu_started,
            python=sys.version, platform=platform.platform(), model_tokens=None,
            external_orchestration_wall_ns=None, external_costs_complete=False,
            existing_renewal_native_artifact_reused=backend_kind == "native",
            new_native_codegen=False, host_integer_peer_mixer=True, physical_parallel_execution=False,
            runtime_slot_changed=False, dense_weights_edited=False, full_stem_executed=False,
            online_cell_birth=False, semantic_circuit_learning=False, production_reward_adoption=False)
        durable_json(output/"QUALIFICATION.json", plain(result))
        return plain(result)
    except BaseException as error:
        failure = dict(schema="hepta.hcsn.scalable-failure.v1", passed=False,
            exception=exception_record(error), backend=backend_kind, cells=cells, scheduler=scheduler,
            actual_owner_snapshot=None if owner is None else owner.snapshot(),
            workers=[worker.summary() for worker in workers], native_returns=[], retention_errors=[],
            measured_wall_ns=time.perf_counter_ns()-started,
            measured_process_cpu_ns=time.process_time_ns()-cpu_started,
            model_tokens=None, external_costs_complete=False)
        for slot, prefix in enumerate(prefixes):
            try:
                if not prefix.closed and not prefix.poisoned:
                    prefix.finish("failed")
                prefix.release()
            except BaseException as storage_error:
                failure["retention_errors"].append(exception_record(storage_error))
                try:
                    prefix.release()
                except BaseException as closing_error:
                    failure["retention_errors"].append(exception_record(closing_error))
            failure["native_returns"].append(dict(slot=slot, retention=prefix.snapshot()))
        if log is not None:
            try:
                if not log.closed and not log.failed:
                    log.append("failed", failure)
                    log.finish("failed")
                else:
                    log.close()
            except BaseException as storage_error:
                failure["retention_errors"].append(exception_record(storage_error))
            failure["event_prefix"] = log.snapshot()
        try:
            durable_json(output/"FAILURE.json", plain(failure))
        except BaseException as storage_error:
            print("failure control could not be retained: "+repr(storage_error), file=sys.stderr)
        print(json.dumps(plain(failure), sort_keys=True), file=sys.stderr)
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    parser.add_argument("--backend", required=True, choices=("native", "integer"))
    parser.add_argument("--cells", required=True, type=int, choices=(4, 8, 16, 32))
    parser.add_argument("--scheduler", required=True, choices=("serial", "atomic_batch"))
    args = parser.parse_args()
    print(json.dumps(qualify(args.output, args.backend, args.cells, args.scheduler), sort_keys=True, indent=2))
