"""Offline synthetic-only integration checks. Existing lexical table is read-only."""
import argparse
from dataclasses import asdict, replace
from hashlib import sha256
import json
from pathlib import Path
from stat import S_IMODE
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
import wave

import numpy as np
import wire as w
import session

c = w.codec
SEED = 20261230
CHANGE = [
    (1, 0, 16, [18808, 116902], [19668, 113373]),
    (9, 1, 3, [110210, 116360], [110211, 116360]),
    (31, 0, 8, [9099, 22698], [9094, 22708]),
    (40, 0, 16, [57669, 70198], [56066, 73240]),
]


def ensure(ok, message):
    if not ok:
        raise AssertionError(message)


def odm(path):
    return S_IMODE(path.stat().st_mode)


def synth(path, values, channels=1, rate=8000):
    with wave.open(str(path), "wb") as f:
        f.setparams((channels, 2, rate, len(values)//channels, "NONE", "not compressed"))
        f.writeframes(values.astype("<i2").tobytes())


def bad(root, raw, expected, binding=None):
    source = root / "proposal.hpcm"
    source.write_bytes(raw)
    dst = root / "must-not-open"
    with patch.object(c, "from_wire", side_effect=AssertionError("state opened")), \
         patch.object(w, "destination", side_effect=AssertionError("output opened")):
        try:
            w.decode(source, dst, expected, binding)
        except ValueError as err:
            ensure(not dst.exists(), "early output")
            return str(err)
    raise AssertionError("unexpected acceptance")


def collisions(root, L, binding):
    rng = np.random.default_rng(SEED)
    pairs = rng.integers(0, c.ALPHABET, (64, 2), dtype="i8")
    results = []
    with w.live(binding) as bound:
        first = w.header(w.BLOCK, L, bound)
    for idx, col, bit, old, new in CHANGE:
        ensure(pairs[idx].tolist() == old, "grid case")
        words = np.empty((1, 2*L), dtype="i8")
        words[0, :2] = old
        words[0, 2:] = (15 << 12) + np.arange(2*L-2)
        original = c.event(words)
        altered = original.copy()
        altered[0, 0, col] ^= 1 << bit
        after = c.read_event(altered)[0]
        ensure(after[0, :2].tolist() == new, "alternate grid case")
        delta = abs(c.decompress_packet(after)-c.decompress_packet(words)).max()
        ensure(delta > 0, "alternate packet")
        good = first+c.to_wire(original)
        wrong = first+c.to_wire(altered)
        ensure(sum((a ^ b).bit_count() for a, b in zip(good, wrong, strict=True)) == 1,
               "single-bit")
        expected = w.Expected(sha256(good).hexdigest(), w.VERSION, L)
        ok = root / "case.hpcm"
        ok.write_bytes(good)
        w.decode(ok, root / f"accepted-{L}-{idx}", expected, binding)
        why = bad(root, wrong, expected, binding)
        ensure(why == "external digest mismatch", "alternate rejection")
        results.append(dict(pair=idx, column=col, bit=bit, before=old, after=new,
                            peak_change=float(delta), refused=why))
    return results


def verify_audio(root, x, src, L):
    dst = root / f"audio-{L}"
    expected = w.encode(src, dst, L)
    packet = dst / "audio.hpcm"
    raw = packet.read_bytes()
    ensure(odm(dst) == 0o700 and odm(packet) == 0o600, "private encoded")
    ensure(expected == w.Expected(sha256(raw).hexdigest(), w.VERSION, L), "external match")
    size = 6*L
    head = raw[:w.HEADER.size]
    body = raw[len(head):]
    ensure(len(body) == 3*size, "three frames")
    restored = root / f"decoded-{L}"
    stats = w.decode(packet, restored, expected)
    wav = restored / "reconstructed.wav"
    ensure(odm(restored) == 0o700 and odm(wav) == 0o600, "private output")
    with wave.open(str(wav), "rb") as f:
        ensure((f.getnchannels(), f.getsampwidth(), f.getframerate(), f.getnframes())
               == (1, 2, 8000, len(x)), "wave shape")
        got = f.readframes(len(x))
    mat = np.zeros((3, 4096), dtype="d")
    mat.flat[:len(x)] = x/32768.
    words = c.compress_packet(mat, L*2)
    ensure(body == c.to_wire(c.event(words)), "exact transport")
    target = np.rint(32768*c.decompress_packet(words).ravel()[:len(x)])
    ensure(got == np.clip(target, -32768, 32767).astype("<i2").tobytes(), "direct 17")
    ensure(stats["clipped_samples"] == int((abs(np.clip(target, -32768, 32767)-target)>0).sum()),
           "clip count")
    for f, args in ((w.encode, (src, dst, L)), (w.decode, (packet, restored, expected))):
        try:
            f(*args)
        except FileExistsError:
            pass
        else:
            raise AssertionError("overwrote result")
    ensure(raw == packet.read_bytes(), "overwrote wire")
    a, b, d = body[:size], body[size:2*size], body[2*size:]
    ensure(len(set((a,b,d))) == 3, "distinct frames")
    cases = dict(swapped=head+b+a+d, repeated=head+a+a+d, concat=raw+raw,
                 erased=head+a+d, short=raw[:-1], inserted=head+a+b+b+d,
                 mixed=head+a[:size//2]+b[size//2:]+b+d, rotated=head+d+a+b)
    refused = {key:bad(root, payload, expected) for key, payload in cases.items()}
    ensure(set(refused.values()) == {"external digest mismatch"}, "order")
    # Structural rejection is also tested with a matching digest.
    for label, payload in (("extra_frame", raw+a), ("cut", raw[:-1])):
        exp = replace(expected, sha256=sha256(payload).hexdigest())
        refused[label] = bad(root, payload, exp)
        ensure(refused[label] == "wire length", "dimension")
    for key, value in dict(wrong_version=replace(expected, version="v0"),
                           wrong_L=replace(expected, L=96-L),
                           wrong_sha=replace(expected, sha256="0"*64),
                           missing_sha=replace(expected, sha256=""),
                           no_expectation=None).items():
        refused[key] = bad(root, raw, value)
    # Exhaust every single bit in this entire three-frame packet plus header.
    bound = (b"", 0, bytes(32))
    flips = 0
    for i in range(len(raw)):
        for bit in range(8):
            copy = bytearray(raw)
            copy[i] ^= 1 << bit
            try:
                w._verify(bytes(copy), expected, bound)
            except ValueError as err:
                ensure(str(err) == "external digest mismatch", "all flips")
                flips += 1
    ensure(flips == 8*len(raw), "flip count")
    # A malformed grid that matches the supplied digest reaches the lower-level
    # checker. No output file is retained after an ordinary decoding exception.
    invalid = head+a+b+bytes(size)
    invalid_path = root / "invalid-grid.hpcm"
    invalid_path.write_bytes(invalid)
    out = root / "failure"
    try:
        w.decode(invalid_path, out, replace(expected, sha256=sha256(invalid).hexdigest()))
    except ValueError:
        ensure(not out.exists(), "partial reconstruction")
    else:
        raise AssertionError("accepted invalid grid")
    return dict(header_bytes=len(head), payload_bytes=len(body), samples=stats,
                direct_s16_identical=True, flips_refused=flips, early_rejection=refused,
                exclusive_output=True, partial_cleaned=True)


def verify_session(root, src, tables):
    store = session.Store(root / "heads", root / "control", tables, "0.1B")
    first, second = (1,b"synthetic::A"), (2,b"fictional::B")
    pin = store.create([first, second])
    old = w.Lexical(store.control, store.size, pin)
    package = root / "bound"
    with patch.object(session, "read_weight", side_effect=AssertionError("head load")), \
         patch.object(session, "load_table", side_effect=AssertionError("table load")):
        exp = w.encode(src, package, 32, old)
        raw = (package / "audio.hpcm").read_bytes()
        w.decode(package / "audio.hpcm", root / "live", exp, old)
        unbound = bad(root, raw, exp)
        ensure(unbound == "profile or session mismatch", "binding stripped")
        cases = {L:collisions(root, L, old) for L in (32,64)}
        cli(root, src, old)
    third = store.withdraw(pin, [2], [first])
    fresh = replace(old, pin=third)
    with patch.object(session, "read_weight", side_effect=AssertionError("old head")), \
         patch.object(session, "load_table", side_effect=AssertionError("table")):
        stale = bad(root, raw, exp, old)
        mismatch = bad(root, raw, exp, fresh)
        ensure(stale == "retired or mismatched revision" and
               mismatch == "profile or session mismatch", "retired version")
        dst = root / "new-bound"
        new_exp = w.encode(src, dst, 32, fresh)
        new = (dst / "audio.hpcm").read_bytes()
        ensure(new_exp != exp and raw[w.HEADER.size:] == new[w.HEADER.size:], "profile-only")
        w.decode(dst / "audio.hpcm", root / "current", new_exp, fresh)
    return dict(before_revision=1, after_revision=2, stripped=unbound, stale=stale,
                changed_expected_session=mismatch, unchanged_payload=True,
                no_lexical_weights_in_wire=True, four_grid_cases=cases)


def cli(root, src, bound):
    args = ["--L", "64", "--lex", str(bound.control), bound.size, bound.pin]
    cmd = [sys.executable, "-B", str(w.HERE / "wire.py")]
    first = root / "cli-a"
    e = json.loads(subprocess.check_output(cmd+["encode", str(src), str(first), *args]))
    second = root / "cli-b"
    d = json.loads(subprocess.check_output(cmd+[
        "decode", str(first / "audio.hpcm"), str(second), *args,
        "--sha256", e["sha256"], "--version", e["version"]]))
    ensure(d["frames"] == 3 and set(e) == set(asdict(w.Expected("", "", 0))), "CLI")


def wav_checks(root):
    source = root / "shape.wav"
    out = root / "not-kept"
    refused = []
    x = np.arange(16, dtype="<i2")
    for kind, samples, channels, rate in (("stereo",x,2,8000), ("wrong_rate",x,1,16000),
                                          ("empty",x[:0],1,8000), ("truncated",x,1,8000)):
        synth(source, samples, channels, rate)
        if kind == "truncated":
            source.write_bytes(source.read_bytes()[:-2])
        try:
            w.encode(source, out, 32)
        except ValueError:
            ensure(not out.exists(), "partial wire")
            refused.append(kind)
    ensure(len(refused) == 4, "wave rejection")
    for n in (1,4095,4096,4097):
        synth(source, np.zeros(n))
        folder = root / f"silence-{n}"
        expected = w.encode(source, folder, 32)
        record = w.decode(folder / "audio.hpcm", root / f"result-{n}", expected)
        ensure(record["samples"] == n and record["frames"] == (n+4095)//4096, "tail")
    return refused


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("tables", type=Path)
    args = a.parse_args()
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        src = root / "synthetic.wav"
        x = np.random.default_rng(SEED+1).integers(-32768,32768,8192+319,dtype="<i2")
        x[:4096] = (-1)**np.arange(4096)*32767
        synth(src, x)
        result = dict(codebook=w.VERSION, wav_refused=wav_checks(root),
                      audio={L:verify_audio(root,x,src,L) for L in (32,64)},
                      session=verify_session(root,src,args.tables), cli=True)
    print(json.dumps(result, sort_keys=True, indent=2, allow_nan=False))
