"""Linux x86-64 HIA row selector; binary keys and exact signed Q24 values.

Metadata handles and active flags must already be validated by the caller.
This isolated profile does not replace MemoryBank provenance or lifecycle rules.
"""

import base64
import ctypes
import hashlib
import json
from numbers import Real
import os
from pathlib import Path
import platform
import tempfile


Q = 1 << 24
MAX_ROWS = 4096
NATIVE_SHA256 = "e3d19b028eb8b806f16107241c8dec2dbba2cd718ba3db036e5f0d26108985e8"


def pack_key(key32):
    key = tuple(key32)
    if len(key) != 32 or any(
        not isinstance(x, Real) or isinstance(x, bool) or x not in (-1, 1) for x in key
    ):
        raise ValueError("HIA binary-key profile requires exactly 32 values in {-1,+1}")
    return sum(int(x == 1) << i for i, x in enumerate(key))


def handle(value):
    if type(value) is not int or not 0 <= value < 1 << 32:
        raise ValueError("metadata handle must be an unsigned 32-bit integer")
    return value


class NativeMatcher:
    """A real HIA shared-library invocation with durable request/return records."""

    def __init__(self, journal_path):
        if platform.system() != "Linux" or platform.machine() not in (
            "x86_64",
            "AMD64",
        ):
            raise OSError("this HIA artifact requires Linux x86-64")
        encoded = Path(__file__).with_name("hia_memory.so.base64").read_text().strip()
        data = base64.b64decode(encoded, validate=True)
        if hashlib.sha256(data).hexdigest() != NATIVE_SHA256:
            raise ValueError("HIA native artifact integrity mismatch")
        self.temporary = tempfile.TemporaryDirectory(prefix="hcsn-memory-hia-")
        binary = Path(self.temporary.name) / "memory.so"
        binary.write_bytes(data)
        self.library = ctypes.CDLL(str(binary))
        self.native = self.library.memory_match
        self.native.argtypes = [ctypes.c_uint64] * 6
        self.native.restype = ctypes.c_uint64
        self.journal = Path(journal_path).open("x", encoding="utf-8")
        self.calls, self.failed = 0, False
        self._record({"kind": "header", "native_sha256": NATIVE_SHA256})

    def _record(self, record):
        if self.failed:
            raise OSError("native return retention previously failed")
        try:
            self.journal.write(
                json.dumps(record, sort_keys=True, allow_nan=False) + "\n"
            )
            self.journal.flush()
            os.fsync(self.journal.fileno())
        except BaseException:
            self.failed = True
            raise

    def match_words(self, *words):
        if len(words) != 6 or any(
            type(x) is not int or not 0 <= x < 1 << 64 for x in words
        ):
            raise ValueError("exactly six unsigned 64-bit words required")
        self._record({"kind": "request", "sequence": self.calls, "words": words})
        result = int(self.native(*words))
        self._record({"kind": "returned", "sequence": self.calls, "raw_return": result})
        self.calls += 1
        return result

    def select(
        self, keys, values_q24, scopes, sources, active, *, key32, scope, source, budget
    ):
        """Return a V row selected by HIA; reject cross-source duplicate keys.

        First scan compares key/scope and active row tokens. A unique match then
        passes the native source gate. Partial scans never return a value.
        """
        packed = tuple(pack_key(k) for k in keys)
        values = tuple(tuple(v) for v in values_q24)
        scopes, sources, active = tuple(scopes), tuple(sources), tuple(active)
        n = len(packed)
        if n > MAX_ROWS or any(len(x) != n for x in (values, scopes, sources, active)):
            raise ValueError("row arrays must have equal length <= 4096")
        if any(
            len(v) != 32 or any(type(x) is not int or not -Q <= x <= Q for x in v)
            for v in values
        ):
            raise ValueError("values must be 32 exact signed Q24 integers in [-Q,Q]")
        scopes, sources = tuple(map(handle, scopes)), tuple(map(handle, sources))
        scope, source, query = handle(scope), handle(source), pack_key(key32)
        if any(type(x) is not bool for x in active):
            raise ValueError("active flags must be caller-validated booleans")
        if type(budget) is not int or not 0 <= budget <= MAX_ROWS:
            raise ValueError("budget must be an integer in [0,4096]")
        result = {"status": "Miss", "index": None, "value_q24": None}
        if budget < n:
            return dict(result, status="BudgetExceeded")
        hits = []
        for i, rowkey in enumerate(packed):
            chosen = self.match_words(
                query,
                rowkey,
                scope << 32,
                scopes[i] << 32,
                i + 1 if active[i] else 0,
                budget,
            )
            if chosen not in (0, i + 1):
                raise ArithmeticError("HIA returned an invalid row token")
            if chosen:
                hits.append(chosen - 1)
        if len(hits) > 1:
            return dict(result, status="Conflict")
        if not hits:
            return result
        i = hits[0]
        chosen = self.match_words(
            query,
            packed[i],
            (scope << 32) | source,
            (scopes[i] << 32) | sources[i],
            i + 1,
            budget,
        )
        if chosen == 0:
            return dict(result, status="SourceMismatch")
        if chosen != i + 1:
            raise ArithmeticError("HIA returned an invalid final row token")
        return {"status": "Hit", "index": chosen - 1, "value_q24": values[chosen - 1]}

    def __enter__(self):
        return self

    def __exit__(self, kind, value, traceback):
        try:
            self._record(
                {
                    "kind": "terminal",
                    "calls": self.calls,
                    "outcome": "completed" if kind is None else "failed",
                }
            )
        finally:
            self.journal.close()
            self.temporary.cleanup()
