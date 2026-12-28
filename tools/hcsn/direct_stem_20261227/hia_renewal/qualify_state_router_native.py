"""Frozen four-Cell hybrid trajectories: host state router, existing HIA renewal only."""
import argparse
from dataclasses import replace
from fractions import Fraction as F
import json
from pathlib import Path
import platform
import sys
import time

from . import state_router as router
from .native_renewal import (Q, durable_json, exact_integer_step, exception_record,
                             require, require_unoptimized)
from .qualify_edit_admission import plain
from .state_router_native_support import (
    PROTOCOL_COMMIT, PROTOCOL_PATH, PROTOCOL_SHA, SemanticTrace, TimedJournal, VersionBook,
    admission_probe, bias, caches, finish_checked, finish_prefixes, open_workers,
    retain_failure, source_package, worker_costs,
)
from .state_router_reference import EndpointBook, continuous_block, finite_envelope, tracking_interval
from .state_router_session import HybridSession


def metrics():
    return dict(stage_attempts=0, stages_returned=0, nonzero_function_edits=0,
        transition_attempts=0, transitions_returned=0, local_blocks_in_returned_transitions=0,
        oracle_block_attempts=0, oracle_blocks_returned=0, probabilities_in_returned_oracle_blocks=0,
        independently_checked_blocks=0, integer_check_attempts=0, integer_checks_returned=0,
        advance_wall_ns=0, advance_process_cpu_ns=0,
        independent_verification_wall_ns=0, independent_verification_process_cpu_ns=0, output_selected_interval_orders={})


def observed_counts(counts):
    return dict(counts, unfinished_transition_internal_work=None if
        counts["transition_attempts"] != counts["transitions_returned"] else 0,
        unfinished_oracle_probability_work=None if
        counts["oracle_block_attempts"] != counts["oracle_blocks_returned"] else 0,
        unfinished_integer_check_work=None if
        counts["integer_check_attempts"] != counts["integer_checks_returned"] else 0)


