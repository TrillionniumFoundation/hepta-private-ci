"""Registered cold-context trajectories and recorded-data controls only."""
from dataclasses import replace
from fractions import Fraction as F

from tools.hcsn.direct_stem_20261227.hia_renewal import state_router as router
from tools.hcsn.direct_stem_20261227.hia_renewal.native_renewal import Q
from .compiled_build import BUILD_SHA256
from .epoch_control_fixtures import copied_permit, endpoint
from .epoch_control_views import owner_view
from .epoch_diagnostic import cold_envelope, stopping_diagnostic
from .epoch_owner import EpochOwner
from .epoch_records import CENTER, EpochContract, TARGET
from .io_bound import publish_json
from .records import decoded, project, require

EXPECTED_LOGITS = {
    -4096: (-16777216, 16777216, -8388608, 8388608),
    0: (0, 0, 0, 0),
    1024: (4194304, -4194304, 2097152, -2097152),
    2048: (8388608, -8388608, 4194304, -4194304),
    4096: (16777216, -16777216, 8388608, -8388608),
}


def envelope_controls(directory):
    rows, requested, primary = [], 0, None
    try:
        for scheduler in ("serial", "atomic_batch"):
            contract = EpochContract(scheduler, BUILD_SHA256)
            for blocks in (12, 13):
                transition = blocks*(contract.math.H+contract.math.D)
                requested += 1
                actual_blocks, bound = cold_envelope(contract, transition)
                rows.append(dict(scheduler=scheduler, blocks=blocks, actual_blocks=actual_blocks,
                    transition=transition, bound=bound, target_pass=bound <= TARGET))
                require(actual_blocks == blocks and (bound <= TARGET) is (blocks == 13),
                        "registered_cold_envelope_boundary")
    except BaseException as error:
        primary = error
        raise
    finally:
        try:
            publish_json(directory/"COLD_ENVELOPE_CONTROLS.json", dict(controls=rows,
                requested=requested, returned=len(rows), complete=primary is None,
                failure=None if primary is None else dict(type=type(primary).__name__, error=str(primary)),
                unreturned_internal_remainder=None if requested != len(rows) else 0,
                memory_or_cell_calls=0))
        except BaseException as error:
            if primary is None:
                raise
            primary.add_note("cold-envelope evidence publication also failed: "+repr(error))
    return rows


def entered(control, query, name, *, adopt):
    previous = owner_view(control.owner)
    snapshot = control.enter(query, name, adopt=adopt)
    context, live = snapshot.context, control.owner.histories()
    origin = context.fixed.origin
    require(origin.raw_logits_q24 == EXPECTED_LOGITS[query]
            and origin.drive_q24 == tuple(max(-Q, min(Q, x)) for x in EXPECTED_LOGITS[query])
            and origin.endpoint == endpoint(query), "registered_actual_rust_readout")
    require(context.fixed.parameters == project(control.owner.contract.math.base, origin.drive_q24),
            "actual_query_projected_map")
    gain = router.gain_bound(context.fixed.parameters)
    require(gain.common_gain <= router.ALPHA, "actual_query_common_domain_gain")
    context.fixed.check(control.owner.contract, live["artifact"])
    current = owner_view(control.owner)
    require(context.state == CENTER and context.transition == 0 and context.used_origins == ()
            and live["states"] == ((0, CENTER),) and live["latest"] == (None,)*4,
            "actual_cold_center_and_empty_materializations")
    require(current["owner"] == previous["owner"]
            and current["claimed_labels"][:-1] == previous["claimed_labels"]
            and current["claimed_origins"][:-1] == previous["claimed_origins"]
            and current["completed_contexts"] == previous["completed_contexts"],
            "query_entry_keeps_global_owner_and_complete_prior_contexts")
    if previous["artifact"] is not None:
        require(current["artifact"] == previous["artifact"]
                and current["artifact_identity"] == previous["artifact_identity"],
                "query_entry_keeps_actual_adopted_model")
    require(context.publication_sequence > (0 if previous["context"] is None
            else previous["context"]["publication_sequence"]), "global_publication_clock_continues")
    publish_json(control.directory/(name+".ADMISSION.json"), dict(query=query,
        raw_logits=origin.raw_logits_q24, drive=origin.drive_q24, common_gain=gain,
        fixed_map=context.fixed.identity, origin=origin.identity,
        local_clock=0, global_publication=context.publication_sequence,
        source=origin.authority_key, actual_rust=True, semantic_learning=False))
    return snapshot


