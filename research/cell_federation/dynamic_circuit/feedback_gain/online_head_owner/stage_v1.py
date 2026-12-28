"""Active-relative proposal staging; metadata publication never advances C."""
from dataclasses import replace
import time

from research.cell_federation.memory_router_adapter.records import digest, require
from .math_v1 import next_prefix, verify_ready
from .records_v1 import (MAX_MODELS, OPERATION_DEADLINE_NS,
    NativeDecision, NativeRefusal, Pending)


def stage(owner, candidate, *, expected):
    with owner._lock:
        old = owner._checked(expected)
        current = old.snapshot
        owner._model(candidate)
        require(current.active.generation < MAX_MODELS-1, "editable_generation_capacity")
        owner._quiet()
        owner._room(14)
        owner._resources(2, 2)
        label = owner._operation("stage")
        deadline = time.monotonic_ns()+OPERATION_DEADLINE_NS
        observation, published, native = current.risk_observation_json, False, None
        native_id = None
        status, reason, pending = "refused", "unclassified", current.pending
        try:
            observation = owner._risk.observe(owner._risk_token, phase="before_editable_stage")
            with owner._port.governed(owner._port_token, owner._inputs, (owner._input_key,),
                    owner._model_keys(candidate), attempt=label) as lease:
                lease.check("before_whole_active_candidate_use")
                owner._deadline(deadline, "before_stage")
                owner._record("stage_open", dict(frontier=current.frontier,
                    active=current.active.identity, candidate=candidate.identity,
                    transition=current.transition, prefix=current.prefix,
                    pending=None if pending is None else pending.identity, operation=label))
                if candidate == current.active.gain.model:
                    status, reason = "alias", "identical_complete_active_model"
                elif pending is not None and candidate.artifact == pending.native.candidate_model.artifact:
                    if candidate == pending.native.candidate_model:
                        status, reason = "already_pending", "exact_pending_provenance"
                    else:
                        reason = "pending_provenance_conflict"
                else:
                    native = lease.compare(current.active.gain.model, candidate,
                        current.anchor.drive_q24, current.frontier, label=label)
                    require(type(native) in (NativeDecision, NativeRefusal)
                            and lease.owns_decision(native), "editable_owned_actual_native_decision")
                    native_id = native.identity
                    require(native.active_model == current.active.gain.model
                            and native.candidate_model == candidate
                            and native.expected_frontier == current.frontier,
                            "editable_native_complete_comparison_origin")
                    if type(native) is NativeRefusal:
                        # The port issues this only for a completed candidate-side
                        # refusal before prediction; an active-side failure raises.
                        reason = native.reason
                    else:
                        require(type(native) is NativeDecision, "editable_native_decision_type")
                        for proof in (native.active_gain, native.candidate_gain):
                            owner._claim_gain(lease, proof)
                        for model, origin in zip((native.active_model, native.candidate_model),
                                native.witness_origins, strict=len(native.witness_origins) == 2):
                            owner._claim_origin(lease, origin, model)
                        require(native.active_gain.model == current.active.gain.model
                                and native.candidate_gain.model == candidate
                                and native.active_gain.build_identity == native.candidate_gain.build_identity
                                    == current.anchor.build_identity
                                and native.active_gain.function_digest == current.active.gain.function_digest
                                and native.active_gain.anchor_words == native.candidate_gain.anchor_words
                                    == current.anchor.drive_q24,
                                "editable_native_active_and_anchor_profile")
                        if native.status == "alias":
                            require(native.numerator == 0 and native.witness_origins == (),
                                    "editable_proved_selected_head_alias")
                            status, reason = "alias", native.reason
                        elif native.status == "refused":
                            reason = native.reason
                        else:
                            proof, numerator = verify_ready(native, current.active,
                                current.anchor, current.frontier)
                            next_prefix(current.prefix, numerator)  # Capacity only, not a charge.
                            require(proof.model == candidate, "editable_actual_candidate_gain")
                            pending = Pending(current.active.identity, native)
                            status, reason = "ready", "uniform_bound_and_separating_witness"
                owner._quiet()
                observation = owner._risk.observe(owner._risk_token, phase="after_editable_stage")
                sequence = owner._record("stage_publication_ready", dict(
                    status=status, reason=reason, previous_frontier=current.frontier,
                    native=native_id,
                    active=current.active.identity, state=current.state,
                    transition=current.transition, prefix=current.prefix,
                    pending=None if pending is None else pending.identity,
                    source_scope=lease.model_guard.observation(),
                    input_scope=lease.input_guard.observation(), risk=digest(observation),
                    new_parameter_generations=0, new_state_transitions=0))
                snapshot = replace(current, revision=current.revision+1, pending=pending,
                                   risk_observation_json=observation)
                lease.publication()
                owner._deadline(deadline, "before_stage_metadata_publication")
                owner._live = replace(old, snapshot=snapshot)
                published = True
                owner._mark("stage_metadata")
            owner._record("stage_returned", dict(status=status, reason=reason,
                sequence=sequence, frontier=snapshot.frontier))
            return dict(status=status, reason=reason, snapshot=snapshot,
                        native=native_id)
        except BaseException as error:
            owner._failed(old, observation, error, published, operation="stage",
                          actual_native_decision=native_id)
            raise