def independent_check(step, block, journal, counts):
    journal.append("independent_block_request", dict(index=step.index, cell=block.cell,
        parameters=step.executed.identity, value_state=step.value_state, feature_state=step.feature_state))
    counts["oracle_block_attempts"] += 1
    began, cpu = time.perf_counter_ns(), time.process_time_ns()
    try:
        image = continuous_block(step.executed.parameters, block.cell, step.value_state, step.feature_state)
        counts["oracle_blocks_returned"] += 1
        counts["probabilities_in_returned_oracle_blocks"] += 1
        row = step.executed.parameters.rows[block.cell]
        p = image.probability.word
        mixed = tuple((p*step.value_state[2*row.support[0]+r]+
                       (Q-p)*step.value_state[2*row.support[1]+r]+Q//2)//Q for r in range(2))
        coefficients = step.executed.parameters.coefficients[block.cell]
        journal.append("independent_integer_request", dict(index=step.index, cell=block.cell,
                                                          mixed=mixed, coefficients=coefficients))
        counts["integer_check_attempts"] += 1
        expected = exact_integer_step(mixed, coefficients)
        counts["integer_checks_returned"] += 1
        journal.append("independent_integer_returned", dict(index=step.index, cell=block.cell, result=expected))
        error = max(max(abs(F(word, Q)-lo), abs(F(word, Q)-hi))
                    for word, (lo, hi) in zip(block.result, image.intervals))
        checks = dict(probability_word=block.probability.word == p,
            interval_overlap=max(block.probability.lower, image.probability.lower) <=
                             min(block.probability.upper, image.probability.upper),
            exact_mixed_state=block.mixed_state == mixed, exact_native_result=block.result == expected,
            published_coordinate=step.next_state[2*block.cell:2*block.cell+2] == expected,
            physical_error=error <= router.EPSILON)
    finally:
        counts["independent_verification_wall_ns"] += time.perf_counter_ns()-began
        counts["independent_verification_process_cpu_ns"] += time.process_time_ns()-cpu
    record = dict(index=step.index, cell=block.cell, independent=image, mixed=mixed,
                  exact_expected=expected, physical_error_upper=error, checks=checks)
    journal.append("independent_block_returned", record)
    require(all(checks.values()), "independent hybrid block comparison")
    counts["independently_checked_blocks"] += 1
    return error


def execute(owner, workers, journal, trace, points, counts):
    contract = owner.contract
    envelope = finite_envelope(contract)
    versions = VersionBook(journal, trace)
    initial = owner.snapshot()
    journal.append("initial_owner", dict(snapshot=versions.snapshot(initial), histories=owner.histories(),
                                        contract=contract, finite_envelope=envelope))
    trace.append("initial", dict(contract=contract, snapshot=versions.snapshot(initial, raw=False)))
    states, functions, updates, latencies = [initial.state], [], [0]*4, []
    max_physical = F(0)
    max_prestate_upper = F(0)
    routing_wall = routing_cpu = postcheck_wall = postcheck_cpu = 0
    for k in range(contract.transitions):
        before = owner.snapshot()
        if k % contract.H == 0:
            amount = F(1, 1024) if (k//contract.H) % 2 == 0 else F(0)
            candidate = bias(before.active.parameters, amount)
            require(candidate != before.active.parameters, "registered main edit must change bias")
            journal.append("stage_request", dict(index=k, before=versions.snapshot(before),
                                                parameters=candidate))
            counts["stage_attempts"] += 1
            verdict = owner.stage(candidate, expected=before)
            counts["stages_returned"] += 1
            staged = owner.snapshot()
            record = dict(index=k, verdict=verdict, after=versions.snapshot(staged))
            journal.append("stage_returned", record)
            trace.append("stage", dict(index=k, verdict=verdict,
                                      after=versions.snapshot(staged, raw=False)))
            require(verdict.accepted and verdict.nu_pair == F(3, 16384)
                    and staged.staged.parameters == candidate and staged.active == before.active
                    and staged.state == before.state and staged.transition == before.transition,
                    "registered nonzero main function edit")
            require(candidate.coefficients[0][3] > 0 and candidate.rows[0].support[0] !=
                    candidate.rows[0].support[1], "strict logistic/positive-ready-map edit witness")
            counts["nonzero_function_edits"] += 1
        staged = owner.snapshot()
        logical = staged.staged or staged.active
        point = points.get(logical.parameters)
        tracking = tracking_interval(staged.state, point, envelope, k)
        record = dict(index=k, logical=versions.version(logical),
                      point_parameters_identity=point.parameters_identity, tracking=tracking)
        journal.append("prestate_tracking", record)
        trace.append("prestate_tracking", record)
        require(tracking["interval_readback_consistent"], "finite prestate interval consistency")
        max_prestate_upper = max(max_prestate_upper, tracking["error_upper"])
        values = tuple(min(k, (k+r) % 3) for r in range(8))
        features = tuple(min(k, (k+2*r+1) % 3) for r in range(8))
        parameter = min(k, (2*k+1) % 3)
        journal.append("transition_request", dict(index=k, before=versions.snapshot(staged),
            value_ages=values, feature_ages=features, parameter_age=parameter))
        counts["transition_attempts"] += 1
        began, cpu = time.perf_counter_ns(), time.process_time_ns()
        try:
            step = owner.advance(value_ages=values, feature_ages=features,
                                 parameter_age=parameter, expected=staged)
            counts["transitions_returned"] += 1
            counts["local_blocks_in_returned_transitions"] += len(step.blocks)
        finally:
            elapsed = time.perf_counter_ns()-began
            counts["advance_wall_ns"] += elapsed
            counts["advance_process_cpu_ns"] += time.process_time_ns()-cpu
        latencies.append(elapsed)
        versions.transition(step)
        functions.append(logical)
        cells = tuple(range((k % contract.H)*contract.B, (k % contract.H+1)*contract.B))
        require(step.index == k and step.updated_cells == cells and step.logical == logical
                and step.executed == functions[k-parameter] and step.parameter_transition == k-parameter,
                "independent parameter and coverage clock")
        require(step.prestate == states[k] and step.value_indices == tuple(k-a for a in values)
                and step.feature_indices == tuple(k-a for a in features)
                and step.value_state == tuple(states[k-values[r]][r] for r in range(8))
                and step.feature_state == tuple(states[k-features[r]][r] for r in range(8)),
                "independent two-vector history clock")
        require(all(step.next_state[r] == step.prestate[r] for r in range(8) if r//2 not in cells),
                "held coordinates changed")
        for slot, block in enumerate(step.blocks):
            require((block.cell, block.worker) == (cells[slot], slot), "block identity")
            max_physical = max(max_physical, independent_check(step, block, journal, counts))
            updates[block.cell] += 1
            key = str(block.probability.order)
            orders = counts["output_selected_interval_orders"]
            orders[key] = orders.get(key, 0)+1
            routing_wall += block.router_wall_ns
            routing_cpu += block.router_thread_cpu_ns
            postcheck_wall += block.postcheck_wall_ns
            postcheck_cpu += block.postcheck_thread_cpu_ns
        distance = max(F(abs(a-b), Q) for a, b in zip(step.next_state, point.center_words))
        diagnostic = dict(state_clock=k+1, fixed_point_clock=k, logical=logical.identity,
            distance_to_center=distance, lower=max(F(0), distance-point.radius),
            upper=distance+point.radius, used_for_prestate_gate=False)
        journal.append("poststate_diagnostic", diagnostic)
        states.append(step.next_state)
    terminal_snapshot = owner.snapshot()
    terminal_box = points.get(terminal_snapshot.active.parameters)
    terminal = tracking_interval(terminal_snapshot.state, terminal_box, envelope,
                                 contract.transitions, terminal=True)
    journal.append("terminal_tracking", dict(snapshot=versions.snapshot(terminal_snapshot), result=terminal))
    trace.append("terminal", dict(snapshot=versions.snapshot(terminal_snapshot, raw=False), result=terminal))
    require(terminal_snapshot.active == functions[-1] and terminal_snapshot.staged is None
            and terminal_snapshot.transition == contract.transitions and not terminal_snapshot.poisoned,
            "terminal has no extra edit or update")
    require(terminal["theoretical_envelope"] <= F(1, 16) and terminal["terminal_target_pass"]
            and terminal["interval_readback_consistent"], "separate finite terminal gates")
    require(updates == [64]*4 and counts["nonzero_function_edits"] == 64
            and terminal_snapshot.active.generation == 64 and len(versions.identities) == 65
            and counts["independently_checked_blocks"] == 256
            and counts["integer_check_attempts"] == counts["integer_checks_returned"] == 256,
            "registered main denominator")
    require(all(worker.backend.calls == 2*contract.transitions for worker in workers),
            "main backend complete-pair scalar count")
    return dict(transitions=contract.transitions, updates_by_cell=updates, terminal=terminal,
        final_snapshot=versions.snapshot(terminal_snapshot), registered_versions=len(versions.identities),
        maximum_observed_prestate_error_upper=max_prestate_upper, maximum_physical_error_upper=max_physical,
        epsilon=router.EPSILON, maximum_edit_drift=F(3, 16384), budget=contract.nu_max,
        zero_function_generations_created=False,
        zero_generation_claim_scope="this registered strict bias schedule; not an API invariant",
        terminal_function_clock=contract.transitions-1, terminal_state_clock=contract.transitions,
        main_router_and_mixer_cost=dict(wall_ns=routing_wall, current_thread_cpu_ns=routing_cpu),
        owner_postcheck_cost=dict(wall_ns=postcheck_wall, current_thread_cpu_ns=postcheck_cpu),
        batch_latency_ns=dict(count=len(latencies), total=sum(latencies), minimum=min(latencies),
                              maximum=max(latencies)), worker_costs=worker_costs(workers))


def expected_failure_probe(owner, workers, journal, trace, mode):
    before = owner.snapshot()
    verdict = owner.stage(bias(before.active.parameters, F(1, 1024)), expected=before)
    require(verdict.accepted, "failure probe stage")
    pending, history = owner.snapshot(), owner.histories()
    journal.append("failure_probe_before", dict(verdict=verdict, owner=pending, histories=history))
    try:
        owner.advance(value_ages=(0,)*8, feature_ages=(0,)*8, parameter_age=0, expected=pending)
    except RuntimeError as error:
        observed = exception_record(error)
    else:
        raise ArithmeticError("registered partial failure did not occur")
    after, after_history = owner.snapshot(), owner.histories()
    journal.append("failure_probe_after", dict(exception=observed, owner=after, histories=after_history,
                                              workers=[worker.summary() for worker in workers]))
    require(observed["message"] == "registered_worker_unavailable_before_FFI"
            and after == replace(pending, poisoned=True) and history == after_history
            and [worker.backend.calls for worker in workers] == [2, 0]
            and [worker.returned for worker in workers] == [1, 0]
            and [worker.raised for worker in workers] == [0, 1], "partial-batch poison and retention")
    try:
        owner.advance(value_ages=(0,)*8, feature_ages=(0,)*8, parameter_age=0, expected=after)
    except RuntimeError as error:
        retry = exception_record(error)
    else:
        raise ArithmeticError("poisoned retry was accepted")
    journal.append("failure_probe_retry_refused", dict(exception=retry, owner=owner.snapshot()))
    require(retry["message"] == "hybrid_owner_poisoned" and owner.snapshot() is after
            and [worker.attempts for worker in workers] == [1, 1], "no backend retry after poison")
    trace.append("expected_failure", dict(original_generation=pending.active.generation,
        retained_pending_generation=pending.staged.generation, state=after.state, clock=after.transition,
        poisoned=True, backend_pairs_returned=1, retry_refused=True))
    return dict(expected_failure=True, native_trap_test=False, main_included=False,
        exact_preserved_snapshot=after, preserved_histories=after_history, publications=0,
        native_scalar_calls=2 if mode == "native" else 0, observed_error=observed,
        retry_error=retry, worker_costs=worker_costs(workers))


def qualify(output, source_commit, mode, scheduler, failure_probe=False):
    require_unoptimized()
    require(mode in ("integer_reference", "native"), "hybrid mode")
    require(not failure_probe or (mode == "native" and scheduler == "atomic_batch"),
            "only the registered separate native B2 failure probe")
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    root = Path(__file__).resolve().parents[4]
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    owner = journal = points = None
    prefixes, workers, counts = [], [], metrics()
    phase = {}
    cache_records = dict(process_start=caches())
    try:
        require(all(info["hits"] == info["misses"] == info["currsize"] == 0
                    for info in cache_records["process_start"].values()), "fresh process interval caches")
        sources = source_package(root, source_commit)
        journal, trace = TimedJournal(output), SemanticTrace()
        open_workers(output, mode, 1 if scheduler == "serial" else 2, journal, prefixes, workers,
                     failure_probe=failure_probe)
        owner = HybridSession(tuple(workers), scheduler)
        plan = dict(schema="hepta.hcsn.state-router.hybrid-plan.v1", source_commit=source_commit,
            protocol_commit=PROTOCOL_COMMIT, protocol_sha256=PROTOCOL_SHA,
            protocol=json.loads((root/PROTOCOL_PATH).read_text()), sources=sources, mode=mode,
            scheduler=scheduler, separate_failure_probe=failure_probe, contract=owner.contract,
            actual_owner_label=owner.snapshot().owner_label, python=sys.version, platform=platform.platform(),
            expected_native_scalar_calls=(2 if failure_probe else 512) if mode == "native" else 0,
            expected_fixed_point_host_local_evaluations=0 if failure_probe else 1024)
        durable_json(output/"PLAN.json", plain(plan))
        journal.append("plan", plan)
        phase["source_and_backend_setup"] = dict(wall_ns=time.perf_counter_ns()-started,
                                                 process_cpu_ns=time.process_time_ns()-cpu)
        if failure_probe:
            result = expected_failure_probe(owner, workers, journal, trace, mode)
        else:
            probes = admission_probe(scheduler, journal, trace)
            cache_records["fixed_point_start"] = caches()
            began, part_cpu = time.perf_counter_ns(), time.process_time_ns()
            points = EndpointBook(owner.contract.base, journal)
            points.build()
            phase["fixed_point_setup"] = dict(wall_ns=time.perf_counter_ns()-began,
                                               process_cpu_ns=time.process_time_ns()-part_cpu)
            cache_records["fixed_point_end"] = caches()
            began, part_cpu = time.perf_counter_ns(), time.process_time_ns()
            result = execute(owner, workers, journal, trace, points, counts)
            phase["main_trajectory"] = dict(wall_ns=time.perf_counter_ns()-began,
                                            process_cpu_ns=time.process_time_ns()-part_cpu)
            result.update(reference_admission_probe=probes, fixed_point=points.snapshot(),
                          observed=observed_counts(counts))
        cache_records["trajectory_end"] = caches()
        cache_work = {}
        intervals = (("whole_case", "process_start", "trajectory_end"),) if failure_probe else (
            ("fixed_point", "fixed_point_start", "fixed_point_end"),
            ("main", "fixed_point_end", "trajectory_end"),
            ("whole_case", "process_start", "trajectory_end"))
        for label, first, last in intervals:
            cache_work[label] = {name:dict(actual_interval_recomputations=cache_records[last][name]["misses"]-
                cache_records[first][name]["misses"], cache_hits=cache_records[last][name]["hits"]-
                cache_records[first][name]["hits"]) for name in cache_records[first]}
        require(source_package(root, source_commit) == sources, "source changed during execution")
        semantics = trace.finish(output)
        began, part_cpu = time.perf_counter_ns(), time.process_time_ns()
        native_returns = finish_prefixes(prefixes, "failed" if failure_probe else "scientific_checks_completed",
                                         (2, 0) if failure_probe else (2*owner.contract.transitions,)*owner.contract.B)
        events = finish_checked(journal, "scientific_checks_completed")
        phase["journal_finalization"] = dict(wall_ns=time.perf_counter_ns()-began,
                                              process_cpu_ns=time.process_time_ns()-part_cpu)
        result.update(schema="hepta.hcsn.state-router.hybrid-qualification.v1", passed=True,
            source_commit=source_commit, protocol_commit=PROTOCOL_COMMIT, mode=mode, scheduler=scheduler,
            separate_failure_probe=failure_probe, semantic_trace=semantics, native_returns=native_returns,
            events=events, journal_costs=journal.costs(), phase_costs=phase, cache_states=cache_records,
            cache_work=cache_work, fixed_point_selected_orders_retained_per_output=True,
            measured_wall_ns_through_journal_readback=time.perf_counter_ns()-started,
            measured_process_cpu_ns_through_journal_readback=time.process_time_ns()-cpu,
            main_native_scalar_calls=512 if mode == "native" and not failure_probe else 0,
            separate_probe_native_scalar_calls=2 if mode == "native" and failure_probe else 0,
            main_reference_backend_pairs=256 if mode == "integer_reference" and not failure_probe else 0,
            reference_backend_host_local_evaluations=256 if mode == "integer_reference" and not failure_probe else 0,
            independent_expected_host_local_evaluations=counts["integer_checks_returned"],
            fixed_point_host_local_evaluations=0 if failure_probe else
                points.metrics["local_evaluations_in_returned_picard_outputs"],
            host_count_scope="integer evaluator calls; owner inline rounding arithmetic is in measured phase costs",
            phases_overlap=True, backend_cost_includes_native_prefix_retention=mode == "native",
            physical_parallel_execution=False, host_router_and_mixer=True, new_native_codegen=False,
            manually_scheduled_function_edits=True, online_learned_weights=False,
            semantic_utility_measured=False, foundation_weights_trained=False,
            external_model_tokens=None, external_costs_complete=False)
        durable_json(output/"QUALIFICATION.json", plain(result))
        return plain(result)
    except BaseException as error:
        retain_failure(error, output, owner, workers, prefixes, journal,
            dict(source_commit=source_commit, mode=mode, scheduler=scheduler, separate_failure_probe=failure_probe,
                fixed_point=None if points is None else points.snapshot(), observed=observed_counts(counts),
                cache_states=dict(cache_records, observed_failure=caches()), completed_phase_costs=phase,
                measured_wall_ns=time.perf_counter_ns()-started,
                measured_process_cpu_ns=time.process_time_ns()-cpu, external_costs_complete=False))
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--mode", required=True, choices=("integer_reference", "native"))
    parser.add_argument("--scheduler", required=True, choices=("serial", "atomic_batch"))
    parser.add_argument("--failure-probe", action="store_true")
    args = parser.parse_args()
    report = qualify(args.output, args.source_commit, args.mode, args.scheduler, args.failure_probe)
    print(json.dumps(dict(passed=report["passed"], scheduler=args.scheduler, mode=args.mode,
        separate_failure_probe=args.failure_probe, main_native_scalar_calls=report["main_native_scalar_calls"],
        separate_probe_native_scalar_calls=report["separate_probe_native_scalar_calls"]), sort_keys=True))
