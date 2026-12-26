"""Create-only durable originals; no model code is called by the storage API."""
import hashlib
from dataclasses import fields, is_dataclass
import io
import json
import os
from pathlib import Path
import struct
import numpy as np

RAW_CAP = 64*1024*1024
RETURN_RESERVE = 128*1024
INTENT_RESERVE = 4096
RETURN_EVENT_RESERVE = 4096


def encode_return(value):
    """Data-only NPZ plus a typed tree; no pickle, eval or model reconstruction."""
    arrays = {}
    def visit(item, depth=0):
        if depth > 12:
            raise ValueError("Returned object nesting exceeds the registered finite layout")
        if isinstance(item, (np.ndarray, np.generic)):
            array = np.asarray(item)
            if array.dtype.hasobject or array.dtype.fields is not None or len(arrays) >= 64:
                raise ValueError("Returned array dtype/count is not a registered numeric layout")
            name = "array"+str(len(arrays))
            arrays[name] = array
            return {"array": name, "dtype": array.dtype.str, "shape": list(array.shape)}
        if is_dataclass(item):
            return {"dataclass": type(item).__module__+"."+type(item).__qualname__,
                    "fields": {f.name: visit(getattr(item, f.name), depth+1) for f in fields(item)}}
        if isinstance(item, (tuple, list)):
            return {type(item).__name__: [visit(x, depth+1) for x in item]}
        if isinstance(item, dict) and all(type(k) is str for k in item):
            return {"dict": {k: visit(v, depth+1) for k, v in item.items()}}
        if type(item) is float:
            return {"binary64_le": struct.pack("<d", item).hex()}
        if item is None or type(item) in (str, int, bool):
            return item
        raise TypeError("Unsupported registered return type: "+type(item).__name__)
    tree = visit(value)
    if sum(a.nbytes for a in arrays.values()) > 32768:
        raise ValueError("Returned array bytes exceed the registered two-context layout")
    tree_raw = json.dumps(tree, sort_keys=True, allow_nan=False, separators=(",", ":")).encode()
    arrays["typed_tree_json"] = np.frombuffer(tree_raw, dtype=np.uint8)
    stream = io.BytesIO()
    np.savez_compressed(stream, **arrays)
    return stream.getvalue()


def plain(value):
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, dict):
        return {str(k): plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [plain(v) for v in value]
    return value


class Store:
    def __init__(self, root):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=False)
        self.journal = (self.root/"journal.jsonl").open("x", encoding="utf-8")
        self.sequence = self.bytes_written = 0
        self.last_return_retention = None

    def child(self, name):
        if not name or not all(c.isalnum() or c in "_-" for c in name):
            raise ValueError("Invalid retained scope name")
        return Sink(self, name)

    def event(self, phase, **fields):
        if {"sequence", "phase"} & fields.keys():
            raise ValueError("Journal metadata cannot be overwritten")
        record = {"sequence": self.sequence, "phase": phase, **plain(fields)}
        text = json.dumps(record, sort_keys=True, allow_nan=False)+"\n"
        if phase == "before_call" and len(text.encode()) > INTENT_RESERVE:
            raise RuntimeError("Call intent exceeds its pre-computation reservation")
        self.sequence += 1
        self.journal.write(text)
        self.journal.flush()
        os.fsync(self.journal.fileno())
        self.bytes_written += len(text.encode())
        self.check_size()

    def check_size(self):
        if self.bytes_written > RAW_CAP:
            raise RuntimeError("The retained 64 MiB scientific-prefix quota is exhausted")

    def reserve_return(self):
        if self.bytes_written+RETURN_RESERVE+INTENT_RESERVE+RETURN_EVENT_RESERVE > RAW_CAP:
            raise RuntimeError("No bounded return reservation remains; operation was not entered")

    def write_return_bytes(self, path, raw):
        with path.open("xb") as stream:
            stream.write(raw); stream.flush(); os.fsync(stream.fileno())
        if path.read_bytes() != raw:
            raise OSError("Complete returned-object byte readback differs")

    def retain_return(self, scope, kind, label, value, entered, completed):
        name = str(self.sequence).zfill(6)+"_"+scope+"_"+kind+"_complete_return.npz"
        self.last_return_retention = {"scope": scope, "kind": kind, "label": label,
            "status": "serialization_not_complete", "path": name, "bytes_retained": False}
        raw = encode_return(value)
        self.last_return_retention.update({"status": "serialized_not_written", "bytes": len(raw),
                                          "sha256": hashlib.sha256(raw).hexdigest()})
        # No event or cooperative quota check may precede this returned-byte write.
        self.write_return_bytes(self.root/name, raw)
        self.bytes_written += len(raw)
        self.last_return_retention.update({"status": "returned_bytes_fsynced_and_readback_verified", "bytes_retained": True})
        self.event("returned_call", scope=scope, kind=kind, label=label,
                   entered=entered, completed=completed, original=dict(self.last_return_retention))
        if len(raw) > RETURN_RESERVE:
            raise RuntimeError("Returned object exceeded its reserved contract; original was retained")
        return dict(self.last_return_retention)

    def close(self):
        self.journal.close()

    def arrays(self, label, values):
        name = str(self.sequence).zfill(6)+"_"+label+".npz"
        path = self.root/name
        self.event("before_array_write", path=name, keys=list(values))
        with path.open("xb") as stream:
            np.savez_compressed(stream, **values)
            stream.flush()
            os.fsync(stream.fileno())
        size = path.stat().st_size
        self.bytes_written += size
        self.event("retained_arrays", path=name, bytes=size, sha256=hashlib.sha256(path.read_bytes()).hexdigest())
        if size > 4*1024*1024:
            raise RuntimeError("One retained array file exceeds 4 MiB")

    def finish(self, name, value):
        path = self.root/name
        with path.open("x", encoding="utf-8") as stream:
            json.dump(plain(value), stream, indent=2, sort_keys=True, allow_nan=False)
            stream.write("\n"); stream.flush(); os.fsync(stream.fileno())
        return path


class Sink:
    def __init__(self, store, name):
        self.store, self.name = store, name

    def event(self, phase, **fields):
        self.store.event(phase, scope=self.name, **fields)

    def arrays(self, label, values):
        self.store.arrays(self.name+"_"+label, values)

    def reserve_return(self):
        self.store.reserve_return()

    def retain_return(self, kind, label, value, entered, completed):
        return self.store.retain_return(self.name, kind, label, value, entered, completed)

    def return_retention_status(self):
        return None if self.store.last_return_retention is None else dict(self.store.last_return_retention)
