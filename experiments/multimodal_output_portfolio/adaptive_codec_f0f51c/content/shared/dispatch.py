"""Request-scoped bridge. The caller owns observations. The service never gets a target."""

import hashlib
import struct

import numpy as np
from counterfactual import known
from delivery import append, decode, encode
from media import SCRIPTS, Outputs
from native import from_words, vector, wire

from backward import CAPS, N
from portfolio import BUDGETS, COST, MASK, MENU, ROUNDING, columns
from visual import blended_visual

EMIT = 24640
REFINE = 60672
BEGIN = 60712
SLICES = (slice(0, 1), slice(65, 129), slice(1, 65), slice(129, 385))
FIELDS = ("script", "image", "audio", "video")


def header(model, n):
    return b"NDUS0001" + wire(model, n)[8:]


def receive(proc, n):
    data = proc.stdout.read(n)
    if len(data) != n:
        raise ValueError("short reply")
    return data


def read_words(proc):
    a = np.frombuffer(receive(proc, 8 * 385), dtype="<f8")
    if not np.isfinite(a).all():
        raise ValueError("nonfinite output")
    return a


def covariates(obs, letter, a):
    return np.r_[
        known(obs)[0],
        abs(letter),
        np.log1p(abs(a[0])),
        np.sign(a[0]),
        a[1:65].mean(),
        a[1:65].std(),
        np.sqrt(np.mean(a[65:] ** 2)),
    ]


def ranked(law, b, z, order):
    # Only observed features, at most two grants. Return the best feasible
    # immediate delivery and the value of continuing with one named grant.
    if not order:
        values = law.start(z[0][None])[0]
        offset = N + BUDGETS.index(b) * 2
        g = int(np.argmax(values[offset : offset + 2])) + 1
        return 0, 0.0, g, float(values[offset + g - 1])
    if len(order) == 1:
        g = order[0]
        values = law.one[g](np.r_[z[0], z[g]][None])[0]
        ids = columns(b, g)
        j = int(ids[values[ids].argmax()])
        if b in CAPS:
            return j, float(values[j]), 3 - g, float(values[N + CAPS.index(b)])
        return j, float(values[j]), 0, 0.0
    scores = law.two(np.r_[z[0], z[1], z[2]][None])[0]
    ids = columns(b, 3)
    j = int(ids[scores[ids].argmax()])
    return j, float(scores[j]), 0, 0.0


def physical_outputs(obs, letter, inputs, final, src):
    chosen = []
    for block, channel, name in zip(SLICES, src, FIELDS, strict=True):
        np.testing.assert_array_equal(final[block], inputs[channel][block])
        # Each decoder uses the phase or final visual frame of its own grant.
        # Use the selected values supplied by the Rust final dense rows.
        chosen.append(getattr(from_words(obs[channel], letter, final), name))
    return Outputs(chosen[0], chosen[2], chosen[3], chosen[1], np.empty(0), np.empty(0))


def packet_digests(proc, payload):
    # The NDU owner ABI is text, audio, image, video, unlike the local codec.
    ordered = [payload[i] for i in (0, 2, 1, 3)]
    for data in ordered:
        proc.stdin.write(struct.pack("<I", len(data)))
        proc.stdin.write(data)
    proc.stdin.flush()
    version, left, used = struct.unpack("<QQQ", receive(proc, 24))
    digests = receive(proc, 128)
    if digests != b"".join(hashlib.sha256(data).digest() for data in ordered):
        raise ValueError("digest mismatch")
    return version, left, used, digests


def deliver(
    proc,
    gate,
    b,
    initial,
    letter,
    read,
    stats,
    policy,
    *,
    scripts=SCRIPTS,
    normalize=None,
    visual=None,
):
    if visual is not None and normalize is not None:
        raise ValueError("incompatible offers")
    if type(b) is not int or b not in BUDGETS:
        raise ValueError("budget")
    obs = {0: initial}
    known_x = {}
    heads = {}
    path = []
    prior = bytes(32)
    remaining = EMIT + (1 if b == 5 else 2) * REFINE
    channel = 0
    proc.stdin.write(bytes([b]))
    while True:
        proc.stdin.write(vector(obs[channel], *stats, letter).astype("<f8").tobytes())
        proc.stdin.flush()
        v = read_words(proc)
        heads[channel] = v
        digest = receive(proc, 32)
        if digest == prior or not any(digest):
            raise ValueError("unchanged latent binding")
        prior = digest
        if struct.unpack("<Q", receive(proc, 8))[0] != remaining:
            raise ValueError("account disagreement")
        known_x[channel] = covariates(obs[channel], letter, v)
        if visual is not None and channel == 2 and visual.needs_message():
            visual.observe(obs, heads, letter, known_x)
        j, send_value, g, buy_value = policy(b, known_x, tuple(path))
        action = MENU[j]
        if action.mask != sum(path) or action.cost > b:
            raise ValueError("bad fallback")
        if g and (g not in (1, 2) or g in path or 2 * (sum(path) + g) > b):
            raise ValueError("unauthorized continuation")
        if gate(sum(path), b, action.source) != action.cost:
            raise ValueError("HIA refused")
        # A policy can discard an identical proposed revision before submission.
        # This cannot affect a purchase or change the first decision to emit.
        if normalize is not None and not (g and buy_value > send_value + ROUNDING):
            proposed = j
            j = normalize(proposed, obs, letter, heads)
            if type(j) is not int or j not in range(len(MENU)):
                raise ValueError("normalization outside menu")
            new = MENU[j]
            if (
                new.mask != action.mask
                or any(
                    after not in (0, before)
                    for before, after in zip(action.source, new.source, strict=True)
                )
                or new.cost > action.cost
                or gate(sum(path), b, new.source) != new.cost
            ):
                raise ValueError("invalid source substitution")
            for name, before, after in zip(
                FIELDS, action.source, new.source, strict=True
            ):
                if before != after:
                    a = getattr(from_words(obs[before], letter, heads[before]), name)
                    c = getattr(from_words(obs[after], letter, heads[after]), name)
                    if not np.array_equal(a, c):
                        raise ValueError("content drift")
            action = new
        # Both options are cost-inclusive. The ledger applies its own 1e-12
        # tolerance. Stop if the selected deployed policy would disagree.
        proc.stdin.write(
            struct.pack("<Bdd4B", g, send_value, buy_value, *action.source)
        )
        proc.stdin.flush()
        grant = receive(proc, 1)[0]
        intended = g if g and buy_value > send_value + ROUNDING else 0
        if grant != intended:
            raise ValueError("ledger and fitted actions differ")
        if grant == 0:
            break
        path.append(grant)
        obs[grant] = append(initial, grant, read(grant))
        channel = grant
        remaining -= REFINE
    last_mask, cost = receive(proc, 2)
    if last_mask != MASK[j] or cost != COST[j]:
        raise ValueError("payment mismatch")
    final = read_words(proc)
    out = physical_outputs(obs, letter, heads, final, action.source)
    if visual is not None:
        out = blended_visual(visual, obs, heads, letter, action.source, out)
    payload = encode(out, scripts=scripts)
    version, left, used, digests = packet_digests(proc, payload)
    if (version, left, used) != (
        len(path) + 1,
        remaining - EMIT,
        BEGIN + len(path) * REFINE + EMIT,
    ):
        raise ValueError("seal mismatch")
    decoded = decode(payload, scripts=scripts)
    for name, a in zip(FIELDS, decoded, strict=True):
        np.testing.assert_array_equal(a, getattr(out, name))
    return j, tuple(path), out, digests, used, known_x
