"""Provenance-checked bridge from MemoryBank through the actual HIA selector."""

from dataclasses import asdict

import numpy as np

from . import memory
from .hia_memory import NativeMatcher, NATIVE_SHA256, Q, pack_key


def query_hia(bank, scope_id, key32, now, source_frontiers, *, native, budget=4096):
    """Return native-selected V only after source/lifecycle and parity checks.

    This strict profile requires the whole bank to have binary keys and exactly
    representable signed Q24 values. Local handle tables are not authentication.
    """
    if not isinstance(native, NativeMatcher):
        raise TypeError("an actual NativeMatcher with return retention is required")
    expected = memory.query(bank, scope_id, key32, now, source_frontiers)
    evidence = dict(
        backend="hia-binary-q24-v1", native_sha256=NATIVE_SHA256, native_calls=0
    )
    if expected["status"] != "Hit":
        return expected | evidence
    scaled = bank.V.astype(np.float64) * Q
    try:
        pack_key(key32)
        for key in bank.K:
            pack_key(key)
        if np.any(scaled != np.trunc(scaled)):
            raise ValueError("bank values are not exactly representable as Q24")
    except ValueError as error:
        return (
            expected
            | evidence
            | dict(
                status="UnsupportedProfile",
                value32=None,
                selected=None,
                profile_error=str(error),
            )
        )
    scopes = {
        name: i for i, name in enumerate(sorted({r.scope_id for r in bank.metadata}))
    }
    sources = {
        name: i for i, name in enumerate(sorted({r.source_id for r in bank.metadata}))
    }
    # The original query above checks actual source revisions and content digests.
    # These collision-free local IDs only encode its validated metadata strings.
    active = [
        not r.revoked and (r.expires_at is None or now < r.expires_at)
        for r in bank.metadata
    ]
    before = native.calls
    chosen = native.select(
        bank.K,
        [tuple(int(x) for x in row) for row in scaled],
        [scopes[r.scope_id] for r in bank.metadata],
        [sources[r.source_id] for r in bank.metadata],
        active,
        key32=key32,
        scope=scopes[scope_id],
        source=sources[expected["selected"]["source_id"]],
        budget=budget,
    )
    evidence["native_calls"] = native.calls - before
    if chosen["status"] != "Hit":
        return (
            expected
            | evidence
            | dict(status=chosen["status"], value32=None, selected=None)
        )
    value = np.asarray(chosen["value_q24"], dtype=memory.F32) / np.float32(Q)
    if asdict(bank.metadata[chosen["index"]]) != expected[
        "selected"
    ] or not np.array_equal(value, expected["value32"]):
        raise ArithmeticError("native selection differs from independent Python query")
    actual = np.frombuffer(value.tobytes(), dtype=memory.F32)
    return expected | evidence | dict(value32=actual, native_row_index=chosen["index"])
