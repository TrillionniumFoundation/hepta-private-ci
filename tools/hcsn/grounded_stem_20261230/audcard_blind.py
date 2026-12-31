"""Custodian only. Validate raw sources and remove paths, test labels, and object identifiers."""
import base64
import gzip
import hashlib
import io
import json
from decimal import Decimal
from pathlib import Path
import sys
import wave

PIN = "6c3e1de14d2f3ef18744c06bdb494da952dabe322c6cc0f023de96a2a9a95a72"
HERE = Path(__file__).resolve().parent


def require(ok, label):
    if not ok:
        raise ValueError(label)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def key(obj):
    return json.dumps(obj, separators=(",", ":"), sort_keys=True, allow_nan=False).encode("ascii")


def unique(items):
    require(len(items) == len(dict(items)), "duplicate")
    return dict(items)


def decode(b):
    return base64.b64encode(b).decode("ascii")


def sources(line):
    manifest = (HERE/"audcard_panel.json").read_bytes()
    require(sha(manifest) == PIN, "panel")
    panel = json.loads(manifest)
    identities = panel["audio"]["rows"]
    image = panel["image"]
    data = json.loads(line.decode("ascii"), object_pairs_hook=unique)
    require(len(data) == 101 and set(data) == {r["sha"] for r in [*identities, image]}, "input list")
    def get(entry):
        b = base64.b64decode(data[entry["sha"]], validate=True)
        require(len(b) == entry["size"] and decode(b) == data[entry["sha"]], "source size or base64")
        blob = b"blob "+str(len(b)).encode()+b"\0"+b
        require(hashlib.sha1(blob).hexdigest() == entry["sha"], "git identity")
        return b
    def speech(entry):
        with wave.open(io.BytesIO(get(entry)), "rb") as f:
            require((f.getnchannels(), f.getframerate(), f.getsampwidth(), f.getcomptype()) ==
                    (1, 8000, 2, "NONE"), "pcm")
            value = f.readframes(f.getnframes())
            require(len(value) == 2*f.getnframes() and len(value) > 400, "samples")
            return value
    pics = gzip.decompress(get(image)).splitlines()
    require(len(pics) == image["rows"] == 1797, "rows")
    def integer(b):
        num = Decimal(b.decode("ascii"))
        require(num == int(num), "integral")
        return int(num)
    def pixels(index):
        # Discard the final CSV field without reading it as a label.
        fields = pics[index].rsplit(b",", 1)[0].split(b",")
        values = bytes(integer(x) for x in fields)
        require(len(values) == 64 and max(values) <= 16, "image")
        return values
    cal = [speech(r) for r in identities if r["split"] == "cal"]
    trials = sorted((r for r in identities if r["split"] == "test"),
                    key=lambda r:sha((panel["order"]["audio"]+r["sha"]).encode()))
    indices = sorted(range(len(pics)), key=lambda i:sha((panel["order"]["image"]+str(i)).encode()))[:40]
    waves = [speech(r) for r in trials]
    require(len(cal) == 60 and len(waves) == 40 and len(set(cal+waves)) == 100, "speech overlap")
    packet = [[decode(v) for v in cal],
              [[decode(w), decode(pixels(i))] for w, i in zip(waves, indices, strict=True)]]
    return key(packet)+b"\n", (trials, indices, pics)


if __name__ == "__main__":
    require(sys.flags.isolated and sys.dont_write_bytecode and len(sys.argv) == 1, "use -IB")
    raw = sys.stdin.buffer.read(1300001)
    require(len(raw) <= 1300000, "size")
    packet, _ = sources(raw)
    sys.stdout.buffer.write(packet)
