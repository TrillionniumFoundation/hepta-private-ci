"""DRAFT synchronous word retention; importing this file does not import NumPy/Torch.

A completed callback means its binary sidecars, event and directory entries have
been fsynced. It does not mean any scientific assertion passed. Partial files
are never replaced, resumed, or silently counted as complete. This is a bounded
cooperative writer, not a hostile-code sandbox or a training-restart facility.
"""
import hashlib
import json
import math
import os
from pathlib import Path
import re
import struct
import sys

TOTAL_CAP = 56 << 20
NORMAL_CAP = 52 << 20
ARRAY_CAP = 16 << 20
IDENTITY_CAP = 128 << 20
JOURNAL_CAP = 3 << 20
MAX_OBJECTS = 2048
CHUNK = 1 << 20


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def fsync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


class Retention:
    def __init__(self, root, budget):
        self.root = Path(root)
        self.root.mkdir(parents=False, exist_ok=False)
        fsync_dir(self.root.parent)
        self.arrays = self.root / "arrays"
        self.arrays.mkdir(exist_ok=False)
        fsync_dir(self.root)
        self.budget = budget
        self.np = self.torch = None
        self.total_bytes = self.journal_bytes = 0
        self.event_id = self.object_id = self.call_id = 0
        self.failed = False
        self.closed = False
        self.objects = []
        self.calls = []
        self.journal = (self.root / "EVENTS.jsonl").open("xb")
        self._line({"kind": "FORMAT", "schema": "hepta.adaround.words.v1",
                    "byte_order": sys.byteorder, "normal_cap": NORMAL_CAP,
                    "total_cap": TOTAL_CAP, "raw_tensor_pickle": False}, True)

    def bind(self, np, torch):
        if self.np is not None or self.torch is not None or self.closed:
            raise ValueError("bind the observed packages once")
        self.np, self.torch = np, torch

    def summary(self):
        return {"calls_started": self.call_id, "calls_complete": len(self.calls),
                "objects_started": self.object_id,
                "objects_complete": sum(x["complete"] for x in self.objects),
                "bytes_written": self.total_bytes, "journal_bytes": self.journal_bytes,
                "writer_failed": self.failed, "journal_closed": self.closed}

    def _line(self, value, emergency=False):
        if self.closed:
            raise ValueError("closed retention journal")
        raw = (json.dumps({"event": self.event_id, **value}, sort_keys=True,
                          separators=(",", ":"), allow_nan=False) + "\n").encode()
        cap = TOTAL_CAP if emergency else NORMAL_CAP
        if (len(raw) > (1 << 20) or self.journal_bytes + len(raw) > JOURNAL_CAP or
                self.total_bytes + len(raw) > cap or self.event_id >= 10000):
            raise ValueError("bounded journal or total output cap")
        count = self.journal.write(raw)
        if count != len(raw):
            raise OSError("short journal write")
        self.total_bytes += count
        self.journal_bytes += count
        self.journal.flush()
        os.fsync(self.journal.fileno())
        fsync_dir(self.root)
        self.event_id += 1

    def _word_view(self, value, identity_only, emergency):
        np, torch = self.np, self.torch
        is_torch = torch is not None and torch.is_tensor(value)
        if is_torch:
            desc = {"origin": "torch", "shape": list(value.shape),
                    "dtype": str(value.dtype), "device": str(value.device),
                    "layout": str(value.layout), "requires_grad": bool(value.requires_grad),
                    "declared_elements": value.numel()}
        elif np is not None and isinstance(value, np.ndarray):
            desc = {"origin": "numpy", "shape": list(value.shape), "dtype": value.dtype.str,
                    "device": "cpu", "strides": list(value.strides), "declared_elements": int(value.size)}
        else:
            raise TypeError("only declared tensor or ndarray words")
        self._line({"kind": "ARRAY_RETURN_OBSERVED", "call": self.call_id,
                    "identity_only": identity_only, "descriptor": desc}, emergency)
        if not emergency:
            self.budget()
        # Descriptors survive a failed device-to-host transfer. No claim of whole
        # retention is made until the full words have been copied and fsynced.
        if is_torch:
            allowed = {"torch.float16": 2, "torch.bfloat16": 2, "torch.float32": 4,
                       "torch.float64": 8, "torch.int8": 1, "torch.uint8": 1,
                       "torch.int16": 2, "torch.int32": 4, "torch.int64": 8,
                       "torch.bool": 1}
            if value.layout != torch.strided or str(value.dtype) not in allowed:
                raise ValueError("unreviewed tensor representation")
            expected = value.numel() * allowed[str(value.dtype)]
            if expected > (IDENTITY_CAP if identity_only else ARRAY_CAP):
                raise ValueError("tensor byte cap before host copy")
            # reshape handles scalar Adam step tensors; uint8 view avoids
            # bfloat16-to-NumPy conversion or any floating-point cast.
            host = value.detach().to(device="cpu", non_blocking=False).contiguous()
            a = host.reshape(-1).view(torch.uint8).numpy()
        else:
            if value.dtype.hasobject or value.dtype.kind not in "biuf":
                raise ValueError("unreviewed NumPy representation")
            expected = int(value.nbytes)
            if expected > (IDENTITY_CAP if identity_only else ARRAY_CAP):
                raise ValueError("array byte cap before contiguous copy")
            a = np.ascontiguousarray(value).view(np.uint8).reshape(-1)
        view = memoryview(a).cast("B")
        if len(view) != expected:
            raise ValueError("returned word extent")
        desc["byte_order"] = sys.byteorder if is_torch else value.dtype.byteorder
        desc["word_bytes"] = expected
        return view, desc

    def _binary(self, view, descriptor, emergency=False, identity_only=False):
        if identity_only:
            h = hashlib.sha256()
            for start in range(0, len(view), CHUNK):
                if not emergency:
                    self.budget()
                h.update(view[start:start + CHUNK])
            result = {**descriptor, "bytes": len(view), "sha256": h.hexdigest(),
                      "full_words_retained": False, "identity_only": True}
            self._line({"kind": "ARRAY_IDENTITY_COMPLETE", "call": self.call_id,
                        "value": result}, emergency)
            return result
        if self.object_id >= MAX_OBJECTS or len(view) > ARRAY_CAP:
            raise ValueError("bounded tensor inventory")
        cap = TOTAL_CAP if emergency else NORMAL_CAP
        if self.total_bytes + len(view) + 16384 > cap:
            raise ValueError("reserve exact output and object metadata before write")
        index = self.object_id
        self.object_id += 1
        relative = "arrays/%06d.bin" % index
        path = self.root / relative
        actual, h, durability = 0, hashlib.sha256(), False
        try:
            with path.open("xb", buffering=0) as stream:
                try:
                    for start in range(0, len(view), CHUNK):
                        if not emergency:
                            self.budget()
                        block = view[start:start + CHUNK]
                        count = stream.write(block)
                        if count:
                            h.update(block[:count])
                            actual += count
                            self.total_bytes += count
                        if count != len(block):
                            raise OSError("short sidecar write")
                finally:
                    stream.flush()
                    os.fsync(stream.fileno())
            fsync_dir(self.arrays)
            durability = True
            result = {**descriptor, "path": relative, "bytes": actual,
                      "sha256": h.hexdigest(), "complete": actual == len(view),
                      "durability_confirmed": True, "full_words_retained": True}
            self._line({"kind": "ARRAY_COMPLETE", "call": self.call_id, "value": result}, emergency)
            self.objects.append(result)
            return result
        except BaseException as exc:
            partial = {**descriptor, "path": relative, "bytes_written_prefix": actual,
                       "prefix_sha256": h.hexdigest(), "complete": False,
                       "durability_confirmed": durability,
                       "error": {"type": type(exc).__name__, "message": str(exc)}}
            self.objects.append(partial)
            self.failed = True
            try:
                self._line({"kind": "ARRAY_FAILED_PREFIX", "call": self.call_id,
                            "value": partial}, True)
            except BaseException:
                pass
            raise

    def _convert(self, value, emergency=False, depth=0, identity_only=False):
        if depth > 12:
            raise ValueError("bounded metadata depth")
        if value is None or type(value) in (str, int, bool):
            if type(value) is str and len(value) > 65536:
                raise ValueError("bounded metadata string")
            if type(value) is int and value.bit_length() > 4096:
                raise ValueError("bounded metadata integer")
            return value
        if type(value) is float:
            return value if math.isfinite(value) else {"nonfinite_python_float_f64_le_word": struct.pack("<d", value).hex()}
        if type(value) is bytes:
            self._line({"kind": "BYTES_RETURN_OBSERVED", "call": self.call_id,
                        "bytes": len(value)}, emergency)
            return self._binary(memoryview(value), {"origin": "bytes"}, emergency, identity_only)
        if ((self.torch is not None and self.torch.is_tensor(value)) or
                (self.np is not None and isinstance(value, self.np.ndarray))):
            view, descriptor = self._word_view(value, identity_only, emergency)
            return self._binary(view, descriptor, emergency, identity_only)
        if type(value) in (tuple, list):
            if len(value) > 1024:
                raise ValueError("bounded metadata sequence")
            return [self._convert(x, emergency, depth + 1) for x in value]
        if type(value) is dict:
            if len(value) > 256 or any(type(k) is not str for k in value):
                raise ValueError("bounded string-keyed metadata")
            return {k: self._convert(v, emergency, depth + 1,
                                     identity_only=(k == "tensor_identity_only"))
                    for k, v in value.items()}
        # Unknown live objects are never pickled or stringified into a fake state.
        self._line({"kind": "UNSUPPORTED_RETURN_TYPE", "call": self.call_id,
                    "module": type(value).__module__, "type": type(value).__qualname__}, True)
        raise TypeError("unsupported observed value type")

    def __call__(self, label, value):
        if self.closed or not re.fullmatch("[A-Z][A-Z0-9_]{0,79}", label):
            raise ValueError("open journal and fixed label")
        emergency = ("FAILED" in label or "FAILURE" in label or
                     (label == "TRAINING_CHECKPOINT" and type(value) is dict and
                      value.get("reason") == "failure_observed_state"))
        if self.failed and not emergency:
            raise ValueError("writer failure does not authorize another normal callback")
        self.call_id += 1
        call = self.call_id
        self._line({"kind": "CALL_STARTED", "call": call, "label": label,
                    "value_type": type(value).__qualname__}, emergency)
        try:
            converted = self._convert(value, emergency)
            self._line({"kind": "CALL_COMPLETE", "call": call, "label": label,
                        "value": converted}, emergency)
            result = {"call": call, "label": label, "value": converted}
            self.calls.append({"call": call, "label": label})
            return result
        except BaseException as exc:
            self.failed = True
            try:
                self._line({"kind": "CALL_FAILED_PREFIX", "call": call, "label": label,
                            "error": {"type": type(exc).__name__, "message": str(exc)}}, True)
            except BaseException:
                pass
            raise

    def finish(self, result):
        """Bounded final metadata; does not touch another tensor or resume work."""
        if self.closed:
            raise ValueError("one final retention seal")
        self._line({"kind": "FINAL_RESULT_BEFORE_SEAL", "value": result}, True)
        self.journal.flush()
        os.fsync(self.journal.fileno())
        self.journal.close()
        self.closed = True
        journal_raw = (self.root / "EVENTS.jsonl").read_bytes()
        index = {"schema": "hepta.adaround.retention-index.v1", "journal": pin(journal_raw),
                 "objects": self.objects, "calls": self.calls, "summary": self.summary(),
                 "not_retained": ["full training images", "full float targets",
                                  "full prefix activations", "all intermediate loss/forward tensors"]}
        for name, value in (("RETENTION_INDEX.json", index), ("RESULT.json", result)):
            raw = (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
            if len(raw) > (1 << 20) or self.total_bytes + len(raw) > TOTAL_CAP:
                raise ValueError("final output cap")
            with (self.root / name).open("xb") as stream:
                count = stream.write(raw)
                if count != len(raw):
                    raise OSError("short final metadata write")
                self.total_bytes += count
                stream.flush()
                os.fsync(stream.fileno())
            fsync_dir(self.root)
        return {"result": pin((self.root / "RESULT.json").read_bytes()),
                "index": pin((self.root / "RETENTION_INDEX.json").read_bytes())}
