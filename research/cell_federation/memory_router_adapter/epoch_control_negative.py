"""Registered refusals; real prefixes remain original and never replay execution."""
import sqlite3
from unittest import mock

from .authority import AuthorityError
from .epoch_control_fixtures import copied_permit
from .epoch_control_positive import EXPECTED_LOGITS, _preflight, drain, entered
from .epoch_control_views import live_preserved, owner_view, update_view
from .io_bound import MAX_BINARY, publish_json, read_bounded, write_new
from .records import decoded, digest, require


def pre_adoption(control):
    owner, expected = control.owner, control.owner.snapshot()
    _preflight(control, "enter-before-adoption",
        lambda: owner.enter(control.permit(0), "unadopted", expected=expected),
        "epoch_explicit_one_time_adoption")
    _preflight(control, "copied-permit-before-adoption",
        lambda: owner.adopt_and_enter(copied_permit(control.permit(0)), "copied",
                                     expected=expected), "epoch_owned_input_permit")
    _preflight(control, "changed-artifact-before-adoption",
        lambda: owner.adopt_and_enter(control.inputs.permit("changed_model"), "changed",
                                     expected=expected), "epoch_query_cannot_edit_artifact")
    require(owner.snapshot() is expected and not expected.claimed_labels
            and expected.context is None and not expected.poisoned, "preflight_zero_claims")
    return dict(refusals=3, actual_calls=0, owner_not_adopted=True)


def risk_rollback(control):
    owner, before = control.owner, owner_view(control.owner)
    retained = control.risk.status()["last"]
    database = control.directory/"RISK.sqlite"
    prior_bytes = read_bounded(database, MAX_BINARY)
    write_new(control.directory/"RISK_BEFORE_TAMPER.sqlite", prior_bytes, MAX_BINARY)
    statements = ("PRAGMA synchronous = EXTRA", "BEGIN IMMEDIATE",
                  "DELETE FROM risk_reservations_v1 WHERE ordinal = 1", "COMMIT")
    publish_json(control.directory/"REGISTERED_TAMPER.json", dict(
        target=str(database), sqlite_statements=statements, isolated_negative_fixture=True,
        initial_file_sha256=digest(prior_bytes), query_owner_refund_api=False))
    connection, primary = None, None
    try:
        connection = sqlite3.connect(database.as_uri()+"?mode=rw", uri=True,
                                     timeout=5, isolation_level=None)
        for index, statement in enumerate(statements):
            control.event("negative_sqlite_statement_request", dict(index=index, sql=statement))
            cursor = connection.execute(statement)
            if index == 2:
                require(cursor.rowcount == 1, "single_registered_negative_deletion")
            control.event("negative_sqlite_statement_return",
                          dict(index=index, rowcount=cursor.rowcount))
    except BaseException as error:
        primary = error
        raise
    finally:
        if connection is not None:
            try:
                connection.close()
            except BaseException as error:
                if primary is None:
                    raise
                primary.add_note("sqlite close also failed: "+repr(error))
    altered_bytes = read_bounded(database, MAX_BINARY)
    write_new(control.directory/"RISK_AFTER_TAMPER.sqlite", altered_bytes, MAX_BINARY)
    control.action("rollback-observation-refuses", lambda: owner.adopt_and_enter(
        control.permit(0), "rollback-entry", expected=owner.snapshot()),
        error=ValueError, contains="risk_prefix_shrank_or_changed")
    after = control.capture("rollback-failed")
    live_preserved(before, after, claims_changed=True)
    status = control.risk.status()
    require(status["failed"] is True and status["last"] == retained
            and after["claimed_labels"] == ("rollback-entry",)
            and not after["claimed_origins"], "shorter_prefix_never_replaces_retained_prefix")
    event = decoded(control.risk.events()[-1])
    require(event["actual_ledger_snapshot_returned"] is True
            and event["observed_allocation_count"] == 0, "actual_sqlite_shorter_prefix_returned")
    return dict(actual_negative_transaction=True, previous_prefix_retained=True,
                actual_readouts=0, ledger_before=digest(prior_bytes),
                ledger_after=digest(altered_bytes), automatic_retry=False)


def input_revoked(control):
    owner, before = control.owner, owner_view(control.owner)
    permit = control.permit(0)
    control.action("revoke-before-query", lambda: control.inputs.revoke(permit))
    control.action("revoked-input-entry", lambda: owner.adopt_and_enter(permit,
        "revoked-entry", expected=owner.snapshot()), error=AuthorityError,
        contains="source_or_runtime_authority_denied")
    after = control.capture("input-revocation-failed")
    live_preserved(before, after, claims_changed=True)
    require(permit.authority_key not in control.inputs.registry.status()[1]
            and after["claimed_labels"] == ("revoked-entry",)
            and after["claimed_origins"] == (), "revoked_input_zero_dispatch")
    return dict(input_revoked=True, actual_readouts=0, claim_consumed=True)


