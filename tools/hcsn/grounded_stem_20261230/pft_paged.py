"""Research-only hierarchical F32LE manifests and parent-bound range overlays.

A local .npy directory supplies read-only extents. No V1 object is emitted.
Input report and schema are trusted out-of-band, not inferred from the payload.
No shard copy is written. The executable test hashes the reconstructed streams.
"""
import argparse
import base64
from dataclasses import dataclass
from hashlib import sha256
import json
import math
from pathlib import Path
import re

import numpy as np


CAP = 64 * 1024 * 1024
SCALES = {"0.1B": (1024, 24), "0.5B": (2048, 30), "1B": (2560, 38)}
FAMILIES = ("PERC", "MEM", "PRED", "CTRL", "VERIFY", "ACT", "LEARN")
SCHEMA = "research.hcsn.paged-f32le.v1"


def check(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return sha256(data).hexdigest()


def wire(obj):
    return json.dumps(obj, allow_nan=False, separators=(",", ":"), sort_keys=True).encode()


def identity(obj):
    return digest(wire(obj))


def layout_for(width, layers):
    def pair(prefix, rows, cols):
        yield prefix + ".weight", (rows, cols)
        yield prefix + ".bias", (rows,)

    yield from pair("input_projection", width, 32)
    for i in range(layers):
        for site in ("drive", "time", "gate", "out"):
            yield from pair(f"blocks.{i}.{site}", width, width)
    for family in FAMILIES:
        yield from pair("heads." + family, 4, width)


@dataclass(frozen=True)
class Span:
    name: str
    shape: tuple
    start: int
    end: int
    path: Path
    offset: int


class Store:
    """Read-only, fixed local source. The trusted layout defines every name and shape."""

    def __init__(self, folder, layout, cap=CAP):
        check(type(cap) is int and 4 <= cap <= CAP and cap % 4 == 0, "bad cap")
        self.spans = {}
        layout = list(layout)
        start = 0
        for name, shape in layout:
            check(re.fullmatch(r"[A-Za-z0-9_.]+", name) and name not in self.spans, "bad name")
            check(shape and all(type(v) is int and v > 0 for v in shape), "bad shape")
            path = Path(folder) / (name + ".npy")
            # Read raw F32 extent without loading a tensor. Products use Python integers.
            with path.open("rb") as f:
                check(np.lib.format.read_magic(f) == (1, 0), "expected NPY v1")
                dims, fortran, dtype = np.lib.format.read_array_header_1_0(f)
                offset = f.tell()
            check(dims == shape and not fortran and dtype.str == "<f4", "NPY layout")
            size = 4 * math.prod(shape)
            check(path.stat().st_size == offset + size, "truncated file or trailing bytes")
            self.spans[name] = Span(name, shape, start, start + size, path, offset)
            start += size
        check(start >= 8, "need at least two scalar values")
        self.size = start
        self.layout_id = identity({"format": "C-F32LE", "tensors": layout})
        # At least two nonempty shards. Normal scales retain the configured full size.
        self.cap = min(cap, ((start // 4 + 1) // 2) * 4)
        self.count = (self.size + self.cap - 1) // self.cap

    def shard(self, index):
        check(type(index) is int and 0 <= index < self.count, "bad index")
        start = index * self.cap
        end = min(self.size, start + self.cap)
        data = bytearray(end - start)
        dest = memoryview(data)
        count = 0
        for s in self.spans.values():
            left, right = max(s.start, start), min(s.end, end)
            if right <= left:
                continue
            with s.path.open("rb") as f:
                f.seek(s.offset + left - s.start)
                got = f.readinto(dest[left-start:right-start])
            check(got == right-left, "short extent")
            count += got
        check(count == len(data), "extent coverage")
        return data

    def reference(self, edits=()):
        """Independent .npy decoder and tensor-order oracle, without page arithmetic."""
        h = sha256()
        for s in self.spans.values():
            a = np.load(s.path, allow_pickle=False, mmap_mode="r")
            check(a.shape == s.shape and a.dtype.str == "<f4" and a.flags.c_contiguous,
                  "reference layout")
            check(np.isfinite(a).all(), "nonfinite parent")
            raw = memoryview(a).cast("B")
            cursor = 0
            for name, element, new in edits:
                if name == s.name:
                    start = element * 4
                    check(cursor <= start < len(raw) and start + len(new) <= len(raw),
                          "reference edit range")
                    h.update(raw[cursor:start])
                    h.update(new)
                    cursor = start + len(new)
            h.update(raw[cursor:])
        return h.hexdigest()

    def manifest(self, leaves, stream, generation=0, predecessor=None, patch=None):
        check(len(leaves) == self.count, "shard count")
        parts = (self.count + 15) // 16
        pages = []
        for j in range(parts):
            first, stop = j*self.count//parts, (j+1)*self.count//parts
            check(2 <= stop-first <= 16, "page fanout")
            pages.append(dict(first=first, shards=leaves[first:stop], layout=self.layout_id))
        root = dict(schema=SCHEMA, generation=generation, predecessor=predecessor, patch=patch,
                    layout=self.layout_id, bytes=self.size, shard_bytes=self.cap, stream=stream,
                    pages=[identity(page) for page in pages])
        return {"root": root, "pages": pages}

    def build(self, expected):
        leaves, h = [], sha256()
        for i in range(self.count):
            data = self.shard(i)
            h.update(data)
            leaves.append(digest(data))
            del data
        check(h.hexdigest() == expected, "parent stream mismatch")
        return self.manifest(leaves, expected)

    def validate(self, doc, pin):
        root = doc["root"]
        check(identity(root) == pin, "unrecognized manifest")
        leaves = [h for p in doc["pages"] for h in p["shards"]]
        check(all(type(v) is str and re.fullmatch("[0-9a-f]{64}", v) for v in leaves),
              "leaf digest format")
        expected = self.manifest(leaves, root["stream"], root["generation"],
                                 root["predecessor"], root["patch"])
        check(wire(expected) == wire(doc), "manifest, page or layout mismatch")
        return leaves

    def load_checked(self, index, leaves):
        buf = self.shard(index)
        check(digest(buf) == leaves[index], "shard bytes")
        return buf

    def patch(self, parent, pin, edits, allowed):
        """Resolve tensor-relative F32 edits. Retain only touched ranges, never whole shards."""
        leaves = self.validate(parent, pin)
        entries, cursor = [], 0
        for name, element, new in edits:
            check(name in self.spans and name in allowed, "masked tensor")
            check(type(element) is int and element >= 0, "bad element")
            check(type(new) is bytes and 0 < len(new) <= self.cap and len(new) % 4 == 0,
                  "bad patch encoding or size")
            check(np.isfinite(np.frombuffer(new, "<f4")).all(), "nonfinite patch")
            s = self.spans[name]
            left, right = s.start + 4*element, s.start + 4*element + len(new)
            check(cursor <= left and right <= s.end, "overlap, order or overflow")
            cursor = right
            before = sha256()
            for i in range(left//self.cap, (right-1)//self.cap + 1):
                b = self.load_checked(i, leaves)
                base = i*self.cap
                before.update(memoryview(b)[max(0, left-base):right-base])
                del b
            check(before.hexdigest() != digest(new), "unchanged patch")
            entries.append(dict(tensor=name, element=element, count=len(new)//4,
                                before=before.hexdigest(), after=digest(new)))
        check(entries, "empty patch")
        return dict(parent=pin, generation=parent["root"]["generation"]+1,
                    entries=entries)

    def reconstruct(self, parent, pin, plan, edits, allowed, expected_child):
        """Validate the plan, apply patches in transient shard buffers, then check both streams.

        Return metadata only after complete verification. No partial generation is exposed.
        """
        edits = tuple(edits)
        check(wire(self.patch(parent, pin, edits, allowed)) == wire(plan), "wrong plan")
        leaves = self.validate(parent, pin)
        before, after = sha256(), sha256()
        changed, child_leaves = [], []
        ranges = [(self.spans[k].start + 4*j, new) for k, j, new in edits]
        for i in range(self.count):
            data = self.load_checked(i, leaves)
            before.update(data)
            base = i*self.cap
            for position, new in ranges:
                left = max(base, position)
                right = min(base+len(data), position+len(new))
                if left < right:
                    data[left-base:right-base] = new[left-position:right-position]
            after.update(data)
            leaf = digest(data)
            child_leaves.append(leaf)
            if leaf != leaves[i]:
                changed.append(i)
            del data
        check(before.hexdigest() == parent["root"]["stream"], "parent reconstruction")
        check(after.hexdigest() == expected_child and changed, "child reconstruction")
        child = self.manifest(child_leaves, expected_child, plan["generation"], pin, identity(plan))
        return child, changed


def evaluate(path, shape, report):
    width, layers = shape
    check((report["width"], report["layers"]) == shape, "profile mismatch")
    store = Store(path, layout_for(width, layers))
    check(store.size == report["parameter_bytes"] == 4*report["parameters"]
          and len(store.spans) == report["tensor_count"], "input inventory")
    parent_hash = report["ordered_f32_sha256"]
    parent = store.build(parent_hash)
    pin = identity(parent["root"])
    edit = np.load(path / "projected.ACT0.npy", allow_pickle=False)
    check(edit.shape == (width+1,) and edit.dtype.str == "<f4", "edit schema")
    payload = edit.tobytes()
    projected = report["projected"]
    check(payload == base64.b64decode(projected["ACT0_weight_then_bias_f32le_b64"], validate=True)
          and digest(payload) == projected["row_plus_bias_sha256"], "projected patch source")
    edits = [("heads.ACT.weight", 0, payload[:-4]), ("heads.ACT.bias", 0, payload[-4:])]
    allowed = {"heads.ACT.weight", "heads.ACT.bias"}
    # A numerically unchanged bias is redundant. Preserve the actual stored bits.
    edits = [(k, i, v) for k, i, v in edits
             if np.load(store.spans[k].path, mmap_mode="r", allow_pickle=False)
             .ravel()[i:i+len(v)//4].tobytes() != v]
    plan = store.patch(parent, pin, edits, allowed)
    child_hash = store.reference(edits)
    child, changed = store.reconstruct(parent, pin, plan, edits, allowed, child_hash)
    child_pin = identity(child["root"])
    store.validate(child, child_pin)
    # Reopen the original source after overlay and evaluate the ENTIRE prior stream.
    rollback = store.reference()
    check(rollback == parent_hash and identity(parent["root"]) == pin, "parent changed")
    check(child_hash != parent_hash, "identical generation")
    changed_pages = [i for i, (a,b) in enumerate(zip(parent["root"]["pages"],
                     child["root"]["pages"], strict=True)) if a != b]
    return dict(tensors=len(store.spans), parameters=store.size//4, physical_bytes=store.size,
                page_fanout=[len(page["shards"]) for page in parent["pages"]],
                shards=store.count, shard_cap=store.cap, final_shard_bytes=store.size-(store.count-1)*store.cap,
                parent=parent, parent_root=pin, child_root=child_pin, child_header=child["root"],
                patch=plan, patch_bytes=sum(len(v) for _, _, v in edits),
                changed_shards=changed, changed_pages=changed_pages,
                replacement_shard_digests={str(i): store.validate(child, child_pin)[i] for i in changed},
                rollback_sha256=rollback, parent_reopened_unchanged=True, independent_child_match=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("weights", type=Path)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    report = json.loads(args.report.read_bytes())
    data = {name: evaluate(args.weights/name, shape, report["scales"][name])
            for name, shape in SCALES.items()}
    print(json.dumps({"schema": SCHEMA, "v1_consumer": False, "physical_shard_files_written": 0,
                      "independent_operators_verified": False, "scales": data},
                     sort_keys=True, indent=2, allow_nan=False))
