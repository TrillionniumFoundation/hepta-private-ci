"""Execute a bound finite policy through the original real live model ports.

No counterfactual prefix table is prepared here. The retained policy value is
not recomputed from one sampled path. No physical-u operator is synthesized.
"""
import json
import torch
from composite_live import LiveCompositeEpisode, SAMPLER_DENOMINATOR
from composite_refinement import FixedMask
from composite_control_binding import (
    BoundControlTarget, cost_manifest, error_record,
)
from frozen_actor_controls import ControlRefusal, label, need, wire
from control_event_join import join_live_prefix, join_realized_event


def _state(state):
    return (state.image_steps, state.speech_steps, state.budget, state.ticks_left)


def _retain(callback, phase, payload, receipts):
    receipt = callback(phase, payload)
    need(type(receipt) is dict and set(receipt) == {"bytes", "sha256", "durable"}
         and type(receipt.get("bytes")) is int
         and 0 < receipt["bytes"] <= 4 * 1024 * 1024
         and type(receipt.get("sha256")) is str
         and len(receipt["sha256"]) == 64
         and all(c in "0123456789abcdef" for c in receipt["sha256"])
         and receipt.get("durable") is True,
         "owner must retain complete private data and return an explicit seal")
    receipts.append({"phase": phase, "receipt": dict(receipt)})


def _counts(journal, live):
    decisions = journal["decisions"]
    journal["selector_attempts"] = len(decisions)
    journal["selector_completed"] = sum(
        row["selection"].get("status") == "COMPLETE" for row in decisions)
    journal["actions_entered"] = sum(row.get("action_entered", False) for row in decisions)
    journal["actions_returned"] = sum(row.get("action_returned", False) for row in decisions)
    if live is not None:
        events = [e for stream in live.streams.values() for e in stream.events]
        journal["original_stream_attempts"] = len(events)
        journal["original_stream_succeeded"] = sum(
            e.get("status") == "SUCCEEDED" for e in events)
        journal["original_gate_attempts"] = sum(
            r.get("gate_started", False) for r in live.journal["ticks"])
        journal["original_gate_completed"] = sum(
            r.get("gate_completed", False) for r in live.journal["ticks"])