def drain(control, label):
    owner, checkpoints = control.owner, []
    initial = control.finish_context(label+"-stop-000")
    require(initial["closed"] is False and not initial["diagnostic"].residual_available
            and initial["diagnostic"].envelope_bound == F(1, 2),
            "center_is_not_an_actual_updated_cell")
    cap, H = owner.contract.transition_limit, owner.contract.math.H
    fixed = owner.snapshot().context.fixed
    for transition in range(1, cap+1):
        before = owner.snapshot().context
        result = control.advance(label+"-step-"+str(transition).zfill(3))
        after = owner.snapshot().context
        require(after.transition == transition and after.fixed is fixed
                and after.publication_sequence > before.publication_sequence
                and result["prestate"] == before.state and result["next_state"] == after.state,
                "registered_fixed_map_atomic_transition")
        history = owner.histories()
        for cell, record in enumerate(history["latest"]):
            if record is not None:
                require(record.result == after.state[2*cell:2*cell+2]
                        and record.request.context_identity == after.identity
                        and record.request.map_identity == fixed.identity,
                        "latest_actual_output_matches_published_cell")
        if transition % H == 0 or transition == cap:
            stopped = control.finish_context(label+"-stop-"+str(transition).zfill(3))
            diagnostic = stopped["diagnostic"]
            require(diagnostic.numeric_target_pass
                    == (diagnostic.residual_pass or diagnostic.envelope_pass),
                    "two_sufficient_bounds_are_or")
            checkpoints.append(dict(transition=transition, closed=stopped["closed"],
                residual=diagnostic.residual_bound, envelope=diagnostic.envelope_bound))
            if stopped["closed"]:
                require(diagnostic.numeric_target_pass, "successful_close_requires_target")
                break
    require(owner.snapshot().context.lifecycle == "converged", "registered_fallback_did_not_close")
    history = owner.histories()
    require(all(record is not None for record in history["latest"]),
            "closed_context_has_actual_latest_records")
    earliest = history["states"][0][0]
    retained = tuple(record.request.identity for record in history["latest"]
        if min((*record.request.value_indices, *record.request.feature_indices)) < earliest)
    if control.scheduler == "serial":
        require(retained, "actual_materialized_inputs_retained_beyond_short_history")
    summary = dict(context=owner.snapshot().context.identity,
        transitions=owner.snapshot().context.transition, fallback_cap=cap,
        checkpoints=checkpoints, latest_beyond_D_history=retained,
        first_registered_passing_checkpoint=True, extra_operator_calls=0)
    publish_json(control.directory/(label+".CONVERGENCE.json"), summary)
    return summary


def _preflight(control, name, function, message):
    before = owner_view(control.owner)
    control.action(name, function, error=ValueError, contains=message)
    require(owner_view(control.owner) == before, "preflight_refusal_mutated_owner")


