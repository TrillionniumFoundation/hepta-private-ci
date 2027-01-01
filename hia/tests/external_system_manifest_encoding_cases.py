"""Real proposal fixtures and independent Python JSON answers for the ABI gate."""

from dataclasses import replace
import hashlib
import importlib.util
import json
from pathlib import Path
import random
import struct
import sys

FIELDS = (
    "systemId", "systemClass", "hostIdentityDigest", "osReleaseDigest",
    "packageInventoryDigest", "filesystemScopeDigest", "identityMapDigest",
    "networkSurfaceDigest", "secretReferenceDigest", "observedAt",
    "authorizationWitness", "serviceGraphDigest",
)
POINTS = (0, 8, 9, 10, 12, 13, 31, 32, 34, 47, 92, 126, 127, 128,
          0x7FF, 0x800, 0xD7FF, 0xD800, 0xDFFF, 0xE000, 0xFFFF,
          0x10000, 0x1F642, 0x10FFFF)
U64 = (1 << 64) - 1


def dumps(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False)


class ObservedText(str):
    def __len__(self):
        return 1

    def replace(self, *args, **kwargs):
        return "1970-01-01T00:00:00.000009+00:00"

    def __iter__(self):
        raise AssertionError("str subclass iterator was consulted")

    def __getitem__(self, key):
        raise AssertionError("str subclass subscription was consulted")

    def encode(self, *args, **kwargs):
        raise AssertionError("str subclass encoding was consulted")

    def __str__(self):
        raise AssertionError("str subclass __str__ was consulted")


def original_module(path):
    name = "assimilation.contracts._frozen_manifest_original"
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def proposal_cases(candidate, options):
    for point in POINTS:
        yield "time-separator-" + hex(point), candidate, {
            **options, "observed_at": "1970-01-01" + chr(point) + "00:00:00.000009Z",
        }
    invalid = (False, True, None, 0, 1, [], ["x"], {})
    for key in ("system_id", "proposal_id", "objective_digest", "owner_identity", "observed_at"):
        for index, value in enumerate(invalid):
            yield f"argument-{key}-{index}", candidate, {**options, key: value}
    for key in ("host_digest", "enrollment_receipt_digest"):
        for index, value in enumerate(invalid):
            changed = json.loads(candidate.payload)
            changed["scope"][key] = value
            raw = dumps(changed).encode("ascii")
            altered = replace(candidate, payload=raw, sha256=hashlib.sha256(raw).hexdigest())
            yield f"scope-{key}-{index}", altered, options
    for length in (0, 1, 4095, 4096, 4097, 8191, 8192, 8193, 65_537):
        text = ("/\\\"\x00\b\f\n\r\t\x7f\ud800\udfff\U0001f642" * (length + 1))[:length]
        yield f"subclass-{length}", candidate, {**options, "observed_at": ObservedText(text)}


def manifest_cases():
    values = ["", "plain", "/\\\"\b\f\n\r\t\x00\x1f\x7f",
              "\ud83d\ude42", "\U0001f642", "".join(chr(point) for point in POINTS)]
    values.extend("x" * size for size in (4095, 4096, 4097, 8193, 65_537))
    rng = random.Random(914)
    for _ in range(32):
        values.append("".join(chr(rng.randrange(0x110000)) for _ in range(rng.randrange(1, 8194))))
    for variant in (0, 1):
        names = FIELDS if variant == 0 else FIELDS[:-1]
        for index, value in enumerate(values):
            rows = list(names)
            rng.shuffle(rows)
            yield f"manifest-{variant}-{index}", {
                key: value if key == "observedAt" else ("value" if index else "")
                for key in rows
            }


def answer(function, candidate, options):
    try:
        result = function(candidate, **options)
        return {"status": "returned", "payload_ascii": result.payload.decode("ascii"),
                "sha256": result.sha256}
    except Exception as error:
        return {"status": "exception", "type": type(error).__name__, "message": str(error)}


class Expected:
    """Independent JSON oracle and observable protocol cursor, never a fallback."""
    def __init__(self, value):
        # json.dumps itself supplies ordering and uses underlying str contents.
        pairs = json.loads(dumps(value), object_pairs_hook=lambda rows: rows)
        self.rows = tuple((key, str.__str__(item)) for key, item in value.items())
        self.keys = tuple(key for key, _ in pairs)
        self.indices = tuple(next(i for i, row in enumerate(self.rows) if row[0] == key)
                             for key in self.keys)
        self.lengths = tuple(len(self.rows[index][1]) for index in self.indices)
        self.variant = int(len(self.rows) == 11)
        self.phase, self.ordinal, self.offset = 0, 0, 0
        self.state = None
        self.plan = []

    def _state(self):
        unused = 12 - len(self.rows)
        return struct.pack("<32Q", 1, self.phase, self.variant, len(self.rows),
                           self.ordinal, self.offset, 0, 0,
                           *self.indices, *([U64] * unused),
                           *self.lengths, *([0] * unused))

    def step(self, raw):
        version, operation, argument, reserved = struct.unpack_from("<4Q", raw)
        assert version == 1
        used = 0
        if operation == 0:
            assert self.state is None
            records = b"".join(
                struct.pack("<2Q", len(key), len(text)) + key.encode("ascii")
                for key, text in self.rows
            )
            assert raw == struct.pack("<4Q", 1, 0, self.variant, len(self.rows)) + records
            fragment = b"{"
        elif operation == 1:
            assert self.phase == 0 and reserved == 0
            assert raw[32:288] == self.state and 0 <= argument <= 4096
            text = self.rows[self.indices[self.ordinal]][1]
            part = str.__getitem__(text, slice(self.offset, self.offset + argument))
            scalars = tuple(ord(char) for char in str.__iter__(part))
            assert len(part) == argument and (argument or not len(text))
            assert raw[288:] == struct.pack("<" + "I" * argument, *scalars)
            prefix = (b"," if self.ordinal else b"") + dumps(self.keys[self.ordinal]).encode() + b':"'
            fragment = (prefix if self.offset == 0 else b"") + dumps(part)[1:-1].encode("ascii")
            self.offset += argument
            if self.offset == len(text):
                fragment += b'"'
                self.ordinal += 1
                self.offset = 0
                self.phase = int(self.ordinal == len(self.rows))
            used = argument
        else:
            assert operation == 2 and argument == reserved == 0 and self.phase == 1
            assert raw == struct.pack("<4Q", 1, 2, 0, 0) + self.state
            self.phase, fragment = 2, b"}"
        self.state = self._state()
        row = self.indices[self.ordinal] if self.phase == 0 else U64
        reply = (struct.pack("<8Q", 1, operation, self.phase, row, self.offset,
                             used, len(fragment), 0) + self.state + fragment)
        self.plan.append((raw, reply))
        return reply
