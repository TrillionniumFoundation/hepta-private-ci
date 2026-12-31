"""Source custodian. Never pass the panel, source bytes or last ten columns to inference."""
import base64
from decimal import Decimal
import hashlib
import io
import json
from pathlib import Path
import sys
import wave

HERE = Path(__file__).resolve().parent
PIN = "f61f523c0e28f1eee8773801e2ac78a2952ef3612586e6714b30db6ba3febaaa"


def require(condition, text):
    if not condition:
        raise ValueError(text)


def key(x):
    return json.dumps(x, separators=(",", ":"), sort_keys=True, allow_nan=False).encode("ascii")


def sha(b):
    return hashlib.sha256(b).hexdigest()


def git(b):
    return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()


def unique(pairs):
    require(len(pairs) == len(dict(pairs)), "duplicate source")
    return dict(pairs)


def encode(b):
    return base64.b64encode(b).decode("ascii")


def pictures(image, content):
    raw = content.replace(b"\r\n", b"\n")
    canonical = raw.replace(b"\n", b"\r\n")
    require(content in (raw, canonical), "newline")
    require(len(raw) == image["lfSize"] and git(raw) == image["lfSha"], "LF variant")
    require(len(canonical) == image["size"] and git(canonical) == image["sha"], "CRLF variant")
    # Both newline variants are independently pinned by Git. Also check torchvision's file digest.
    require(any(hashlib.md5(b, usedforsecurity=False).hexdigest() == image["torchvision"]
                for b in (raw, canonical)), "UCI distribution")
    rows = raw.splitlines()
    require(len(rows) == image["rows"] == 1593, "row count")
    return rows


def fold(row):
    fields = row.split()
    require(len(fields) == 266, "row format")
    # Take only pixels. The final ten fields are ignored until independent scoring.
    bits = [Decimal(x.decode("ascii")) for x in fields[:256]]
    require(all(x in (0, 1) for x in bits), "binary image")
    return bytes(4*int(sum(bits[v+w] for w in (0,1,16,17)))
                 for i in range(0,256,32) for v in range(i,i+16,2))


def sources(raw):
    manifest = (HERE/"semcard_panel.json").read_bytes()
    require(sha(manifest) == PIN, "panel")
    panel = json.loads(manifest)
    table = json.loads(raw.decode("ascii"), object_pairs_hook=unique)
    image = panel["image"]
    audio = panel["audio"]["rows"]
    extra = set(table)-{r["sha"] for r in audio}
    require(len(table) == 101 and extra in ({image["sha"]}, {image["lfSha"]}), "source list")

    def original(identity):
        b = base64.b64decode(table[identity], validate=True)
        require(encode(b) == table[identity] and git(b) == identity, "source bytes")
        return b

    def pcm(r):
        b = original(r["sha"])
        require(len(b) == r["size"], "length")
        with wave.open(io.BytesIO(b), "rb") as stream:
            require((stream.getnchannels(), stream.getframerate(), stream.getsampwidth(), stream.getcomptype())
                    == (1, 8000, 2, "NONE"), "encoding")
            sound = stream.readframes(stream.getnframes())
            require(len(sound) == 2*stream.getnframes() > 400, "frame count")
            return sound

    pics = pictures(image, original(next(iter(extra))))
    indices = sorted(range(len(pics)), key=lambda j:sha((panel["order"]["image"]+str(j)).encode()))
    exam = sorted((r for r in audio if r["split"] == "test"),
                  key=lambda r:sha((panel["order"]["audio"]+r["sha"]).encode()))
    cal = [pcm(r) for r in audio if r["split"] == "cal"]
    voices = [pcm(r) for r in exam]
    require(len(cal) == 60 and len(voices) == 40 and len(set(cal+voices)) == 100, "audio")
    packet = [[encode(b) for b in cal], [encode(b) for b in voices], [encode(fold(pics[j])) for j in indices]]
    return key(packet)+b"\n", (exam, indices, pics)


def collect():
    raw = sys.stdin.buffer.read(5200001)
    require(len(raw) <= 5200000, "source size")
    return sources(raw)


if __name__ == "__main__":
    require(sys.flags.isolated and sys.dont_write_bytecode and len(sys.argv) == 1, "use -IB")
    sys.stdout.buffer.write(collect()[0])
