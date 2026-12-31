"""Independent malformed-codec and consumer-contract probes for the new ABI."""

from dataclasses import FrozenInstanceError, replace
import hashlib
import struct

import torch

from .exact_state import (ExactQ48State, Q48Profile, SCALE, MAX_STATE, MAX_MODES, MAX_WORDS,
                          STATE_HEADER, PROFILE_HEADER, MODE_RECORD)
from .exact_inference_adapter import SOURCE_SHA256
from .inference_adapter import IMAGE_SHA256


def boundary_profile(model):
    model.rates = torch.tensor([.75 / 4097], dtype=torch.float64)
    model.weights = torch.ones(1, dtype=torch.float64)
    model.dt = 4097 / SCALE


def codec_fixture():
    profile = Q48Profile.create([.1 * (i + 1) for i in range(7)], [1 / 7] * 7,
                               .125, IMAGE_SHA256, SOURCE_SHA256)
    return ExactQ48State(profile, 1, 1, (0, 1, (1 << 24) - 1, (1 << 53) - 1, 1 << 53, MAX_STATE - 1, MAX_STATE))


def codec_roundtrip():
    state = codec_fixture()
    encoded = state.encode()
    restored = ExactQ48State.decode(encoded, expected_profile=state.profile, expected_shape=state.shape)
    if restored.words != state.words or restored.encode() != encoded:
        raise AssertionError("codec changed an exact word or canonical byte")
    try:
        restored.words = (0,)
    except FrozenInstanceError:
        pass
    else:
        raise AssertionError("state is mutable")
    return {"words": list(restored.words), "bytes": len(encoded), "sha256": hashlib.sha256(encoded).hexdigest(),
            "profile_fingerprint": state.profile.fingerprint, "immutable": True}


def codec_rejection(name):
    state = codec_fixture()
    raw = bytearray(state.encode())
    header = list(STATE_HEADER.unpack_from(raw))
    ph = list(PROFILE_HEADER.unpack_from(raw, STATE_HEADER.size))
    offset = STATE_HEADER.size + PROFILE_HEADER.size
    first = list(MODE_RECORD.unpack_from(raw, offset))
    expected_profile = expected_shape = None
    if name in ("version", "flags", "zero_batch", "count_over_cap", "count_mismatch"):
        index, value = {"version": (1, 2), "flags": (2, 1), "zero_batch": (3, 0),
                        "count_over_cap": (7, MAX_WORDS + 1), "count_mismatch": (7, 8)}[name]
        header[index] = value
        STATE_HEADER.pack_into(raw, 0, *header)
    elif name == "truncated": raw = raw[:-1]
    elif name == "trailing_bytes": raw.extend(b"x")
    elif name == "integrity": raw[-1] ^= 1
    elif name == "out_of_range_word": struct.pack_into("<Q", raw, STATE_HEADER.size + header[6], MAX_STATE + 1)
    elif name == "duplicate_mode_id": first[0] = 1; MODE_RECORD.pack_into(raw, offset, *first)
    elif name == "coefficient_mismatch": first[3] -= 1; MODE_RECORD.pack_into(raw, offset, *first)
    elif name == "nan_rate": first[1] = float("nan"); MODE_RECORD.pack_into(raw, offset, *first)
    elif name == "zero_dt": ph[4] = 0.; PROFILE_HEADER.pack_into(raw, STATE_HEADER.size, *ph)
    elif name == "fraction_bits": ph[2] = 47; PROFILE_HEADER.pack_into(raw, STATE_HEADER.size, *ph)
    elif name == "expected_shape": expected_shape = (1, 7, 1)
    elif name in ("expected_image", "expected_mode_order", "expected_weights"):
        changes = {"expected_image": {"image_sha256": "0" * 64},
                   "expected_mode_order": {"mode_ids": tuple(reversed(state.profile.mode_ids))},
                   "expected_weights": {"weights": (0., *state.profile.weights[1:])}}[name]
        expected_profile = replace(state.profile, **changes)
    else: raise ValueError("unknown malformed-codec probe")
    if name not in ("truncated", "trailing_bytes", "integrity"):
        raw[-32:] = hashlib.sha256(raw[:-32]).digest()
    try:
        ExactQ48State.decode(bytes(raw), expected_profile=expected_profile, expected_shape=expected_shape)
    except (ValueError, TypeError) as error:
        return {"rejected": True, "message": str(error)}
    raise AssertionError("invalid checkpoint accepted")


def cap_case(model, name):
    try:
        if name == "profile_mode_cap":
            Q48Profile.create([1.] * (MAX_MODES + 1), [1.] * (MAX_MODES + 1), .125, IMAGE_SHA256, SOURCE_SHA256)
        else:
            with torch.no_grad():
                model.memory(torch.zeros(10000, 1, 1, dtype=torch.float64), None)
    except ValueError as error:
        return {"rejected": True, "message": str(error)}
    raise AssertionError("bounded factory accepted oversized state/profile")


def consumer_rejection(model, name):
    profile = model.memory_profile()
    initial = ExactQ48State(profile, 1, 1, (0,) * len(profile.mode_ids))
    drive = torch.zeros(1, 1, 1, dtype=torch.float64)
    if name == "nonzero_f64": initial = torch.ones(1, 1, len(profile.mode_ids), dtype=torch.float64)
    elif name == "shape": initial = ExactQ48State(profile, 2, 1, initial.words * 2)
    elif name in ("image_binding", "source_binding", "mode_binding", "weights_binding", "dt_binding"):
        if name == "dt_binding":
            other = Q48Profile.create(profile.rates, profile.weights, .25, IMAGE_SHA256, SOURCE_SHA256)
        else:
            changes = {"image_binding": {"image_sha256": "0" * 64}, "source_binding": {"source_sha256": "0" * 64},
                       "mode_binding": {"mode_ids": tuple(reversed(profile.mode_ids))},
                       "weights_binding": {"weights": (profile.weights[0] + .1, *profile.weights[1:])}}[name]
            other = replace(profile, **changes)
        initial = replace(initial, profile=other)
    elif name == "output_bound":
        boundary_profile(model)
        initial = ExactQ48State(model.memory_profile(), 1, 1, (MAX_STATE,))
        drive.fill_(1.)
    elif name != "grad_enabled": raise ValueError("unknown consumer probe")
    before = model.native_calls
    try:
        with torch.enable_grad() if name == "grad_enabled" else torch.no_grad():
            model.memory(drive, initial)
    except (ValueError, RuntimeError, TypeError) as error:
        if model.native_calls != before:
            raise AssertionError("rejected state reached native execution")
        return {"rejected": True, "message": str(error), "native_calls": 0}
    raise AssertionError("incompatible carried state accepted")
