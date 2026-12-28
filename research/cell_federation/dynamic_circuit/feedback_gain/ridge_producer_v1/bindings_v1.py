"""Recompute content bindings and exact integer checks, never a second solver."""
import struct

from .codec_v1 import (
    DRIVE_PROFILE, Q, Q12_PROFILE, QUERY_BYTES, RIDGE_PROFILE, S, SOLVER_PROFILE,
    digest, require, words)

EDIT_PROFILE = b"hepta.memory.quantized-head-edit.v1:hidden=original-q12;affine-feature=hidden/4096;affine-weight=word/4096;affine-target=logit/16777216;weight-round=half-up-exact-half-threshold;i16-overflow=reject;preserve-logits=exact;replace-logits=declared-integer-tolerance;whole-head-drift=integer;max-hidden=256;max-bits=16;max-rows=512"


def prelabel_source_binding(request, prelabel_raw, targets):
    return digest(b"hepta.memory-ridge.producer-observed-source.v2\0"
        + bytes.fromhex(request["candidate_source_recipe"])
        + bytes.fromhex(digest(prelabel_raw))
        + bytes.fromhex(request["observation_id"])
        + b"".join(value.to_bytes(8, "little", signed=True) for value in targets)
        + (1).to_bytes(2, "little"))


def snapshots(request, source, source_binding, targets):
    selected = request["source"]["selected"]
    epoch_parts = (request["epoch_id"], selected["encoder_digest"],
        selected["preprocessor_digest"], request["target_projection_digest"],
        request["objective_digest"], request["candidate_source_recipe"])
    epoch = digest(RIDGE_PROFILE+Q12_PROFILE+DRIVE_PROFILE+bytes.fromhex(digest(source))
        + b"".join(bytes.fromhex(value) for value in epoch_parts)
        + Q.to_bytes(8, "little")+(1).to_bytes(8, "little"))
    observation = digest(b"hepta.memory.ridge.observation.v1\0"
        + bytes.fromhex(epoch)+bytes.fromhex(request["observation_id"])
        + bytes.fromhex(source_binding)+(1).to_bytes(2, "little")+QUERY_BYTES
        + b"".join(value.to_bytes(8, "little", signed=True) for value in targets))
    prefix = b"hepta.memory.ridge.contribution-set.v1\0"+bytes.fromhex(epoch)
    before = dict(epoch_binding=epoch, contribution_set=digest(prefix+(0).to_bytes(8, "little")),
        revision=0, active_identities=0, lifetime_identities=0, statistics_bytes=192)
    after = dict(epoch_binding=epoch, contribution_set=digest(prefix+(1).to_bytes(8, "little")
        + bytes.fromhex(request["observation_id"])+b"\x01"+bytes.fromhex(observation)),
        revision=1, active_identities=1, lifetime_identities=1, statistics_bytes=192)
    return before, after


def hard_guard_binding(request, source, targets):
    dimensions = b"".join(value.to_bytes(8, "little") for value in (8, 1, 4))
    source_digest = bytes.fromhex(digest(source))
    state = digest(b"hepta.memory.frozen-features.v1"+source_digest+Q12_PROFILE+dimensions)
    decoder = digest(b"hepta.memory.nonnegative-bit.v1"+Q12_PROFILE+dimensions)
    bindings = (digest(source), request["source"]["selected"]["encoder_digest"],
        request["objective_digest"], digest(EDIT_PROFILE), digest(Q12_PROFILE),
        digest(DRIVE_PROFILE), state, decoder)
    raw = b"hepta.memory.integer-edit-request.v1\0"
    raw += b"".join(bytes.fromhex(value) for value in bindings)+dimensions
    raw += struct.pack("<dqqQ", 3/S, 4*S, 2*S, 1)
    raw += b"hepta.memory.edit-input.q12.v1\0"+(8).to_bytes(8, "little")+QUERY_BYTES
    raw += b"\x01"+(4).to_bytes(8, "little")
    raw += b"".join(value.to_bytes(8, "little", signed=True) for value in targets)
    return digest(raw)


def proposal_binding(request, source, after, hard_guard):
    return digest(b"hepta.memory.ridge.proposal-request.v1\0"+SOLVER_PROFILE
        + bytes.fromhex(after["epoch_binding"])+bytes.fromhex(after["contribution_set"])
        + (1).to_bytes(8, "little")+bytes.fromhex(digest(source))
        + request["source"]["selected"]["generation"].to_bytes(8, "little")
        + (24*Q).to_bytes(16, "little", signed=True)+bytes.fromhex(hard_guard))


def integer_candidate(source, candidate, targets):
    before, after = words(source), words(candidate)
    require(after[:9] == before[:9], "ridge_actual_candidate_feature_map")
    # The registered real hidden activation is S. This is a direct integer
    # artifact/receipt check; it does not call the native model or fit a head.
    prior = [S*(before[9+k]+before[13+k]) for k in range(4)]
    actual = [S*(after[9+k]+after[13+k]) for k in range(4)]
    square_words = sum((new-old)**2 for old, new in zip(before[9:], after[9:]))
    data = sum((value-target)**2 for value, target in zip(actual, targets))
    anchor = Q*square_words
    objective = dict(data=str(data), anchor=str(anchor), total=str(data+anchor))
    raw_bounds = [S*(abs(after[9+k]-before[9+k])+abs(after[13+k]-before[13+k]))
                  for k in range(4)]
    value = lambda logits: sum(1 << k for k, item in enumerate(logits) if item >= 0)
    constraint = dict(input_digest=digest(b"hepta.memory.edit-input.q12.v1\0"
        + (8).to_bytes(8, "little")+QUERY_BYTES), source_logits_q24=prior,
        target_logits_q24=targets, candidate_logits_q24=actual,
        source_value=value(prior), candidate_value=value(actual),
        maximum_absolute_residual_q24=max(abs(a-b) for a, b in zip(actual, targets)))
    return objective, raw_bounds, constraint, square_words