def execute_bound_policy(point, evaluation, loaded, predictors, fence, mean_image,
                         checkpoint_binding, gate, words, word_source_id,
                         retain, journal):
    """One fresh episode; retain is an owner-supplied data-only durable sink.

    This module never calls a planner or replaces the frozen state lookup.
    Existing shared-gate forwards are charged by the unchanged live tick.
    """
    need(type(journal) is dict and not journal, "fresh caller-retained execution journal")
    journal.update(
        status="STARTED", phase="ADMISSION", first_error=None, integrity_errors=[],
        final_retention_error=None, receipts=[], decisions=[], live_journal=None,
        live_prefix_joins=[],
        original_stream_attempts=0, original_stream_succeeded=0,
        original_gate_attempts=0, original_gate_completed=0,
        selector_attempts=0, selector_completed=0, actions_entered=0, actions_returned=0,
        terminal_calls_entered=0, terminal_calls_returned=0,
        lookup_fees_charged_incrementally=False,
        actual_live_replanning_calls=0, parameter_updates=0,
        risk_calls_in_this_executor=0, H_calls_in_this_executor=0,
        physical_control_implemented=False,
        single_path_is_not_expected_NDU=True,
    )
    primary = None
    live = None
    result = None
    admitted = False
    used_word_indices = []
    try:
        need(type(point) is BoundControlTarget, "one exact bound control target")
        need(point.actor.origin == "DECLARED_TARGET_FREE_POLICY",
             "retrospective target oracle is not an admitted live actor")
        need(type(evaluation) is dict and evaluation.get("status") == "COMPLETE"
             and evaluation.get("binding_id") == point.identity
             and evaluation.get("selection_invoice_consumed_in_setup") is True,
             "same-point original backup with the new invoice already consumed")
        need(type(words) is tuple and len(words) == 2
             and all(type(v) is int and 0 <= v < SAMPLER_DENOMINATOR for v in words),
             "two predeclared uint32 words; this module does not draw randomness")
        label(word_source_id)
        need(callable(retain), "durable retention callback owned by the enclosing run")
        need(not torch.is_inference_mode_enabled(), "versioned no_grad, not inference_mode")
        metadata = json.loads(point.context)
        live = LiveCompositeEpisode(
            loaded, predictors, metadata["split"], metadata["ordinal"], fence,
            mean_image, checkpoint_binding, point.costs)
        journal["live_journal"] = live.journal
        point.check(live.admitted, gate)
        admitted = True
        need(cost_manifest(live.costs) == cost_manifest(point.costs),
             "live and backup use one exact complete cost object")
        setup_invoice = {
            "binding_id": point.identity, "episode_id": point.episode_id,
            "objective_setup_amount": evaluation["original_setup_cost"],
            "original_cost_ledger": evaluation["original_cost_ledger"],
            "selection": point.invoice.manifest(),
            "placement": "ALREADY_INCLUDED_ONCE_IN_SETUP_BACKUP",
            "no_second_subtraction_at_stop_or_lookup": True,
            "observed_path_costs_do_not_define_recursive_NDU": True,
            "physical_cost_measurement_established": False,
        }
        journal.update(
            binding_id=point.identity, actor_id=point.actor.identity,
            registry_id=point.actor.registry.identity,
            setup_invoice=setup_invoice,
            words=words, word_source_id=word_source_id,
            word_distribution_verified=False,
            machine_sampler_nominal_law_bridge_established=False,
            original_value_band_inherited=False,
        )
        _retain(retain, "bound_valuation_before_live", {
            "binding": wire(point.manifest()), "evaluation": evaluation,
            "execution_prefix": journal}, journal["receipts"])
        point.check(live.admitted, gate)
        journal["phase"] = "FRESH_LIVE_ENCODE"
        with torch.no_grad():
            live.start()
        need(live.journal["setup"]["external_setup_fee_requires_separate_invoice"]
             == point.costs.extra_setup_fee,
             "live setup carries the same original plus selector/replanning fee")
        live.journal["setup"]["control_invoice_reference"] = point.invoice.invoice_id
        journal["live_prefix_joins"].append({
            "state": _state(live.state), "identities": join_live_prefix(evaluation, live)})
        _retain(retain, "live_encoded", {"live": live, "execution_prefix": journal},
                journal["receipts"])

        terminal_result = None
        for ordinal in range(2):
            if live.state.forced_stop:
                break
            row = {
                "index": ordinal, "status": "STARTED",
                "state_before": _state(live.state), "selection": {},
                "action_entered": False, "action_returned": False,
                "same_event_fee": None,
                "prepaid_selector_invoice_id": point.invoice.invoice_id,
                "selector_fee_is_prepaid_not_free": True,
                "uniform_word_index": None,
            }
            journal["decisions"].append(row)
            journal["phase"] = "SELECT_CONTROL_ID"
            control = point.actor.select(_state(live.state), row["selection"])
            row.update(control_id=control.control_id, semantics=control.semantics)
            _retain(retain, "control_selected_before_execution", {
                "decision": row, "live": live, "execution_prefix": journal},
                journal["receipts"])
            point.check(live.admitted, gate)
            join_live_prefix(evaluation, live)
            journal["phase"] = "EXECUTE_REGISTERED_CONTROL"
            row["action_entered"] = True
            with torch.no_grad():
                if control.semantics == "STOP":
                    journal["terminal_calls_entered"] += 1
                    terminal_result = live.stop()
                    journal["terminal_calls_returned"] += 1
                elif control.semantics == "FIXED_MASK":
                    live.tick_fixed(FixedMask(*control.payload))
                elif control.semantics == "SHARED_GATE_MASK_LAW":
                    word_index = 2 - live.state.ticks_left
                    need(word_index not in used_word_indices, "no draw-word reuse")
                    used_word_indices.append(word_index)
                    row["uniform_word_index"] = word_index
                    live.tick(gate, control.payload, words[word_index])
                else:
                    raise ControlRefusal("unsupported physical control cannot reach execution")
            row["action_returned"] = True
            row["state_after"] = _state(live.state)
            if control.semantics != "STOP":
                actual = live.journal["ticks"][-1]
                gate_evaluated = control.semantics == "SHARED_GATE_MASK_LAW"
                expected_fee = point.costs.mask_cost(actual["mask"], gate_evaluated)
                need(actual["same_event_fee"] == expected_fee
                     and actual["gate_completed"] == gate_evaluated,
                     "same realized event, selected output work and original gate charge")
                row["event_join"] = join_realized_event(
                    evaluation, row["state_before"], actual, point.costs,
                    None if not gate_evaluated else words[row["uniform_word_index"]])
                row.update(
                    mask=actual["mask"], same_event_fee=expected_fee,
                    original_tick_index=len(live.journal["ticks"]) - 1,
                    gate_fee_waived_only_for_fixed_mask=not gate_evaluated,
                )
            point.check(live.admitted, gate)
            journal["live_prefix_joins"].append({
                "state": _state(live.state), "identities": join_live_prefix(evaluation, live)})
            row["status"] = "COMPLETE"
            _retain(retain, "control_execution_returned", {
                "decision": row, "live": live, "execution_prefix": journal},
                journal["receipts"])
            if terminal_result is not None:
                break

        if terminal_result is None:
            need(live.state.forced_stop and live.journal["status"] == "ACTIVE",
                 "two-tick/two-call horizon reaches forced STOP")
            journal["phase"] = "FORCED_STOP_WITHOUT_SELECTOR"
            with torch.no_grad():
                journal["terminal_calls_entered"] += 1
                terminal_result = live.stop()
                journal["terminal_calls_returned"] += 1
            journal["forced_stop"] = True
        else:
            journal["forced_stop"] = False
        point.check(live.admitted, gate)
        journal.update(
            phase="RETURNED", terminal_state=_state(live.state),
            used_word_indices=tuple(used_word_indices),
            unused_word_indices=tuple(i for i in range(2) if i not in used_word_indices),
            both_outputs_retained=True,
            terminal_payoff_before_recursive_costs=terminal_result[1],
            no_online_counterfactual_table_prepared=True,
            selector_checkpoint_created=False,
            recursive_expected_value_equals_one_sample_claim=False,
        )
        result = terminal_result
    except BaseException as error:
        primary = error
        journal["first_error"] = error_record(error)
    finally:
        if admitted:
            try:
                point.check(live.admitted, gate)
            except BaseException as error:
                journal["integrity_errors"].append(error_record(error))
        _counts(journal, live)
        journal["failed_partial_live_work_unknown"] = (
            any(row.get("action_entered") and not row.get("action_returned")
                for row in journal["decisions"])
            or journal["terminal_calls_entered"] > journal["terminal_calls_returned"]
            or (live is not None and live.journal["status"] in ("STARTED", "FAILED"))
        )
    failed = primary is not None or bool(journal["integrity_errors"])
    journal["status"] = "FAILED_OR_REFUSED" if failed else "COMPLETE"
    if failed and live is not None:
        # Do not overwrite an original model/stream error or retry a partial episode.
        live.journal["controller_failure"] = journal["first_error"]
        live.journal["controller_original_status"] = live.journal["status"]
        live.journal["status"] = "FAILED"
    try:
        _retain(retain, "control_episode_final", {
            "result": result, "live": live, "execution_prefix": journal},
            journal["receipts"])
    except BaseException as error:
        journal["final_retention_error"] = error_record(error)
        journal["status"] = "FAILED_FINAL_RETENTION"
        if primary is None:
            primary = error
    if primary is not None:
        raise primary
    if journal["integrity_errors"]:
        raise ControlRefusal("final live control identity check failed")
    return result
