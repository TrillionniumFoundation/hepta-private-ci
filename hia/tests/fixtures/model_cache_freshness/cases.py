"""Full cache inputs; all expected answers come from actual Rust execution."""
import copy
import hashlib
import json
from pathlib import Path

U64_MAX = (1 << 64) - 1
MIN_SECONDS = -8_334_601_228_800
MAX_SECONDS = 8_210_266_876_799
TTL_MAX_SECONDS = 9_223_372_036_854_775
TTL_MAX_NANOSECONDS = 807_000_000

def instant(seconds, nanoseconds=0):
    return {"seconds": seconds, "nanoseconds": nanoseconds}

def request(fetched, ttl, now=(0, 0), phase=0):
    return [1, phase, fetched[0] & U64_MAX, fetched[1], ttl[0], ttl[1],
            now[0] & U64_MAX, now[1], 0, 0]

def make(catalog_path):
    catalog = json.loads(Path(catalog_path).read_bytes())
    assert isinstance(catalog["models"], list) and catalog["models"]
    rows = []
    def add(operation, *, fetched=(0, 0), ttl=(300, 0), now=(0, 0),
            version="v1", expected="v1", setup="missing", models=None,
            etag="original-etag", raw="", clock=None):
        entry = {"fetched_at": "1970-01-01T00:00:00Z", "etag": etag,
                 "client_version": version, "models": [] if models is None else copy.deepcopy(models)}
        values = clock if clock is not None else [instant(*now), instant(now[0] + 1, 123_456_789)]
        rows.append({"id": "object-" + str(len(rows)), "operation": operation,
                     "entry": entry, "fetched": instant(*fetched),
                     "ttl_seconds": ttl[0], "ttl_nanoseconds": ttl[1],
                     "expected_version": expected, "clock": values,
                     "setup": {"kind": setup, "raw": raw}})
    ttls = [(0, 0), (0, 1), (0, 999_999_999), (1, 0), (1, 1),
            (300, 0), (TTL_MAX_SECONDS, TTL_MAX_NANOSECONDS - 1),
            (TTL_MAX_SECONDS, TTL_MAX_NANOSECONDS),
            (TTL_MAX_SECONDS, TTL_MAX_NANOSECONDS + 1),
            (TTL_MAX_SECONDS + 1, 0), (U64_MAX, 999_999_999)]
    timeline = [(0, 0), (0, 1), (-1, 999_999_999), (59, 999_999_999),
                (59, 1_000_000_000), (59, 1_999_999_999), (-1, 1_999_999_999),
                (-86_401, 1_000_000_000), (86_399, 1_999_999_999),
                (MIN_SECONDS, 0), (MAX_SECONDS, 999_999_999)]
    for fetched in timeline:
        for now in [(fetched[0] - 1, 999_999_999), (fetched[0], 0),
                    (fetched[0], 999_999_999), (fetched[0] + 1, 0), (0, 0)]:
            if MIN_SECONDS <= now[0] <= MAX_SECONDS:
                for ttl in ttls:
                    add("freshness", fetched=fetched, ttl=ttl, now=now)
    for operation in ("load", "refresh"):
        for age in (-1, 0, 1, 149, 150, 151, 299, 300, 301):
            for ttl in ((0, 0), (0, 1), (1, 1), (300, 0),
                        (TTL_MAX_SECONDS, TTL_MAX_NANOSECONDS),
                        (TTL_MAX_SECONDS, TTL_MAX_NANOSECONDS + 1)):
                add(operation, fetched=(10_000, 987_654_321), ttl=ttl,
                    now=(10_000 + age, 987_654_321), setup="entry")
        for version in (None, "", "v1", "different", "版本-α", "v1\u0000tail"):
            add(operation, fetched=(10, 0), now=(11, 0), setup="entry",
                version=version, expected="v1", models=catalog["models"][:1])
        for setup in ("missing", "directory", "nonempty-directory", "parent-file"):
            add(operation, setup=setup)
        for raw in ("", "{", "[]", "null", "{\"models\":[]}",
                    "{\"fetched_at\":\"not-a-timestamp\",\"models\":[]}",
                    "{\"fetched_at\":\"1970-01-01T00:00:00Z\",\"models\":false}",
                    "{\"fetched_at\":\"1970-01-01T00:00:00Z\",\"models\":[],\"client_version\":4}"):
            add(operation, setup="raw", raw=raw)
        for stamp in ("1970-01-01 00:00:00Z", "1970-01-01T00:00:00+00:00",
                      "1969-12-31T23:59:60.123456789Z"):
            raw = json.dumps({"fetched_at": stamp, "models": [], "client_version": "v1"})
            add(operation, setup="raw", raw=raw, now=(0, 0))
    for setup in ("missing", "entry", "raw", "directory", "nonempty-directory", "parent-file"):
        add("store", setup=setup, raw="old malformed cache", models=catalog["models"][:2],
            fetched=(-1, 1_234_567_890))
    for operation in ("load", "refresh", "store"):
        add(operation, setup="entry", fetched=(1, 0), now=(500, 0),
            ttl=(1000 if operation == "load" else 300, 0),
            models=catalog["models"][:1], etag="complete-object-" + "x" * 1_050_000)
    add("load", setup="entry", models=catalog["models"], now=(1, 0))
    add("refresh", setup="entry", fetched=(100, 0), now=(251, 0),
        expected="different-version-is-intentionally-ignored", version="v1",
        clock=[instant(251, 0), instant(77, 222_333_444)])
    numeric_times = timeline + [(60, 0), (-60, 0), (86_400, 0), (-86_400, 0)]
    for fetched in numeric_times:
        for ttl in ttls:
            rows.append({"id": "numeric-" + str(len(rows)), "operation": "numeric",
                         "request_words": request(fetched, ttl)})
        for now in numeric_times:
            for ttl in ((0, 1), (1, 0), (300, 0),
                        (TTL_MAX_SECONDS, TTL_MAX_NANOSECONDS)):
                rows.append({"id": "numeric-" + str(len(rows)), "operation": "numeric",
                             "request_words": request(fetched, ttl, now, 1)})
    invalid = []
    valid = request((59, 1_000_000_000), (1, 0), (60, 0), 1)
    mutations = {
        0: (0, 2, U64_MAX), 1: (2, U64_MAX),
        2: ((MIN_SECONDS - 1) & U64_MAX, MAX_SECONDS + 1, 1 << 63, (1 << 63) - 1),
        3: (2_000_000_000, U64_MAX), 5: (1_000_000_000, U64_MAX),
        6: ((MIN_SECONDS - 1) & U64_MAX, MAX_SECONDS + 1),
        7: (1_000_000_000, 2_000_000_000, U64_MAX),
        8: (1, U64_MAX), 9: (1, U64_MAX),
    }
    for index, values in mutations.items():
        for value in values:
            mutated = valid.copy()
            mutated[index] = value
            invalid.append(mutated)
    invalid += [request((0, 1_000_000_000), (1, 0)),
                request((0, 0), (0, 0), (0, 0), 1),
                request((0, 0), (U64_MAX, 0), (0, 0), 1),
                request((0, 0), (1, 0), (1, 0), 0), valid[:-1], valid + [0]]
    for words in invalid:
        rows.append({"id": "numeric-invalid-" + str(len(rows)), "operation": "numeric",
                     "request_words": words})
    assert len({row["id"] for row in rows}) == len(rows)
    return rows

def write(path, catalog_path):
    rows = make(catalog_path)
    raw = b"".join((json.dumps(row, ensure_ascii=False, sort_keys=True,
                              separators=(",", ":")) + "\n").encode() for row in rows)
    with Path(path).open("xb") as output:
        output.write(raw)
    objects = sum(row["operation"] != "numeric" for row in rows)
    return {"cases": len(rows), "whole_object_cases": objects,
            "numeric_reference_cases": len(rows) - objects, "bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest(),
            "largest_case_bytes": max(map(len, raw.splitlines())),
            "expected_results_embedded": False}
