"""Behavioral rejection and retry checks against the actual frozen phase model."""
from dataclasses import replace
import json

from context_owner import PhaseContextOwner


def check_contract(module, entries, first_observation):
    owner = PhaseContextOwner(module, "context-contract-owner", entries)
    first, second = entries[0][0], entries[1][0]
    checks = {}

    def open_stream(context, stream):
        return owner.open_stream(context.context_id, stream,
            expected_artifact_sha256=context.artifact_sha256, epoch=1)

    token = open_stream(first, "stream_one")
    other_stream = open_stream(first, "stream_two")
    other_context = open_stream(second, "stream_one")

    def rejects(name, action, unchanged):
        before = [owner.checkpoint(item) for item in unchanged]
        try:
            action()
        except (ValueError, TypeError):
            checks[name] = [owner.checkpoint(item) for item in unchanged] == before
        else:
            checks[name] = False
        assert checks[name], name

    for field, value in (("context_id", second.context_id), ("stream_id", "stream_two"),
                         ("owner_id", "another_owner"), ("artifact_sha256", "0" * 64),
                         ("runtime_id", "0" * 64), ("model_id", "0" * 64),
                         ("registry_digest", "0" * 64), ("state_digest", "0" * 64),
                         ("epoch", 2), ("revision", 1)):
        rejects("reject_wrong_" + field,
                lambda f=field, v=value: owner.forecast(replace(token, **{f: v}), 0),
                [token, other_stream, other_context])
    rejects("reject_duplicate_stream", lambda: open_stream(first, "stream_one"), [token, other_context])
    rejects("reject_wrong_open_artifact", lambda: owner.open_stream(first.context_id, "stream_three",
            expected_artifact_sha256=second.artifact_sha256, epoch=1), [token])
    rejects("reject_epoch_rollback", lambda: owner.advance_epoch(first.context_id,
            expected_epoch=1, new_epoch=1), [token])
    rejects("reject_invalid_sensor", lambda: owner.observe(token, 1, "unknown", .1,
            operation_id="bad_sensor"), [token])
    rejects("reject_negative_elapsed", lambda: owner.observe(token, 1, "coarse", -.1,
            operation_id="bad_time"), [token])
    observed, sensor, elapsed = first_observation
    receipt = owner.observe(token, observed, sensor, elapsed, operation_id="once")
    current = receipt.token
    before_retry = owner.call_counts()
    assert owner.observe(token, observed, sensor, elapsed, operation_id="once") == receipt
    checks["exact_retry_has_no_second_model_call"] = owner.call_counts()["observe_attempts"] == before_retry["observe_attempts"]
    rejects("reject_operation_semantic_conflict", lambda: owner.observe(token, -observed, sensor, elapsed,
            operation_id="once"), [current])
    rejects("reject_stale_new_operation", lambda: owner.observe(token, observed, sensor, elapsed,
            operation_id="new_operation"), [current])
    other_before = owner.checkpoint(other_context)
    owner.advance_epoch(first.context_id, expected_epoch=1, new_epoch=2)
    try:
        owner.forecast(current, 0)
    except ValueError:
        checks["old_epoch_invalidated"] = True
    else:
        checks["old_epoch_invalidated"] = False
    fresh = owner.open_stream(first.context_id, "stream_one",
                              expected_artifact_sha256=first.artifact_sha256, epoch=2)
    direct = module.Model.loads(entries[0][1])
    checks["new_epoch_starts_from_original_initial"] = json.loads(owner.checkpoint(fresh))["model_checkpoint"] == json.loads(direct.checkpoint(direct.initial()))
    checks["other_context_survives_epoch_change_exactly"] = owner.checkpoint(other_context) == other_before
    assert all(checks.values())
    return checks, owner.call_counts()
