"""Turn sealed proposals into four original synthetic artifacts. No public source or evaluator imports."""
import base64
import hashlib
import io
import json
import math
import struct
import sys
import wave
import zlib


def need(ok, why):
    if not ok:
        raise ValueError(why)


def key(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")


def sha(b):
    return hashlib.sha256(b).hexdigest()


def code(i, d, quantity, phase):
    s = f"{i:02d}{d}{quantity:02d}{phase}"
    return s+str(sum(j*int(v) for j, v in enumerate(s, 1)) % 10)


def waveform(s):
    # Synthetic machine-readable chords. No microphone, speech model or playback.
    samples = []
    for digit in map(int, s):
        row, col = divmod(digit, 3)
        for j in range(160):
            t = 2*math.pi*j/8000
            samples.append(round(8400*(math.sin(t*(500+row*100))+math.sin(t*(1200+col*100)))))
        samples.extend([0]*40)
    out = io.BytesIO()
    with wave.open(out, "wb") as f:
        f.setparams((1, 2, 8000, 0, "NONE", ""))
        f.writeframes(struct.pack("<1400h", *samples))
    return out.getvalue()


W, H = 156, 36
SEGS = ["abcdef", "bc", "abged", "abgcd", "fgbc", "afgcd", "afgecd", "abc", "abcdefg", "abcdfg"]
RECTS = [(4, 2, 16, 5), (15, 5, 18, 16), (15, 19, 18, 30), (4, 30, 16, 33),
         (2, 19, 5, 30), (2, 5, 5, 16), (4, 16, 16, 19)]


def pixels(s):
    rows = [bytearray([255]*W) for _ in range(H)]
    for j, c in enumerate(s):
        for part in SEGS[int(c)]:
            a, u, b, v = RECTS[ord(part)-97]
            for r in rows[u:v]:
                r[2+j*22+a:2+j*22+b] = bytes(b-a)
    return zlib.compress(b"".join(b"\0"+r for r in rows), 9)


def chunk(name, data):
    return struct.pack(">I", len(data))+name+data+struct.pack(">I", zlib.crc32(name+data))


def draw(s, motion):
    parts = [b"\x89PNG\r\n\x1a\n", chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 0, 0, 0, 0))]
    if motion:
        parts.append(chunk(b"acTL", struct.pack(">II", 3, 1)))
        for i, (seq, length) in enumerate(((0,2), (1,5), (3,7))):
            parts.append(chunk(b"fcTL", struct.pack(">IIIIIHHBB", seq, W, H, 0, 0, 1, 4, 0, 0)))
            raw = pixels(s[:length])
            parts.append(chunk(b"fdAT", struct.pack(">I", seq+1)+raw) if i else chunk(b"IDAT", raw))
    else:
        parts.append(chunk(b"IDAT", pixels(s)))
    return b"".join(parts+[chunk(b"IEND", b"")])


def card(i, slot, quantity, phase):
    s = code(i, slot, quantity, phase)
    text = f"E{s[:2]} SLOT {s[2]} QTY {s[3:5]} STEP {s[5]} CHECK {s[6]}\n".encode()
    return {k:base64.b64encode(b).decode("ascii") for k, b in (
        ("txt", text), ("wav", waveform(s)), ("png", draw(s, False)), ("apng", draw(s, True)))}


def render(pred, anchor):
    need(sha(pred) == anchor, "sealed prediction")
    data = json.loads(pred)
    need(key(data)+b"\n" == pred, "canonical")
    arms = data["arms"]
    need(set(arms) == {"main","no_audio","no_image","silence","empty","swap_audio","swap_image"}, "arms")
    out = {}
    for name, rows in arms.items():
        need(len(rows) == 40, "coverage")
        cases = out[name] = []
        for i, (slot, qty) in enumerate(rows):
            pair = []
            cases.append(pair)
            if slot is None or qty is None:
                continue
            need(type(slot) is type(qty) is int and 0 <= slot <= 9 and 1 <= qty <= 10, "proposal")
            prev = sha(key([anchor, name, i]))
            for g in (1, 2):
                row = [g, prev, card(i, slot, qty, g)]
                pair.append(row)
                prev = sha(key(row))
    return dict(anchor=anchor, arms=out)


if __name__ == "__main__":
    need(sys.flags.isolated and sys.dont_write_bytecode and len(sys.argv) == 2, "use -IB and prediction SHA")
    sys.stdout.buffer.write(key(render(sys.stdin.buffer.read(50000), sys.argv[1]))+b"\n")
