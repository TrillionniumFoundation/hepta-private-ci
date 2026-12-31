"""Lossless bounded binary snapshots; no pickle and no candidate computations."""
import dataclasses
from fractions import Fraction
from .q_io import require

MAX_NODES = 65536
MAX_DEPTH = 16
MAX_INTEGER_BITS = 524352
MAX_BYTES = 2097152
_ALLOWED_MODULES = frozenset(("dyadic_endpoint_v1.contract", "dyadic_endpoint_v1.bounded",
                              "joint_mass_trainable_critic_v1.contract",
                              "joint_mass_trainable_critic_v1.work"))


def snapshot(value) -> bytes:
    parts = [b"HEPTA-DYADIC-QUALIFICATION-SNAPSHOT-V2\x00"]
    total, nodes = len(parts[0]), 0

    def put(raw):
        nonlocal total
        require(type(raw) is bytes, "SNAPSHOT_BYTES")
        total += len(raw)
        require(total <= MAX_BYTES, "SNAPSHOT_CAPACITY")
        parts.append(raw)

    def length(number):
        require(0 <= number < 2**32, "SNAPSHOT_LENGTH")
        put(number.to_bytes(4, "big"))

    def integer(number):
        require(number.bit_length() <= MAX_INTEGER_BITS, "SNAPSHOT_INTEGER_BITS")
        raw = abs(number).to_bytes((number.bit_length() + 7) // 8, "big")
        put(b"-" if number < 0 else b"+")
        length(len(raw))
        put(raw)

    def visit(item, depth):
        nonlocal nodes
        nodes += 1
        require(nodes <= MAX_NODES and depth <= MAX_DEPTH, "SNAPSHOT_NODE_DEPTH")
        kind = type(item)
        if item is None:
            put(b"N")
        elif kind is bool:
            put(b"T" if item else b"F")
        elif kind is int:
            put(b"I")
            integer(item)
        elif kind is Fraction:
            put(b"Q")
            integer(item.numerator)
            integer(item.denominator)
        elif kind is bytes:
            put(b"B")
            length(len(item))
            put(item)
        elif kind is str:
            raw = item.encode("utf-8")
            require(len(raw) <= 32768, "SNAPSHOT_STRING")
            put(b"S")
            length(len(raw))
            put(raw)
        elif kind in (tuple, list):
            put(b"(" if kind is tuple else b"[")
            length(len(item))
            for member in item:
                visit(member, depth + 1)
        elif kind is dict:
            require(all(type(k) is str for k in item), "SNAPSHOT_DICT_KEYS")
            put(b"D")
            length(len(item))
            for key in sorted(item):
                visit(key, depth + 1)
                visit(item[key], depth + 1)
        elif dataclasses.is_dataclass(item) and not isinstance(item, type):
            require(kind.__module__ in _ALLOWED_MODULES, "SNAPSHOT_NOMINAL_MODULE")
            fields = dataclasses.fields(item)
            require(len(fields) <= 32, "SNAPSHOT_FIELD_COUNT")
            put(b"C")
            visit(kind.__module__ + "." + kind.__qualname__, depth + 1)
            length(len(fields))
            for field in fields:
                visit(field.name, depth + 1)
                visit(getattr(item, field.name), depth + 1)
        else:
            raise TypeError("UNSUPPORTED_SNAPSHOT_TYPE:" + kind.__module__ + "." + kind.__name__)

    visit(value, 0)
    result = b"".join(parts)
    require(len(result) <= MAX_BYTES, "SNAPSHOT_FINAL_BYTES")
    return result


def report_fields(value) -> dict:
    require(dataclasses.is_dataclass(value) and not isinstance(value, type), "WORK_DATACLASS")
    require(type(value).__module__ in _ALLOWED_MODULES, "WORK_NOMINAL_MODULE")
    return {field.name: getattr(value, field.name) for field in dataclasses.fields(value)}