def metadata_controls(control, first_latest):
    owner = control.owner
    live, context = owner.histories(), owner.snapshot().context
    latest = live["latest"]
    changed = (replace(latest[0], issuer=object()), *latest[1:])
    check = lambda state, rows: stopping_diagnostic(owner.contract, state, rows,
        materialization_issuer=owner._materialization_issuer)
    before = owner_view(owner)
    control.action("metadata-foreign-issuer", lambda: check(context, changed),
                   error=ValueError, contains="epoch_record_not_owned")
    control.action("metadata-actual-old-context", lambda: check(context, first_latest),
                   error=ValueError, contains="epoch_latest_actual_pair_binding")
    rows = tuple(replace(row, features=tuple(tuple(value/2 for value in vector)
        for vector in row.features)) for row in context.fixed.parameters.rows)
    parameters = replace(context.fixed.parameters, rows=rows)
    gain = router.gain_bound(parameters)
    require(gain.common_gain <= router.ALPHA, "nonbaseline_metadata_is_gain_admissible")
    changed_context = replace(context, fixed=replace(context.fixed, parameters=parameters))
    control.action("metadata-nonbaseline-feature-scope",
        lambda: check(changed_context, latest), error=ValueError,
        contains="epoch_diagnostic_baseline_own_ready_features")
    require(owner_view(owner) == before, "pure_metadata_checks_mutated_owner")
    publish_json(control.directory/"RECORDED_METADATA_CONTROLS.json", dict(
        count=3, original_old_context=first_latest[0].context_identity,
        current_context=context.identity, nonbaseline_gain=gain,
        new_memory_or_cell_calls=0, observations_only=True))


def serial_queries(control):
    owner, summaries, first_latest = control.owner, [], None
    for index, query in enumerate(control.plan["queries_q12"]):
        name = "serial-context-"+str(index)
        entered(control, query, name, adopt=index == 0)
        summaries.append(drain(control, name))
        if index == 0:
            first_latest = owner.histories()["latest"]
            expected = owner.snapshot()
            _preflight(control, "second-adoption",
                lambda: owner.adopt_and_enter(control.permit(query), "second-adopt", expected=expected),
                "epoch_explicit_one_time_adoption")
            _preflight(control, "consumed-context-label",
                lambda: owner.enter(control.permit(query), name, expected=expected),
                "epoch_context_label_consumed")
            _preflight(control, "changed-artifact",
                lambda: owner.enter(control.inputs.permit("changed_model"), "changed", expected=expected),
                "epoch_query_cannot_edit_artifact")
            _preflight(control, "copied-permit",
                lambda: owner.enter(copied_permit(control.permit(query)), "copied", expected=expected),
                "epoch_owned_input_permit")
            control.reserve_fixture("extension")
        if index == 1:
            metadata_controls(control, first_latest)
    _preflight(control, "fifth-context-cap", lambda: owner.enter(control.permit(0),
        "fifth-context", expected=owner.snapshot()), "epoch_global_entry_capacity")
    _preflight(control, "new-owner-cannot-reclaim",
        lambda: EpochOwner(control.builder, control.inputs, control.risk,
            tuple(control.workers), control.scheduler, endpoint(0)), "risk_observer_already_claimed")
    require(len(control.risk.status()["last"]["allocations"]) == 2,
            "query_owner_observed_real_utility_prefix_extension")
    return dict(contexts=summaries, artifacts_adopted=1, risk_prefix_extensions=1)


def batch_queries(control):
    first, second = control.plan["queries_q12"]
    entered(control, first, "batch-context-0", adopt=True)
    left = drain(control, "batch-context-0")
    before = owner_view(control.owner)
    key = control.permit(first).authority_key
    control.action("revoke-completed-old-input", lambda: control.inputs.revoke(control.permit(first)))
    require(key not in control.inputs.registry.status()[1], "actual_old_input_revocation")
    entered(control, second, "batch-context-1", adopt=False)
    require(key not in control.inputs.registry.status()[1]
            and control.permit(second).authority_key in control.inputs.registry.status()[1]
            and owner_view(control.owner)["completed_contexts"] == before["completed_contexts"],
            "new_input_does_not_renew_old_scope")
    right = drain(control, "batch-context-1")
    return dict(contexts=(left, right), old_input_remains_revoked=True,
                physical_parallelism=False, independent_statistical_sources=False)
