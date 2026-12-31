"""Bounded whole-observation reuse for one trusted serial process; exact full-byte keys."""
from fractions import Fraction as F
import hashlib
import re
import time

import hcsn_io as io
from exact_endpoint_codec import check_fraction

CAPACITY = 28
REQUEST_CAP = 141
IDENTITY_CAP = 65536
INPUT_CAP = 8192
RETAINED_WIRE_CAP = 4194304

class Rejected(ValueError):
    pass

def need(ok, message):
    if not ok:
        raise Rejected(message)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

class WholeObservationCache:
    """No eviction, retries or concurrent producers; a failed evaluated miss poisons this instance."""
    def __init__(self, oracle, progress):
        need(callable(oracle) and type(progress) is dict and not progress, "fresh cache and callable oracle")
        self._oracle, self._progress = oracle, progress
        self._entries, self._busy, self._failed = {}, False, False
        progress.update(schema="hepta.hcsn.coalesced.cache.v2", status="ready", records=[],
            counts={"logical_attempted": 0, "logical_returned": 0,
                "lookups_attempted": 0, "lookups_completed": 0, "hits": 0, "misses": 0,
                "miss_evaluations_attempted": 0, "miss_evaluations_returned": 0,
                "misses_completed": 0, "misses_failed": 0, "insertions_attempted": 0,
                "insertions_completed": 0, "insertions_rolled_back": 0,
                "identity_serializations": 0, "input_serializations": 0,
                "payload_serializations": 0, "explicit_sha256_calls": 0,
                "serialized_key_bytes_processed": 0, "payload_bytes_encoded": 0},
            retained_entries=0, retained_wire_bytes=0, capacity=CAPACITY, evictions=0,
            failed_miss_retry_allowed=False, physical_network_measured=False,
            cost={"cpu_seconds_including_oracle": 0.0, "wall_seconds_including_oracle": 0.0})
        self._counts = progress["counts"]

    def lookup(self, coordinates, purpose, identity):
        counts, progress = self._counts, self._progress
        counts["logical_attempted"] += 1
        row = {"logical_index": len(progress["records"]), "purpose": purpose, "status": "started",
               "hit": False, "miss_evaluation_attempted": False, "miss_evaluation_returned": False}
        progress["records"].append(row)
        started, cpu = time.perf_counter(), time.process_time()
        before_entries = self._entries
        owns_busy = evaluated = False
        answer = None
        try:
            need(counts["logical_attempted"] <= REQUEST_CAP, "logical cache request cap")
            need(not self._failed, "prior evaluated miss failed; no retry")
            need(not self._busy, "trusted serial cache forbids reentry or concurrent producers")
            need(type(purpose) is str and 1 <= len(purpose) <= 128, "bounded request purpose")
            need(type(identity) is dict and set(identity) ==
                 {"context", "profile", "graph", "arithmetic", "precision"}, "complete cache identity")
            need(type(identity["context"]) is str and re.fullmatch("[0-9a-f]{64}", identity["context"]),
                 "context digest")
            need(all(type(identity[key]) is dict and identity[key] for key in
                     ("profile", "graph", "arithmetic", "precision")), "nonempty identity components")
            profile_raw = io.canonical(identity["profile"])
            need(len(profile_raw) <= IDENTITY_CAP, "profile byte cap")
            counts["explicit_sha256_calls"] += 1
            need(sha(profile_raw) == identity["context"], "context/profile exact identity")
            identity_raw = io.canonical(identity)
            counts["identity_serializations"] += 1
            need(len(identity_raw) <= IDENTITY_CAP, "complete identity byte cap")
            need(type(coordinates) is tuple and len(coordinates) == 7, "complete seven-coordinate input")
            for value in coordinates:
                check_fraction(value)
                d = value.denominator
                need(abs(value) <= F(1, 100000) and d & (d-1) == 0 and d.bit_length() <= 49,
                     "fixed in-box dyadic grid input")
            point_raw = io.canonical(coordinates)
            counts["input_serializations"] += 1
            need(len(point_raw) <= INPUT_CAP, "complete input byte cap")
            key = (identity_raw, point_raw)  # Full bytes, never digest-only equality.
            key_wire = len(identity_raw).to_bytes(8, "big") + identity_raw + point_raw
            counts["serialized_key_bytes_processed"] += len(key_wire)
            counts["explicit_sha256_calls"] += 3
            row.update(identity_sha256=sha(identity_raw), input_digest=sha(point_raw),
                       key_sha256=sha(key_wire), key_wire_bytes=len(key_wire),
                       context=identity["context"])
            counts["lookups_attempted"] += 1
            entry = self._entries.get(key)
            counts["lookups_completed"] += 1
            if entry is not None:
                counts["hits"] += 1
                row.update(status="hit", hit=True, source_miss_index=entry["source_miss_index"],
                    intervals_sha256=entry["intervals_sha256"], payload_bytes=entry["payload_bytes"])
                answer = entry["intervals"]
            else:
                counts["misses"] += 1
                need(len(self._entries) < CAPACITY, "cache capacity; no eviction or evaluation")
                self._busy = owns_busy = True
                evaluated = True
                counts["miss_evaluations_attempted"] += 1
                source_index = counts["miss_evaluations_attempted"] - 1
                row.update(miss_evaluation_attempted=True, source_miss_index=source_index)
                t, c = time.perf_counter(), time.process_time()
                try:
                    values = self._oracle(coordinates, purpose)
                    counts["miss_evaluations_returned"] += 1
                    row["miss_evaluation_returned"] = True
                finally:
                    row.update(oracle_wall_seconds=time.perf_counter()-t, oracle_cpu_seconds=time.process_time()-c)
                need(type(values) in (list, tuple) and len(values) == 7, "complete seven interval payload")
                immutable = []
                for pair in values:
                    need(type(pair) in (list, tuple) and len(pair) == 2, "interval pair")
                    low, high = (check_fraction(value) for value in pair)
                    need(low <= high, "ordered complete interval payload")
                    immutable.append((low, high))
                immutable = tuple(immutable)
                payload_raw = io.canonical(immutable)
                counts["payload_serializations"] += 1
                counts["payload_bytes_encoded"] += len(payload_raw)
                counts["explicit_sha256_calls"] += 1
                payload_sha = sha(payload_raw)
                wire_bytes = len(key_wire) + len(payload_raw)
                old_bytes = sum(item["wire_bytes"] for item in self._entries.values())
                need(old_bytes + wire_bytes <= RETAINED_WIRE_CAP, "retained canonical-byte cap")
                entry = {"intervals": immutable, "intervals_sha256": payload_sha,
                    "source_miss_index": source_index, "payload_bytes": len(payload_raw), "wire_bytes": wire_bytes}
                counts["insertions_attempted"] += 1
                replacement = dict(self._entries); replacement[key] = entry
                self._entries = replacement
                counts["insertions_completed"] += 1
                counts["misses_completed"] += 1
                row.update(status="miss_completed", intervals_sha256=payload_sha, payload_bytes=len(payload_raw))
                answer = immutable
        except BaseException as error:
            if self._entries is not before_entries:
                self._entries = before_entries
                counts["insertions_rolled_back"] += 1
            if evaluated:
                self._failed = True
                counts["misses_failed"] += 1
                progress["status"] = "failed_evaluated_miss"
            row.update(status="failed", error_type=type(error).__name__, error=str(error))
            raise
        finally:
            if owns_busy:
                self._busy = False
            progress["retained_entries"] = len(self._entries)
            progress["retained_wire_bytes"] = sum(item["wire_bytes"] for item in self._entries.values())
            row.update(retained_entries_after=len(self._entries),
                       cpu_seconds=time.process_time()-cpu, wall_seconds=time.perf_counter()-started)
            progress["cost"]["cpu_seconds_including_oracle"] += row["cpu_seconds"]
            progress["cost"]["wall_seconds_including_oracle"] += row["wall_seconds"]

        counts["logical_returned"] += 1
        return answer
