"""Complete typed captures with exact-word content-addressed compression.

Uses the frozen MM4 graph encoder and class registry. No pickle, live-handle
serialization, reconstruction of a native session, or object-id reuse across
captures. Every new blob is flushed and read back before durable ACK.
"""
import hashlib
import json
import os
from pathlib import Path
import time
import zlib
import numpy as np
from mm4_typed import Encoder, GraphView, admitted_classes


def compact(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False) + "\n").encode()


def write_new(path, raw):
    path = Path(path)
    with path.open("xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    if path.read_bytes() != raw:
        raise OSError("Complete written bytes differ")
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


class Retention:
    def __init__(self, root, *, seconds=1100, raw_cap=8 << 30, disk_cap=2 << 30):
        self.root = Path(root)
        self.root.mkdir(exist_ok=False)
        (self.root / "blobs").mkdir()
        (self.root / "entries").mkdir()
        self.started = time.monotonic()
        self.seconds, self.raw_cap, self.disk_cap = seconds, raw_cap, disk_cap
        self.blobs, self.entries = {}, []
        self.raw_bytes = self.disk_bytes = 0
        self.classes = admitted_classes()
        self.native_commands = {"LINEARIZE": 0, "VJP": 0, "HELLO": 0, "QUIT": 0}
        self.native_returns = dict(self.native_commands)
        self.native_terminal = None

    def gate(self):
        if time.monotonic() - self.started > self.seconds:
            raise TimeoutError("Fixed vector qualification wall budget")
        if self.raw_bytes > self.raw_cap or self.disk_bytes > self.disk_cap:
            raise ValueError("Fixed complete evidence storage budget")

    def blob(self, raw):
        if type(raw) is not bytes:
            raise TypeError("Immutable exact blob bytes")
        self.gate()
        digest = hashlib.sha256(raw).hexdigest()
        if digest in self.blobs:
            pin = self.blobs[digest]
            if pin["bytes"] != len(raw):
                raise ValueError("Content-address collision")
            return dict(pin)
        if self.raw_bytes + len(raw) > self.raw_cap:
            raise ValueError("Pre-admitted raw evidence ceiling")
        compressed = zlib.compress(raw, 3)
        if self.disk_bytes + len(compressed) > self.disk_cap:
            raise ValueError("Pre-admitted compressed evidence ceiling")
        path = self.root / "blobs" / (digest + ".zlib")
        pin = {"bytes": len(raw), "sha256": digest,
               "compressed": write_new(path, compressed)}
        if zlib.decompress(path.read_bytes()) != raw:
            raise ValueError("Original complete blob readback differs")
        self.raw_bytes += len(raw)
        self.disk_bytes += len(compressed)
        self.blobs[digest] = pin
        return dict(pin)

    def raw(self, pin):
        data = (self.root / "blobs" / (pin["sha256"] + ".zlib")).read_bytes()
        if {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()} != pin["compressed"]:
            raise ValueError("Compressed complete identity differs")
        raw = zlib.decompress(data)
        if len(raw) != pin["bytes"] or hashlib.sha256(raw).hexdigest() != pin["sha256"]:
            raise ValueError("Uncompressed complete identity differs")
        return raw

    def emit_part(self, part):
        arrays = []
        for value in part["arrays"]:
            arrays.append({"dtype": value.dtype.str, "shape": list(value.shape),
                           "raw": self.blob(value.tobytes(order="C"))})
        saved = {"schema": part["schema"], "logical_id": part["logical_id"],
                 "part": part["part"], "nodes_jsonl": self.blob(part["nodes_jsonl"]),
                 "arrays": arrays, "byte_values": [self.blob(x) for x in part["byte_values"]]}
        return self.blob(compact(saved))

    def load_part(self, pin):
        saved = json.loads(self.raw(pin))
        arrays = tuple(np.frombuffer(self.raw(a["raw"]), dtype=a["dtype"]).reshape(a["shape"])
                       for a in saved["arrays"])
        return {"schema": saved["schema"], "logical_id": saved["logical_id"], "part": saved["part"],
                "nodes_jsonl": self.raw(saved["nodes_jsonl"]), "arrays": arrays,
                "byte_values": tuple(self.raw(x) for x in saved["byte_values"])}

    def snapshot(self, label, value, *, compare=False):
        self.gate()
        if type(label) is not str or len(label) > 256 or len(self.entries) >= 24000:
            raise ValueError("Bounded named typed capture")
        seq = len(self.entries) + 1
        graph = Encoder(seq, self.emit_part, self.classes).encode(value)
        result = {"sequence": seq, "label": label, "graph": graph}
        if compare:
            view = GraphView(graph, self.load_part)
            try:
                result["typed_readback"] = view.validate()
                result["compare_original"] = view.compare_original(value, self.classes)
            finally:
                view.close()
        name = "%06d.json" % seq
        pin = write_new(self.root / "entries" / name, compact(result))
        self.disk_bytes += pin["bytes"]
        self.entries.append({"name": name, "label": label, **pin})
        return {"durable": True, "sequence": seq, "sha256": pin["sha256"]}

    def retain(self, envelope):
        return self.snapshot(envelope["label"], envelope["value"])

    def live(self, label, value):
        return self.snapshot(label, value, compare=label in
                             ("complete_live_scalar_forward", "complete_live_pullback_return"))

    def native(self, value):
        receipt = self.snapshot("native_original", value)
        if value.get("operation") == "native_numeric":
            target = self.native_commands if value["phase"] == "request" else self.native_returns
            target[value["command"]] += 1
        if value.get("operation") == "native_worker_terminal":
            self.native_terminal = value
        return receipt

    def finish(self):
        for pin in self.blobs.values():
            self.raw(pin)
        for entry in self.entries:
            raw = (self.root / "entries" / entry["name"]).read_bytes()
            if len(raw) != entry["bytes"] or hashlib.sha256(raw).hexdigest() != entry["sha256"]:
                raise ValueError("Complete logical record identity differs")
        result = {"schema": "ndu.mm4.vector.content-addressed-retention.v1",
                  "entries": self.entries, "blobs": self.blobs,
                  "raw_unique_bytes": self.raw_bytes, "disk_bytes": self.disk_bytes,
                  "all_blob_and_entry_bytes_read_back": True,
                  "logical_graphs_use_original_MM4_encoder": True,
                  "cross_capture_object_id_cache": False,
                  "native_commands": self.native_commands, "native_returns": self.native_returns,
                  "native_terminal": self.native_terminal}
        write_new(self.root / "INDEX.json", compact(result))
        return {k: v for k, v in result.items() if k not in ("entries", "blobs")}
