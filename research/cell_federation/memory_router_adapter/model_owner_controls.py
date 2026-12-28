"""M09..M12/M15/M16: actual-origin owner history, faults, lineage and bounds."""
from dataclasses import asdict

from tools.hcsn.direct_stem_20261227.hia_renewal.state_router_session import HybridSession
from .authority import AuthorityError
from .io_bound import MAX_CONTROL, publish_json, read_bounded, write_new
from .model_fixtures import endpoint
from .model_observation import owner_view, retained_live_except_poison
from .readback import failed_prefix
from .records import decoded, digest, require


def block_semantics(block):
    return dict(cell=block.cell, worker=block.worker, probability=asdict(block.probability),
        mixed_state=block.mixed_state, result=block.result,
        native_rounding_errors=block.native_rounding_errors,
        ideal_intervals=block.ideal_intervals, physical_error_upper=block.physical_error_upper)


def compared_transition(actual, reference):
    names = ("index", "updated_cells", "parameter_transition", "value_indices", "feature_indices",
             "prestate", "value_state", "feature_state", "next_state")
    left = {name: actual[name] for name in names}
    right = {name: getattr(reference, name) for name in names}
    for name in ("logical", "executed"):
        a, b = actual[name], getattr(reference, name)
        left[name] = dict(generation=a.generation, parameters=asdict(a.parameters))
        right[name] = dict(generation=b.generation, parameters=asdict(b.parameters))
    left["blocks"] = tuple(block_semantics(block) for block in actual["blocks"])
    right["blocks"] = tuple(block_semantics(block) for block in reference.blocks)
    require(left == right, "bound_owner_different_from_frozen_reference_semantics")
    return dict(bound=left, reference=right,
        excluded_fields="distinct typed owner/version/origin identities and observational timing",
        full_raw_records_retained=True)


def m09(c):
    owner, _ = c.owner(c.initial())
    legacy_worker = c.worker("legacy-0", legacy=True)
    legacy = HybridSession((legacy_worker,), c.scheduler)
    require(owner.snapshot().state == legacy.snapshot().state
            and owner.snapshot().active.parameters == legacy.snapshot().active.parameters,
            "same_initial_scientific_problem")
    for k in range(16):
        if k in (0, 1):
            proposal = c.proposal(owner, "edit"+str(k), endpoint(c.case,
                bias=8*(k+1), source=("B", "C")[k]))
            c.stage(owner, proposal, "stage"+str(k))
            verdict = c.action("legacy-stage"+str(k), lambda: legacy.stage(
                owner.snapshot().staged.parameters, expected=legacy.snapshot()))
            require(verdict.accepted and verdict.reason == "admitted", "legacy_same_edit_rejected")
        value = tuple((k+r) % (min(k, 2)+1) for r in range(8))
        feature = tuple((k+2*r+1) % (min(k, 2)+1) for r in range(8))
        parameter = min(k, 2)
        actual = c.advance(owner, "bound-step"+str(k), value_ages=value,
                           feature_ages=feature, parameter_age=parameter)
        reference = c.action("legacy-step"+str(k), lambda: legacy.advance(value_ages=value,
            feature_ages=feature, parameter_age=parameter, expected=legacy.snapshot()))
        publish_json(c.directory/("legacy-step"+str(k)+".transition.json"), asdict(reference))
        publish_json(c.directory/("comparison"+str(k)+".json"), compared_transition(actual, reference))
        states, maps, _, _ = owner.histories()
        old_states, old_maps = legacy.histories()
        require(states == old_states and tuple((t, v.generation, v.parameters) for t, v in maps)
                == tuple((t, v.generation, v.parameters) for t, v in old_maps),
                "state_and_full_parameter_history_semantics")
        require(owner.snapshot().state == legacy.snapshot().state
                and owner.snapshot().active.parameters == legacy.snapshot().active.parameters,
                "published_semantic_state")
    before = c.capture("before-transition-cap", owner)
    c.advance(owner, "transition17-refused", error=ValueError, contains="bound_transition_capacity")
    require(owner_view(owner) == before, "capacity_refusal_changed_live")
    return dict(compared_transitions=16, new_reference_integer_pairs=16,
                original_native_trajectory_replayed=False, arbitrary_query_epochs=False)


def m10(c):
    owner, workers = c.owner(c.initial())
    proposal = c.proposal(owner, "pending8", endpoint(c.case, bias=8))
    c.stage(owner, proposal, "stage8")
    before = c.capture("before-partial-failure", owner)
    workers[1].failure = "quiescent"
    c.advance(owner, "partial-failure", error=RuntimeError,
              contains="registered_host_backend_quiescent")
    retained_live_except_poison(before, c.capture("after-partial-failure", owner))
    require(workers[0].pair_returns == 1 and workers[1].entries == 1
            and workers[1].pair_attempts == 0 and not c.registry.status()[2],
            "confirmed_partial_failure_accounting")
    c.action("stage-after-poison", lambda: owner.stage(proposal, expected=owner.snapshot()),
             error=RuntimeError, contains="bound_owner_poisoned")
    c.advance(owner, "advance-after-poison", error=RuntimeError, contains="bound_owner_poisoned")
    return dict(published_half_batch=False, known_partial_pair_returns=1, poisoned=True)


