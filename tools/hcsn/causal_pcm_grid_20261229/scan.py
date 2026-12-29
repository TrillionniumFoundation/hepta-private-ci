"""Synthetic-only 17-bit grid recovery and transport checks. No waveform files."""
from pathlib import Path
import hashlib
import json
import sys
import tempfile
from collections import Counter

import numpy as np
import scipy

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "causal_pcm_20261229"))
import packet as p

A, Q = 1 << 17, 1 << 24
SEED = 20261229
BATCH = 32768


def require(ok, why):
    if not ok:
        raise ArithmeticError(why)


def cases():
    rng = np.random.default_rng(SEED)
    for _ in range(32):
        yield "iid", rng.integers(0, A, (BATCH, 2), dtype="i8")
    full = np.arange(A, dtype="i8")
    for fixed in (0, 1, A-2, A-1, A//2-1, A//2):
        for axis in range(2):
            pairs = np.column_stack((full, full))
            pairs[:, axis] = fixed
            name = "boundary" if fixed in (0, 1, A-2, A-1) else "center"
            for block in np.split(pairs, A//BATCH):
                yield name, block
    for u in (0, A-256):
        for v in (0, A-256):
            ids = np.arange(256*256, dtype="i8")
            for block in np.split(np.column_stack((u+ids//256, v+ids%256)), 2):
                yield "corners", block


def scans(op):
    out = {}
    stream = hashlib.sha256()
    for i, (name, pairs) in enumerate(cases()):
        L = 32 if i % 2 == 0 else 64
        words = pairs.reshape(-1, 2*L)
        state = p.event(words, op)
        blob = p.to_wire(state)
        require(len(blob) == 6*len(pairs), "wire length")
        stream.update(blob)
        reread = p.from_wire(blob, L)
        require(np.array_equal(reread, state), "transport")
        original, error = p.read_event(reread)
        require(np.array_equal(original, words) and error < .5, "grid inverse")
        s = state.reshape(-1, 2)
        h = .64 + .32*(pairs[:, 0]+.5)/A
        t = .35 + .60*(pairs[:, 1]+.5)/A
        ref = np.column_stack(p.forward(h, t))
        residual = s-Q*ref
        require(residual.min() > -1.51 and residual.max() < .51, "quantization envelope")
        g = out.setdefault(name, dict(pairs=0, recovered_pairs=0,
            min_state_ba=[Q, Q], max_state_ba=[0, 0], peak_word_error=0.,
            min_error_Q_ba=[0., 0.], max_error_Q_ba=[0., 0.]))
        g["pairs"] += len(pairs)
        g["recovered_pairs"] += len(pairs)
        g["peak_word_error"] = max(g["peak_word_error"], error)
        g["min_state_ba"] = np.minimum(g["min_state_ba"], s.min(0)).tolist()
        g["max_state_ba"] = np.maximum(g["max_state_ba"], s.max(0)).tolist()
        g["min_error_Q_ba"] = np.minimum(g["min_error_Q_ba"], residual.min(0)).tolist()
        g["max_error_Q_ba"] = np.maximum(g["max_error_Q_ba"], residual.max(0)).tolist()
    require(sum(g["pairs"] for g in out.values()) == op.report["pairs"], "native count")
    return dict(sets=out, wire_sha256=stream.hexdigest(), native=op.report)


def transport():
    rng = np.random.default_rng(SEED+1)
    words = rng.integers(0, A, (1, 128), dtype="i8")
    state = p.event(words)
    reasons = Counter()
    valid = []
    for index in range(64):
        single = state[:, index:index+1].copy()
        for col in range(2):
            for bit in range(24):
                changed = single.copy()
                changed[0, 0, col] ^= 1 << bit
                try:
                    guess, _ = p.read_event(changed)
                except ValueError as err:
                    reasons[str(err)] += 1
                    continue
                require(np.array_equal(p.event(guess), changed), "reencode")
                orig = words[:, 2*index:2*index+2]
                require(not np.array_equal(orig, guess), "distinct")
                valid.append(dict(input=orig[0].tolist(), output=guess[0].tolist(),
                    before=single[0, 0].tolist(), after=changed[0, 0].tolist(),
                    column=col, bit=bit))
    require(len(valid)+sum(reasons.values()) == 64*48, "flips")
    replacement = words.copy()
    replacement[0, 0] = (replacement[0, 0]+1) % A
    updated = p.event(replacement)
    require(np.array_equal(updated[:, 1:], state[:, 1:]) and
            np.array_equal(p.read_event(updated)[0], replacement), "substitution")
    # Framing alone does not specify L or enforce packet validity.
    wire = p.to_wire(state)
    reframe = p.from_wire(wire, 32)
    require(np.array_equal(p.read_event(reframe)[0], words.reshape(2, 64)), "framing")
    # The concrete first case also arises inside a numerically valid
    # payload at either width. Equal-amplitude zeros occupy distinct bins.
    require(len(valid) > 0, "example missing")
    changed_packet = {}
    for L in (32, 64):
        packet = np.empty((1, 2*L), dtype="i8")
        packet[0, :2] = valid[0]["input"]
        packet[0, 2:] = (15 << 12) + np.arange(2*L-2)
        before = p.decompress_packet(packet)
        state = p.event(packet)
        state[0, 0, valid[0]["column"]] ^= 1 << valid[0]["bit"]
        after = p.decompress_packet(p.read_event(state)[0])
        require(not np.array_equal(before, after), "payload example")
        changed_packet[L] = float(abs(after-before).max())
    return dict(pairs=64, flips=64*48, rejected=dict(reasons),
                changed_packet_max_abs_sample=changed_packet,
                accepted_other_codes=len(valid), first_example=valid[:1],
                replacement_accepted=True, changed_L_also_parses=True)


def packets():
    rng = np.random.default_rng(SEED+2)
    x = np.zeros((8, 4096), dtype="d")
    x[1] = 1.
    x[2] = -1.
    x[3, 0] = 1.
    x[4, -1] = -1.
    x[5] = (-1.)**np.arange(4096)
    x[6:] = rng.uniform(-1, 1, (2, 4096))
    results = {}
    for L in (32, 64):
        w = p.compress_packet(x, 2*L)
        s = p.event(w)
        y, _ = p.read_event(p.from_wire(p.to_wire(s), L))
        require(np.array_equal(w, y), "packet inversion")
        z = p.decompress_packet(y)
        require(np.array_equal(p.decompress_packet(w), z), "direct identity")
        require(not np.array_equal(x, z), "lossy examples")
        # A nonzero low-energy residual can be discarded by gain quantization.
        tiny = np.zeros_like(x[:1])
        tiny[:, :1024] = 2.**-48
        require(np.array_equal(p.compress_packet(tiny, 2*L), w[:1]), "lossy collision")
        invalid = w.copy()
        invalid[:, 1] = (31 << 12) | (invalid[:, 1] & 4095)
        repeated = w.copy()
        repeated[:, 1] = repeated[:, 2]
        negative = s.copy()
        negative[0, 0, 1] = -1
        large = s.copy()
        large[0, 0, 1] = Q
        checks = dict(
            high_word=lambda: p.event(np.full_like(w, A)),
            low_word=lambda: p.event(-1-np.zeros_like(w)),
            odd_word=lambda: p.event(w[:, :-1]),
            wrong_dtype=lambda: p.read_event(s.astype("d")),
            wrong_dimension=lambda: p.read_event(s[:, :, 1]),
            negative=lambda: p.read_event(negative),
            large=lambda: p.read_event(large),
            off_grid=lambda: p.read_event(np.zeros_like(s)),
            short_wire=lambda: p.from_wire(p.to_wire(s)[:-1], L),
            empty_wire=lambda: p.from_wire(b"", L),
            wrong_L=lambda: p.from_wire(p.to_wire(s), 31),
            wrong_slots=lambda: p.to_wire(s[:, :-1]),
            reserved_amplitude=lambda: p.decompress_packet(p.read_event(p.event(invalid))[0]),
            repeated_address=lambda: p.decompress_packet(p.read_event(p.event(repeated))[0]))
        failures = {}
        for name, fn in checks.items():
            try:
                fn()
            except ValueError as err:
                failures[name] = str(err)
            else:
                raise ArithmeticError("accepted "+name)
        results[L] = dict(rows=len(x), equal_direct_17=True, zero_and_tiny_same_words=True,
                          rejected=failures)
    return results


if __name__ == "__main__":
    require((Q, A) == (p.Q, p.ALPHABET), "constants")
    with tempfile.TemporaryDirectory() as tmp:
        report = dict(seed=SEED, numpy=np.__version__, scipy=scipy.__version__,
                      scans=scans(p.Native(tmp)), transport=transport(), packets=packets())
    print(json.dumps(report, indent=2, sort_keys=True, allow_nan=False))
