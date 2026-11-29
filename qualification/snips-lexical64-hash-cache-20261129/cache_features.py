"""The sole candidate: a fresh, bounded, full-key-checked SHA mapping cache."""
import hashlib
import re
import sys
import zlib
from array import array

import numpy as np

SLOTS = 8192
MAX_TOKEN_BYTES = 64
MAX_RETAINED_BYTES = 1_048_576
DOMAIN_TAGS = (b"\x00", b"\x01", b"\x02")
HASH_DOMAINS = (b"w\0", b"c3\0", b"c4\0")
COUNTER_NAMES = (
    "requests", "hits", "misses", "bypasses", "evictions", "occupied",
    "current_key_bytes", "peak_key_bytes",
)
REQUESTS, HITS, MISSES, BYPASSES, EVICTIONS, OCCUPIED, CURRENT_BYTES, PEAK_BYTES = range(8)


class MappingCache:
    """Instance prefix binds the seed; a full domain/token key binds each entry."""

    __slots__ = ("prefix", "keys", "values", "counters")

    def __init__(self, prefix):
        self.prefix = prefix
        self.keys = [None] * SLOTS
        self.values = bytearray(SLOTS)
        self.counters = array("Q", [0] * len(COUNTER_NAMES))
        if self.counters.itemsize != 8:
            raise ValueError("cache counters require 64-bit unsigned array entries")
        if self.maximum_retained_bytes() > MAX_RETAINED_BYTES:
            raise ValueError("cache object bound exceeds the frozen 1 MiB limit")

    def fixed_retained_bytes(self):
        # Count None once, even when the list later becomes fully occupied.
        return sum(sys.getsizeof(value) for value in (
            self, self.prefix, self.keys, self.values, self.counters, None,
        ))

    def maximum_retained_bytes(self):
        # No retained key can exceed one domain byte plus 64 token bytes.
        return self.fixed_retained_bytes() + SLOTS * sys.getsizeof(bytes(MAX_TOKEN_BYTES + 1))

    def digest_code(self, domain, raw):
        digest = hashlib.sha256(self.prefix + HASH_DOMAINS[domain] + raw).digest()
        bucket = int.from_bytes(digest[:8], "big") % (32 if domain == 0 else 31)
        if domain:
            bucket += 32
        return bucket | (64 if digest[8] & 1 else 0)

    def lookup(self, domain, raw):
        self.counters[REQUESTS] += 1
        if len(raw) > MAX_TOKEN_BYTES:
            self.counters[BYPASSES] += 1
            return self.digest_code(domain, raw)
        key = DOMAIN_TAGS[domain] + raw
        slot = zlib.crc32(key) & (SLOTS - 1)
        prior = self.keys[slot]
        if prior == key:
            self.counters[HITS] += 1
            return self.values[slot]
        self.counters[MISSES] += 1
        code = self.digest_code(domain, raw)
        current = self.counters[CURRENT_BYTES]
        if prior is None:
            self.counters[OCCUPIED] += 1
        else:
            self.counters[EVICTIONS] += 1
            current -= sys.getsizeof(prior)
        current += sys.getsizeof(key)
        self.keys[slot] = key
        self.values[slot] = code
        self.counters[CURRENT_BYTES] = current
        if current > self.counters[PEAK_BYTES]:
            self.counters[PEAK_BYTES] = current
        return code

    def report(self):
        counter_values = {name: int(value) for name, value in zip(COUNTER_NAMES, self.counters, strict=True)}
        measured_keys = sum(sys.getsizeof(key) for key in self.keys if key is not None)
        if measured_keys != counter_values["current_key_bytes"]:
            raise ValueError("retained key accounting mismatch")
        if counter_values["occupied"] != sum(key is not None for key in self.keys):
            raise ValueError("cache occupancy accounting mismatch")
        if counter_values["requests"] != sum(counter_values[name] for name in ("hits", "misses", "bypasses")):
            raise ValueError("cache lookup accounting mismatch")
        fixed = self.fixed_retained_bytes()
        maximum = self.maximum_retained_bytes()
        peak = fixed + counter_values["peak_key_bytes"]
        if peak > maximum or maximum > MAX_RETAINED_BYTES:
            raise ValueError("cache retained object limit exceeded")
        return {
            "enabled": True, "slots": SLOTS, "max_token_utf8_bytes": MAX_TOKEN_BYTES,
            "namespace_prefix_sha256": hashlib.sha256(self.prefix).hexdigest(),
            "counters": counter_values, "fixed_retained_bytes": fixed,
            "observed_final_retained_bytes": fixed + measured_keys,
            "observed_peak_retained_bytes": peak, "proven_maximum_retained_bytes": maximum,
            "hard_retained_limit_bytes": MAX_RETAINED_BYTES, "retained_limit_gate": True,
            "scope": "cache instance and retained containers/keys only; excludes shared class/module objects, transient locals/report and feature matrices; not process RSS",
        }


def cached_features(rows, config):
    result = np.zeros((len(rows), 64), dtype=np.float64)
    prefix = (config["seed_domain"] + "\0").encode()
    cache = MappingCache(prefix)
    for index, row in enumerate(rows):
        text = row["normalized_text"]
        vector = result[index]
        for token in re.findall(r"\w+", text, flags=re.UNICODE):
            code = cache.lookup(0, token.encode())
            vector[code & 63] += 1.0 if code & 64 == 0 else -1.0
        padded = "^" + text + "$"
        for width in (3, 4):
            for offset in range(len(padded) - width + 1):
                code = cache.lookup(width - 2, padded[offset:offset + width].encode())
                vector[code & 63] += 1.0 if code & 64 == 0 else -1.0
        for channel in (vector[:32], vector[32:63]):
            norm = np.linalg.norm(channel)
            if norm:
                channel /= norm
        vector[63] = 1.0
        vector /= np.linalg.norm(vector)
    if not np.isfinite(result).all() or np.max(np.abs(result)) > 1.0:
        raise ValueError("invalid fixed features")
    result.flags.writeable = False
    labels = np.array([config["labels"].index(row["label"]) for row in rows], dtype=np.int64)
    targets = np.eye(7, dtype=np.float64)[labels]
    roles = np.array([row["role"] for row in rows])
    identities = [hashlib.sha256((row["source_id"] + "\0" + row["normalized_sha256"]).encode()).digest() for row in rows]
    return (result, targets, labels, roles, identities), cache.report()
