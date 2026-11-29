"""The single bounded dictionary candidate; generation accounting is included."""
import hashlib
import os
import re
import struct
import sys
from array import array

import numpy as np

CAPACITY = 4096
MAX_TOKEN_BYTES = 64
MAX_RETAINED_BYTES = 1_048_576
DICT_CONTAINER_CEILING = 262_144
GENERATIONS, INSERTIONS, BYPASSES, PEAK_BYTES, PEAK_CONTAINER, FIXED_BYTES, BOUND_BYTES, FINAL_ENTRIES = range(8)


def _initialize_accounting(cache, prefix, get_mapping, accounting):
    # Called once per features() invocation, never once per lookup.
    if sys.implementation.name != "cpython" or sys.version_info[:3] != (3, 12, 14):
        raise ValueError("design bound requires the pinned CPython 3.12.14 runtime")
    if struct.calcsize("P") != 8:
        raise ValueError("design bound requires a 64-bit process")
    if os.environ.get("PYTHONHASHSEED") != "20261129":
        raise ValueError("the proposed future protocol requires its fixed hash seed")
    if accounting.itemsize != 8:
        raise ValueError("accounting requires unsigned 64-bit entries")
    accounting[FIXED_BYTES] = sum(sys.getsizeof(value) for value in (prefix, get_mapping, accounting))
    accounting[BOUND_BYTES] = (
        DICT_CONTAINER_CEILING
        + CAPACITY * (sys.getsizeof(bytes(MAX_TOKEN_BYTES + 1)) + sys.getsizeof(126))
        + accounting[FIXED_BYTES]
    )
    if accounting[BOUND_BYTES] > MAX_RETAINED_BYTES:
        raise ValueError("retained object structural bound exceeds 1 MiB")
    if sys.getsizeof(cache) > DICT_CONTAINER_CEILING:
        raise ValueError("empty dict violates the pinned container bound")


def _account_generation(cache, accounting):
    # No deletion or replacement occurs within a generation. On the pinned
    # CPython layout, this full/final state bounds that generation's retained
    # graph. Count every value per entry, conservatively overcounting shared
    # small integers, and include the actual dict's complete container size.
    entries = len(cache)
    container = sys.getsizeof(cache)
    if entries > CAPACITY or container > DICT_CONTAINER_CEILING:
        raise ValueError("dictionary capacity or container bound exceeded")
    retained = container + accounting[FIXED_BYTES]
    for key, code in cache.items():
        if type(key) is not bytes or len(key) > MAX_TOKEN_BYTES + 1:
            raise ValueError("invalid retained dictionary key")
        if type(code) is not int or not 0 <= code <= 126:
            raise ValueError("invalid retained bucket/sign code")
        retained += sys.getsizeof(key) + sys.getsizeof(code)
    if retained > accounting[BOUND_BYTES] or retained > MAX_RETAINED_BYTES:
        raise ValueError("retained object graph exceeds its structural bound")
    accounting[GENERATIONS] += 1
    accounting[INSERTIONS] += entries
    accounting[PEAK_BYTES] = max(accounting[PEAK_BYTES], retained)
    accounting[PEAK_CONTAINER] = max(accounting[PEAK_CONTAINER], container)
    accounting[FINAL_ENTRIES] = entries


def dict_cached_features(rows, config):
    result = np.zeros((len(rows), 64), dtype=np.float64)
    prefix = (config["seed_domain"] + "\0").encode()
    cache = {}
    get_mapping = cache.get
    accounting = array("Q", [0] * 8)
    _initialize_accounting(cache, prefix, get_mapping, accounting)
    for index, row in enumerate(rows):
        text = row["normalized_text"]
        vector = result[index]
        for token in re.findall(r"\w+", text, flags=re.UNICODE):
            raw = token.encode()
            if len(raw) <= MAX_TOKEN_BYTES:
                key = b"\x00" + raw
                code = get_mapping(key)
                if code is None:
                    digest = hashlib.sha256(prefix + b"w\0" + raw).digest()
                    code = (int.from_bytes(digest[:8], "big") % 32) | (64 if digest[8] & 1 else 0)
                    if len(cache) == CAPACITY:
                        _account_generation(cache, accounting)
                        cache.clear()
                    cache[key] = code
            else:
                accounting[BYPASSES] += 1
                digest = hashlib.sha256(prefix + b"w\0" + raw).digest()
                code = (int.from_bytes(digest[:8], "big") % 32) | (64 if digest[8] & 1 else 0)
            vector[code & 63] += 1.0 if code & 64 == 0 else -1.0
        padded = "^" + text + "$"
        for width in (3, 4):
            domain = prefix + f"c{width}\0".encode()
            key_domain = b"\x01" if width == 3 else b"\x02"
            for offset in range(len(padded) - width + 1):
                raw = padded[offset:offset + width].encode()
                if len(raw) <= MAX_TOKEN_BYTES:
                    key = key_domain + raw
                    code = get_mapping(key)
                    if code is None:
                        digest = hashlib.sha256(domain + raw).digest()
                        code = (32 + int.from_bytes(digest[:8], "big") % 31) | (64 if digest[8] & 1 else 0)
                        if len(cache) == CAPACITY:
                            _account_generation(cache, accounting)
                            cache.clear()
                        cache[key] = code
                else:
                    accounting[BYPASSES] += 1
                    digest = hashlib.sha256(domain + raw).digest()
                    code = (32 + int.from_bytes(digest[:8], "big") % 31) | (64 if digest[8] & 1 else 0)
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
    _account_generation(cache, accounting)
    observation = {
        "implementation_id": "dict4096-full-clear-design-v1",
        "capacity": CAPACITY, "max_token_utf8_bytes": MAX_TOKEN_BYTES,
        "generations_including_final": int(accounting[GENERATIONS]),
        "full_table_clears": int(accounting[GENERATIONS]) - 1,
        "eligible_mapping_misses_derived_from_insertions": int(accounting[INSERTIONS]),
        "long_token_bypasses": int(accounting[BYPASSES]),
        "final_entries": int(accounting[FINAL_ENTRIES]),
        "fixed_retained_object_bytes": int(accounting[FIXED_BYTES]),
        "observed_conservative_peak_retained_bytes": int(accounting[PEAK_BYTES]),
        "observed_max_dict_container_bytes": int(accounting[PEAK_CONTAINER]),
        "structural_maximum_retained_bytes": int(accounting[BOUND_BYTES]),
        "hard_retained_limit_bytes": MAX_RETAINED_BYTES,
        "scope": "retained cache objects only; shared values counted once per entry as an upper bound; excludes transient locals/report, allocator fragmentation, encoder arrays and process RSS",
        "request_and_hit_counts": "not instrumented per lookup in this candidate",
    }
    return (result, targets, labels, roles, identities), observation
