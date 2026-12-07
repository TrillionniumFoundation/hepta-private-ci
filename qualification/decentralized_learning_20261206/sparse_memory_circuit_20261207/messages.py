"""Bounded Q24 local programs and independent packet receiver."""
import hashlib
import hmac
import json
import struct
import numpy as np

Q = 1 << 24
PROGRAMS = (("instant", 0, 1), ("ema_half", 1, 2), ("ema_7_8", 7, 8),
            ("ema_31_32", 31, 32), ("gated_half", 1, 2),
            ("gated_7_8", 7, 8), ("gated_hold", 1, 1))
POLICIES = ("dense", "periodic8", "rise1", "rise1_retry")
FAULTS = ("normal", "drop_first_event", "delay3")
HEADER = struct.Struct("<4sBBHHH32s32sii")
PACKET_BYTES = HEADER.size + 32
assert PACKET_BYTES == 116


def rounded_divide(value, denominator):
    magnitude = (abs(value) + denominator // 2) // denominator
    return np.where(value < 0, -magnitude, magnitude)


def local_traces(observed, program):
    name, numerator, denominator = program
    if program not in PROGRAMS:
        raise ValueError("unfrozen local program")
    n = len(observed)
    state = np.zeros((n, 7, 2), dtype=np.int64)
    emitted = np.empty((n, 40, 7, 2), dtype=np.int32)
    for step in range(40):
        emitted[:, step] = state
        incoming = observed[:, step].astype(np.int64)
        if name == "instant":
            state = incoming
        elif name.startswith("ema"):
            state = rounded_divide(numerator * state + (denominator - numerator) * incoming,
                                   denominator)
        else:
            active = incoming[:, :, 1] != 0
            decayed = rounded_divide(numerator * state[:, :, 0], denominator)
            state[:, :, 0] = np.where(active, incoming[:, :, 0], decayed)
            state[:, :, 1] = np.maximum(state[:, :, 1], incoming[:, :, 1])
        if np.any(abs(state) > (1 << 31) - 1):
            raise ArithmeticError("local Q24 state overflow")
    active = observed[:, :, :, 1] != 0
    exists = active.any(axis=1)
    first = np.argmax(active, axis=1)
    time = np.arange(40)[None, :, None]
    event = exists[:, None, :] & (time == first[:, None, :] + 1)
    retry = exists[:, None, :] & (time == first[:, None, :] + 2)
    heartbeat = np.broadcast_to(time % 8 == 0, event.shape)
    flags = heartbeat.astype(np.uint16) | (event.astype(np.uint16) << 1) | (retry.astype(np.uint16) << 2)
    return emitted, flags


def send_mask(flags, policy):
    if policy == "dense":
        return np.ones(flags.shape, dtype=bool)
    if policy == "periodic8":
        return (flags & 1) != 0
    if policy == "rise1":
        return (flags & 3) != 0
    if policy == "rise1_retry":
        return (flags & 7) != 0
    raise ValueError("unfrozen policy")


def offline_view(emitted, flags, policy, fault):
    if fault not in FAULTS:
        raise ValueError("unfrozen fault")
    sent = send_mask(flags, policy)
    retained = sent.copy()
    if fault == "drop_first_event":
        retained &= (flags & 2) == 0
    if fault == "delay3":
        retained[:, 37:, :] = False
    last = np.full((len(emitted), 7, 2), 0, dtype=np.int32)
    for step in range(40):
        last = np.where(retained[:, step, :, None], emitted[:, step], last)
    return last, sent.sum(axis=1, dtype=np.int64)


def profile_digest(program, policy, pair):
    value = {"schema": "hepta.research.sparse-memory-circuit.v1",
             "program": list(program), "policy": policy, "pair": list(pair)}
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).digest()


def fixture_key(source):
    return hashlib.sha256(b"public-synthetic-message-key-v1/" + bytes([source])).digest()


def packet(source, sequence, step, flags, scope, profile, values):
    body = HEADER.pack(b"HCM1", source, 7, sequence, step, flags, scope, profile,
                       int(values[0]), int(values[1]))
    return body + hmac.digest(fixture_key(source), body, "sha256")


