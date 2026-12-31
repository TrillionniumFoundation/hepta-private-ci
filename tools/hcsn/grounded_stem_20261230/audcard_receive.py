"""Independent reader. Standard library + Pillow, no source corpus, producer or model."""
import base64
from contextlib import closing
from copy import deepcopy
import hashlib
import io
import json
import math
import re
import sqlite3
import struct
import sys
import wave

from PIL import Image


def need(ok, label):
    if not ok:
        raise ValueError(label)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def pack(obj):
    return json.dumps(obj, separators=(",", ":"), allow_nan=False, sort_keys=True).encode("ascii")


def parse_text(b):
    result = re.fullmatch(rb"E(\d\d) SLOT (\d) QTY (\d\d) STEP ([12]) CHECK (\d)\n", b)
    need(result, "text")
    return b"".join(result.groups()).decode("ascii")


def tone_power(samples, frequency):
    coeff = 2*math.cos(math.tau*frequency/8000)
    a = b = 0.
    for value in samples:
        a, b = value+coeff*a-b, a
    return a*a+b*b-coeff*a*b


def parse_wave(b):
    with wave.open(io.BytesIO(b), "rb") as f:
        need(f.getparams()[:5] == (1, 2, 8000, 1400, "NONE"), "format")
        x = struct.unpack("<1400h", f.readframes(1400))
    out = []
    for k in range(0, 1400, 200):
        block = x[k:k+160]
        need(not any(x[k+160:k+200]), "pause")
        def closest(freqs):
            power = [tone_power(block, v) for v in freqs]
            j = max(range(len(freqs)), key=power.__getitem__)
            need(power[j] > 4e11 and sum(power)-power[j] < 1e7, "spectrum")
            return j
        digit = 3*closest((500, 600, 700, 800))+closest((1200, 1300, 1400))
        need(digit < 10, "tone")
        out.append(str(digit))
    return "".join(out)


# Read top, upper pair, centre, lower pair, bottom. Each position is inside a stroke.
GLYPHS = ("1110111","0010010","1011101","1011011","0111010",
          "1101011","1101111","1010010","1111111","1111011")
PROBES = [(10,3), (3,10), (16,10), (10,17), (3,25), (16,25), (10,31)]


def glyphs(image, n):
    need(image.size == (156,36), "dimensions")
    im = image.convert("L")
    counts = im.histogram()
    need(counts[0]+counts[255] == 156*36, "palette")
    characters = []
    area = 0
    for j in range(7):
        word = "".join("1" if im.getpixel((2+22*j+x, y)) == 0 else "0" for x, y in PROBES)
        if j >= n:
            need(word == "0000000", "future")
            continue
        need(word in GLYPHS, "digit")
        area += sum(w for v, w in zip(word, (36,33,33,36,33,33,36), strict=True) if v == "1")
        characters.append(str(GLYPHS.index(word)))
    need(counts[0] == area, "ink")
    return "".join(characters)


def parse_png(b, moving):
    with Image.open(io.BytesIO(b), formats=["PNG"]) as image:
        need(image.format == "PNG" and image.n_frames == (3 if moving else 1), "frames")
        words = []
        for j, n in enumerate([2,5,7] if moving else [7]):
            image.seek(j)
            word = glyphs(image, n)
            need(not words or word.startswith(words[-1]), "prefix")
            if moving:
                need(image.info.get("duration") == 250, "duration")
            words.append(word)
        return words[-1]


def decode(media, index, step):
    need(set(media) == {"txt","png","wav","apng"}, "missing")
    data = {}
    for name, s in media.items():
        need(type(s) is str and len(s) <= 8192, "size")
        data[name] = base64.b64decode(s, validate=True)
        need(base64.b64encode(data[name]).decode() == s, "base64")
    txt = parse_text(data["txt"])
    need(txt == parse_wave(data["wav"]) == parse_png(data["png"], False) ==
         parse_png(data["apng"], True), "different")
    num = list(map(int, txt))
    need(sum(x*w for w,x in enumerate(num[:-1], 1)) % 10 == num[6], "check digit")
    need(int(txt[:2]) == index and num[5] == step and 1 <= int(txt[3:5]) <= 10, "assignment")
    return num[2], int(txt[3:5])


