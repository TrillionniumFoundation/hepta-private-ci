"""Strict bounded properties for the new codec only; no model or Torch import."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import stat
import time
import types

EXPECTED = "628752ca394611eaa66ceaaf615e0a2ba61605734c5545368aead03af2353b36"
START = time.monotonic()
CHECKS = 0


def check(ok, message):
    global CHECKS
    CHECKS += 1
    if not ok:
        raise AssertionError(message)
    if CHECKS % 256 == 0 and time.monotonic() - START >= 20:
        raise TimeoutError("shared property-test checkpoint")


def load_codec(path):
    check(path.is_absolute() and path.resolve() == path, "canonical codec source")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as f:
        before = os.fstat(f.fileno())
        check(stat.S_ISREG(before.st_mode) and 0 < before.st_size <= 65536, "codec source bound")
        raw = f.read(65537)
        after = os.fstat(f.fileno())
    check(len(raw) == before.st_size and
          (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) ==
          (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
          "stable codec source")
    check(hashlib.sha256(raw).hexdigest() == EXPECTED, "frozen codec identity")
    module = types.ModuleType("reviewed_completion_codec")
    module.__file__ = str(path)
    exec(compile(raw, str(path), "exec"), module.__dict__)
    return module


def raw_rows(raw):
    for position in range(64):
        row = [-2.0] * 257
        row[256] = 4.0
        if position < len(raw):
            row[raw[position]] = 8.0
        yield row


def validate(codec, rows):
    tokens = codec.utf8_tokens(rows)
    check(len(tokens) == 64 and tokens[0] != 256, "64 positions, first EOS forbidden")
    end = tokens.index(256)
    check(1 <= end <= 63 and tokens[end:] == [256] * (64-end), "reserved EOS / padding")
    raw = codec.emit(0, tokens)
    raw.decode("utf-8", "strict")  # Independent standard-library UTF-8 validator.
    decoded = codec.decode(0, raw)
    check(decoded[0] and tuple(raw) == decoded[1], "actual decoder agrees")
    check(codec.output_complete(0, decoded), "structural text completion")
    return raw


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--codec", required=True)
    args = p.parse_args()
    codec = load_codec(Path(args.codec))
    scalars = [0, 1, 0x7f, 0x80, 0x7ff, 0x800, 0xd7ff,
               0xe000, 0xffff, 0x10000, 0x10ffff]
    samples = [chr(x).encode("utf-8") for x in scalars]
    samples += [b"a"*63, b"a"*61+"\u0080".encode(),
                b"a"*60+"\u0800".encode(), b"a"*59+"\U0010ffff".encode(),
                "\u6c49\u5b57\U0001f642".encode(), b" \n", b"\x00"*63]
    for raw in samples:
        check(validate(codec, raw_rows(raw)) == raw, "Unicode/boundary string representability")
    for preferred in range(257):
        def rows():
            for position in range(64):
                row = [0.0] * 257
                row[preferred if position == 0 else 256] = 10.0
                yield row
        validate(codec, rows())
    states = ((0, 0, 0), (1, 128, 191), (2, 128, 191), (2, 160, 191),
              (2, 128, 159), (3, 128, 191), (3, 144, 191), (3, 128, 143))
    transitions = 0
    for position in range(64):
        for state in states:
            if (position == 0 and state[0]) or state[0] > 63-position:
                continue
            allowed = codec.utf8_allowed(position, state)
            check(bool(allowed) and len(set(allowed)) == len(allowed), "nonempty unique menu")
            check((256 in allowed) == (state == (0, 0, 0) and position > 0), "EOS legality")
            for word in allowed:
                if word == 256:
                    continue
                nxt = codec.utf8_step(state, word)
                check(nxt in states and bool(codec.utf8_allowed(position+1, nxt)),
                      "every allowed transition remains completable")
                transitions += 1
    check(all(x not in codec.utf8_allowed(0, (0, 0, 0))
              for x in [128, 191, 192, 193, 245, 255, 256]), "invalid starts excluded")
    for lead, forbidden in [(224,159), (237,160), (240,143), (244,144)]:
        state = codec.utf8_step((0, 0, 0), lead)
        check(forbidden not in codec.utf8_allowed(1, state), "overlong/surrogate/range exclusion")
    check(all(x < 128 or x == 256 for x in codec.utf8_allowed(62, (0,0,0))), "one payload slot")
    check(194 in codec.utf8_allowed(61, (0,0,0)) and
          224 not in codec.utf8_allowed(61, (0,0,0)), "two payload slots")
    check(224 in codec.utf8_allowed(60, (0,0,0)) and
          240 not in codec.utf8_allowed(60, (0,0,0)), "three payload slots")
    check(240 in codec.utf8_allowed(59, (0,0,0)), "four payload slots")
    check(codec.decode(0, b"")[0] and not codec.output_complete(0, codec.decode(0, b"")),
          "codec validity distinct from completion")
    check(not codec.output_complete(0, codec.decode(0, b"\xff")), "invalid UTF-8 incomplete")
    bad = [[float("nan")] * 257]
    try:
        codec.utf8_tokens(bad)
    except ValueError:
        pass
    else:
        raise AssertionError("nonfinite visited row accepted")
    check(time.monotonic()-START < 20, "shared property-test duration")
    print(json.dumps({"schema":"hepta.completion-utf8.properties.v1", "passed":True,
                      "checks":CHECKS, "unicode_examples":len(samples),
                      "adversarial_first_preferences":257, "allowed_transitions":transitions,
                      "source_sha256":EXPECTED, "model_calls":0, "rng_calls":0,
                      "elapsed_seconds":time.monotonic()-START}, sort_keys=True))


if __name__ == "__main__":
    main()