def replace_source(c, owner):
    proposal = c.proposal(owner, "sourceB8", endpoint(c.case, bias=8, source="B"))
    c.stage(owner, proposal, "stage-sourceB")
    return proposal


def m11(c):
    initial = c.initial()
    owner, workers = c.owner(initial)
    c.advance(owner, "executeA")
    replace_source(c, owner)
    c.advance(owner, "executeB")
    require(dict(owner.histories()[1])[0].origin is initial
            and owner.snapshot().active.origin.authority_key != initial.authority_key,
            "actually_retained_old_execution_version")
    c.action("revokeA", lambda: c.registry.revoke(initial.authority_key))
    before = c.capture("before-old-source-refusal", owner)
    count = workers[0].entries
    c.advance(owner, "old-source-refused", parameter_age=2, error=AuthorityError,
              contains="source_or_runtime_authority_denied")
    retained_live_except_poison(before, c.capture("after-old-source-refusal", owner))
    require(workers[0].entries == count, "revoked_old_parameter_dispatched")
    return dict(current_source_still_admitted=True, historical_version_selected=True,
                retained_used_lineage_also_denies=True, authority_checks_independently_isolated=False)


def m12(c):
    initial = c.initial()
    owner, workers = c.owner(initial)
    c.advance(owner, "executeA")
    replace_source(c, owner)
    for k in range(1, 5):
        c.advance(owner, "executeB"+str(k))
    _, maps, _, used = owner.histories()
    require(all(version.origin is not initial for _, version in maps)
            and initial.identity in used, "old_executed_source_outside_P_window_but_in_lineage")
    c.action("revoke-old-lineage", lambda: c.registry.revoke(initial.authority_key))
    before = c.capture("before-lineage-refusal", owner)
    count = workers[0].entries
    c.advance(owner, "lineage-refused", error=AuthorityError,
              contains="source_or_runtime_authority_denied")
    retained_live_except_poison(before, c.capture("after-lineage-refusal", owner))
    require(workers[0].entries == count, "revoked_used_lineage_dispatched")
    return dict(parameter_window_can_expire=True, state_lineage_is_retained=True)


def m15(c):
    initial = c.initial()
    owner, workers = c.owner(initial)
    before = c.capture("before-unknown-use", owner)
    workers[1].failure = "unknown"
    c.advance(owner, "unknown-use", error=RuntimeError,
              contains="backend_governed_use_not_confirmed_quiescent")
    retained_live_except_poison(before, c.capture("after-unknown-use", owner))
    require(c.registry.status()[2] and not workers[1].quiescent(),
            "unknown_use_requires_unresolved_authority")
    c.action("revocation-blocked", lambda: c.registry.revoke(initial.authority_key),
             error=AuthorityError, contains="revocation_completion_blocked_by_unresolved_use")
    original = c.builder._root/"initial/rust/EVENTS.jsonl"
    raw = read_bounded(original, MAX_CONTROL)
    lines, prefix = raw.splitlines(keepends=True), []
    for line in lines:
        prefix.append(line)
        event = decoded(line)
        if event["event"] == "api_request" and event["data"]["api"] == "raw_predict_q12":
            break
    else:
        raise ValueError("original_actual_prediction_request_missing")
    copy = c.directory/"copied-incomplete-prefix"
    copy.mkdir()
    write_new(copy/"EVENTS.jsonl", b"".join(prefix))
    observed = failed_prefix(copy, initial.execution_id)
    require(observed["unmatched_requests"] == ((2, "raw_predict_q12"),)
            and observed["counts"]["raw_predict_q12"]["observed_requests"] == 1
            and observed["counts"]["raw_predict_q12"]["observed_returns"] == 0
            and observed["unobserved_or_unmatched_actual_calls"] is None,
            "incomplete_prefix_must_not_claim_zero_actual_prediction")
    require(read_bounded(original, MAX_CONTROL) == raw, "original_journal_changed_by_prefix_control")
    publish_json(c.directory/"COPIED_PREFIX_OBSERVATION.json",
                 dict(original_sha256=digest(raw), observation=observed, new_model_calls=0))
    return dict(unresolved_registry_retained=True, original_prefix_unchanged=True,
                copied_prefix_is_not_a_new_prediction=True)


def m16(c):
    owner, _ = c.owner(c.initial())
    before = None
    for bias in range(1, 17):
        proposal = c.proposal(owner, "candidate"+str(bias), endpoint(c.case, bias=bias))
        require(proposal.mode_bound <= owner.contract.math.nu_max, "cap_candidate_numerical_budget")
        if bias < 16:
            c.stage(owner, proposal, "stage"+str(bias))
            require(len(owner.histories()[2]) == bias+1, "retained_pending_origin_history")
        else:
            before = c.capture("before-origin-cap", owner)
            c.stage(owner, proposal, "origin-cap-refused", "bound_origin_capacity", False)
    require(owner_view(owner) == before and len(owner.histories()[2]) == 16
            and owner.snapshot().active.generation == 0
            and owner.snapshot().staged.origin.drive_q24 == (15*4096,)*4,
            "origin_cap_did_not_preserve_full_pending_history")
    return dict(actual_candidate_readouts=16, retained_origins=16,
                rejected_candidate_does_not_forget_pending=True)