class Ledger:
    def __init__(self, db, root, arm, i):
        self.db, self.i = db, i
        self.first = sha(pack([root, arm, i]))
        db.executescript("CREATE TABLE slots(id INTEGER PRIMARY KEY,n INTEGER NOT NULL);"
                         "CREATE TABLE log(phase INTEGER PRIMARY KEY,hash TEXT UNIQUE,slot INTEGER,qty INTEGER);")
        with db:
            db.executemany("INSERT INTO slots VALUES(?,100)", [(j,) for j in range(10)])

    def read(self):
        return [x[0] for x in self.db.execute("SELECT n FROM slots ORDER BY id")]

    def accept(self, event):
        phase, previous, media = event
        need(type(phase) is int and phase in (1,2), "phase")
        log = list(self.db.execute("SELECT hash,slot,qty FROM log ORDER BY phase"))
        stamp = sha(pack(event))
        if phase <= len(log):
            need(log[phase-1][0] == stamp, "conflict")
            return log[phase-1]
        need(phase == len(log)+1, "order")
        need(previous == (log[0][0] if log else self.first), "predecessor")
        d, amount = decode(media, self.i, phase)
        need(not log or (d,amount) == log[0][1:], "inverse")
        target = [100]*10
        if phase == 1:
            target[d] += amount
        with self.db:
            update = self.db.execute("UPDATE slots SET n=n+? WHERE id=? AND n=?",
                (amount if phase == 1 else -amount, d, 100 if phase == 1 else 100+amount))
            need(update.rowcount == 1 and self.read() == target, "wrong state")
            self.db.execute("INSERT INTO log VALUES(?,?,?,?)", (phase,stamp,d,amount))
        need(self.read() == target, "readback")
        return stamp, d, amount


def controls(anchor, name, index, pair):
    denied = {}
    with closing(sqlite3.connect(":memory:")) as db:
        ledger = Ledger(db, anchor, name, index)
        def rejects(label, expected, trial):
            prev = ledger.read(), db.total_changes
            try:
                ledger.accept(trial)
            except ValueError as exc:
                need(str(exc) == expected, "wrong check "+label)
                denied[label] = expected
            else:
                raise RuntimeError("accepted "+label)
            need(prev == (ledger.read(), db.total_changes), "failure effect")
        rejects("undo_first", "order", pair[1])
        for lane in ("txt","wav","png","apng"):
            e = deepcopy(pair[0])
            e[2][lane] = pair[1][2][lane]
            rejects("swap_"+lane, "different", e)
            e = deepcopy(pair[0])
            del e[2][lane]
            rejects("drop_"+lane, "missing", e)
        e = deepcopy(pair[0])
        b = bytearray(base64.b64decode(e[2]["wav"]))
        b[-1] ^= 1
        e[2]["wav"] = base64.b64encode(b).decode()
        rejects("byte", "pause", e)
        ledger.accept(pair[0])
        rejects("replay_fork", "conflict", e)
        e = deepcopy(pair[1])
        e[1] = pair[0][1]
        rejects("detached", "predecessor", e)
        ledger.accept(pair[1])
        need(ledger.read() == [100]*10, "control cleanup")
    return denied


def consume(raw, anchor, seal):
    need(sha(raw) == seal, "bundle")
    data = json.loads(raw.decode("ascii"))
    need(pack(data)+b"\n" == raw and data["anchor"] == anchor and set(data) == {"anchor","arms"}, "canonical")
    need(set(data["arms"]) == {"main","no_audio","no_image","silence","empty","swap_audio","swap_image"}, "arms")
    result, tests = {}, None
    for name, cases in sorted(data["arms"].items()):
        need(len(cases) == 40, "batch")
        records = result[name] = []
        for i, pair in enumerate(cases):
            if pair == []:
                records.append(None)
                continue
            need(len(pair) == 2, "pair")
            with closing(sqlite3.connect(":memory:")) as db:
                one = Ledger(db, anchor, name, i)
                try:
                    receipt, d, amount = one.accept(pair[0])
                    after = one.read()
                    count = db.total_changes
                    need(one.accept(pair[0]) == (receipt,d,amount) and count == db.total_changes, "repeat save")
                    final, u, a = one.accept(pair[1])
                    count = db.total_changes
                    need(one.accept(pair[1]) == (final,u,a) and count == db.total_changes, "repeat inverse")
                    need(d == u and a == amount and one.read() == [100]*10, "restore")
                except Exception as exc:
                    records.append({"error":type(exc).__name__})
                    continue
                records.append([d,amount,receipt,final,sha(pack(after))])
            if tests is None and name == "main":
                tests = controls(anchor, name, i, pair)
    return dict(anchor=anchor, bundle=seal, replies=result, controls=tests,
                sqlite=sqlite3.sqlite_version, devices=0, external_calls=0)


if __name__ == "__main__":
    need(sys.flags.isolated and sys.dont_write_bytecode and len(sys.argv) == 3, "use -IB PREDICTION_SHA MEDIA_SHA")
    raw = sys.stdin.buffer.read(4000001)
    need(len(raw) <= 4000000, "size")
    sys.stdout.buffer.write(pack(consume(raw, *sys.argv[1:]))+b"\n")