def model_revoked(control):
    owner, before, origins = control.owner, owner_view(control.owner), []
    original = owner._readout
    def read_then_revoke(permit, label, guard):
        require(not origins, "one_registered_readout_fault")
        origin = original(permit, label, guard)
        origins.append(origin)
        require(origin.raw_logits_q24 == EXPECTED_LOGITS[4096], "actual_fault_readout_logits")
        control.action("revoke-actual-readout-model", lambda: control.registry.revoke(origin.authority_key))
        return origin
    with mock.patch.object(owner, "_readout", read_then_revoke):
        control.action("model-revoked-before-adoption", lambda: owner.adopt_and_enter(
            control.permit(4096), "model-revoked", expected=owner.snapshot()),
            error=AuthorityError, contains="source_or_runtime_authority_denied")
    after = control.capture("model-revocation-failed")
    live_preserved(before, after, claims_changed=True)
    require(len(origins) == 1 and after["artifact"] is None and after["context"] is None
            and after["claimed_origins"] == (origins[0].identity,)
            and origins[0].authority_key not in control.registry.status()[1],
            "actual_origin_retained_without_adoption")
    return dict(actual_readout_origins=(origins[0].identity,), local_adoptions=0,
                original_cost_retained=True, model_revoked=True)


def old_response(control):
    owner = control.owner
    entered(control, 0, "old-context", adopt=True)
    first = drain(control, "old-context")
    original_record = owner.histories()["latest"][1]
    old, worker = original_record.response, control.workers[1]
    require(old.request.cell == 1 and old.request.slot == 1
            and worker.owns_response(owner._worker_tokens[1], old.request, old),
            "actual_old_private_worker_response")
    publish_json(control.directory/"ACTUAL_OLD_RESPONSE.json", update_view(original_record))
    write_new(control.directory/"ACTUAL_OLD_RETURN.json", old.receipt_json, 65536)
    entered(control, 4096, "new-context", adopt=False)
    before, replays = owner_view(owner), []
    def return_original(request, *, token):
        require(not replays and token is owner._worker_tokens[1], "one_original_response_replay")
        replays.append(request.identity)
        control.event("original_response_replayed", dict(new_request=request.identity,
            original_response=old.identity, original_request=old.request.identity,
            original_receipt_sha256=digest(old.receipt_json), new_pair_calls=0))
        return old
    with mock.patch.object(worker, "execute", return_original):
        control.action("old-response-new-batch-refused", lambda: owner.advance(
            value_ages=(0,)*8, feature_ages=(0,)*8, expected=owner.snapshot()),
            error=ValueError, contains="epoch_foreign_or_changed_response")
    after = control.capture("old-response-batch-failed")
    live_preserved(before, after)
    require(len(replays) == 1 and after["context"]["local_transition"] == 0
            and after["latest"] == (None,)*4 and after["context"]["state"] == before["context"]["state"],
            "old_response_no_half_batch")
    return dict(first_context=first, original_response=old.identity, rejected_request=replays[0],
                new_context_publications=0, new_actual_pair_calls=1, original_response_unchanged=True)


def unknown_completion(control):
    owner = control.owner
    entered(control, 2048, "unknown-context", adopt=True)
    before, worker, returned = owner_view(owner), control.workers[0], []
    original_execute, original_quiet = worker.execute, worker.quiescent
    def execute_once(request, *, token):
        require(not returned, "one_unknown_observation_control")
        response = original_execute(request, token=token)
        returned.append(response)
        return response
    def unavailable_after_return():
        return False if returned else original_quiet()
    with mock.patch.object(worker, "execute", execute_once), \
            mock.patch.object(worker, "quiescent", unavailable_after_return):
        control.action("completion-observation-unavailable", lambda: owner.advance(
            value_ages=(0,)*8, feature_ages=(0,)*8, expected=owner.snapshot()),
            error=RuntimeError, contains="epoch_pair_governed_completion_or_recording_unconfirmed")
    after = control.capture("completion-unavailable-failed")
    live_preserved(before, after)
    require(len(returned) == 1 and worker.quiescent()
            and control.registry.status()[2] and control.inputs.registry.status()[2],
            "observation_restoration_cannot_clear_governed_unknown")
    saved = owner_view(owner)
    control.action("unknown-owner-enter-refused", lambda: owner.enter(control.permit(512),
        "unknown-retry", expected=owner.snapshot()), error=ValueError, contains="epoch_owner_poisoned")
    control.action("unknown-owner-advance-refused", lambda: owner.advance(
        value_ages=(0,)*8, feature_ages=(0,)*8, expected=owner.snapshot()),
        error=ValueError, contains="epoch_owner_poisoned")
    require(owner_view(owner) == saved, "unknown_owner_not_reset")
    return dict(actual_synchronous_pair_ended=True, unavailable_completion_observation=True,
                model_unresolved=True, input_unresolved=True, automatic_retry=False)
