"""Bounded HMCELL3 codec and accounting for a fresh native worker per request."""
from collections import Counter
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import struct
import subprocess
from time import perf_counter_ns

from prefix import encoded
from stream_owner import require

HEADER = struct.Struct("<8s4H2I")
IDENTITY = (4096, 0, 0, 0, 4096, 0, 0, 0, 4096, 0, 0, 0)
COLD = (HEADER.pack(b"HMCELL3\0", 1, 3, 3, 1, 4096, 16)
        + struct.pack("<16h", *IDENTITY, 0, 0, 0, -1024))


def words(raw):
    require(len(raw) == 56 and HEADER.unpack_from(raw) == (b"HMCELL3\0", 1, 3, 3, 1, 4096, 16)
            and struct.unpack_from("<12h", raw, 24) == IDENTITY, "unexpected HMCELL3 layout")
    return struct.unpack_from("<4h", raw, 48)


def score(raw, context):
    require(type(context) is int and 0 <= context <= 3, "context")
    values = words(raw)
    return 4096*(values[3]+(values[context-1] if context else 0))


def digest(raw):
    return sha256(raw).hexdigest()


@dataclass(frozen=True)
class Stamp:
    generation: int
    source: str


@dataclass(frozen=True)
class Bundle:
    stamp: Stamp
    weights: bytes
    manifest: str
    pin: str


def pack(stamp, raw):
    words(raw)
    manifest = encoded(dict(schema="hepta.memory.native-model.v1", model_id="q12-continuation",
                            generation=stamp.generation, weights_sha256=digest(raw),
                            encoder_sha256=digest(b"encoder"), preprocessor_sha256=digest(b"preprocessor"),
                            source_set_sha256=stamp.source, input_dimension=3, hidden_width=3,
                            output_bits=1))
    return Bundle(stamp, raw, manifest.decode("ascii"), digest(manifest))


class Program:
    def __init__(self, path):
        self.path = Path(path).resolve(strict=True)
        self.code = digest(self.path.read_bytes())
        self.meter = Counter()

    def call(self, kind, group, packet):
        start = perf_counter_ns()
        require(digest(self.path.read_bytes()) == self.code, "changed binary")
        wire = encoded({kind: packet})
        proc = subprocess.run([self.path], input=wire, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL, env={}, timeout=10)
        self.meter.update({group+"_ns": perf_counter_ns()-start, group+"_processes": 1,
                           group+"_sent": len(wire), group+"_received": len(proc.stdout)})
        proc.check_returncode()
        require(len(proc.stdout) <= 1024, "reply cap")
        return json.loads(proc.stdout)

    def edit(self, old, updates, *, protect, group):
        answer = self.call("Edit", group, dict(weights=list(old), updates=updates, protect=protect))
        new = bytes(answer["weights"])
        delta = [b-a for a, b in zip(words(old), words(new), strict=True)]
        require(sum(x*x for x in delta) == answer["delta_word_sq"] <= 4096**2
                and sum(x != 0 for x in delta) == answer["changed"]
                and answer["rank"] == (4 if protect else len(updates)), "word budget")
        for context, sign in updates:
            require(score(new, context) == sign*2**22, "exact installed target")
        if protect:
            for i in set(range(4))-set(dict(updates)):
                require(score(old, i) == score(new, i), "preserve exact Q24 output")
        return new

    def read(self, bundle, context, *, group):
        reply = self.call("Read", group, dict(weights=list(bundle.weights), manifest=bundle.manifest,
                                              pin=bundle.pin, generation=bundle.stamp.generation,
                                              source=bundle.stamp.source, context=context))
        require(reply["q24"] == score(bundle.weights, context) and reply["resident"] > 0
                and reply["bit"] == int(reply["q24"] >= 0), "native read disagreement")
        return "D" if reply["bit"] else "S"
