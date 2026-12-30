"""Pinned source/data reading and bounded evidence writing; no scientific model."""
from __future__ import annotations
from fractions import Fraction as F
import hashlib
import json
import pathlib
import struct

PART = 2097152
MENU_SHA = "b59753aef4dbf38a43c6f6a441cc87c945c41b96ddb04545a7e08e0dc3fd6bc2"
NATIVE_SHA = "dd67a32894130ac8ea3eac4e6252ba662015fcd0bce209b972b763ed056fed28"
FROZEN = {
    "teacher.hcsnq": "5b796d072b9b80a4e317132f229344f880b45e9982a4f96290caa2df3f2098de",
    "trained_raw.hcsnq": "143327a76405958b17ccf3ea6f7c3db50b5f4f9efca4c7f339104562a7b39299",
    "trained_anchored_folded.hcsnq": "0ceae27ca0dab28d059612fc88d395475e543f349c71c4122eafb3f1204e3f26",
    "development_inputs.bin": "ea7433fb6da645255eabed3b2ef3540fdb44fcc0e01ddad47335bb6cbd8430d6",
    "holdout16.golden": "e6d801736a500968ce56614589357055295d47011ea5cc9ec6c7beed1f13fb86",
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def safe(name):
    p = pathlib.PurePosixPath(name)
    if p.is_absolute() or ".." in p.parts or "\\" in name or not p.parts:
        raise ValueError("unsafe source path")
    return pathlib.Path(*p.parts)


def sources(root, digest, size):
    root = root.resolve()
    raw = (root / "PACKAGE_MANIFEST.json").read_bytes()
    if len(raw) != size or sha(raw) != digest:
        raise ValueError("external source-manifest pin mismatch")
    manifest = json.loads(raw)
    upstream_raw = (root / "UPSTREAM_PINS.json").read_bytes()
    item = next(x for x in manifest["files"] if x["path"] == "UPSTREAM_PINS.json")
    if len(upstream_raw) != item["bytes"] or sha(upstream_raw) != item["sha256"]:
        raise ValueError("upstream map pin mismatch")
    upstream = {x["path"]: x["repository_path"] for x in json.loads(upstream_raw)["files"]}
    normal = (root.name == "qvi_second_jet_reference_v1" and root.parent.name == "hcsn"
              and root.parent.parent.name == "tools")
    repository = root.parent.parent.parent.resolve()
    result = {}
    for item in manifest["files"]:
        name = item["path"]
        if name in result:
            raise ValueError("duplicate source member")
        path = root / safe(name)
        if not path.is_file():
            if not normal or name not in upstream:
                raise FileNotFoundError(name)
            path = (repository / safe(upstream[name])).resolve()
            if not path.is_relative_to(repository):
                raise ValueError("upstream path escapes repository")
        data = path.read_bytes()
        if len(data) != item["bytes"] or sha(data) != item["sha256"]:
            raise ValueError("source member pin mismatch: " + name)
        result[name] = data
    if sha(result["MENU.json"]) != MENU_SHA or sha(result["hcsn_qvi.rs"]) != NATIVE_SHA:
        raise ValueError("fixed scientific menu/native source changed")
    for name, digest in FROZEN.items():
        if sha(result["fixtures/" + name]) != digest:
            raise ValueError("frozen qualification data changed: " + name)
    return result


def frozen_cases(source):
    models, header = {}, None
    for name in ["trained_raw", "trained_anchored_folded", "teacher"]:
        raw = source["fixtures/" + name + ".hcsnq"]
        if len(raw) != 1526 or raw[:8] != b"HCSNQ001":
            raise ValueError("frozen model shape")
        if header is not None and raw[40:128] != header:
            raise ValueError("physical constant headers differ")
        header = raw[40:128]
        models[name] = [F.from_float(x) for x in struct.unpack("<166d", raw[198:])]
    raw = source["fixtures/development_inputs.bin"]
    if len(raw) != 240715 or raw[:8] != b"HCSNI01\0" or struct.unpack_from(">III", raw, 8) != (1495, 8, 10):
        raise ValueError("frozen development shape")
    cases = []
    for model in ["trained_raw", "trained_anchored_folded"]:
        for sample in [0, 1494]:
            inputs = [[F.from_float(struct.unpack_from("<f", raw, 20 + 4 * ((sample * 8 + t // 10) * 5 + j))[0])
                       for j in range(5)] for t in range(80)]
            cases.append((model + "_" + str(sample), models[model], inputs))
    raw = source["fixtures/holdout16.golden"]
    if raw[:8] != b"HCSNQT01" or struct.unpack_from(">II", raw, 8) != (2, 16):
        raise ValueError("frozen teacher input shape")
    pos = 16
    for sample in range(2):
        inputs = [[F.from_float(struct.unpack_from("<d", raw, pos + 8 * (5 * t + j))[0])
                   for j in range(5)] for t in range(16)]
        pos += (16 * 5 + 16 * 448 + 26) * 8
        cases.append(("teacher_holdout16_" + str(sample), models["teacher"], inputs))
    if pos != len(raw):
        raise ValueError("frozen teacher trailing bytes")
    return cases, header


def encoded(value):
    if isinstance(value, F):
        return {"n_hex": hex(value.numerator), "d_hex": hex(value.denominator)}
    if isinstance(value, dict):
        return {key: encoded(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [encoded(item) for item in value]
    return value


class Rows:
    def __init__(self, root):
        self.root, self.parts, self.position = root, [], 0
        self.current, self.current_size, self.current_hash = None, 0, None

    def append(self, row):
        raw = (json.dumps(encoded(row), sort_keys=True, separators=(",", ":")) + "\n").encode()
        if len(raw) > 65536:
            raise ValueError("one complete bound row exceeds the fixed 64 KiB contract")
        if self.current is not None and self.current_size + len(raw) > PART:
            self.flush()
        if self.current is None:
            name = "BOUND_ROWS.part%03d.jsonl" % len(self.parts)
            self.current = (self.root / name).open("xb")
            self.current_size, self.current_hash = 0, hashlib.sha256()
        written = self.current.write(raw)
        if written != len(raw):
            raise OSError("incomplete bound evidence write")
        self.current.flush()
        self.current_hash.update(raw)
        self.current_size += len(raw)

    def flush(self):
        if self.current is None:
            return
        name = "BOUND_ROWS.part%03d.jsonl" % len(self.parts)
        self.current.flush()
        self.current.close()
        if (self.root / name).stat().st_size != self.current_size:
            raise OSError("bound evidence size mismatch")
        self.parts.append({"path": name, "offset": self.position, "bytes": self.current_size,
                           "sha256": self.current_hash.hexdigest()})
        self.position += self.current_size
        self.current, self.current_size, self.current_hash = None, 0, None
