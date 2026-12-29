"""The original finite trajectory checks with a separate process owner.

The mathematical loop is retained from d423911's qualify_state_router_native.
Only worker accounting changes; no reference trajectory or Picard is rerun.
"""
from fractions import Fraction as F
import time

from . import state_router as router
from .native_renewal import Q, require
from .qualify_state_router_native import independent_check
from .state_router_native_support import VersionBook, bias
from .state_router_reference import finite_envelope, tracking_interval

def execute(owner, pool, journal, trace, points, counts):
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
    require(pool.tasks == contract.transitions and len(pool.slots) == 2
            and all(slot.sealed == contract.transitions for slot in pool.slots),
            "main complete two-process batch count")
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
                              maximum=max(latencies)),
        fully_returned_process_batches=pool.tasks)