def receive(raw, scope, profile, allowed, now, last_sequence):
    if len(raw) != PACKET_BYTES:
        raise ValueError("packet length")
    body, tag = raw[:-32], raw[-32:]
    magic, source, destination, sequence, step, flags, actual_scope, actual_profile, a, b = HEADER.unpack(body)
    if source not in allowed:
        raise ValueError("unselected source")
    if not hmac.compare_digest(tag, hmac.digest(fixture_key(source), body, "sha256")):
        raise ValueError("authentication")
    if magic != b"HCM1" or destination != 7 or flags > 7:
        raise ValueError("packet header")
    if actual_scope != scope or actual_profile != profile:
        raise ValueError("packet domain")
    if not 0 <= step <= now < 40 or not 1 <= sequence <= 40:
        raise ValueError("packet time or sequence")
    if sequence <= last_sequence.get(source, 0):
        raise ValueError("packet replay")
    if abs(a) > 3 * Q // 2 or not 0 <= b <= Q:
        raise ValueError("packet state range")
    last_sequence[source] = sequence
    return source, (a, b)


def wire_view(emitted, flags, program, policy, pair, fault, context):
    """Only decoded packet fields can change the receiver's four coordinates."""
    if fault not in FAULTS or len(set(pair)) != 2 or any(x not in range(7) for x in pair):
        raise ValueError("wire request")
    profile = profile_digest(program, policy, pair)
    sent = send_mask(flags, policy)
    sink = np.zeros((len(emitted), 2, 2), dtype=np.int32)
    counts = {"sent": 0, "delivered": 0, "lost": 0, "late": 0, "encoded_bytes": 0}
    stream = hashlib.sha256()
    canaries = []
    for row in range(len(emitted)):
        scope = hashlib.sha256(context + struct.pack("<Q", row)).digest()
        queue = []
        for source in pair:
            sequence = 0
            for step in np.flatnonzero(sent[row, :, source]):
                step = int(step)
                sequence += 1
                raw = packet(source, sequence, step, int(flags[row, step, source]),
                             scope, profile, emitted[row, step, source])
                stream.update(raw)
                counts["sent"] += 1
                counts["encoded_bytes"] += len(raw)
                if row < 2:
                    canaries.append({"episode": row, "source": source, "step": step, "hex": raw.hex()})
                if fault == "drop_first_event" and flags[row, step, source] & 2:
                    counts["lost"] += 1
                    continue
                arrive = step + (3 if fault == "delay3" else 0)
                if arrive >= 40:
                    counts["late"] += 1
                    continue
                queue.append((arrive, source, sequence, raw))
        last_sequence = {}
        for arrive, _, _, raw in sorted(queue):
            source, values = receive(raw, scope, profile, pair, arrive, last_sequence)
            sink[row, pair.index(source)] = values
            counts["delivered"] += 1
    expected, expected_counts = offline_view(emitted, flags, policy, fault)
    expected = expected[:, pair, :]
    if not np.array_equal(sink, expected):
        raise ArithmeticError("wire-only receiver differs from offline Q24 view")
    if counts["sent"] != int(expected_counts[:, pair].sum()):
        raise ArithmeticError("actual wire count differs")
    if counts["delivered"] + counts["lost"] + counts["late"] != counts["sent"]:
        raise ArithmeticError("packet accounting")
    return sink.reshape(len(sink), 4), {**counts, "stream_sha256": stream.hexdigest(),
           "all_receiver_coordinates_bitwise_equal": True}, canaries


def qualify_packet_boundary():
    scope, profile = bytes(32), bytes([1]) * 32
    raw = packet(0, 1, 1, 2, scope, profile, (Q, Q))
    source, values = receive(raw, scope, profile, (0, 1), 1, {})
    assert source == 0 and values == (Q, Q)
    wrong_destination = bytearray(raw[:-32])
    wrong_destination[5] = 6
    wrong_destination = bytes(wrong_destination)
    wrong_destination += hmac.digest(fixture_key(0), wrong_destination, "sha256")
    cases = {
        "wrong_destination_with_valid_tag": (wrong_destination, scope, profile, (0, 1), 1, {}),
        "corrupt_authentication": (raw[:-1] + bytes([raw[-1] ^ 1]), scope, profile, (0, 1), 1, {}),
        "wrong_scope": (raw, bytes([2]) * 32, profile, (0, 1), 1, {}),
        "wrong_profile": (raw, scope, bytes([3]) * 32, (0, 1), 1, {}),
        "unselected_source": (raw, scope, profile, (2, 3), 1, {}),
        "future_packet": (raw, scope, profile, (0, 1), 0, {}),
        "duplicate_sequence": (raw, scope, profile, (0, 1), 1, {0: 1}),
        "truncated_packet": (raw[:-1], scope, profile, (0, 1), 1, {}),
    }
    refused = {}
    for name, args in cases.items():
        try:
            receive(*args)
        except ValueError as exc:
            refused[name] = str(exc)
        else:
            raise AssertionError("unrefused packet: " + name)
    return refused
