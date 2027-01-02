"""Bounded exact event capture; the caller supplies create-only durable storage."""
from dataclasses import fields
from fractions import Fraction as F
from hashlib import sha256
import json
import struct

from cell_global_mm_adapter import Parameters
from cell_terminal_law import (CommonContract, CostMode, EvaluationError,
                               FrozenLaw, ObjectiveFamily, TerminalAtom)
from poll_protocol import WIRE_DATACLASSES

MAX_EVENT_BYTES = 4 << 20
MAX_TRACE_BYTES = 64 << 20
MAX_EVENTS = 160


def encode(value):
    count = 0
    kinds = WIRE_DATACLASSES + (Parameters, CommonContract, EvaluationError,
                               FrozenLaw, TerminalAtom)

    def walk(item, depth):
        nonlocal count
        count += 1
        if depth > 24 or count > 100000:
            raise ValueError("poll retained structure bound")
        kind = type(item)
        if item is None or kind is bool:
            return item
        if kind is int:
            if abs(item).bit_length() > 512:
                raise ValueError("poll retained integer bound")
            return {"int": str(item)}
        if kind is F:
            if max(abs(item.numerator).bit_length(), item.denominator.bit_length()) > 512:
                raise ValueError("poll retained Fraction bound")
            return {"Fraction": [str(item.numerator), str(item.denominator)]}
        if kind is float:
            return {"binary64": struct.pack(">d", item).hex()}
        if kind is bytes:
            if len(item) > 65536:
                raise ValueError("poll retained source byte bound")
            return {"bytes_hex": item.hex()}
        if kind is str:
            if len(item) > 262144 or len(item.encode()) > 262144:
                raise ValueError("poll retained text bound")
            return item
        if kind in (ObjectiveFamily, CostMode):
            return {"enum": kind.__name__, "value": item.value}
        if kind in kinds:
            return {"dataclass": kind.__name__,
                    "fields": {f.name: walk(getattr(item, f.name), depth + 1)
                               for f in fields(item)}}
        if kind in (tuple, list):
            if len(item) > 256:
                raise ValueError("poll retained sequence bound")
            return {"sequence": kind.__name__, "items": [walk(x, depth + 1) for x in item]}
        if kind is dict and len(item) <= 128 and all(type(k) is str for k in item):
            return {k: walk(v, depth + 1) for k, v in item.items()}
        raise TypeError("unsupported poll retained type: " + kind.__name__)

    raw = (json.dumps(walk(value, 0), sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False) + "\n").encode()
    if len(raw) > MAX_EVENT_BYTES:
        raise ValueError("poll event byte bound")
    return raw


def error_record(error):
    try:
        message = str(error)
    except BaseException:
        message = "<exception message unavailable>"
    raw = message.encode("utf-8", "backslashreplace")
    return {"module": type(error).__module__, "type": type(error).__name__,
            "message": {"prefix": raw[:4096].decode("utf-8", "replace"),
                        "bytes": len(raw), "sha256": sha256(raw).hexdigest(),
                        "complete": len(raw) <= 4096}}


class Trace:
    def __init__(self, sink, journal):
        if type(journal) is not dict or journal:
            raise ValueError("fresh poll trace journal required")
        self.sink, self.journal, self.failed = sink, journal, False
        journal.update(events=[], bytes=0, pending=None, first_retention_error=None)

    def put(self, kind, payload):
        if self.failed:
            raise RuntimeError("poll retention failure is latched")
        event = {"index": len(self.journal["events"]), "kind": kind, "payload": payload}
        self.journal["pending"] = event
        try:
            if event["index"] >= MAX_EVENTS:
                raise ValueError("poll event count bound")
            raw = encode(event)
            if self.journal["bytes"] + len(raw) > MAX_TRACE_BYTES:
                raise ValueError("poll trace aggregate bound")
            event_id = sha256(raw).hexdigest()
            receipt = self.sink.append_once(event["index"], event_id, raw)
            if type(receipt) is not bytes or not 0 < len(receipt) <= 65536:
                raise ValueError("complete bounded retention receipt required")
            self.journal["events"].append(
                {"event": json.loads(raw), "sha256": event_id, "bytes": len(raw), "receipt": receipt})
            self.journal["bytes"] += len(raw)
            self.journal["pending"] = None
            return event_id
        except BaseException as error:
            self.failed = True
            self.journal["first_retention_error"] = error_record(error)
            raise
